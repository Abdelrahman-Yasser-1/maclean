"""Keyboard navigation regression tests using disposable terminals."""
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import Terminal, current_tab


def project_fixture(name):
    def seed(home, config):
        project = home / "Projects" / name
        (project / "node_modules" / "dep").mkdir(parents=True)
        (project / "package.json").write_text(f'{{"name":"{name}"}}')
        (project / "package-lock.json").write_text("{}")
        (config / "config.zsh").write_text(f'PROJECT_SCAN_ROOTS=("{project.parent.resolve()}")\n')
    return seed


class NavigationTests(unittest.TestCase):
    def test_arrows_focus_worth_a_look_and_enter_opens_it(self):
        terminal = Terminal(self, 100, [], no_color=True)
        terminal.settle()
        screen = terminal.press(b"\x1b[B")
        self.assertRegex(screen, r"[>›]\s+!\s+2 simulator runtimes")
        screen = terminal.press(b"\r")
        self.assertEqual(current_tab(screen), "Clean up")
        self.assertIn("[Careful", screen)
        self.assertIn("iOS 26.2 runtime", screen)
        self.assertNotIn("Yarn cache", screen)

    def test_back_keys_return_to_overview(self):
        for key in (b"\x1b[D", b"\x7f", b"\x1b"):
            with self.subTest(key=key):
                terminal = Terminal(self, 100, ["pick"], no_color=True)
                terminal.settle()
                screen = terminal.press(key)
                self.assertEqual(current_tab(screen), "Overview")
                self.assertIn("You can free about", screen)
                self.assertIsNone(terminal.process.poll())

    def test_project_details_open_from_the_projects_filter(self):
        terminal = Terminal(self, 100, [], no_color=True, fixture=project_fixture("navigation-fixture"))
        terminal.settle()
        terminal.press(b"2")
        for _ in range(3):
            screen = terminal.press(b"f")
        self.assertIn("[Projects 1]", screen)
        self.assertIn("navigation-fixture", screen)
        screen = terminal.press(b"i")
        self.assertIn("navigation-fixture", screen)
        self.assertIn("Status", screen)
        self.assertIn("Checks", screen)
        screen = terminal.press(b"\x1b")
        self.assertIn("[Projects 1]", screen)

    def test_certificate_rows_open_details_and_are_report_only(self):
        terminal = Terminal(self, 100, [], no_color=True)
        terminal.settle()
        screen = terminal.press(b"3")
        self.assertIn("Signing certificates", screen)
        screen = terminal.press(b" ")
        self.assertIn("never removes certificates", screen)
        self.assertNotIn("1 selected", screen)
        screen = terminal.press(b"i")
        self.assertIn("SHA-1", screen)
        self.assertIn("never removes certificates or keys", screen)
        screen = terminal.press(b"\x1b")
        self.assertEqual(current_tab(screen), "Certificates")


if __name__ == "__main__":
    unittest.main(verbosity=2)
