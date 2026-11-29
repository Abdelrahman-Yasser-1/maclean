"""Read-only full-device discovery regressions; no host directory is traversed.

Run: python3 -IB tests/full-scan.py. The external find boundary redirects
device roots into temporary fixtures and rejects all other host paths. Native
stat, du, JSON inspection, CLI routing and PTY interaction remain real.
"""
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import Terminal, ROOT, FRAME_END


FIND_SHIM = r'''
import json, os, pathlib, signal, subprocess, sys, time
base = pathlib.Path(__file__).resolve().parent.parent
args = sys.argv[1:]
index = 0
while index < len(args) and args[index] in ("-x", "-P", "-H", "-L", "-X"):
    index += 1
if index == len(args):
    sys.exit(96)
root = pathlib.Path(args[index])
with (base / "find-calls").open("a") as log:
    log.write(json.dumps(args) + "\n")
device = (str(root) in ("/", "/System/Volumes/Data") or
          root.parent == pathlib.Path("/Volumes"))
if device:
    args[index] = str(base / "Device")
elif not root.resolve().is_relative_to(base):
    with (base / "find-violations").open("a") as log:
        log.write(str(root) + "\n")
    print("fixture find refused host path: " + str(root), file=sys.stderr)
    sys.exit(97)
if (index + 1 < len(args) and not args[index + 1].startswith("-")
        and args[index + 1] not in ("(", "!")) or "-delete" in args:
    (base / "find-violations").write_text("unexpected roots or mutating find\n")
    sys.exit(98)
if device and (base / "slow").exists():
    with (base / "find-pids").open("a") as log:
        log.write(str(os.getpid()) + "\n")
    while not (base / "release").exists():
        time.sleep(.05)
result = subprocess.run(["/usr/bin/find", *args])
if device and (base / "deny").exists():
    print("find: fixture restricted directory: Permission denied", file=sys.stderr)
    sys.exit(1)
sys.exit(result.returncode)
'''


class FullScanTests(unittest.TestCase):
    def seed(self, home, config):
        home = home.resolve()
        binary = home / "bin"
        binary.mkdir()
        finder = binary / "find"
        finder.write_text(f"#!{sys.executable}\n" + FIND_SHIM)
        finder.chmod(0o755)
        mount = binary / "mount"
        mount.write_text("#!/bin/sh\nprintf '%s\\n' '/dev/fixture on / (apfs, local)'\n")
        mount.chmod(0o755)
        # Process visibility is deliberately unknown, a legitimate read-only
        # scan state. Avoid an expensive snapshot of the developer's processes.
        lsof = binary / "lsof"
        lsof.write_text("#!/bin/sh\nexit 1\n")
        lsof.chmod(0o755)
        (config / "config.zsh").write_text(
            f'UI_ICONS=ascii\nUI_MOUSE=1\n'
            f'PROJECT_SCAN_ROOTS=({shlex.quote(str(home / "Projects"))})\n'
            f'PROJECT_SCAN_MAX_DEPTH=2\n'
            f'path=({shlex.quote(str(binary))} $path)\n')
        self.project(home / "Projects" / "configured-app")
        # Eight directory levels, outside configured scan roots. A depth-six
        # walk or accidental reuse of configured roots misses this project.
        self.deep = home / "Device" / "outside" / "a/b/c/d/e/f/g/h" / "deep-app"
        self.project(self.deep)
        self.project(self.deep / "node_modules" / "nested-dependency")
        # Directory symlinks cannot contribute duplicate or extra projects.
        (home / "Device" / "alias").symlink_to(self.deep, target_is_directory=True)
        self.marker = self.deep / "node_modules" / "keep.txt"
        self.marker.write_text("dependency data must survive discovery\n")

    @staticmethod
    def project(path):
        (path / "node_modules").mkdir(parents=True)
        (path / "package.json").write_text(json.dumps({"name": path.name}))
        (path / "package-lock.json").write_text('{"lockfileVersion":3}')

    def fixture(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        home = Path(temporary.name).resolve()
        config = home / ".config" / "maclean"
        config.mkdir(parents=True)
        self.seed(home, config)
        return home

    def cli(self, home, *args):
        return subprocess.run([str(ROOT / "maclean"), *args],
            env=dict(os.environ, HOME=str(home),
                     XDG_CONFIG_HOME=str(home / ".config")),
            text=True, capture_output=True, timeout=20)

    def assert_safe(self, home):
        self.assertFalse((home / "find-violations").exists(),
                         "find attempted traversal outside controlled fixtures")
        self.assertEqual(self.marker.read_text(),
                         "dependency data must survive discovery\n")
        history = home / ".config/maclean/history.log"
        self.assertFalse(history.exists() and history.read_text().strip())

    def scan_json(self, home):
        result = self.cli(home, "projects", "scan", "--all", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_cli_discovers_deep_external_dependencies_once_and_read_only(self):
        home = self.fixture()
        configured = self.cli(home, "projects", "scan", "--json")
        self.assertEqual(configured.returncode, 0, configured.stderr)
        self.assertEqual([p["name"] for p in json.loads(configured.stdout)["projects"]],
                         ["configured-app"])
        result = self.scan_json(home)
        self.assertEqual(result["scan"].get("mode"), "all")
        self.assertIsNone(result["scan"]["max_depth"])
        self.assertEqual(result["scan"]["status"], "completed")
        self.assertEqual(result["scan"]["warnings"], [])
        self.assertEqual([p["path"] for p in result["projects"]], [str(self.deep)])
        self.assertEqual(result["projects"][0]["eligible"], 0)
        self.assert_safe(home)

    def test_permission_failure_preserves_results_and_reports_partial(self):
        home = self.fixture()
        (home / "deny").touch()
        result = self.scan_json(home)
        self.assertEqual(result["scan"]["status"], "partial")
        self.assertTrue(result["scan"]["warnings"])
        self.assertEqual([p["path"] for p in result["projects"]], [str(self.deep)])
        self.assertEqual(result["projects"][0]["eligible"], 0)
        self.assert_safe(home)

    def test_all_clean_is_rejected_before_discovery_or_deletion(self):
        home = self.fixture()
        result = self.cli(home, "projects", "clean", "--all", "--path", str(self.deep), "--yes")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--all", result.stderr)
        self.assertFalse((home / "find-calls").exists())
        self.assert_safe(home)

    def terminal(self, width=120, slow=False):
        def seed(home, config):
            self.seed(home, config)
            if slow:
                (home / "slow").touch()
        terminal = Terminal(self, width, [], ascii_icons=True, no_color=True, fixture=seed)
        # Job-control regressions can move workers outside Terminal's original
        # process group. Reap only descendants of this test's session wrapper.
        self.addCleanup(self.reap_descendants, terminal)
        return terminal

    @staticmethod
    def reap_descendants(terminal):
        if terminal.process.poll() is not None:
            return
        snapshot = subprocess.run(["/bin/ps", "-axo", "pid=,ppid="],
                                  text=True, capture_output=True, timeout=5)
        parents = [tuple(map(int, line.split())) for line in snapshot.stdout.splitlines()
                   if len(line.split()) == 2]
        owned = {terminal.process.pid}
        while True:
            descendants = {pid for pid, parent in parents if parent in owned}
            if descendants <= owned:
                break
            owned.update(descendants)
        for pid in sorted(owned - {terminal.process.pid}, reverse=True):
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    def exchange(self, terminal, data):
        terminal.send(data)
        screen = terminal.frame()
        while FRAME_END in terminal.pending or terminal.read(.1):
            if FRAME_END in terminal.pending:
                screen = terminal.frame()
        return screen

    def projects(self, terminal):
        terminal.settle()
        self.exchange(terminal, b"2")
        for _ in range(3):
            screen = self.exchange(terminal, b"f")
        self.assertIn("[node_modules 1]", screen)
        self.assertIn("configured-app", screen)
        self.assertNotIn("deep-app", screen)
        return screen

    def until(self, terminal, text):
        deadline = time.monotonic() + 20
        screens = []
        while time.monotonic() < deadline:
            screen = terminal.frame()
            screens.append(screen)
            if text.lower() in screen.lower():
                return screen
        self.fail(f"Missing {text!r}: {screens[-3:]}")

    def test_keyboard_starts_full_discovery_with_progress(self):
        terminal = self.terminal(slow=True)
        self.projects(terminal)
        screen = self.exchange(terminal, b"m")
        self.assertRegex(screen.lower(), r"finding disks|node_modules folders so far")
        self.assertIn("Search entire Mac for node_modules", screen)
        self.assertIn("Nothing is removed", screen)
        self.assertNotIn("deep-app", screen)
        if "node_modules folders so far" not in screen:
            screen = self.until(terminal, "node_modules folders so far")
        self.assertIn("0 node_modules folders so far", screen)
        (terminal.home / "release").touch()
        screen = self.until(terminal, "deep-app")
        self.assertRegex(screen.lower(), r"entire mac|all accessible|unlimited")
        self.assertIn("Review needed", screen)
        terminal.send(b"q")
        self.assertEqual(terminal.wait(), 0)
        self.assert_safe(terminal.home)

    def test_mouse_full_scan_button_at_wide_and_narrow_widths(self):
        for width in (120, 50):
            with self.subTest(width=width):
                terminal = self.terminal(width)
                screen = self.projects(terminal)
                matches = [(line.index("Search entire Mac") + 1, row)
                           for row, line in enumerate(screen.splitlines(), 1)
                           if "Search entire Mac" in line]
                self.assertTrue(matches, screen)
                x, y = matches[0]
                screen = self.exchange(terminal, f"\x1b[<0;{x};{y}M".encode())
                if "deep-app" not in screen:
                    screen = self.until(terminal, "deep-app")
                self.assertNotIn("configured-app", screen)
                terminal.send(b"q")
                self.assertEqual(terminal.wait(), 0)
                self.assert_safe(terminal.home)

    def test_escape_cancels_worker_without_publishing_partial_results(self):
        terminal = self.terminal(slow=True)
        self.projects(terminal)
        self.exchange(terminal, b"m")
        deadline = time.monotonic() + 5
        pids_file = terminal.home / "find-pids"
        while not pids_file.exists() and time.monotonic() < deadline:
            terminal.read(.05)
        self.assertTrue(pids_file.exists(), "full scan never reached find boundary")
        pids = [int(pid) for pid in pids_file.read_text().splitlines()]
        # Ensure test teardown also reaps a regressed orphan boundary process.
        def reap():
            for pid in pids:
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        self.addCleanup(reap)
        screen = self.exchange(terminal, b"\x1b")
        if "configured-app" not in screen:
            screen = self.until(terminal, "configured-app")
        self.assertRegex(screen.lower(), r"stopped|cancelled")
        self.assertNotIn("deep-app", screen)
        self.assertIn("configured-app", screen)
        self.assertNotRegex(screen.lower(), r"status\s+completed|entire mac \| completed")
        deadline = time.monotonic() + 3
        alive = pids[:]
        while alive and time.monotonic() < deadline:
            alive = [pid for pid in alive if self.alive(pid)]
            time.sleep(.05)
        self.assertEqual(alive, [], "cancelled scan left find processes alive")
        terminal.send(b"q")
        self.assertEqual(terminal.wait(), 0)
        self.assert_safe(terminal.home)

    @staticmethod
    def alive(pid):
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False


if __name__ == "__main__":
    unittest.main(verbosity=2)
