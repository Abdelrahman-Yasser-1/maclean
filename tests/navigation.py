"""Keyboard navigation regression tests using disposable terminals."""
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import Terminal


class NavigationTests(unittest.TestCase):
    def test_arrows_open_navigation_without_tab(self):
        terminal = Terminal(self, 100, [])
        terminal.frame()
        terminal.send(b"\x1b[B")
        self.assertRegex(terminal.frame(), r">.*Smart Scan")
        terminal.send(b"\r")
        screen = terminal.frame()
        for _ in range(6):
            if "Measured targets" in screen:
                break
            screen = terminal.frame()
        self.assertIn("Measured targets", screen)

    def test_back_keys_return_from_targets(self):
        for key in (b"\x1b[D", b"\x7f", b"\x1b"):
            with self.subTest(key=key):
                terminal = Terminal(self, 100, ["pick"])
                terminal.frame()
                terminal.send(key)
                screen = terminal.frame()
                self.assertIn("Dashboard", screen)
                self.assertNotIn("Filter:", screen)

    def test_project_details_open_with_enter(self):
        def seed(home, config):
            project = home / "Projects" / "navigation-fixture"
            project.mkdir(parents=True)
            (project / "package.json").write_text('{"name":"navigation-fixture"}')
            (config / "config.zsh").write_text(f'PROJECT_SCAN_ROOTS=("{project.parent.resolve()}")\n')
        terminal = Terminal(self, 100, [], fixture=seed)
        terminal.frame()
        for key in (b"\t", b"j", b"j", b"j", b"\r"):
            terminal.send(key)
            screen = terminal.frame()
        if "Scanning" in screen:
            screen = terminal.frame()
        self.assertIn("navigation-fixture", screen)
        terminal.send(b"\r")
        self.assertIn("Project details", terminal.frame())


if __name__ == "__main__":
    unittest.main(verbosity=2)
