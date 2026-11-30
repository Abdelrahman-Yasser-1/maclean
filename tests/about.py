"""About navigation, layout and external actions in disposable homes/terminals."""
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

LINKS = ('Source code', 'Docs', 'Report an issue', 'Changelog',
         'Email', 'Phone', 'LinkedIn', 'GitHub')


class AboutTests(unittest.TestCase):
    def focused(self, screen, label):
        return next(line for line in screen.splitlines() if label in line)

    def test_demo_widths_plain_ascii_and_cycle(self):
        for width in (150, 100, 80, 60, 45):
            with self.subTest(width=width):
                t = Terminal(self, width, [], ascii_icons=True, no_color=True)
                t.settle()
                screen = t.press(b'6')
                self.assertIn('maclean 1.2.2', screen)
                self.assertIn('Project', screen)
                for label in ('Source code', 'Docs', 'Report an issue', 'Changelog'):
                    self.assertIn(label, screen)
                self.assertIn('MIT', screen)
                self.assertNotIn('TODO', screen)
                self.assertNotIn('Portfolio', screen)
                if width >= 60:  # narrow windows scroll the contacts below the fold
                    self.assertIn('Author', screen)
                    self.assertIn('Abdelrahman Yasser', screen)
                    self.assertIn('Email', screen)
                # The first link is focused: cursor, bold value and its action.
                first = self.focused(screen, 'Source code')
                self.assertTrue(first.strip().startswith('>'), first)
                if width >= 100:  # narrower rows drop the hint rather than wrap the value
                    self.assertIn('enter Open', first)
                self.assertIn('c Copy', screen)
                self.assertIn('q Quit', screen)
                # Narrow screens scroll/wrap contacts; inspect each focused row.
                for key, label, value in ((b'\x1b[B' * 4, 'Email', 'abdelrahman.yasser.365@gmail.com'),
                                          (b'\x1b[B', 'Phone', '+201019347297'),
                                          (b'\x1b[B', 'LinkedIn', 'linkedin.com/in/abdelrahman-yasser-346491197'),
                                          (b'\x1b[B', 'GitHub', 'github.com/Abdelrahman-Yasser-1')):
                    contact = t.press(key)
                    flat = ''.join(contact.split()).replace('enterOpen', '')
                    self.assertIn(value, flat)
                    self.assertTrue(self.focused(contact, label).strip().startswith('>'), contact)
                t.press(b'g')
                self.assertTrue(screen.isascii())
                self.assertNotIn(b'\x1b[36m', t.raw)
                self.assertTrue(all(len(line) <= width for line in screen.splitlines()))
                self.assertIn('Demo mode: would open' if width >= 60 else 'Demo mode: would',
                              t.press(b'\r'))
                self.assertIn('Overview', t.press(b'\t').splitlines()[1])
                self.assertIn('About', t.press(b'\x1b[Z').splitlines()[1])
                self.assertIn('Settings' if width >= 69 else 'Set', t.press(b'\x1b[Z').splitlines()[1])
                self.assertIn('About', t.press(b'\t').splitlines()[1])
                t.send(b'q')
                self.assertEqual(t.wait(), 0)

    def test_block_is_centered_and_capped_on_wide_terminals(self):
        t = Terminal(self, 150, [], ascii_icons=True, no_color=True)
        t.settle()
        screen = t.press(b'6')
        title = self.focused(screen, 'maclean 1.2.2')
        self.assertGreaterEqual(len(title) - len(title.lstrip()), 20)
        content = ('maclean 1.2.2', 'Reclaim ', 'MIT ', 'Project', 'Source code', 'Docs',
                   'Report an issue', 'Changelog', 'Author', 'Abdelrahman Yasser',
                   'Email', 'Phone', 'LinkedIn', 'GitHub')
        for line in screen.splitlines():
            if 'Thoughtfully' not in line and any(label in line for label in content):
                # The compact mascot lives in the free corner, right of the card.
                self.assertLessEqual(len(line[:120].strip()), 76, line)

    def test_values_never_split_mid_segment_and_hint_never_wraps(self):
        url = 'github.com/Abdelrahman-Yasser-1/maclean/tree/main/docs'
        for width in (150, 100, 80):
            with self.subTest(width=width):
                t = Terminal(self, width, [], ascii_icons=True, no_color=True)
                t.settle()
                t.press(b'6')
                screen = t.press(b'\x1b[B')  # focus Docs
                lines = [l[:120].strip() for l in screen.splitlines()]
                row = next(i for i, l in enumerate(lines) if l.startswith('> ') and 'Docs' in l)
                value = lines[row].split('Docs', 1)[1].replace('enter Open', '').strip()
                pieces = [value]
                nxt = lines[row + 1]
                if nxt and url.endswith(nxt) and not value == url:
                    pieces.append(nxt)
                joined = ''.join(pieces)
                self.assertEqual(joined, url, lines[row:row + 3])
                if len(pieces) > 1:
                    self.assertTrue(pieces[0].endswith('/'), pieces)  # clean break
                    self.assertNotIn('enter Open', lines[row], lines[row])
                if 'enter Open' in lines[row]:
                    self.assertEqual(pieces, [url])
                t.send(b'q')
                self.assertEqual(t.wait(), 0)

    def test_mascot_only_fills_free_corner(self):
        art = '\u2580\u2584\u2588'
        for width, shown in ((150, True), (100, False), (60, False)):
            with self.subTest(width=width):
                t = Terminal(self, width, [], no_color=True)
                t.settle()
                screen = t.press(b'6')
                self.assertEqual(any(c in screen for c in art), shown, screen)
                for text in ('maclean 1.2.2', 'Source code', 'Report an issue'):
                    self.assertIn(text, screen)
                t.send(b'q')
                self.assertEqual(t.wait(), 0)

    def test_labels_are_dim_and_values_bold_in_color_mode(self):
        t = Terminal(self, 100, [], ascii_icons=True)
        t.settle()
        t.press(b'6')
        self.assertIn(b'\x1b[2m', t.raw)
        self.assertIn(b'\x1b[1m', t.raw)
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
        for _ in range(7):
            screen = t.press(b'\x1b[B')
        self.assertRegex(screen, r'[>›]\s+.*GitHub')
        self.assertIn('Copied.', t.press(b'c'))
        self.assertEqual(copied.read_text(), 'github.com/Abdelrahman-Yasser-1')
        t.press(b'\r')
        self.assertEqual(opened.read_text().splitlines()[-1], 'https://github.com/Abdelrahman-Yasser-1')
        for key, value, url in ((b'g' + b'\x1b[B' * 4, 'abdelrahman.yasser.365@gmail.com',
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
