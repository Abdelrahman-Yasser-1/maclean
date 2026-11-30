"""node_modules discovery never freezes the app; full checks run when a project is selected."""
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard
from dashboard import Terminal, current_tab


def make_project(root, name, hardlink=False):
    project = root / name
    (project / "node_modules" / "dep").mkdir(parents=True)
    (project / "package.json").write_text(f'{{"name":"{name}"}}')
    (project / "package-lock.json").write_text("{}")
    data = project / "node_modules" / "dep" / "index.js"
    data.write_text("module.exports = 1\n")
    if hardlink:
        os.link(data, project / "node_modules" / "dep" / "shared.js")
    # Old enough to pass the recent-activity check.
    old = time.time() - 400 * 86400
    for path in [project, *project.rglob("*")]:
        os.utime(path, (old, old), follow_symlinks=False)
    return project


def real_terminal(case, width, slow_du, projects, height=32):
    temporary = tempfile.TemporaryDirectory()
    case.addCleanup(temporary.cleanup)
    home = Path(temporary.name).resolve()
    tools = home / "fake-bin"
    tools.mkdir()
    (tools / "security").write_text('#!/bin/sh\n[ "$1" = find-identity ] && echo "     0 valid identities found"\nexit 0\n')
    (tools / "openssl").write_text("#!/bin/sh\nexit 0\n")
    (tools / "codesign").write_text("#!/bin/sh\nexit 0\n")
    # Known-idle process snapshot (same fixture as project-clean.py): no program uses the projects.
    (tools / "ps").write_text("#!/bin/sh\nprintf '%s %s S\\n' 1 \"$(id -u)\"\n")
    (tools / "lsof").write_text("#!/bin/sh\nprintf '%s\\000\\n%s\\000%s\\000\\n' p1 fcwd n/\n")
    marker = f"nmscan-{uuid.uuid4().hex}"
    case.marker = marker
    if slow_du:
        # A slow du (only for node_modules) makes the scan long enough to interact with.
        (tools / "du").write_text(
            "#!/bin/sh\n"
            f'case "$*" in *node_modules*) /bin/sleep {slow_du} {marker} 2>/dev/null || /bin/sleep {slow_du} ;; esac\n'
            'exec /usr/bin/du "$@"\n')
    for tool in tools.iterdir():
        tool.chmod(0o755)
    root = home / "Projects"
    root.mkdir()
    for name, hard in projects:
        make_project(root, name, hardlink=hard)
    config = home / ".config" / "maclean"
    config.mkdir(parents=True)
    (config / "settings.zsh").write_text("setup_done = on\n")
    env = dict(HOME=str(home), PATH=f"{tools}:/usr/bin:/bin:/usr/sbin:/sbin", LC_ALL="en_US.UTF-8",
               MACLEAN_SECURITY=str(tools / "security"), MACLEAN_OPENSSL=str(tools / "openssl"),
               MACLEAN_CODESIGN=str(tools / "codesign"), MACLEAN_NO_RESIZE="1", MACLEAN_NO_MASCOT="1",
               MACLEAN_NO_ANIMATION="1")
    return Terminal(case, width, [], no_color=True, home=home, env=env, height=height)


def scanning(screen):
    # Only the node_modules step: sizes are already measured, certificates not started.
    return "Measured sizes" in screen and "Looked for node_modules" not in screen \
        and ("Looking for node_modules" in screen or "Reading projects" in screen or "Measuring node_modules" in screen)


class NodeModulesScanTests(unittest.TestCase):
    assert_restored = dashboard.DashboardTests.assert_restored

    def no_leftovers(self):
        time.sleep(0.3)
        found = subprocess.run(["pgrep", "-f", self.marker], capture_output=True, text=True)
        self.assertEqual(found.stdout.strip(), "", "scan jobs were left running")

    def test_screen_keeps_updating_and_q_quits_during_the_scan(self):
        terminal = real_terminal(self, 100, slow_du=2, projects=[(f"app{n}", False) for n in range(8)])
        terminal.until(scanning)
        first = terminal.frame()
        time.sleep(0.4)
        second = terminal.frame()
        self.assertTrue(scanning(second), second)
        self.assertNotEqual(first, second, "the loading screen stopped updating during the node_modules scan")
        started = time.monotonic()
        terminal.send(b"q")
        self.assert_restored(terminal, {0})
        self.assertLess(time.monotonic() - started, 2.5, "q took too long during the scan")
        self.no_leftovers()

    def test_ctrl_c_during_the_scan_exits_130_and_stops_jobs(self):
        terminal = real_terminal(self, 100, slow_du=2, projects=[(f"app{n}", False) for n in range(8)])
        terminal.until(scanning)
        terminal.send(b"\x03")
        self.assert_restored(terminal, {130, -signal.SIGINT})
        self.no_leftovers()

    def open_node_modules(self, terminal):
        terminal.settle()
        screen = terminal.press(b"2")
        for _ in range(6):
            if "[node_modules" in screen:
                break
            screen = terminal.press(b"f")
        self.assertIn("[node_modules", screen)
        return screen

    def wait_for(self, terminal, text):
        deadline = time.monotonic() + 20
        while text.encode() not in terminal.output and time.monotonic() < deadline:
            terminal.read(0.1)
        self.assertIn(text.encode(), terminal.output, terminal.output[-800:])

    def test_projects_start_unchecked_and_details_say_so(self):
        terminal = real_terminal(self, 110, slow_du=0, projects=[("webapp", False)])
        screen = self.open_node_modules(terminal)
        self.assertIn("Not checked", screen)
        screen = terminal.press(b"i")
        self.assertIn("Not checked yet", screen)
        self.assertIn("checked when you select it", screen)
        self.assertNotIn("Not changed in", screen, "unchecked details must not claim checks that did not run")

    def test_selecting_runs_the_checks_and_a_hardlinked_install_stays_blocked(self):
        terminal = real_terminal(self, 110, slow_du=0, projects=[("linked", True)])
        self.open_node_modules(terminal)
        terminal.send(b" ")
        self.wait_for(terminal, "can't be removed")
        screen = terminal.press(b"\x1b[A")
        self.assertNotRegex(screen.splitlines()[-2], r"\b1 selected")
        self.assertIn("Unusual", screen)

    def test_selecting_a_clean_project_checks_then_selects_it(self):
        terminal = real_terminal(self, 110, slow_du=0, projects=[("tidy", False)])
        self.open_node_modules(terminal)
        terminal.send(b" ")
        self.wait_for(terminal, "1 selected")
        self.wait_for(terminal, "Reinstall later")


def missing_folder_terminal(case, width=100):
    """A throwaway HOME with no ~/Projects folder and no custom scan roots."""
    temporary = tempfile.TemporaryDirectory()
    case.addCleanup(temporary.cleanup)
    home = Path(temporary.name).resolve()
    tools = home / "fake-bin"
    tools.mkdir()
    (tools / "security").write_text(
        '#!/bin/sh\n[ "$1" = find-identity ] && echo "     0 valid identities found"\nexit 0\n')
    (tools / "openssl").write_text("#!/bin/sh\nexit 0\n")
    (tools / "codesign").write_text("#!/bin/sh\nexit 0\n")
    (tools / "ps").write_text("#!/bin/sh\nprintf '%s %s S\\n' 1 \"$(id -u)\"\n")
    (tools / "lsof").write_text("#!/bin/sh\nprintf '%s\\000\\n%s\\000%s\\000\\n' p1 fcwd n/\n")
    for tool in tools.iterdir():
        tool.chmod(0o755)
    config = home / ".config" / "maclean"
    config.mkdir(parents=True)
    (config / "settings.zsh").write_text("setup_done = on\n")
    env = dict(HOME=str(home), PATH=f"{tools}:/usr/bin:/bin:/usr/sbin:/sbin", LC_ALL="en_US.UTF-8",
               MACLEAN_SECURITY=str(tools / "security"), MACLEAN_OPENSSL=str(tools / "openssl"),
               MACLEAN_CODESIGN=str(tools / "codesign"), MACLEAN_NO_RESIZE="1", MACLEAN_NO_MASCOT="1")
    return Terminal(case, width, [], no_color=True, home=home, env=env, height=32)


class MissingScanFolderTests(unittest.TestCase):
    """A missing default folder is a normal empty state, never an error."""

    assert_restored = dashboard.DashboardTests.assert_restored

    def open_node_modules(self, terminal):
        screen = terminal.press(b"2")
        for _ in range(6):
            if "[node_modules" in screen:
                break
            screen = terminal.press(b"f")
        self.assertIn("[node_modules", screen)
        return screen

    def test_app_reports_a_missing_folder_and_offers_the_picker(self):
        terminal = missing_folder_terminal(self)
        screen = terminal.settle()
        self.assertEqual(current_tab(screen), "Overview")
        self.assertIn("No ~/Projects folder", screen)
        self.assertNotIn("Couldn't read", screen)
        self.assertNotIn("Couldn't scan", screen)
        screen = self.open_node_modules(terminal)
        self.assertIn("No scan folder yet", screen)
        self.assertIn("Settings", screen)
        settings = terminal.press(b"5")
        self.assertIn("Folders to scan", settings)
        terminal.send(b"q")
        self.assert_restored(terminal, {0})

    def test_cli_names_the_folder_and_how_to_change_it(self):
        with tempfile.TemporaryDirectory() as home:
            config = Path(home) / ".config" / "maclean"
            config.mkdir(parents=True)
            result = subprocess.run(
                [str(dashboard.ROOT / "maclean"), "node-modules", "scan"],
                env=dict(HOME=home, PATH="/usr/bin:/bin:/usr/sbin:/sbin",
                         NO_COLOR="1", LC_ALL="en_US.UTF-8"),
                capture_output=True, text=True, timeout=30)
            message = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, message)
            self.assertIn("~/Projects", message)
            self.assertRegex(message, r"(doesn't|does not) exist")
            self.assertIn("maclean config", message)
            self.assertIn("Settings", message)


if __name__ == "__main__":
    unittest.main(verbosity=2)
