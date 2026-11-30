"""Window-op lifecycle on disposable PTYs; no terminal automation is used."""
import fcntl
import os
import subprocess
from pathlib import Path
import signal
import struct
import sys
import tempfile
import termios
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import Terminal


class ResizeFixtures(unittest.TestCase):
    """Mock the blocked size syscall, keeping real gating, emission and restore."""
    def run_window(self, rows=24, cols=80, responds=True, tty=True, **extra):
        with tempfile.TemporaryDirectory() as home:
            master, slave = os.openpty()
            try:
                result = subprocess.run(['zsh', '-c', r'''
                    source <(sed '/^# ---* main --/,$d' "$1")
                    TTY=/dev/null
                    [[ $TEST_OFF == 1 ]] && settings_assign grow_window off
                    fixture_rows=$TEST_ROWS fixture_cols=$TEST_COLS
                    stty() { [[ $1 == size ]] && print "$fixture_rows $fixture_cols"; return 0; }
                    sleep() { :; }
                    tput() { [[ $1 == rmcup ]] && print -rn -- END_ALT; }
                    functions[emit_window_size]=$functions[tui_window_size]
                    tui_window_size() {
                      emit_window_size "$@" >> "$HOME/output"
                      if [[ $TEST_RESPONDS == yes ]]; then fixture_rows=$1 fixture_cols=$2; fi
                    }
                    tui_grow_window
                    UI_ENTERED=1
                    tui_restore >> "$HOME/output"; tui_restore >> "$HOME/output"
                    ''', 'resize-fixture', str(Path(__file__).resolve().parents[1] / 'maclean')],
                    env=dict(dict(HOME=home, PATH='/usr/bin:/bin', TERM='xterm', MACLEAN_NO_ANIMATION='1'),
                             TEST_ROWS=str(rows), TEST_COLS=str(cols),
                             TEST_RESPONDS='yes' if responds else 'no', **extra),
                    stdout=slave if tty else subprocess.PIPE,
                    stderr=subprocess.PIPE, check=True)
                self.assertEqual(result.stderr, b'')
                return (Path(home) / 'output').read_bytes()
            finally:
                os.close(master)
                if slave is not None:
                    os.close(slave)

    def test_observed_growth_restores_once_after_alternate_screen(self):
        self.assertEqual(self.run_window(), b'\x1b[8;30;100t\x1b[?1000l\x1b[?1006l\x1b[?25hEND_ALT\x1b[8;24;80t')
        self.assertNotIn(b'\x1b[8;24;80t', self.run_window(responds=False))
        self.assertIn(b'\x1b[8;30;150t', self.run_window(cols=150))
        self.assertIn(b'\x1b[8;40;100t', self.run_window(rows=40))

    def test_skip_contexts_and_large_windows(self):
        for extra in ({'MACLEAN_NO_RESIZE': '1'}, {'TMUX': 'fixture'},
                      {'STY': 'fixture'}, {'TERM_PROGRAM': 'vscode'}, {'TEST_OFF': '1'},
                      {'TERM': 'screen-256color'}, {'TERM': 'tmux-256color'}):
            self.assertNotIn(b'\x1b[8;', self.run_window(**extra))
        self.assertNotIn(b'\x1b[8;', self.run_window(tty=False))
        self.assertNotIn(b'\x1b[8;', self.run_window(rows=40, cols=150))


class WindowTerminal(Terminal):
    def resize(self, width, height=24):
        fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack('HHHH', height, width, 0, 0))


class ResizeTests(unittest.TestCase):
    def start(self, width=80, height=24, **overrides):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        home = Path(temporary.name)
        env = dict(HOME=str(home), PATH='/usr/bin:/bin:/usr/sbin:/sbin',
                   MACLEAN_DEMO='1', LC_ALL='en_US.UTF-8', MACLEAN_NO_ANIMATION='1', **overrides)
        t = WindowTerminal(self, width, [], home=home, env=env, height=height,
                           fixture=lambda h, c: (c / 'settings.zsh').write_text(
                               'grow_window = off\n' if overrides.get('OFF') else ''))
        t.resize(width, height)
        return t

    def test_request_and_restore_only_after_observed_growth(self):
        for responds in (False, True):
            with self.subTest(responds=responds):
                t = self.start()
                while b'\x1b[8;30;100t' not in t.output:
                    self.assertTrue(t.read(2), t.output)
                if responds:
                    t.resize(100, 30)
                t.settle()
                t.send(b'q')
                self.assertEqual(t.wait(), 0)
                self.assertEqual(b'\x1b[8;24;80t' in t.output, responds)
                if responds:
                    self.assertGreater(t.output.rfind(b'\x1b[8;24;80t'),
                                       t.output.rfind(b'\x1b[?1049l'))

    def test_skip_and_never_shrink(self):
        for options in ({'MACLEAN_NO_RESIZE': '1'}, {'TMUX': 'fixture'},
                        {'STY': 'fixture'}, {'TERM_PROGRAM': 'vscode'}, {'OFF': '1'},
                        {'TERM': 'screen-256color'}, {'TERM': 'tmux-256color'}):
            with self.subTest(options=options):
                t = self.start(**options)
                t.settle(); t.send(b'q'); self.assertEqual(t.wait(), 0)
                self.assertNotIn(b'\x1b[8;', t.output)
        t = self.start(width=150, height=40)
        t.settle(); t.send(b'q'); self.assertEqual(t.wait(), 0)
        self.assertNotIn(b'\x1b[8;', t.output)

    def test_each_dimension_only_grows_and_all_exit_paths_restore(self):
        for key, sig, expected in ((b'\x03', None, {130, -2}),
                                   (b'\x04', None, {0}),
                                   (None, signal.SIGTERM, {143}),
                                   (None, signal.SIGHUP, {129})):
            with self.subTest(key=key, sig=sig):
                t = self.start(width=150)
                while b'\x1b[8;30;150t' not in t.output:
                    self.assertTrue(t.read(2), t.output)
                t.resize(150, 30)
                t.settle()
                if sig:
                    # Signal maclean itself; the harness's /bin/sh wrapper would
                    # otherwise die first and hide maclean's own exit status.
                    child = subprocess.check_output(['pgrep', '-P', str(t.process.pid)]).split()[0]
                    os.kill(int(child), sig)
                else:
                    t.send(key)
                self.assertIn(t.wait(), expected)
                self.assertIn(b'\x1b[8;24;150t', t.output)


if __name__ == '__main__':
    unittest.main(verbosity=2)
