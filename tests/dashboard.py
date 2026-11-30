"""Interactive CLI regression tests. Run with python3 tests/dashboard.py."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent)); import sandbox  # noqa: E402  stand-ins for tools that act on the whole Mac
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
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CSI = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")
FRAME_END = b"\x1b[J"
TIMEOUT = 8
SCREENS = ("Overview", "Clean up", "Certificates", "History", "Settings", "About")
SHORT = ("Overview", "Clean", "Certs", "History", "Settings", "About")


class Terminal:
    """Run maclean on a controlling terminal and consume one full paint at a time."""

    def __init__(self, case, width, args, ascii_icons=False, no_color=False, fixture=None,
                 home=None, env=None, height=32, record_residue=False):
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
                   TERM="xterm-256color", MACLEAN_DEMO="1", MACLEAN_NO_RESIZE="1", LC_ALL="en_US.UTF-8")
        if base is not None:
            # A real (non-demo) run in a throwaway HOME: the caller owns the environment.
            env = dict(base)
            env.setdefault("TERM", "xterm-256color")
        # Content tests need quiet screens; motion tests explicitly opt in.
        env.setdefault("MACLEAN_NO_ANIMATION", "1")
        if no_color:
            env["NO_COLOR"] = "1"
        self.master, self.slave = os.openpty()
        case.addCleanup(os.close, self.master)
        case.addCleanup(os.close, self.slave)
        self.resize(width, height)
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
        if record_residue:
            import shlex
            drain = 'while read -ru 0 -k 1 -t 0.3 ch; do print -rn -- "$ch"; done'
            wrapper = ('trap : INT; stty -g > before; "$@"; code=$?; '
                       'stty -g > after; stty -echo -icanon min 1 time 0; '
                       '/bin/zsh -c ' + shlex.quote(drain) +
                       ' > residue; exit "$code"')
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
            if time.monotonic() >= deadline:
                raise AssertionError(f"Output did not go quiet after exit: {self.output[-300:]!r}")
        return self.process.returncode

    def resize(self, width, height=32):
        fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack("HHHH", height, width, 0, 0))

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
        # Large bursts must not deadlock: while the tty input queue is full the app
        # may itself be blocked writing frames, so keep draining its output.
        view = memoryview(keys)
        os.set_blocking(self.master, False)
        while view:
            readable, writable, _ = select.select([self.master], [self.master], [], 1)
            if readable:
                self.read(0)
            if writable:
                try:
                    view = view[os.write(self.master, view[:512]):]
                except BlockingIOError:
                    pass
        os.set_blocking(self.master, True)

    def settle(self, quiet=0.25, screen=None):
        """Consume every complete paint until the program goes quiet."""
        deadline = time.monotonic() + TIMEOUT * 4
        if screen is None:
            screen = self.frame()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AssertionError(f"Screen did not go quiet. Last output: {self.output[-600:]!r}")
            if FRAME_END in self.pending:
                screen = self.frame()
            elif not self.read(min(quiet, remaining)):
                # The loading screen pauses between steps; the app is not up yet.
                loading = "Getting things ready" in screen or "Measuring again" in screen
                if loading:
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
    """Return the full screen name from any NO_COLOR header band."""
    first = next((line for line in screen.splitlines() if line.strip()), "")
    match = re.search(r"\[(?:(\d)(?: [A-Za-z ]+)?|([A-Za-z ]+))\]", first)
    if match:
        return SCREENS[int(match[1]) - 1] if match[1] else match[2]
    match = re.search(r"[<‹] ([A-Za-z ]+) [>›]", first)
    return match and match[1]


def gb(text):
    value, unit = text.split()
    return float(value) * {"GB": 1048576, "MB": 1024, "KB": 1}[unit]


class TerminalHarnessTests(unittest.TestCase):
    def test_settle_times_out_on_continuous_output(self):
        for data in (b"tick", b"Overview" + FRAME_END):
            with self.subTest(data=data):
                terminal = Terminal.__new__(Terminal)
                terminal.pending = b"Overview" + FRAME_END
                terminal.output = b""
                ticks = iter(i / 10 for i in range(100))
                reads = 0

                def read(timeout):
                    nonlocal reads
                    reads += 1
                    terminal.pending += data
                    terminal.output += data
                    # Stop the pre-fix helper too, so this regression cannot hang.
                    return reads < 20

                terminal.read = read
                with patch.object(time, "monotonic", side_effect=lambda: next(ticks)), \
                     patch(__name__ + ".TIMEOUT", 0.1):
                    with self.assertRaisesRegex(AssertionError, "did not go quiet"):
                        terminal.settle()


class CurrentTabTests(unittest.TestCase):
    def test_reads_rendered_tabs_and_preserves_dry_badge_in_every_band(self):
        # Exercise the real header without entering a terminal or measuring HOME.
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(
                ["zsh", "-c", r'''source <(sed '/^# ---* main --/,$d' "$1")
                H=32 UI_ASCII=1 DEMO=1 DISK_FREE=1048576
                for DRY in 0 1; do
                  for W in 150 100 85 80 75 74 70 69 65 64 60 59 50 49 45 40; do
                    for SCREEN in 1 2 3 4 5 6; do
                      ui_layout; mouse_frame_begin; shell_header
                      print -r -- "$DRY:$W:$SCREEN:$LN"
                    done
                  done
                done''', "header-test", str(ROOT / "maclean")],
                env=dict(HOME=home, PATH="/usr/bin:/bin:/usr/sbin:/sbin", NO_COLOR="1",
                         LC_ALL="en_US.UTF-8"), capture_output=True, text=True, check=True,
            )
        headers = result.stdout.splitlines()
        self.assertEqual(len(headers), 192)
        for row in headers:
            dry, width, active, header = row.split(":", 3)
            width = int(width)
            with self.subTest(dry=dry, width=width, active=active):
                self.assertEqual(current_tab(header), SCREENS[int(active) - 1])
                self.assertLessEqual(len(header), width)
                if dry == "1":
                    self.assertIn("DRY RUN", header)
                if width >= (75 if dry == "1" else 65):
                    self.assertTrue(all(t in header for t in SCREENS), header)

    def test_reads_active_tab_in_every_band(self):
        for header, expected in (
            (" maclean  Overview [Clean up] Certificates History Settings About  DRY RUN", "Clean up"),
            (" 1 Overview [2 Clean] 3 Certs 4 History 5 Settings 6 About", "Clean up"),
            (" 1 Overview 2 Clean [3 Certs] 4 History 5 Settings 6 About", "Certificates"),
            (" 1 Overview 2 Clean 3 Certs [4 Hist] 5 Set 6 About", "History"),
            (" 1 Overview 2 Clean 3 Certs 4 Hist [5 Set] 6 About", "Settings"),
            (" 1 2 3 4 5 [6]  DRY RUN", "About"),
            (" maclean  < Clean up >  DRY RUN", "Clean up"),
            (" maclean  ‹ Certificates ›", "Certificates"),
        ):
            with self.subTest(header=header):
                self.assertEqual(current_tab(header), expected)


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
            self.assertIn(title, screen.splitlines()[1])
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
                          (b"5", "Settings"), (b"6", "About"), (b"1", "Overview")):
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
        terminal = Terminal(self, 150, [], ascii_icons=True, no_color=True)
        bars = []
        widths = (150, 100, 80, 65, 64, 60, 59, 50, 49, 45, 40, 38, 150)
        for index, width in enumerate(widths):
            if index:
                terminal.resize(width)
            frame = terminal.settle()
            with self.subTest(width=width):
                self.assertLessEqual(max(map(len, frame.splitlines())), width)
                first = frame.splitlines()[1]
                if width < 40:
                    self.assertIn("Make the window bigger", frame)
                    continue
                self.assertEqual(current_tab(frame), "Overview")
                inner = width - (4 if width >= 60 else 2)
                if inner >= 65:
                    self.assertIn("maclean", first)
                    self.assertTrue(all(t in first for t in SCREENS), first)
                elif inner >= 60:
                    self.assertTrue(all(f"{i} {t}" in first for i, t in enumerate(SHORT, 1)), first)
                    self.assertNotIn("maclean", first)
                elif inner >= 50:
                    self.assertTrue(all(t in first for t in ("1 Overview", "2 Clean", "3 Certs",
                                                            "4 Hist", "5 Set", "6 About")), first)
                else:
                    self.assertIn("< Overview >", first)
                bar = re.search(r"([#.]+)\s+\d+% used", frame)
                self.assertIsNotNone(bar, frame)
                bars.append((width, len(bar[1])))
        self.assertEqual([w for w, _ in bars], [w for w in widths if w >= 40])
        self.assertEqual(bars[0], bars[-1])
        for (wide_width, wider), (width, narrower) in zip(bars[:-2], bars[1:-1]):
            with self.subTest(wider_width=wide_width, narrower_width=width):
                if wide_width == 60:
                    # The side margin drops from 2 to 1 at 59 columns, so the
                    # inner area (and the bar) can grow by that one column.
                    self.assertLessEqual(abs(wider - narrower), 2)
                elif width >= 100:
                    self.assertGreaterEqual(wider, narrower)
                else:
                    self.assertGreater(wider, narrower)

    def test_dry_header_and_active_tab_in_every_band(self):
        terminal = Terminal(self, 100, ["--dry-run"], ascii_icons=True, no_color=True)
        terminal.settle()
        for width in (80, 75, 74, 70, 69, 60, 59, 50, 49, 40):
            terminal.resize(width)
            terminal.settle()
            for key, name in enumerate(SCREENS, 1):
                screen = terminal.press(str(key).encode())
                first = next((line for line in screen.splitlines() if line.strip()), "")
                with self.subTest(width=width, screen=name):
                    self.assertLessEqual(len(first), width)
                    self.assertIn("DRY RUN", first)
                    self.assertEqual(current_tab(screen), name)
                    inner = width - (4 if width >= 60 else 2)
                    if inner >= 75:
                        self.assertTrue(all(t in first for t in SCREENS), first)
                    elif inner >= 70:
                        self.assertTrue(all(t in first for t in SHORT), first)
                    elif inner >= 60:
                        self.assertIn("4 Hist", first.replace("[", "").replace("]", ""))
                        self.assertIn("5 Set", first.replace("[", "").replace("]", ""))
                    elif inner >= 50:
                        self.assertIn(f"[{key}]", first)
                    else:
                        self.assertIn(f"< {name} >", first)
        terminal.send(b"q")
        self.assert_restored(terminal, {0})

    def test_every_screen_fits_each_width(self):
        terminal = Terminal(self, 150, [], ascii_icons=True)
        terminal.settle()
        for width in (150, 100, 80, 60, 45):
            if width != 150:
                terminal.resize(width)
                terminal.settle()
            for key in b"123456":
                screen = terminal.press(bytes([key]))
                with self.subTest(width=width, screen=key - 48):
                    lines = screen.splitlines()
                    self.assertLessEqual(max(map(len, lines)), width)
                    self.assertLessEqual(len(lines), 32)
                    self.assertIn("Quit", lines[-2])

    def test_ascii_and_no_color(self):
        terminal = Terminal(self, 120, [], ascii_icons=True, no_color=True)
        frame = terminal.settle()
        for key in b"123456":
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
        header = re.search(r"([\d.]+ [GMK]B) free", screen.splitlines()[1])[1]
        disk = re.search(r"([\d.]+ [GMK]B) free of", screen)[1]
        self.assertEqual(header, disk)
        for key in b"2345":
            first = terminal.press(bytes([key])).splitlines()[1]
            self.assertIn(f"{header} free", first)

    def test_pick_opens_clean_up(self):
        terminal = Terminal(self, 120, ["pick"], no_color=True)
        screen = terminal.settle()
        self.assertEqual(current_tab(screen), "Clean up")
        self.assertIn("DerivedData", screen)
        self.assertRegex(screen, "(?i)select")


if __name__ == "__main__":
    unittest.main(verbosity=2)
