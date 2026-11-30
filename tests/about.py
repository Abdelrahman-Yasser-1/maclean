"""About navigation and external actions in disposable homes/terminals."""
import importlib.util
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import Terminal

spec = importlib.util.spec_from_file_location('cleanup', Path(__file__).with_name('clean-up-projects.py'))
cleanup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cleanup)


class AboutTests(unittest.TestCase):
    def test_demo_widths_plain_ascii_and_cycle(self):
        for width in (150, 100, 80, 60, 45):
            with self.subTest(width=width):
                t = Terminal(self, width, [], ascii_icons=True, no_color=True)
                t.settle()
                screen = t.press(b'6')
                self.assertIn('maclean 1.1.0', screen)
                self.assertIn('Source code', screen)
                self.assertNotIn('TODO', screen)
                if width >= 60:  # narrower windows scroll the contacts below the fold
                    self.assertIn('Email', screen)
                self.assertNotIn('Portfolio', screen)
                # Narrow screens scroll/wrap contacts; inspect each focused row.
                for key, value in ((b'\x1b[B' * 3, 'abdelrahman.yasser.365@gmail.com'),
                                   (b'\x1b[B', '+201019347297'),
                                   (b'\x1b[B', 'linkedin.com/in/abdelrahman-yasser-346491197')):
                    contact = t.press(key)
                    self.assertIn(value, ''.join(line.strip(' >') for line in contact.splitlines()))
                t.press(b'g')
                self.assertTrue(screen.isascii())
                self.assertNotIn(b'\x1b[36m', t.raw)
                self.assertTrue(all(len(line) <= width for line in screen.splitlines()))
                self.assertIn('Demo mode: would open' if width >= 60 else 'Demo mode: would', t.press(b'\r'))
                self.assertIn('Overview', t.press(b'\t').splitlines()[1])
                self.assertIn('About', t.press(b'\x1b[Z').splitlines()[1])
                self.assertIn('Settings' if width >= 69 else 'Set', t.press(b'\x1b[Z').splitlines()[1])
                self.assertIn('About', t.press(b'\t').splitlines()[1])
                t.send(b'q')
                self.assertEqual(t.wait(), 0)


class AboutActions(unittest.TestCase):
    def setUp(self):
        fixture = cleanup.CleanUpProjectTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.home, self.tools, self.env = fixture.home, fixture.tools, fixture.env
        self.snapshot = fixture.snapshot

    def ui(self):
        return cleanup.CleanUpProjectTests.ui(self)

    def test_open_copy_and_mouse(self):
        opened = self.home / 'opened'
        copied = self.home / 'copied'
        self.snapshot('open-about', f'printf "%s\\n" "$@" >> "{opened}"\n')
        self.snapshot('copy-about', f'cat > "{copied}"\n')
        self.env.update(MACLEAN_OPEN=str(self.tools / 'open-about'),
                        MACLEAN_PBCOPY=str(self.tools / 'copy-about'))
        t = self.ui()
        screen = t.press(b'6')
        self.assertIn('Source code', screen)
        self.assertIn('Opened github.com/', t.press(b'\r'))
        self.assertEqual(opened.read_text(), 'https://github.com/Abdelrahman-Yasser-1/maclean\n')
        for _ in range(6):
            screen = t.press(b'\x1b[B')
        self.assertRegex(screen, r'[>›]\s+GitHub')
        self.assertIn('Copied.', t.press(b'c'))
        self.assertEqual(copied.read_text(), 'github.com/Abdelrahman-Yasser-1')
        t.press(b'\r')
        self.assertEqual(opened.read_text().splitlines()[-1], 'https://github.com/Abdelrahman-Yasser-1')
        for key, value, url in ((b'g' + b'\x1b[B' * 3, 'abdelrahman.yasser.365@gmail.com',
                                 'mailto:abdelrahman.yasser.365@gmail.com'),
                                (b'\x1b[B', '+201019347297', 'tel:+201019347297'),
                                (b'\x1b[B', 'linkedin.com/in/abdelrahman-yasser-346491197',
                                 'https://www.linkedin.com/in/abdelrahman-yasser-346491197/')):
            t.press(key)
            t.press(b'c')
            self.assertEqual(copied.read_text(), value)
            t.press(b'\r')
            self.assertEqual(opened.read_text().splitlines()[-1], url)
        screen = t.press(b'g')
        row = next(i for i, line in enumerate(screen.splitlines(), 1) if 'Source code' in line)
        t.press(f'\x1b[<0;8;{row}M\x1b[<0;8;{row}m'.encode())
        self.assertEqual(opened.read_text().splitlines()[-1], 'https://github.com/Abdelrahman-Yasser-1/maclean')
        t.send(b'q')
        self.assertEqual(t.wait(), 0)

    def test_demo_does_not_open(self):
        opened = self.home / 'opened'
        self.snapshot('open-about', f'touch "{opened}"\n')
        self.env.update(MACLEAN_DEMO='1', MACLEAN_OPEN=str(self.tools / 'open-about'))
        t = self.ui()
        t.press(b'6')
        self.assertIn('Demo mode: would open', t.press(b'\r'))
        self.assertFalse(opened.exists())


if __name__ == '__main__':
    unittest.main()
