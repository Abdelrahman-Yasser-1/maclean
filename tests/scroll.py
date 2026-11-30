"""Burst input must stay responsive, preserve steps, and leave a clean tty."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import re
import signal
import os
import subprocess
import tempfile
import time
import unittest

from dashboard import Terminal
from mouse import sgr

WHEELS = sgr(40, 12, 65) * 300


class ScrollFixtures(unittest.TestCase):
    def test_queued_folder_expansion_uses_updated_rows(self):
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / 'A/child').mkdir(parents=True)
            (Path(home) / 'B').mkdir()
            result = subprocess.run(['zsh', '-c', r'''
                source <(sed '/^# ---* main --/,$d' "$1")
                screen_size() { W=120 H=32; frame_area; }
                paint() { :; }
                typeset -a FB_ROOTS FB_ROWS FB_DEPTH FB_PARENTS
                typeset -A FB_CHILDREN FB_LOADED FB_OPEN FB_CAN FB_NOTE FB_MORE FB_COUNT
                UI_MOUSE=1 UI_ASCII=1 DEMO=1 SCREEN=5 QUIT=0 RUN=0
                folder_browser_open scan_root
                FB_CUR=${FB_ROWS[(Ie)$HOME/A]}
                tui_loop
                print -r -- "focused:${FB_ROWS[FB_CUR]}"
                ''', 'folder-queue', str(Path(__file__).resolve().parents[1] / 'maclean')],
                input=b'\x1b[C\x1b[Bq', capture_output=True,
                env=dict(HOME=home, PATH='/usr/bin:/bin', NO_COLOR='1'), timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, b'')
            self.assertEqual(result.stdout.strip(), f'focused:{home}/A/child'.encode())

    def test_restore_drains_packets_arriving_after_mouse_disable(self):
        with tempfile.TemporaryDirectory() as home:
            process = subprocess.Popen(['zsh', '-c', r'''
                source <(sed '/^# ---* main --/,$d' "$1")
                tput() { print -r -- LEAVE; }
                stty() { print -r -- ECHO; }
                TTY=/dev/null UI_ENTERED=1 SAVED_STTY=fixture
                tui_restore
                rest=
                while read -ru 0 -k 1 -t 0.1 ch; do rest+=$ch; done
                print -r -- "residue:$rest"
                ''', 'restore-fixture', str(Path(__file__).resolve().parents[1] / 'maclean')],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                env=dict(HOME=home, PATH='/usr/bin:/bin', NO_COLOR='1'))
            self.addCleanup(lambda: process.poll() is None and process.kill())
            # Synchronize on the reporting-disable boundary, rather than startup time.
            disabled = process.stdout.read(len(b'\x1b[?1000l\x1b[?1006l\x1b[?25h'))
            self.assertEqual(disabled, b'\x1b[?1000l\x1b[?1006l\x1b[?25h')
            process.stdin.write(WHEELS[:240])
            process.stdin.flush()
            time.sleep(0.02)
            process.stdin.write(sgr(40, 12, 65))
            process.stdin.flush()
            stdout, stderr = process.communicate(timeout=2)
        self.assertEqual(process.returncode, 0, stderr)
        self.assertEqual(stderr, b'')
        self.assertEqual(stdout, b'LEAVE\nECHO\nresidue:\n')

    def test_real_input_loop_coalesces_and_preserves_every_step_and_key(self):
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(['zsh', '-c', r'''
                source <(sed '/^# ---* main --/,$d' "$1")
                screen_size() { (( sizes++ )); W=120 H=32; frame_area; }
                paint() { (( frames++ )); }
                for i in {1..400}; do
                  target Fixture item-$i "Item $i" "$HOME/cache-$i" : '' ''
                  T_KB[i]=$i T_SEL[i]=0
                done
                build_rows
                P_SORT=size P_FILTER=all
                SCREEN=2 CUR=1 OFF=0 UI_MOUSE=1 UI_ASCII=1 DEMO=1
                QUIT=0 RUN=0 UI_RESIZED=0 frames=0 sizes=0
                tui_loop
                print -r -- "cursor:$CUR frames:$frames sizes:$sizes selected:${T_SEL[100]}"
                ''', 'scroll-fixture', str(Path(__file__).resolve().parents[1] / 'maclean')],
                input=WHEELS + b' ' + b'q', capture_output=True,
                env=dict(HOME=home, PATH='/usr/bin:/bin', NO_COLOR='1'), timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b'')
        match = re.search(rb'cursor:(\d+) frames:(\d+) sizes:(\d+) selected:(\d+)', result.stdout)
        self.assertIsNotNone(match, result.stdout)
        cursor, frames, sizes, selected = map(int, match.groups())
        self.assertEqual(cursor, 302)
        self.assertEqual(selected, 1)  # row 301 is Item 100 (descending size)
        self.assertLess(frames, 80)
        self.assertLess(sizes, 80)


class ScrollTests(unittest.TestCase):
    def terminal(self):
        def seed(home, config):
            (config / 'config.zsh').write_text('UI_MOUSE=1\nUI_ICONS=ascii\n')
            (config / 'targets.zsh').write_text(''.join(
                f'target Scroll scroll-{i:03} "Scroll item {i:03}" '
                f'"$HOME/cache-{i}" : "" ""\n' for i in range(90)))
        t = Terminal(self, 120, ['pick'], fixture=seed, no_color=True,
                     ascii_icons=True, record_residue=True)
        t.settle()
        return t

    def test_burst_preserves_cursor_with_far_fewer_frames(self):
        t = self.terminal()
        start = len(t.output)
        wheel_screen = t.press(WHEELS)
        frames = t.output[start:].count(b'\x1b[H')
        self.assertLess(frames, 80)
        t.press(b'g')
        key_screen = t.press(b'\x1b[B' * 300)
        focused = lambda s: next(line for line in s.splitlines() if line.lstrip().startswith('> '))
        self.assertEqual(focused(wheel_screen), focused(key_screen))
        self.assertEqual(focused(wheel_screen), focused(t.press(b'G')))
        t.send(b'q')
        self.assertEqual(t.wait(), 0)

    def test_burst_quit_is_fast_and_drains_late_packets(self):
        for key, codes in ((b'q', {0}), (b'\x03', {130, -signal.SIGINT}), (b'\x04', {0})):
            with self.subTest(key=key):
                t = self.terminal()
                started = time.monotonic()
                t.send(WHEELS + key + WHEELS[:240])
                # Packets arriving during shutdown must be drained too.
                time.sleep(0.02)
                t.send(sgr(40, 12, 65) * 10)
                self.assertIn(t.wait(), codes)
                self.assertLess(time.monotonic() - started, 1.5)
                self.assertEqual((t.home / 'residue').read_bytes(), b'')
                after = t.output.rsplit(b'\x1b[?1049l', 1)[-1]
                after = after.replace(b'\x1b[23;0;0t', b'')  # paired xterm rmcup
                self.assertNotIn(b'\x1b', after)
                self.assertNotIn(b'[<65;', after)
                self.assertNotIn(b'^[', after)
                # The only text allowed is the summary line, with the mascot's exit mark.
                text = after.strip()
                self.assertTrue(text == b'' or text.endswith((b'Nothing changed.', b'Stopped.')), text)
                self.assertNotRegex(text, rb'\[<|\d+;\d+[Mm]')


if __name__ == '__main__':
    unittest.main(verbosity=2)
