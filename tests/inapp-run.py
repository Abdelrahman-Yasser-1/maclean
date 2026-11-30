"""Cleanup lifecycle regressions, always in a disposable HOME with fake targets."""
import os
import re
from pathlib import Path
import signal
import sys
import tempfile
import time
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard
from dashboard import Terminal, current_tab


def fixture(home, config):
    (config / 'config.zsh').write_text('SETUP_DONE=1\nPROJECT_SCAN_ROOTS=("$HOME/absent")\n')
    (config / 'targets.zsh').write_text(r'''
# Sizes leave independent evidence of every actual measurement.
target Test first 'First fixture' '' 'print output-from-first; sleep 1.2; touch "$HOME/first-cleaned"' '' '' 'print x >> "$HOME/measure-first"; sleep 0.2; print 8192'
target Test second 'Second fixture' '' 'touch "$HOME/second-cleaned"' '' '' 'print x >> "$HOME/measure-second"; print 4096'
target Test failure 'Failing fixture' '' 'print "failure reason"; false' '' '' 'print 2048'
''')


class CleanupTests(unittest.TestCase):
    assert_restored = dashboard.DashboardTests.assert_restored

    def start(self, change=None, width=100):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        home = Path(temporary.name).resolve()
        tools = home / 'tools'
        tools.mkdir()
        # Harmless stand-ins first on PATH: the built-in targets (xcrun, tmutil, gem,
        # pip3) must never reach the real tools, because these tests press y.
        for name in ('security', 'openssl', 'codesign', 'xcrun', 'tmutil', 'gem', 'pip3'):
            tool = tools / name
            tool.write_text('#!/bin/sh\nexit 0\n')
            tool.chmod(0o755)
        def setup(home, config):
            fixture(home, config)
            if change:
                change(home, config)
        env = dict(HOME=str(home), PATH=f'{tools}:/usr/bin:/bin:/usr/sbin:/sbin',
                   TERM='xterm-256color', LC_ALL='en_US.UTF-8', MACLEAN_NO_RESIZE='1',
                   MACLEAN_SECURITY=str(tools / 'security'), MACLEAN_OPENSSL=str(tools / 'openssl'),
                   MACLEAN_CODESIGN=str(tools / 'codesign'))
        terminal = Terminal(self, width, ['pick'], home=home, env=env, fixture=setup,
                            no_color=True, ascii_icons=True)
        screen = terminal.until(lambda s: current_tab(s) == 'Clean up')
        # No real simulator runtime may show up: the tests press y on rows they pick by name.
        self.assertNotIn('runtime', screen)
        return terminal

    def wait_output(self, terminal, text):
        deadline = time.monotonic() + 8
        while text not in terminal.output and time.monotonic() < deadline:
            terminal.read(0.1)
        self.assertIn(text, terminal.output)

    def pick(self, terminal, *labels):
        """Select rows by name: the built-in targets sort before the fixtures."""
        screen = terminal.press(b'\x1b[H')
        for label in labels:
            for _ in range(60):
                line = next((l for l in screen.splitlines() if re.match(r'\s*[>\u203a]', l)), '')
                if label in line:
                    break
                screen = terminal.press(b'\x1b[B')
            else:
                self.fail(f'Could not focus {label}:\n{screen}')
            screen = terminal.press(b' ')

    def approve(self, terminal, *labels):
        self.pick(terminal, *labels)
        terminal.until(lambda s: 'y' in s and 'Cancel' in s, b'\r')
        terminal.send(b'y')

    def test_cleanup_stays_in_app_shows_tail_and_only_remeasures_selected(self):
        terminal = self.start()
        self.approve(terminal, 'First fixture')
        screen = terminal.until(lambda s: 'Cleaning' in s and 'output-from-first' in s)
        self.assertIsNone(current_tab(screen))
        self.assertIn('0 of 1', screen)
        screen = terminal.until(lambda s: 'Enter Back to maclean' in s)
        self.assertIn('1 of 1', screen)
        self.assertIn('done', screen.lower())
        self.assertIn('Total freed', screen)
        self.assertNotIn(b'\x1b[?1049l', terminal.output)
        self.assertTrue((terminal.home / 'first-cleaned').exists())
        self.assertEqual((terminal.home / 'measure-first').read_text().splitlines(), ['x', 'x'])
        self.assertEqual((terminal.home / 'measure-second').read_text().splitlines(), ['x'])
        screen = terminal.until(lambda s: 'Done. Freed' in s, b'\r')
        self.assertEqual(current_tab(screen), 'Clean up')
        self.assertNotIn(b'\x1b[?1049l', terminal.output)
        terminal.send(b'q')
        self.assert_restored(terminal, {0})

    def test_q_stops_after_current_item(self):
        terminal = self.start()
        self.approve(terminal, 'First fixture', 'Second fixture')
        terminal.until(lambda s: 'output-from-first' in s)
        terminal.send(b'q')
        screen = terminal.until(lambda s: 'Enter Back to maclean' in s)
        self.assertIn('stopped', screen.lower())
        self.assertTrue((terminal.home / 'first-cleaned').exists())
        self.assertFalse((terminal.home / 'second-cleaned').exists())
        terminal.send(b'q')
        self.assert_restored(terminal, {0})

    def test_ctrl_c_finishes_current_item_and_exits_130(self):
        terminal = self.start()
        self.approve(terminal, 'First fixture')
        terminal.until(lambda s: 'output-from-first' in s)
        terminal.send(b'\x03')
        self.assert_restored(terminal, {130})
        self.assertTrue((terminal.home / 'first-cleaned').exists())

    def test_second_ctrl_c_stops_now(self):
        terminal = self.start()
        self.approve(terminal, 'First fixture')
        terminal.until(lambda s: 'output-from-first' in s)
        terminal.send(b'\x03')
        terminal.until(lambda s: 'stop after' in s.lower())
        terminal.send(b'\x03')
        self.assert_restored(terminal, {130})
        self.assertFalse((terminal.home / 'first-cleaned').exists())
        time.sleep(1.3)
        self.assertFalse((terminal.home / 'first-cleaned').exists())

    def test_failure_reason_is_visible_and_logged(self):
        terminal = self.start()
        self.approve(terminal, 'Failing fixture')
        screen = terminal.until(lambda s: 'Enter Back to maclean' in s)
        self.assertIn('failed', screen.lower())
        self.assertIn('failure reason', screen)
        terminal.send(b'q')
        self.assert_restored(terminal, {0})
        logs = list(terminal.home.rglob('history*'))
        self.assertTrue(any('failed' in p.read_text() for p in logs if p.is_file()))

    def test_sudo_command_uses_normal_screen(self):
        def interactive(home, config):
            tool = home / 'tools/sudo'
            tool.write_text('#!/bin/sh\n# Like sudo: the prompt and the answer use the terminal, not stdout.\necho fixture-password-prompt > /dev/tty\nread answer < /dev/tty\ntouch "$HOME/sudo-cleaned"\n')
            tool.chmod(0o755)
            (config / 'targets.zsh').write_text("target Test auth 'Auth fixture' '' 'sudo true' sudo '' 'print 8192'\n")
        terminal = self.start(interactive)
        self.approve(terminal, 'Auth fixture')
        self.wait_output(terminal, b'fixture-password-prompt')
        self.assertIn(b'\x1b[?1049l', terminal.output)
        terminal.send(b'password\n')
        self.wait_output(terminal, b'Press Enter to return')
        self.assertTrue((terminal.home / 'sudo-cleaned').exists())
        screen = terminal.until(lambda s: 'Done. Freed' in s, b'\r')
        self.assertEqual(current_tab(screen), 'Clean up')
        self.assertGreater(terminal.output.rfind(b'\x1b[?1049h'), terminal.output.rfind(b'\x1b[?1049l'))
        terminal.send(b'q')
        self.assert_restored(terminal, {0})

    def test_cleaned_row_updates_and_others_keep_their_size(self):
        def sized(home, config):
            (config / 'targets.zsh').write_text(r'''
target Test first 'First fixture' '' 'touch "$HOME/first-cleaned"' '' '' 'print x >> "$HOME/measure-first"; [[ -e $HOME/first-cleaned ]] && print 0 || print 8192'
target Test second 'Second fixture' '' 'touch "$HOME/second-cleaned"' '' '' 'print x >> "$HOME/measure-second"; print 4096'
''')
        terminal = self.start(sized)
        self.approve(terminal, 'First fixture')
        terminal.until(lambda s: 'Enter Back to maclean' in s)
        screen = terminal.until(lambda s: 'Done. Freed' in s, b'\r')
        self.assertEqual(current_tab(screen), 'Clean up')
        self.assertNotIn('First fixture', screen)
        self.assertIn('Second fixture', screen)
        self.assertEqual((terminal.home / 'measure-second').read_text().splitlines(), ['x'])
        self.assertNotIn(b'\x1b[?1049l', terminal.output)
        terminal.send(b'q')
        self.assert_restored(terminal, {0})

    def test_interactive_item_runs_after_the_in_app_items(self):
        def mixed(home, config):
            tool = home / 'tools/sudo'
            tool.write_text('#!/bin/sh\necho fixture-password-prompt > /dev/tty\nread answer < /dev/tty\ntouch "$HOME/sudo-cleaned"\n')
            tool.chmod(0o755)
            fixture(home, config)
            with (config / 'targets.zsh').open('a') as extra:
                extra.write("target Test auth 'Auth fixture' '' 'sudo true' sudo '' 'print 1024'\n")
        terminal = self.start(mixed)
        self.approve(terminal, 'Second fixture', 'Auth fixture')
        self.wait_output(terminal, b'fixture-password-prompt')
        # The in-app item finished before the prompt, and the prompt is on the normal screen.
        self.assertTrue((terminal.home / 'second-cleaned').exists())
        self.assertIn(b'\x1b[?1049l', terminal.output)
        terminal.send(b'password\n')
        self.wait_output(terminal, b'Press Enter to return')
        terminal.send(b'\n')
        screen = terminal.until(lambda s: 'Enter Back to maclean' in s)
        self.assertIn('Second fixture', screen)
        self.assertIn('Auth fixture', screen)
        self.assertIn('in the terminal', screen)
        terminal.send(b'\r')
        terminal.until(lambda s: current_tab(s) == 'Clean up')
        terminal.send(b'q')
        self.assert_restored(terminal, {0})

    def test_dry_run_never_changes_files(self):
        terminal = self.start()
        terminal.press(b'd')
        self.approve(terminal, 'First fixture')
        terminal.until(lambda s: 'Enter Back to maclean' in s)
        self.assertFalse((terminal.home / 'first-cleaned').exists())
        terminal.until(lambda s: 'Dry run: nothing was changed.' in s, b'\r')
        self.assertEqual((terminal.home / 'measure-first').read_text().splitlines(), ['x'])
        terminal.send(b'q')
        self.assert_restored(terminal, {0})


if __name__ == '__main__':
    unittest.main(verbosity=2)
