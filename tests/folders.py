"""Folder selection through the real UI, with an isolated HOME."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent)); import sandbox  # noqa: E402  stand-ins for tools that act on the whole Mac
from pathlib import Path
import re
import sys
import unittest
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings


class FolderTests(unittest.TestCase):
    start = settings.SettingsTests.start
    focus_setting = settings.SettingsTests.focus_setting
    def setUp(self):
        settings.SettingsTests.setUp(self)
        (self.config / 'config.zsh').write_text('# existing installation\n')
        (self.home / 'A/B/C/D').mkdir(parents=True)
        (self.home / 'A/E').mkdir()
        (self.home / 'A/B/package.json').write_text('{}')
        (self.home / '.secret').mkdir()
        (self.home / 'Alias').symlink_to(self.home / 'A', target_is_directory=True)
        locked = self.home / 'Locked'
        locked.mkdir()
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o700)

    def browser(self, width=100):
        t = self.start(width=width)
        self.focus_setting(t, 'scan_root')
        t.press(b'\ra')
        return t

    def focus(self, t, name):
        screen = t.press(b'/' + name.encode() + b'\r')
        # Keep the frame margin in the line so mouse coordinates stay absolute.
        row, line = next((row, line) for row, line in enumerate(screen.splitlines(), 1)
                         if re.search(r'^ {1,2}(?:[›>] |  )\[[ x]\] +[▸▾+\- ] ' + re.escape(name) + r'(\s|$)', line))
        x = line.index(name) + 1
        t.press(f'\x1b[<0;{x};{row}M'.encode())

    def test_nested_choose_cover_replace_and_last_root(self):
        t = self.browser()
        self.focus(t, 'A')
        t.press(b'\x1b[C')
        self.focus(t, 'B')
        t.press(b'\x1b[C')
        self.focus(t, 'C')
        t.press(b'\x1b[C ')
        self.assertIn('scan_root = ~/A/B/C\n', self.file.read_text())
        self.focus(t, 'D')
        self.assertIn('already covers', t.press(b' '))
        self.focus(t, 'E')
        t.press(b' ')
        self.focus(t, 'A')
        self.assertIn('Replace 2 chosen', t.press(b' '))
        t.press(b'y')
        text = self.file.read_text()
        self.assertIn('scan_root = ~/A\n', text)
        self.assertNotIn('scan_root = ~/A/B/C', text)
        # Remove the original default then refuse to remove the final root.
        self.focus(t, 'Projects')
        t.press(b' ')
        self.focus(t, 'A')
        self.assertIn('Keep at least one', t.press(b' '))

    def test_hidden_link_permissions_and_narrow_frames(self):
        for width in (100, 60, 45):
            if self.file.exists():
                self.file.unlink()
            t = self.browser(width)
            screen = t.press(b'g')
            self.assertNotIn('.secret', screen)
            self.assertIn("can't open", screen)
            self.assertIn('link', screen)
            self.assertIn('.secret', t.press(b'.'))
            self.focus(t, 'Alias')
            t.press(b'\x1b[C')
            screen = t.press(b'/\r')
            self.assertNotRegex(screen, r'\[[ x]\] +[▸▾+\- ] B(\s|$)')
            self.focus(t, 'Alias')
            t.press(b' ')
            self.assertIn('scan_root = ~/A\n', self.file.read_text())
            self.assertTrue(all(len(line) <= width for line in screen.splitlines()))
            t.send(b'\x1b\x1bq')
            self.assertEqual(t.wait(), 0)

    def test_ascii_tree_and_mouse_expander_checkbox(self):
        (self.config / 'config.zsh').write_text('UI_ICONS=ascii\n')
        t = self.browser(60)
        screen = t.press(b'g')
        self.assertRegex(screen, r'\[ \] - ~ \(your home\)')
        self.assertNotIn('▸', screen)
        row, line = next((r, l) for r, l in enumerate(screen.splitlines(), 1)
                         if re.search(r'\[[ x]\] +\+ A(\s|$)', l))
        t.press(f'\x1b[<0;{line.index("+")+1};{row}M'.encode())
        self.focus(t, 'A')
        screen = t.press(b'g')
        row, line = next((r, l) for r, l in enumerate(screen.splitlines(), 1)
                         if re.search(r'\[[ x]\] +- A(\s|$)', l))
        t.press(f'\x1b[<0;{line.index("[")+2};{row}M'.encode())
        self.assertIn('scan_root = ~/A\n', self.file.read_text())

    def test_chosen_count_counts_folders_not_characters(self):
        t = self.browser()
        self.assertRegex(t.press(b'g'), r'\b1 chosen\.')
        self.focus(t, 'A')
        self.assertRegex(t.press(b' '), r'\b2 chosen\.')
        self.focus(t, 'Projects')
        t.press(b' ')
        self.focus(t, 'A')
        screen = t.press(b'/A\r')
        self.assertRegex(screen, r'\b1 chosen\.')
        self.assertNotRegex(screen, r'\b\d\d+ chosen')
        self.focus(t, 'A')
        self.assertIn('Keep at least one', t.press(b' '))

    def test_checkbox_sits_next_to_folder_name(self):
        for width in (150, 100, 80, 60, 45):
            t = self.browser(width)
            screen = t.press(b'g')
            self.assertTrue(all(len(line) <= width for line in screen.splitlines()), width)
            line = next(l for l in screen.splitlines() if re.search(r'\[[ x]\] +[▸▾+\- ] Projects', l))
            self.assertRegex(line, r'^ {1,2}(?:[›>] |  )\[x\] +Projects')
            self.assertLess(line.index('Projects'), 16)
            t.send(b'\x1b\x1bq')
            t.wait()


if __name__ == '__main__':
    unittest.main(verbosity=2)
