"""Interactive CLI regression tests. Run with python3 tests/dashboard.py."""
import errno
import fcntl
import os
from pathlib import Path
import re
import select
import signal
import struct
import subprocess
import tempfile
import termios
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
CSI = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")
FRAME_END = b"\x1b[J"
TIMEOUT = 8
DESTINATIONS = (
    "Dashboard", "Smart Scan", "Cleanup Targets", "Projects", "Cleanup History",
    "Automation", "Settings",
)


class Terminal:
    """Run maclean on a controlling terminal and consume one full paint at a time."""

    def __init__(self, case, width, args, ascii_icons=False, no_color=False, fixture=None):
        temporary = tempfile.TemporaryDirectory()
        case.addCleanup(temporary.cleanup)
        home = Path(temporary.name)
        config = home / ".config" / "maclean"
        config.mkdir(parents=True)
        if ascii_icons:
            (config / "config.zsh").write_text("UI_ICONS=ascii\n")
        if fixture:
            fixture(home, config)
        env = dict(HOME=str(home), PATH="/usr/bin:/bin:/usr/sbin:/sbin",
                   TERM="xterm-256color", MACLEAN_DEMO="1", LC_ALL="en_US.UTF-8")
        if no_color:
            env["NO_COLOR"] = "1"
        self.master, self.slave = os.openpty()
        case.addCleanup(os.close, self.master)
        case.addCleanup(os.close, self.slave)
        self.resize(width)
        # A hard-coded "stty echo" would look correct on a default PTY.
        original = termios.tcgetattr(self.slave)
        original[3] &= ~termios.ECHO
        termios.tcsetattr(self.slave, termios.TCSANOW, original)
        self.home = home
        self.pending = b""
        self.output = b""

        def take_terminal():
            os.setsid()
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)

        # A shell owns the terminal just as it would in an interactive session.
        # Capture the restored mode before macOS revokes the slave on shell exit.
        wrapper = ('trap : INT; stty -g > before; "$@"; code=$?; '
                   'stty -g > after; exit "$code"')
        self.process = subprocess.Popen(
            ["/bin/sh", "-c", wrapper, "pty-test", str(ROOT / "maclean"), *args],
            cwd=home, env=env, stdin=self.slave, stdout=self.slave,
            stderr=self.slave, preexec_fn=take_terminal,
        )
        case.addCleanup(self.close)

    def close(self):
        if self.process.poll() is None:
            os.killpg(self.process.pid, signal.SIGKILL)
            self.wait()

    def wait(self):
        # macOS drains pending tty output when a session leader exits.
        deadline = time.monotonic() + TIMEOUT
        while self.process.poll() is None:
            if time.monotonic() >= deadline:
                raise AssertionError(f"maclean still running. Last output: {self.output[-300:]!r}")
            self.read(0.05)
        while self.read(0):
            pass
        return self.process.returncode

    def resize(self, width):
        fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack("HHHH", 32, width, 0, 0))

    def read(self, timeout):
        if not select.select([self.master], [], [], timeout)[0]:
            return False
        try:
            data = os.read(self.master, 65536)
        except OSError as error:
            if error.errno != errno.EIO:
                raise
            return False
        self.output += data
        self.pending += data
        return bool(data)

    def frame(self):
        deadline = time.monotonic() + TIMEOUT
        while FRAME_END not in self.pending:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not self.read(remaining):
                raise AssertionError(f"No complete screen. Last output: {self.output[-600:]!r}")
        raw, _, self.pending = self.pending.partition(FRAME_END)
        self.raw = raw.rsplit(b"\x1b[H", 1)[-1]
        return CSI.sub(b"", self.raw).decode().replace("\r", "")

    def send(self, keys):
        os.write(self.master, keys)


class DashboardTests(unittest.TestCase):
    def assert_restored(self, terminal, expected_status):
        code = terminal.wait()
        self.assertIn(code, expected_status)
        before = (terminal.home / "before").read_text().strip()
        self.assertTrue(before, "stty failed before maclean started")
        after = (terminal.home / "after").read_text().strip()
        # Darwin sets PENDIN while switching back to canonical input. This bit
        # describes pending driver input and clears on the next terminal read.
        def settings(snapshot):
            return re.sub(r"lflag=([0-9a-f]+)",
                          lambda m: f"lflag={int(m[1], 16) & ~termios.PENDIN:x}",
                          snapshot)
        self.assertEqual(settings(before), settings(after))
        for enter, leave in ((b"\x1b[?1049h", b"\x1b[?1049l"),
                             (b"\x1b[?25l", b"\x1b[?25h")):
            self.assertIn(enter, terminal.output)
            self.assertGreater(terminal.output.rfind(leave), terminal.output.rfind(enter))

    def test_default_opens_dashboard(self):
        terminal = Terminal(self, 120, [])
        self.assertIn("Dashboard", terminal.frame())

        terminal.send(b"q")
        self.assert_restored(terminal, {0})

    def test_eof_and_interrupt_restore_terminal(self):
        for key, codes in ((b"\x04", {0}), (b"\x03", {130, -signal.SIGINT})):
            with self.subTest(key=key):
                terminal = Terminal(self, 80, [])
                self.assertIn("Dashboard", terminal.frame())
                terminal.send(key)
                self.assert_restored(terminal, codes)

    def test_navigation_opens_cleanup_targets(self):
        # At 50 columns Tab opens a separate menu with room for every entry.
        terminal = Terminal(self, 50, [])
        self.assertIn("Dashboard", terminal.frame())
        terminal.send(b"\t")
        nav = terminal.frame()
        entries = [re.sub(r"^[^A-Za-z]+", "", line.strip()) for line in nav.splitlines()]
        first = entries.index("Dashboard")
        self.assertEqual(tuple(entries[first:first + len(DESTINATIONS)]), DESTINATIONS)
        self.assertFalse(any(entries[first + len(DESTINATIONS):-1]), nav)
        for _ in range(2):
            terminal.send(b"\x1b[B")
            terminal.frame()
        terminal.send(b"\r")
        self.assert_picker(terminal.frame())

    def test_projects_navigation_scans_configured_roots(self):
        def seed(home, config):
            project = home / "Projects" / "fixture-app"
            project.mkdir(parents=True)
            (project / "package.json").write_text('{"name":"fixture-app"}')
            (config / "config.zsh").write_text(f'PROJECT_SCAN_ROOTS=("{project.parent.resolve()}")\n')
        terminal = Terminal(self, 120, [], fixture=seed)
        terminal.frame()
        for key in (b"\t", b"j", b"j", b"j"):
            terminal.send(key)
            terminal.frame()
        terminal.send(b"\r")
        for _ in range(3):
            screen = terminal.frame()
            if "fixture-app" in screen:
                break
        self.assertIn("fixture-app", screen)
        self.assertIn("missing", screen)

    def test_smart_scan_lists_measured_targets(self):
        terminal = Terminal(self, 80, [])
        terminal.frame()
        for key in (b"\t", b"j", b"\r"):
            terminal.send(key)
            frame = terminal.frame()
        for _ in range(6):
            if "Measured targets" in frame:
                break
            frame = terminal.frame()
        self.assertIn("Measured targets", frame)
        self.assertIn("Yarn cache", frame)

    def test_resize_repaints_at_each_breakpoint(self):
        terminal = Terminal(self, 120, [], ascii_icons=True)
        bars = []
        for index, width in enumerate((120, 80, 50, 49, 120)):
            if index:
                terminal.resize(width)
            frame = terminal.frame()
            with self.subTest(width=width):
                self.assertLessEqual(max(map(len, frame.splitlines())), width)
                self.assertIn("Dashboard", frame)
                self.assertEqual("Smart Scan" in frame, width >= 80)
                bar = re.search(r"([#.]+)\s+\d+% used", frame)
                self.assertIsNotNone(bar, frame)
                bars.append(len(bar[1]))
        self.assertEqual(bars[0], bars[-1])
        self.assertGreater(bars[0], bars[1])
        self.assertGreater(bars[1], bars[2])
        self.assertGreater(bars[2], bars[3])

    def test_ascii_and_no_color(self):
        terminal = Terminal(self, 120, [], ascii_icons=True, no_color=True)
        frame = terminal.frame()
        self.assertIn("Dashboard", frame)
        self.assertTrue(frame.isascii(), frame)
        self.assertNotRegex(terminal.raw, rb"\x1b\[[0-9;:]*m")

    def test_refresh_remeasures(self):
        def seed(home, config):
            self.size = home / "fixture-kb"
            self.size.write_text("0")
            (config / "targets.zsh").write_text(
                """target Fixture fixture Fixture "" ':' "" "" 'print "$(<$HOME/fixture-kb)"'\n"""
            )

        terminal = Terminal(self, 120, [], fixture=seed)
        initial = terminal.frame()
        self.assertIn("Dashboard", initial)
        self.assertNotIn("64.0 GB", initial)
        # Largest target after refresh. Its size must replace the stale estimate.
        self.size.write_text(str(64 * 1024 * 1024))
        terminal.send(b"r")
        refreshed = terminal.frame()
        if "Largest safe cache" not in refreshed:
            refreshed = terminal.frame()
        self.assertRegex(refreshed, r"(?i)Largest safe cache[^\n]*\b64(?:\.0)? GB")

    def assert_picker(self, screen):
        self.assertTrue(screen.lstrip().startswith("Cleanup Targets"), screen)
        self.assertIn("derived", screen.lower())
        self.assertRegex(screen, "(?i)select")

    def test_pick_opens_target_list(self):
        terminal = Terminal(self, 120, ["pick"])
        self.assert_picker(terminal.frame())


if __name__ == "__main__":
    unittest.main(verbosity=2)
