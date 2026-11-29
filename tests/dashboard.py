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
SCREENS = ("Overview", "Clean up", "Certificates", "History", "Settings")
SHORT = ("Overview", "Clean", "Certs", "History", "Settings")


class Terminal:
    """Run maclean on a controlling terminal and consume one full paint at a time."""

    def __init__(self, case, width, args, ascii_icons=False, no_color=False, fixture=None,
                 home=None, env=None):
        if home is None:
            temporary = tempfile.TemporaryDirectory()
            case.addCleanup(temporary.cleanup)
            home = Path(temporary.name)
        config = home / ".config" / "maclean"
        config.mkdir(parents=True, exist_ok=True)
        if ascii_icons:
            (config / "config.zsh").write_text("UI_ICONS=ascii\n")
        if fixture:
            fixture(home, config)
        base = env
        env = dict(HOME=str(home), PATH="/usr/bin:/bin:/usr/sbin:/sbin",
                   TERM="xterm-256color", MACLEAN_DEMO="1", LC_ALL="en_US.UTF-8")
        if base is not None:
            # A real (non-demo) run in a throwaway HOME: the caller owns the environment.
            env = dict(base, TERM="xterm-256color")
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

    def settle(self, quiet=0.25):
        """Consume every complete paint until the program goes quiet."""
        screen = self.frame()
        deadline = time.monotonic() + TIMEOUT * 4
        while True:
            if FRAME_END in self.pending:
                screen = self.frame()
            elif not self.read(quiet):
                # The loading screen pauses between steps; the app is not up yet.
                loading = "Getting things ready" in screen or "Measuring again" in screen
                if loading and time.monotonic() < deadline:
                    continue
                return screen

    def press(self, keys):
        self.send(keys)
        return self.settle()

    def until(self, predicate, keys=None):
        """Read paints until predicate(screen) holds."""
        if keys:
            self.send(keys)
        deadline = time.monotonic() + TIMEOUT
        screen = ""
        while time.monotonic() < deadline:
            screen = self.frame()
            if predicate(screen):
                return screen
        raise AssertionError(f"Condition never held. Last screen:\n{screen}")


def current_tab(screen):
    """The bracketed tab in a NO_COLOR frame."""
    match = re.search(r"\[(?:\d )?([A-Za-z ]+)\]", screen.splitlines()[0])
    return match and match[1]


def gb(text):
    value, unit = text.split()
    return float(value) * {"GB": 1048576, "MB": 1024, "KB": 1}[unit]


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

    def test_default_opens_overview(self):
        terminal = Terminal(self, 120, [], no_color=True)
        screen = terminal.settle()
        self.assertEqual(current_tab(screen), "Overview")
        for title in SCREENS:
            self.assertIn(title, screen.splitlines()[0])
        self.assertRegex(screen, r"You can free about [\d.]+ [GMK]B safely")
        self.assertIn("Worth a look", screen)
        terminal.send(b"q")
        self.assert_restored(terminal, {0})

    def test_eof_and_interrupt_restore_terminal(self):
        for key, codes in ((b"\x04", {0}), (b"\x03", {130, -signal.SIGINT})):
            with self.subTest(key=key):
                terminal = Terminal(self, 80, [])
                self.assertIn("Overview", terminal.frame())
                terminal.send(key)
                self.assert_restored(terminal, codes)

    def test_number_keys_and_tab_switch_screens(self):
        terminal = Terminal(self, 120, [], no_color=True)
        terminal.settle()
        for key, name in ((b"2", "Clean up"), (b"3", "Certificates"), (b"4", "History"),
                          (b"5", "Settings"), (b"1", "Overview")):
            with self.subTest(key=key):
                self.assertEqual(current_tab(terminal.press(key)), name)
        for name in SCREENS[1:] + SCREENS[:1]:
            self.assertEqual(current_tab(terminal.press(b"\t")), name)
        for name in (SCREENS[-1], SCREENS[-2]):
            self.assertEqual(current_tab(terminal.press(b"\x1b[Z")), name)
        terminal.send(b"q")
        self.assert_restored(terminal, {0})

    def test_escape_on_overview_does_not_quit_and_keeps_the_next_key(self):
        terminal = Terminal(self, 100, [], no_color=True)
        terminal.settle()
        screen = terminal.press(b"\x1b")
        self.assertIsNone(terminal.process.poll())
        self.assertEqual(current_tab(screen), "Overview")
        # Esc followed at once by another key: the key must not be swallowed.
        terminal.send(b"\x1b2")
        screen = terminal.until(lambda s: current_tab(s) == "Clean up")
        screen = terminal.press(b"\x1b")
        self.assertEqual(current_tab(screen), "Overview")
        terminal.send(b"q")
        self.assert_restored(terminal, {0})

    def test_clean_up_lists_targets(self):
        terminal = Terminal(self, 80, [])
        terminal.settle()
        screen = terminal.press(b"2")
        self.assertIn("Yarn cache", screen)
        self.assertIn("DerivedData", screen)
        self.assertNotIn("derived-old", screen)

    def test_resize_repaints_at_each_breakpoint(self):
        terminal = Terminal(self, 150, [], ascii_icons=True)
        bars = []
        for index, width in enumerate((150, 100, 80, 60, 45, 38, 150)):
            if index:
                terminal.resize(width)
            frame = terminal.settle()
            with self.subTest(width=width):
                self.assertLessEqual(max(map(len, frame.splitlines())), width)
                first = frame.splitlines()[0]
                if width < 40:
                    self.assertIn("Make the window bigger", frame)
                    continue
                if width >= 71:
                    self.assertTrue(all(t in first for t in SCREENS), first)
                elif width >= 50:
                    self.assertTrue(all(t in first for t in SHORT), first)
                else:
                    self.assertIn("< Overview >", first)
                bar = re.search(r"([#.]+)\s+\d+% used", frame)
                self.assertIsNotNone(bar, frame)
                bars.append(len(bar[1]))
        self.assertEqual(bars[0], bars[-1])
        self.assertGreaterEqual(bars[0], bars[1])
        self.assertGreater(bars[1], bars[2])
        self.assertGreater(bars[2], bars[3])
        self.assertGreater(bars[3], bars[4])

    def test_every_screen_fits_each_width(self):
        terminal = Terminal(self, 150, [], ascii_icons=True)
        terminal.settle()
        for width in (150, 100, 80, 60, 45):
            if width != 150:
                terminal.resize(width)
                terminal.settle()
            for key in b"12345":
                screen = terminal.press(bytes([key]))
                with self.subTest(width=width, screen=key - 48):
                    lines = screen.splitlines()
                    self.assertLessEqual(max(map(len, lines)), width)
                    self.assertLessEqual(len(lines), 32)
                    self.assertIn("Quit", lines[-1])

    def test_ascii_and_no_color(self):
        terminal = Terminal(self, 120, [], ascii_icons=True, no_color=True)
        frame = terminal.settle()
        for key in b"12345":
            frame = terminal.press(bytes([key]))
            with self.subTest(screen=key - 48):
                self.assertTrue(frame.isascii(), frame)
                self.assertNotRegex(terminal.raw, rb"\x1b\[[0-9;:]*m")
                self.assertEqual(current_tab(frame), SCREENS[key - 49])

    def test_refresh_remeasures(self):
        def seed(home, config):
            self.size = home / "fixture-kb"
            self.size.write_text("0")
            (config / "targets.zsh").write_text(
                """target Fixture fixture Fixture "" ':' "" "" 'print "$(<$HOME/fixture-kb)"'\n"""
            )

        terminal = Terminal(self, 120, [], fixture=seed)
        initial = terminal.settle()
        self.assertIn("Overview", initial)
        self.assertNotIn("64.0 GB", initial)
        self.size.write_text(str(64 * 1024 * 1024))
        refreshed = terminal.until(lambda s: "Measured again" in s, b"r")
        self.assertRegex(refreshed, r"Fixture\s+64(?:\.0)? GB")

    def test_overview_total_does_not_double_count(self):
        terminal = Terminal(self, 120, [], no_color=True)
        screen = terminal.settle()
        total = re.search(r"You can free about ([\d.]+ [GMK]B) safely", screen)[1]
        scan = subprocess.run([str(ROOT / "maclean"), "scan", "--json"], text=True,
                              capture_output=True, timeout=30,
                              env=dict(os.environ, HOME=str(terminal.home), MACLEAN_DEMO="1"))
        import json
        rows = {t["id"]: t for t in json.loads(scan.stdout)["targets"]}
        safe = {k: t["kb"] for k, t in rows.items() if not t["careful"] and t["kb"] > 0}
        naive = sum(safe.values())
        nested = sum(safe.get(child, 0) for parent, child in
                     (("derived", "derived-old"), ("devsupport", "devsupport-old")) if parent in safe)
        self.assertGreater(nested, 0)
        self.assertAlmostEqual(gb(total), naive - nested, delta=0.06 * 1048576)
        # a selects the same deduplicated set, and the review heading agrees.
        screen = terminal.press(b"a")
        self.assertIn(f"Selected every safe cache: about {total}", screen)
        screen = terminal.press(b"j")
        selected = re.search(r"\d+ selected \S about ([\d.]+ [GMK]B)", screen)
        self.assertIsNotNone(selected, screen)
        self.assertEqual(selected[1], total)
        self.assertRegex(screen, r"DerivedData, projects not used.*Included above")
        review = terminal.press(b"\r")
        self.assertIn(f"free about {total} from", review.replace("\n  ", " "))
        terminal.send(b"\x1bq")
        self.assert_restored(terminal, {0})

    def test_free_space_is_the_same_on_every_screen(self):
        terminal = Terminal(self, 120, [], no_color=True)
        screen = terminal.settle()
        header = re.search(r"([\d.]+ [GMK]B) free", screen.splitlines()[0])[1]
        disk = re.search(r"([\d.]+ [GMK]B) free of", screen)[1]
        self.assertEqual(header, disk)
        for key in b"2345":
            first = terminal.press(bytes([key])).splitlines()[0]
            self.assertIn(f"{header} free", first)

    def test_pick_opens_clean_up(self):
        terminal = Terminal(self, 120, ["pick"], no_color=True)
        screen = terminal.settle()
        self.assertEqual(current_tab(screen), "Clean up")
        self.assertIn("DerivedData", screen)
        self.assertRegex(screen, "(?i)select")


if __name__ == "__main__":
    unittest.main(verbosity=2)
