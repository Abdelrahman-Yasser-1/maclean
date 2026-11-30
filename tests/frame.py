"""Frame contracts, using disposable homes for both sourced renders and PTYs."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import ROOT, CSI, current_tab
from loading import real_terminal, loading
import folders
import mouse


class FrameFixtures(unittest.TestCase):
    def render(self, width, height, loading_screen=False, no_color=True, scene="1"):
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(['zsh', '-c', r'''
                width=$2 height=$3 loading_screen=$4 scene=$5
                source <(sed '/^# ---* main --/,$d' "$1")
                screen_size() { W=$width; H=$height; frame_area; }
                UI_ASCII=1; SCREEN=1; DEMO=1
                if [[ -z $NO_COLOR ]]; then
                  B=$'\e[1m' D=$'\e[2m' C=$'\e[36m' G=$'\e[32m' N=$'\e[0m'
                fi
                if [[ $loading_screen == yes ]]; then
                  LD_TITLE='Getting things ready' LD_STEP=2 LD_FOUND=31
                  LD_TOTAL=31 LD_DONE=18 LD_TICK=0 LD_AGE=0
                  MEASURE_BIG_I=1 MEASURE_BIG_KB=17196646 T_LABEL=('Gradle caches')
                  tui_loading_render
                else
                  target Fixture fixture 'Fixture cache' "$HOME/cache" : '' 'Rebuild later'
                  T_KB=(1024); T_SEL=(1); MAXKB=1024; build_rows
                  read_key() { KEY=esc; }
                  case $scene in
                    <->) SCREEN=$scene; tui_render ;;
                    help) help_overlay || : ;;
                    review) tui_review ;;
                    profile) tui_profile ;;
                    editor) SCREEN=5 SET_EDIT=age_days SET_INPUT=30; settings_render ;;
                    folders) SCREEN=5 SET_LIST=scan_root; settings_render ;;
                  esac
                fi
                ''', 'frame', str(ROOT / 'maclean'), str(width), str(height),
                'yes' if loading_screen else 'no', scene], capture_output=True,
                env=dict(HOME=home, PATH='/usr/bin:/bin:/usr/sbin:/sbin',
                         LC_ALL='en_US.UTF-8', **({'NO_COLOR': '1'} if no_color else {})), check=True)
        self.assertEqual(result.stderr, b'')
        return CSI.sub(b'', result.stdout).decode().replace('\r', '').splitlines()

    def test_loading_centered_without_tabs_at_all_sizes(self):
        for width in (150, 100, 80, 60, 45):
            for height in (40, 24, 12):
                with self.subTest(width=width, height=height):
                    lines = self.render(width, height, True)
                    text = '\n'.join(lines)
                    self.assertIn('maclean 1.1.0', text)
                    self.assertIn('Getting things ready', text)
                    self.assertIn('q Quit', text)
                    self.assertIn('Abdelrahman Yasser', text)
                    self.assertNotRegex(text, r'Overview|Clean up|Certificates|selected|free')
                    self.assertLessEqual(len(lines), height)
                    self.assertTrue(all(len(line) <= width for line in lines))
                    block = [line for line in lines if line.strip() and 'Yasser' not in line and 'q Quit' not in line]
                    left = min(len(line) - len(line.lstrip()) for line in block)
                    right = width - max(len(line) for line in block)
                    self.assertLessEqual(abs(left - right), 2)
                    first = next(i for i, line in enumerate(lines) if 'maclean 1.1.0' in line)
                    last = max(i for i, line in enumerate(lines) if line in block)
                    margin = int(height >= 16)
                    self.assertLessEqual(abs((first - margin) - (height - margin - 3 - last)), 2)
                    if height == 12:
                        self.assertNotIn('Sizes are remembered', text)

    def test_footer_gap_on_all_screens_with_compact_short_fallback(self):
        for height in (12, 15, 16, 24):
            for scene in ('1', '2', '3', '4', '5', '6'):
                for loading_screen in (False, True):
                    lines = self.render(100, height, loading_screen, scene=scene)
                    margin = int(height >= 16)
                    credit = height - margin - (3 if height >= 16 else 2)
                    self.assertIn('Yasser', lines[credit])
                    if height >= 16:
                        self.assertFalse(lines[credit + 1].strip())
                    self.assertIn('Quit', lines[height - margin - 1])

    def test_color_does_not_change_loading_alignment(self):
        self.assertEqual(self.render(100, 24, True, no_color=False),
                         self.render(100, 24, True))

    def test_padding_on_tabs_overlays_and_settings(self):
        for width in (100, 50):
            for scene in ('1', '2', '3', '4', '5', '6', 'help', 'review',
                          'profile', 'editor', 'folders'):
                with self.subTest(width=width, scene=scene):
                    lines = self.render(width, 24, scene=scene)
                    self.assertEqual(len(lines), 24)
                    self.assertFalse(lines[0].strip())
                    self.assertFalse(lines[-1].strip())
                    margin = 2 if width == 100 else 1
                    for line in lines:
                        self.assertFalse(line[:margin].strip())
                        self.assertLessEqual(len(line.rstrip()), width - margin)

    def test_loading_drops_biggest_after_tip_under_height_pressure(self):
        self.assertIn('Biggest so far', '\n'.join(self.render(100, 12, True)))
        self.assertNotIn('Biggest so far', '\n'.join(self.render(100, 10, True)))

    def test_mouse_packets_match_painted_tabs_rows_hints_and_credit(self):
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(['zsh', '-c', r'''
                source <(sed '/^# ---* main --/,$d' "$1")
                screen_size() { W=100 H=24; frame_area; }
                UI_ASCII=1 UI_MOUSE=1 SCREEN=2 CUR=1 MAXKB=1024
                target Fixture fixture 'Fixture cache' "$HOME/cache" : '' 'Rebuild later'
                T_KB=(1024); T_SEL=(0); build_rows
                tui_render
                for box in "${UI_MOUSE_HITS[@]}"; do
                  fields=(${=box})
                  mouse_read <<< "0;${fields[1]};${fields[2]}M"
                  print -r -- "BOX:$box|$KEY"
                done
                ''', 'mouse-frame', str(ROOT / 'maclean')],
                env=dict(HOME=home, PATH='/usr/bin:/bin:/usr/sbin:/sbin',
                         NO_COLOR='1', LC_ALL='en_US.UTF-8'),
                capture_output=True, check=True)
        self.assertEqual(result.stderr, b'')
        raw, boxes = result.stdout.split(b'\x1b[J', 1)
        lines = CSI.sub(b'', raw).decode().splitlines()
        seen = set()
        labels = {'screen:2': 'Clean up', 'row:1': 'Fixture cache',
                  '?': '? Keys', 'q': 'q Quit'}
        for record in boxes.decode().splitlines():
            coordinates, key = record.removeprefix('BOX:').split('|')
            x1, y1, x2, y2, action = coordinates.split()
            self.assertEqual(key, action)
            x1, y1, x2, y2 = map(int, (x1, y1, x2, y2))
            self.assertEqual(y1, y2)
            self.assertGreaterEqual(x1, 3)
            self.assertLessEqual(x2, 98)
            self.assertGreaterEqual(y1, 2)
            self.assertLessEqual(y2, 23)
            span = lines[y1 - 1][x1 - 1:x2]
            if action in labels:
                self.assertIn(labels[action], span)
                seen.add(action)
            if action == 'screen:6' and y1 == 21:
                self.assertEqual(span, 'Thoughtfully crafted by Abdelrahman Yasser')
                seen.add('credit')
        self.assertEqual(seen, {'screen:2', 'row:1', '?', 'q', 'credit'})

    def test_folder_browser_mouse_targets_match_painted_controls(self):
        for width in (150, 100, 80, 60, 45):
            for ascii_icons in (0, 1):
                with self.subTest(width=width, ascii_icons=ascii_icons), tempfile.TemporaryDirectory() as home:
                    (Path(home) / 'A/B').mkdir(parents=True)
                    (Path(home) / 'Projects').mkdir()
                    result = subprocess.run(['zsh', '-c', r'''
                        width=$2 ascii_icons=$3
                        source <(sed '/^# ---* main --/,$d' "$1")
                        typeset -a FB_ROOTS FB_ROWS FB_DEPTH FB_PARENTS
                        typeset -A FB_CHILDREN FB_LOADED FB_OPEN FB_CAN FB_NOTE FB_MORE FB_COUNT
                        screen_size() { W=$width H=32; frame_area; }
                        UI_ASCII=$ascii_icons UI_MOUSE=1 SCREEN=5
                        folder_browser_open scan_root
                        FB_CUR=${FB_ROWS[(Ie)$HOME/A]}
                        KEY=right; folder_browser_key
                        settings_render
                        for box in "${UI_MOUSE_HITS[@]}"; do
                          fields=(${=box})
                          [[ ${fields[5]} == fb* ]] || continue
                          mouse_read <<< "0;${fields[1]};${fields[2]}M"
                          print -r -- "BOX:$box|$KEY"
                        done
                        ''', 'folder-frame', str(ROOT / 'maclean'), str(width), str(ascii_icons)],
                        env=dict(HOME=home, PATH='/usr/bin:/bin:/usr/sbin:/sbin',
                                 NO_COLOR='1', LC_ALL='en_US.UTF-8'), capture_output=True, check=True)
                    self.assertEqual(result.stderr, b'')
                    raw, boxes = result.stdout.split(b'\x1b[J', 1)
                    screen = CSI.sub(b'', raw).decode()
                    lines = screen.splitlines()
                    # Exercise the PTY helper against actual paints even without tty ioctls.
                    class PaintedTerminal:
                        def __init__(self):
                            self.keys = []

                        def press(self, keys):
                            self.keys.append(keys)
                            return screen

                    terminal = PaintedTerminal()
                    folders.FolderTests.focus(self, terminal, 'A')
                    row, line = next((r, l) for r, l in enumerate(lines, 1)
                                     if re.search(r'\[ \] +[▾-] A(\s|$)', l))
                    self.assertEqual(terminal.keys[-1], f'\x1b[<0;{line.index("A")+1};{row}M'.encode())
                    seen = set()
                    for record in boxes.decode().splitlines():
                        coordinates, key = record.removeprefix('BOX:').split('|')
                        x1, y1, x2, y2, action = coordinates.split()
                        self.assertEqual(key, action)
                        x1, y1, x2, y2 = map(int, (x1, y1, x2, y2))
                        self.assertEqual(y1, y2)
                        span = lines[y1 - 1][x1 - 1:x2]
                        kind = action.split(':')[0]
                        if kind == 'fbchoose':
                            self.assertRegex(span, r'^\[[ x]\]$')
                        elif kind == 'fbexpand':
                            self.assertIn(span, (' ', '+', '-', '▸', '▾'))
                        else:
                            self.assertIn('[', span)
                        seen.add(kind)
                    self.assertEqual(seen, {'fbchoose', 'fbexpand', 'fbfocus'})

    def test_resize_invalidates_hits_when_inner_height_stays_the_same(self):
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(['zsh', '-c', r'''
                source <(sed '/^# ---* main --/,$d' "$1")
                screen_size() { W=100 H=15; frame_area; }
                UI_MOUSE=1; screen_size; mouse_frame_begin; mouse_hit 1 1 5 1 q
                # 15 and 17 outer rows both have 15 inner rows, but the origin moves.
                screen_size() { W=100 H=17; frame_area; }
                UI_RESIZED=0; mouse_read <<< '0;3;1M'
                print -r -- "key:$KEY hits:${#UI_MOUSE_HITS}"
                ''', 'stale-mouse', str(ROOT / 'maclean')],
                env=dict(HOME=home, PATH='/usr/bin:/bin', NO_COLOR='1'),
                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.strip(), 'key:resize hits:0')

    def test_padding_and_outer_minimum(self):
        for width in (100, 50, 40):
            lines = self.render(width, 24)
            self.assertEqual(len(lines), 24)
            self.assertFalse(lines[0].strip())
            self.assertFalse(lines[-1].strip())
            margin = 2 if width >= 60 else 1
            for line in lines:
                self.assertFalse(line[:margin].strip())
                self.assertLessEqual(len(line.rstrip()), width - margin)
            self.assertNotIn('Make the window', '\n'.join(lines))
        self.assertIn('Make the window at least 40 × 10 (now 36 × 9).', ' '.join(' '.join(self.render(36, 9)).split()))


class FramePTY(unittest.TestCase):
    def test_tabs_only_after_loading_and_refresh_uses_same_frame(self):
        t = real_terminal(self, 100)
        screen = t.until(loading)
        self.assertNotIn('Overview', screen)
        self.assertIn('q Quit', screen)
        screen = t.until(lambda s: 'You can free about' in s)
        self.assertEqual(current_tab(screen), 'Overview')
        screen = t.until(lambda s: 'Measuring again' in s, b'r')
        self.assertNotIn('Overview', screen)
        t.send(b'q')
        self.assertEqual(t.wait(), 0)

    def test_padded_tabs_rows_and_hints(self):
        helper = mouse.MouseTests()
        helper._cleanups = self._cleanups
        t = helper.terminal(['pick', '--dry-run'], width=100)
        screen = t.frame()
        for label in ('Overview', 'Clean up', 'DerivedData (all projects)', 'Review'):
            screen = helper.click(t, screen, label, last=label == 'Review')
            lines = screen.splitlines()
            self.assertFalse(lines[0].strip())
            self.assertFalse(lines[-1].strip())
            self.assertTrue(all(not line[:2].strip() and len(line.rstrip()) <= 98 for line in lines))
        self.assertIn('Review dry run', screen)
        helper.assert_untouched(t)
        t.send(b'q')
        self.assertEqual(t.wait(), 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
