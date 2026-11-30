"""Keyboard navigation regression tests using disposable terminals."""
import sys
import tempfile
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


def roots_fixture(*names, create=()):
    def seed(home, config):
        roots = []
        for name in names:
            root = home / name
            if name in create:
                root.mkdir(parents=True, exist_ok=True)
            roots.append(f'"{home / name}"')
        (config / "config.zsh").write_text(f"PROJECT_SCAN_ROOTS=({' '.join(roots)})\n")
    return seed


def term(case, width, fixture):
    """A terminal whose HOME is the resolved temp path, so scan roots pass the symlink check."""
    temporary = tempfile.TemporaryDirectory()
    case.addCleanup(temporary.cleanup)
    return Terminal(case, width, [], no_color=True, fixture=fixture, home=Path(temporary.name).resolve())


def row(screen, text):
    return next((l for l in screen.splitlines() if text in l), "")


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
        self.assertIn("[node_modules 1]", screen)
        self.assertIn("navigation-fixture", screen)
        screen = terminal.press(b"i")
        self.assertIn("navigation-fixture", screen)
        self.assertIn("Status", screen)
        self.assertIn("Checks", screen)
        screen = terminal.press(b"\x1b")
        self.assertIn("[node_modules 1]", screen)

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

    def test_missing_project_folder_is_a_hint_not_a_scan_failure(self):
        terminal = term(self, 104, roots_fixture("NoSuchProjects"))  # 100 inner columns after margins
        screen = terminal.settle()
        line = row(screen, "No ~/NoSuchProjects folder")
        self.assertTrue(line, screen)
        self.assertIn("Choose where to look for node_modules in Settings", line)
        self.assertNotIn("!", line)
        self.assertNotIn("Couldn't scan", screen)
        screen = terminal.press(b"G")
        self.assertRegex(row(screen, "No ~/NoSuchProjects folder"), r"^\s*[>\u203a]")
        screen = terminal.press(b"\r")
        self.assertEqual(current_tab(screen), "Settings")
        self.assertRegex(row(screen, "Folders to scan"), r"^\s*[>\u203a]")

    def test_several_missing_project_folders_use_the_plural_wording(self):
        terminal = term(self, 110, roots_fixture("NoA", "NoB"))
        screen = terminal.settle()
        self.assertIn("None of your scan folders exist. Choose where to look for node_modules in Settings", screen)

    def test_missing_folder_next_to_a_scanned_one_shows_no_row(self):
        terminal = term(self, 110,
                        roots_fixture("HereProjects", "NoSuchProjects", create=("HereProjects",)))
        screen = terminal.settle()
        self.assertNotIn("No ~/", screen)
        self.assertNotIn("None of your scan folders", screen)
        self.assertNotIn("Couldn't", screen)

    def test_existing_project_folder_shows_no_folder_row(self):
        terminal = term(self, 100, roots_fixture("HereProjects", create=("HereProjects",)))
        screen = terminal.settle()
        self.assertNotIn("No ~/", screen)
        self.assertNotIn("Couldn't", screen)

    def test_unreadable_project_folder_warns_and_opens_the_scan_report(self):
        def seed(home, config):
            roots_fixture("Locked", create=("Locked",))(home, config)
            (home / "Locked").chmod(0)
            self.addCleanup((home / "Locked").chmod, 0o755)
        terminal = term(self, 110, seed)
        screen = terminal.settle()
        line = row(screen, "Couldn't read ~/Locked")
        self.assertTrue(line, screen)
        self.assertIn("!", line)
        self.assertIn("permission denied", line)
        self.assertIn("Scan report", line)
        terminal.press(b"G")
        screen = terminal.press(b"\r")
        self.assertIn("Scan report", screen)
        self.assertIn("Searched", screen)


if __name__ == "__main__":
    unittest.main(verbosity=2)
