"""Loading screen PTY tests: the app is entered first and shows progress."""
import re
import signal
import sys
import subprocess
import tempfile
import time
import unittest
import uuid
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard
from dashboard import Terminal, current_tab


def slow_fixture(home, config):
    # Each terminal owns a unique argv marker, even across concurrent suites.
    duration = f"2.0{uuid.uuid4().int}"
    (config / "sleep-marker").write_text(duration)
    with (config / "config.zsh").open("a") as existing:
        existing.write("# existing installation\n")
    (config / "targets.zsh").write_text(
        f"""target "Test" slow-one "Slow test target" "" 'touch "$HOME/marker-one"' "" "" 'sleep {duration}; print 2048'\n"""
        f"""target "Test" slow-two "Second slow target" "" 'touch "$HOME/marker-two"' "" "" 'sleep {duration}; print 4096'\n"""
    )


def real_terminal(case, width, runtime_env=None, **kw):
    """A real (not demo) run in a throwaway HOME; demo data loads instantly and skips the screen."""
    temporary = tempfile.TemporaryDirectory()
    case.addCleanup(temporary.cleanup)
    home = Path(temporary.name).resolve()
    # Fake keychain tools: these tests never read the real keychain.
    tools = home / "fake-bin"
    tools.mkdir()
    (tools / "security").write_text('#!/bin/sh\n[ "$1" = find-identity ] && echo "     0 valid identities found"\nexit 0\n')
    (tools / "openssl").write_text("#!/bin/sh\nexit 0\n")
    (tools / "codesign").write_text("#!/bin/sh\nexit 0\n")
    for tool in tools.iterdir():
        tool.chmod(0o755)
    env = dict(HOME=str(home), PATH="/usr/bin:/bin:/usr/sbin:/sbin", LC_ALL="en_US.UTF-8",
               MACLEAN_SECURITY=str(tools / "security"), MACLEAN_OPENSSL=str(tools / "openssl"),
               MACLEAN_CODESIGN=str(tools / "codesign"), MACLEAN_NO_RESIZE="1",
               MACLEAN_NO_ANIMATION="1")
    if runtime_env:
        env.update(runtime_env)
    return Terminal(case, width, [], fixture=slow_fixture, no_color=True, home=home, env=env, **kw)


def loading(screen):
    return "Getting things ready" in screen and " of " in screen


class LoadingFixtureTests(unittest.TestCase):
    def test_slow_fixture_preserves_ascii_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            config = home / '.config/maclean'
            config.mkdir(parents=True)
            (config / 'config.zsh').write_text('UI_ICONS=ascii\n')
            slow_fixture(home, config)
            self.assertIn('UI_ICONS=ascii', (config / 'config.zsh').read_text())
            self.assertIn('sleep 2', (config / 'targets.zsh').read_text())


class LoadingTests(unittest.TestCase):
    assert_restored = dashboard.DashboardTests.assert_restored

    def start(self, width=100, **kw):
        terminal = real_terminal(self, width, **kw)
        screen = terminal.until(loading)
        return terminal, screen

    def test_loading_screen_then_overview(self):
        terminal, screen = self.start()
        self.assertIsNone(current_tab(screen))
        self.assertRegex(screen, r"Measuring sizes\s+\d+ of \d+")
        self.assertIn("Found", screen)
        self.assertIn("Looking for node_modules", screen)
        self.assertIn("Checking code signing certificates", screen)
        self.assertIn("q Quit", screen.splitlines()[-2])
        screen = terminal.until(lambda s: "You can free about" in s)
        self.assertEqual(current_tab(screen), "Overview")
        terminal.send(b"q")
        self.assert_restored(terminal, {0})

    def test_q_during_loading_exits_and_restores(self):
        terminal, _ = self.start()
        terminal.send(b"q")
        self.assert_restored(terminal, {0})

    def test_ctrl_c_during_loading_exits_and_restores(self):
        terminal, _ = self.start()
        terminal.send(b"\x03")
        self.assert_restored(terminal, {130, -signal.SIGINT})

    def test_quitting_stops_the_measuring_jobs(self):
        terminal, _ = self.start()
        terminal.until(lambda s: "Measuring sizes" in s)
        duration = (terminal.home / ".config/maclean/sleep-marker").read_text()
        pattern = rf"^sleep {re.escape(duration)}$"
        self.assertEqual(subprocess.run(["pgrep", "-f", pattern], capture_output=True).returncode, 0)
        terminal.send(b"q")
        self.assert_restored(terminal, {0})
        time.sleep(0.3)
        self.assertEqual(subprocess.run(["pgrep", "-f", pattern], capture_output=True).returncode, 1)

    def test_keys_typed_while_loading_never_reach_the_app(self):
        terminal, _ = self.start()
        terminal.send(b"a\ry")
        screen = terminal.until(lambda s: "You can free about" in s)
        # Any later paint would show a dropped key acting. Bound the quiet wait.
        screen = terminal.settle(quiet=0.5, screen=screen)
        self.assertEqual(current_tab(screen), "Overview")
        self.assertNotIn("selected", screen.splitlines()[-2])
        self.assertNotRegex(screen, r"(?i)review")
        self.assertFalse((terminal.home / "marker-one").exists())
        self.assertFalse((terminal.home / "marker-two").exists())
        terminal.send(b"q")
        self.assert_restored(terminal, {0})

    def test_escape_does_nothing_while_loading(self):
        terminal, _ = self.start()
        terminal.send(b"\x1b")
        self.assertIsNone(terminal.process.poll())
        terminal.until(lambda s: "You can free about" in s)
        terminal.send(b"q")
        self.assert_restored(terminal, {0})

    def test_refresh_shows_measuring_again(self):
        terminal, _ = self.start()
        terminal.until(lambda s: "You can free about" in s)
        screen = terminal.until(lambda s: "Measuring again" in s and " of " in s, b"r")
        self.assertRegex(screen, r"Measuring sizes\s+\d+ of \d+")
        screen = terminal.until(lambda s: "Measured again" in s)
        terminal.send(b"q")
        self.assert_restored(terminal, {0})

    def test_ascii_no_color_loading_screen_is_plain(self):
        terminal, screen = self.start(ascii_icons=True)
        self.assertTrue(screen.isascii(), screen)
        self.assertNotRegex(terminal.raw, rb"\x1b\[[0-9;:]*m")
        self.assertRegex(screen, r"[|/\\-]\s+Measuring sizes")
        terminal.send(b"q")
        self.assert_restored(terminal, {0})

    def test_loading_fits_narrow_and_wide_windows(self):
        for width in (150, 100, 80, 60, 45):
            with self.subTest(width=width):
                terminal, screen = self.start(width, ascii_icons=True)
                self.assertLessEqual(max(map(len, screen.splitlines())), width)
                bar = re.search(r"[#.]{6,}", screen.split("Measuring sizes", 1)[1].splitlines()[0])
                self.assertEqual(bool(bar), width >= 60, screen)
                terminal.send(b"q")
                self.assert_restored(terminal, {0})

    def test_too_small_window_keeps_the_notice(self):
        terminal = real_terminal(self, 38)
        screen = terminal.until(lambda s: "Make the window bigger" in s)
        terminal.send(b"q")
        self.assert_restored(terminal, {0})


if __name__ == "__main__":
    unittest.main(verbosity=2)
