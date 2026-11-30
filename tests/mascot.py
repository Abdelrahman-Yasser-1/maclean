"""Mascot integration on disposable controlling terminals; never use the real HOME."""
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import tempfile
import statistics
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard
from dashboard import Terminal, current_tab, ROOT, CSI
import loading

ART = re.compile('[▀▄█]')


def fixture(home, config):
    # Real settings parser, demo measurements. No cleanup or real keychain access.
    (config / 'settings.zsh').write_text('setup_done = on\n')


class EngineTests(unittest.TestCase):
    def run_engine(self, body, **extra):
        with tempfile.TemporaryDirectory() as home:
            env = dict(HOME=home, PATH='/usr/bin:/bin:/usr/sbin:/sbin',
                       LC_ALL='en_US.UTF-8', TERM='xterm-256color')
            env.update(extra)
            result = subprocess.run(['zsh', '-c', r"""
                source <(sed '/^# ---* main --/,$d' "$1")
                """ + body, 'mascot-fixture', str(ROOT/'maclean')],
                env=env, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertEqual(result.stderr, b'')
        return result.stdout

    def test_narrow_status_keeps_message_before_optional_mark(self):
        data = self.run_engine(r"""
        functions[mascot_enabled]=${functions[mascot_enabled]/'-t 1'/'-n fixture'}
        TUI_MASCOT=1 W=48 H=30 UI_ASCII=1
        HINTS=(enter 'enter Review' '?' '? Keys' q 'q Quit') HINT_PIN=('?' q)
        say warning 'Select something first (space selects, a selects all safe caches).'
        shell_status; print -r -- "$LN"
        """, NO_COLOR='1')
        self.assertIn('Select something first', data.decode())

    def test_review_content_stays_beside_mascot_without_reserved_rows(self):
        data = self.run_engine(r"""
        functions[mascot_enabled]=${functions[mascot_enabled]/'-t 1'/'-n fixture'}
        TUI_MASCOT=1 UI_MOUSE=0 SCREEN=2 ANIMATION=off
        screen_size() { W=120 H=30 X0=0 Y0=0; }
        read_key() { KEY=esc; }
        REVIEW_GO='y Clean up' PAGES_KIND= LY_PANE=0
        picker_pages review 'Review cleanup' $'n\tYou are about to free 2 MB.' $'n\tFixture item' || true
        """, NO_COLOR='1')
        rows = CSI.sub(b'', data).decode().splitlines()
        self.assertIn('You are about to free 2 MB.', rows[4])
        self.assertRegex(rows[4], '[▀▄█]')
        self.assertIn('Fixture item', rows[5])

    def test_padded_certificate_rows_allow_corner_without_losing_content(self):
        data = self.run_engine(r"""
        functions[mascot_enabled]=${functions[mascot_enabled]/'-t 1'/'-n fixture'}
        TUI_MASCOT=1 W=120 H=30 LY_BODY=26 UI_ASCII=0 ANIMATION=off
        BODY=("$(printf '%-120s' 'Code signing')" "$(printf '%-120s' '1 needs attention')" '' '' '')
        mascot_corner warning
        print -- "$M_VISIBLE:$M_STATE"
        """, NO_COLOR='1')
        self.assertIn(b'1:warning', data)

    def test_exit_message_is_on_second_mark_row(self):
        data = self.run_engine(r"""
        functions[mascot_enabled]=${functions[mascot_enabled]/'-t 1'/'-n fixture'}
        TUI_MASCOT=1 UI_ASCII=0
        mascot_exit 'Nothing changed.'
        """, NO_COLOR='1')
        rows = data.decode().splitlines()
        self.assertEqual(len(rows), 2)
        self.assertRegex(rows[1], r'^[▀▄█ ]{6} Nothing changed\.$')

    def test_concerned_brows_raise_the_inner_ends_at_every_face_size(self):
        data = self.run_engine(r"""
        for sz in compact large showcase; do
          for st in warning error analyzing; do
            mascot_bitmap $sz $st 1; print -r -- "$sz $st $REPLY"
          done
        done
        """)
        # Pixel coordinates are read from the approved face, independent of deltas.
        faces = {'compact': (14, (3, 5, 8, 10), (3, 2)),
                 'large': (26, (5, 7, 15, 17), (7, 6)),
                 'showcase': (40, (8, 12, 22, 26), (11, 10))}
        for line in data.decode().splitlines():
            size, state, bitmap = line.split()
            width, (lo, li, ri, ro), (low, high) = faces[size]
            def pixel(x, y):
                return bitmap[(y//2*width+x)*2+y%2]
            if state in ('warning', 'error'):
                raised = high - (state == 'error' and size != 'compact')
                for x, y in ((lo, low), (li, raised), (ri, raised), (ro, low)):
                    self.assertEqual(pixel(x,y), 'k', (size,state,x,y))
                self.assertNotEqual(pixel(li,low), 'k', (size,state,'angry left brow'))
                self.assertNotEqual(pixel(ri,low), 'k', (size,state,'angry right brow'))
            else:
                self.assertEqual(pixel(li,high), 'k', (size,state))
                self.assertNotEqual(pixel(ri,high), 'k', (size,state))

    def test_settings_reset_repaints_default_after_demo_editor(self):
        data = self.run_engine(r"""
        functions[mascot_enabled]=${functions[mascot_enabled]/'-t 1'/'-n fixture'}
        TUI_MASCOT=1 DEMO=1 UI_MOUSE=0 SCREEN=5 SET_CUR=2 SET_OFF=0
        screen_size() { W=146 H=30 X0=2 Y0=1; }
        settings_render
        KEY=right; tui_key; settings_render
        KEY=enter; tui_key
        KEY=2; tui_key; KEY=1; tui_key; KEY=enter; tui_key; settings_render
        KEY=x; tui_key; settings_render
        """, NO_COLOR='1')
        frames = data.split(b'\x1b[J')
        self.assertEqual(len(frames), 5)
        for frame in frames[:-1]:
            self.assertIn(b'q Quit', frame)
        edited = CSI.sub(b'', frames[-3]).decode()
        reset = CSI.sub(b'', frames[-2]).decode()
        self.assertRegex(edited, r'Age for "not used" items\s+21 days')
        self.assertRegex(reset, r'Age for "not used" items\s+30 days')
        self.assertIn('Demo mode: not saved.', reset)

    def test_certificate_keychain_warning_appears_beside_compact_mascot(self):
        data = self.run_engine(r"""
        functions[mascot_enabled]=${functions[mascot_enabled]/'-t 1'/'-n fixture'}
        TUI_MASCOT=1 DEMO=1 SCREEN=3 UI_MOUSE=0 CERT_CUR=1 CERT_OFF=0
        screen_size() { W=120 H=30 X0=0 Y0=0; }
        _certs_reset; CERTS_KEYCHAIN_OK=0
        cert_render
        [[ $M_STATE == warning && $M_VISIBLE == 1 ]] || exit 1
        """, COLORTERM='truecolor')
        rows = CSI.sub(b'', data).decode().splitlines()
        self.assertIn('1 needs attention', rows[2])
        self.assertIn("Couldn't read the login keychain", rows[5])
        self.assertRegex(rows[2], '[▀▄█]')
        self.assertRegex(rows[5], '[▀▄█]')

    def test_review_rows_below_mascot_use_full_width(self):
        data = self.run_engine(r"""
        functions[mascot_enabled]=${functions[mascot_enabled]/'-t 1'/'-n fixture'}
        TUI_MASCOT=1 UI_MOUSE=0 SCREEN=2 ANIMATION=off
        screen_size() { W=100 H=30 X0=0 Y0=0; }
        read_key() { KEY=esc; }
        REVIEW_GO='y Clean up' PAGES_KIND=
        picker_pages review 'Review cleanup' first second third \
          'This complete explanation fits below the mascot at the full width of this review page.' || true
        """, NO_COLOR='1')
        rows = CSI.sub(b'', data).decode().splitlines()
        self.assertIn('This complete explanation fits below the mascot at the full width of this review page.', rows[7])

    def test_policy_disables_noninteractive_and_environment_controls(self):
        for env in ({}, {'CI':'1'}, {'MACLEAN_NO_MASCOT':'1'}, {'TERM':'dumb'}):
            self.run_engine('TUI_MASCOT=1; mascot_enabled && exit 1; exit 0', **env)
        # Substitute the terminal capability only; retain all production policy.
        body = r"""
        functions[mascot_enabled]=${functions[mascot_enabled]/'-t 1'/'-n fixture'}
        TUI_MASCOT=1
        mascot_enabled || exit 1
        for mode in flag env settings json ci dumb; do
          (
            case $mode in
              flag) NO_MASCOT_OPT=1;; env) MACLEAN_NO_MASCOT=1;;
              settings) settings_assign mascot off;; json) JSON=1;;
              ci) CI=1;; dumb) TERM=dumb;;
            esac
            mascot_enabled && exit 1
            exit 0
          ) || exit 1
        done
        """
        self.run_engine(body)

    def test_loading_all_widths_fit_and_palette_and_ascii_modes(self):
        data = self.run_engine(r"""
        functions[mascot_enabled]=${functions[mascot_enabled]/'-t 1'/'-n fixture'}
        TUI_MASCOT=1 UI_MOUSE=0 SCREEN=1 LD_TITLE='Getting things ready'
        LD_STEP=2 LD_FOUND=10 LD_DONE=2 LD_TOTAL=10 LD_TICK=1 LD_AGE=0 MEASURE_BIG_I=0
        screen_size() { W=$width H=$height X0=0 Y0=0; }
        for width in 150 100 80 60 45; do
          for height in 40 32 24 16 12; do
            for UI_ASCII in 0 1; do
              print -r -- "FRAME $width $height $UI_ASCII"
              tui_loading_render
              print
            done
          done
        done
        """)
        for frame in data.split(b'FRAME ')[1:]:
            header, _, frame = frame.partition(b'\n')
            width, height, ascii_mode = map(int, header.split())
            text = CSI.sub(b'', frame).decode().replace('\r','')
            self.assertLessEqual(max(map(len, text.splitlines())), width)
            self.assertLessEqual(len(text.splitlines()), height)
            self.assertIn('Getting things ready', text)
            if ascii_mode:
                self.assertTrue(text.isascii())
        dark = self.run_engine('MASCOT_THEME=dark; mascot_render compact idle 1; print -rl -- "${M_LINES[@]}"', COLORTERM='truecolor')
        light = self.run_engine('MASCOT_THEME=light; mascot_render compact idle 1; print -rl -- "${M_LINES[@]}"', COLORTERM='truecolor')
        self.assertNotEqual(dark, light)
        self.assertEqual(CSI.sub(b'', dark), CSI.sub(b'', light))
        mono = self.run_engine('mascot_render compact idle 1; print -rl -- "${M_LINES[@]}"', NO_COLOR='')
        self.assertNotIn(b'\x1b[', mono)

    def test_cleanup_results_report_failure_and_profile_success(self):
        data = self.run_engine(r"""
        functions[mascot_enabled]=${functions[mascot_enabled]/'-t 1'/'-n fixture'}
        TUI_MASCOT=1 UI_ASCII=0
        target Fixture bad 'Failing fixture' "$HOME/cache" false '' '' 'print 1'
        T_KB=(1)
        run_targets 1
        (( CLEAN_FAILURES == 1 )) || exit 1
        mascot_result
        [[ $M_STATE == error ]] || exit 1
        DEMO=1
        run_profiles "$HOME/old.mobileprovision"
        """, NO_COLOR='1')
        text = data.decode()
        self.assertIn('Cleanup finished with failures.', text)
        self.assertRegex(text, r'[▀▄█ ]{6} ✓ old.mobileprovision')

    def test_status_expression_survives_monochrome_styles(self):
        data = self.run_engine(r"""
        functions[mascot_enabled]=${functions[mascot_enabled]/'-t 1'/'-n fixture'}
        TUI_MASCOT=1 W=100 H=32 UI_ASCII=0 Y= R= N=
        HINTS=(q 'q Quit') HINT_PIN=(q)
        say warning Attention
        shell_status; print -r -- "$LN"
        say error Failure
        shell_status; print -r -- "$LN"
        """, NO_COLOR='1')
        rows = data.decode().splitlines()
        self.assertRegex(rows[0], r'^ [▀▄█ ]{6} Attention')
        self.assertRegex(rows[1], r'^ [▀▄█ ]{6} Failure')
        self.assertNotEqual(rows[0][:7], rows[1][:7])

    def test_read_key_blocks_in_static_modes_and_preserves_fast_input(self):
        for animation in ('full', 'reduced', 'off'):
            with self.subTest(animation=animation), tempfile.TemporaryDirectory() as home:
                script = r"""
                animation=$2
                source <(sed '/^# ---* main --/,$d' "$1")
                functions[mascot_enabled]=${functions[mascot_enabled]/'-t 1'/'-n fixture'}
                TUI_MASCOT=1 W=150 H=32 UI_RESIZED=0 UI_MOUSE_DISCARD=0
                ANIMATION=$animation
                mascot_size compact; mascot_state scanning; mascot_draw 3 130
                print READY
                for i in {1..6}; do read_key; print -r -- "KEY=$KEY"; done
                """
                process = subprocess.Popen(['zsh','-c',script,'read-fixture',str(ROOT/'maclean'),animation],
                    env=dict(HOME=home,PATH='/usr/bin:/bin:/usr/sbin:/sbin',LC_ALL='en_US.UTF-8',TERM='xterm',NO_COLOR='1'),
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                self.addCleanup(lambda p=process: p.kill() if p.poll() is None else None)
                self.assertEqual(process.stdout.readline(), b'READY\n')
                time.sleep(.6)
                self.assertIsNone(process.poll())
                output, error = process.communicate(b'234561', timeout=3)
                self.assertEqual(error, b'')
                self.assertEqual(re.findall(rb'KEY=(.)', output), [bytes([c]) for c in b'234561'])
                if animation == 'full':
                    self.assertIn(b'\x1b[3;130H', output)
                else:
                    self.assertNotIn(b'\x1b[', output)

    def test_demo_first_frame_overhead_below_100ms(self):
        # Same demo loading frame and source parsing, with only TTY capability
        # supplied by the fixture. PTY wall-clock startup is measured separately.
        body = r"""
        functions[mascot_enabled]=${functions[mascot_enabled]/'-t 1'/'-n fixture'}
        TUI_MASCOT=1 UI_MOUSE=0 SCREEN=1 DEMO=1
        screen_size() { W=150 H=32 X0=0 Y0=0; }
        LD_TITLE='Getting things ready' LD_STEP=1 LD_FOUND=0 LD_DONE=0 LD_TOTAL=0 LD_TICK=0 LD_AGE=0 MEASURE_BIG_I=0
        """
        timings = {}
        for enabled in (0,1):
            samples=[]
            for _ in range(5):
                started=time.perf_counter()
                self.run_engine(body+f'\nMASCOT={enabled}; tui_loading_render')
                samples.append(time.perf_counter()-started)
            timings[enabled]=statistics.median(samples)
        delta=timings[1]-timings[0]
        print(f'\nDemo first frame: off={timings[0]*1000:.1f}ms on={timings[1]*1000:.1f}ms delta={delta*1000:.1f}ms')
        self.assertLess(abs(delta),.1)


class MascotTests(unittest.TestCase):
    assert_restored = dashboard.DashboardTests.assert_restored

    def start(self, args=(), settings='', runtime_env=None, **kw):
        def configure(home, config):
            fixture(home, config)
            with (config / 'settings.zsh').open('a') as f:
                f.write(settings)
        env = dict(HOME='', PATH='/usr/bin:/bin:/usr/sbin:/sbin', TERM='xterm-256color',
                   MACLEAN_DEMO='1', MACLEAN_NO_RESIZE='1', LC_ALL='en_US.UTF-8',
                   MACLEAN_NO_ANIMATION='0')
        env.update(runtime_env or {})
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        home = Path(temporary.name)
        env['HOME'] = str(home)
        kw.update(home=home, env=env)
        term = Terminal(self, 150, list(args), fixture=configure, no_color=True, **kw)
        term.until(lambda s: current_tab(s) == 'Overview')
        return term

    def drain_for(self, term, duration):
        start = len(term.output)
        end = time.monotonic() + duration
        while time.monotonic() < end:
            term.read(min(.05, end-time.monotonic()))
        return term.output[start:]

    def test_loading_art_changes_with_real_measurement_steps(self):
        term = loading.real_terminal(self, 100, runtime_env={'MACLEAN_NO_ANIMATION': '0'})
        first = term.frame()
        measured = term.until(loading.loading)
        def art(screen):
            return [row.strip() for row in screen.splitlines()
                    if row.strip() and set(row) <= set(' ▀▄█')]
        self.assertTrue(art(first))
        self.assertTrue(art(measured))
        self.assertNotEqual(art(first), art(measured))
        term.send(b'q'); self.assert_restored(term, {0})

    def test_environment_controls_suppress_art_and_periodic_output(self):
        for env in ({'MACLEAN_NO_MASCOT':'1'}, {'CI':'1'}, {'TERM':'dumb'},
                    {'MACLEAN_NO_ANIMATION':'1'}):
            with self.subTest(env=env):
                term = self.start(runtime_env=env)
                self.assertEqual(self.drain_for(term, 1.1), b'')
                term.send(b'q')
                if env.get('TERM') == 'dumb':
                    self.assertEqual(term.wait(), 0)
                else:
                    self.assert_restored(term, {0})
                if 'MACLEAN_NO_ANIMATION' not in env:
                    self.assertNotRegex(CSI.sub(b'', term.output).decode(), '[▀▄]')

    def test_idle_ticks_only_mascot_rectangle_at_bounded_rate(self):
        term = self.start()
        data = self.drain_for(term, 1.2)
        self.assertTrue(ART.search(CSI.sub(b'', data).decode()), data)
        self.assertNotIn(b'\x1b[H', data)
        self.assertNotIn(b'\x1b[J', data)
        moves = re.findall(rb'\x1b\[(\d+);(\d+)H', data)
        self.assertTrue(moves)
        self.assertLessEqual(len(moves), 12*5*1.2)
        self.assertLessEqual(len({int(y) for y, x in moves}), 5)
        self.assertEqual(len({int(x) for y, x in moves}), 1)
        term.send(b'q'); self.assert_restored(term, {0})

    def test_static_modes_do_not_write_periodically(self):
        for mode in ('reduced', 'off'):
            with self.subTest(mode=mode):
                term = self.start(settings=f'animation = {mode}\n')
                self.assertEqual(self.drain_for(term, 1.1), b'')
                term.send(b'q'); self.assert_restored(term, {0})

    def test_disable_flag_and_setting_remove_corner_and_exit_art(self):
        for args, settings in ((['--no-mascot'], ''), ([], 'mascot = off\n')):
            with self.subTest(args=args, settings=settings):
                term = self.start(args, settings)
                self.assertEqual(self.drain_for(term, 1.1), b'')
                term.send(b'q'); self.assert_restored(term, {0})
                # Overview's bars are blocks too; inline exit art is after rmcup.
                tail = term.output.split(b'\x1b[?1049l')[-1].decode()
                self.assertNotRegex(tail, '[▀▄]')

    def test_fast_navigation_keys_are_not_consumed_by_ticks(self):
        term = self.start()
        term.send(b'234561')
        screen = term.until(lambda s: current_tab(s) == 'Overview')
        self.assertIn('You can free about', screen)
        term.send(b'q'); self.assert_restored(term, {0})

    def test_every_exit_restores_with_animation_active(self):
        for key, sig, codes in ((b'q', None, {0}), (b'\x04', None, {0}),
                                (b'\x03', None, {130, -signal.SIGINT}),
                                (None, signal.SIGTERM, {143, -signal.SIGTERM}),
                                (None, signal.SIGHUP, {129, -signal.SIGHUP})):
            with self.subTest(key=key, sig=sig):
                term = self.start()
                self.assertTrue(self.drain_for(term, .9))
                child = subprocess.run(['pgrep', '-P', str(term.process.pid)], capture_output=True).stdout.split()
                self.assertEqual(len(child), 1)
                if sig:
                    os.kill(int(child[0]), sig)
                else:
                    term.send(key)
                self.assert_restored(term, codes)
                self.assertEqual(subprocess.run(['pgrep', '-P', child[0].decode()], capture_output=True).returncode, 1)

    def test_no_animation_flag_keeps_static_art(self):
        term = self.start(['--no-animation'])
        self.assertEqual(self.drain_for(term, 1.1), b'')
        term.send(b'q'); self.assert_restored(term, {0})


if __name__ == '__main__':
    unittest.main()
