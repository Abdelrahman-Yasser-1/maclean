"""Footer credit contracts on real terminal frames in disposable homes."""
import sys
import os
import subprocess
import tempfile
from pathlib import Path
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import Terminal, ROOT
from loading import real_terminal, loading

FULL = 'Thoughtfully crafted by Abdelrahman Yasser'


class LoadingInputTests(unittest.TestCase):
    def test_incomplete_mouse_packet_does_not_block_loading(self):
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(
                ['zsh', '-c', """source <(sed '/^# ---* main --/,$d' "$1");
                 SCREEN=1; UI_MOUSE=1; tui_loading_poll; print -r -- "done:$SCREEN"
                 """,
                 'credit-input', str(ROOT / 'maclean')],
                input=b'a\ry\x1b[<0;1;', capture_output=True, timeout=2,
                env=dict(os.environ, HOME=home, XDG_CONFIG_HOME=home + '/config'))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), b'done:1')


class CreditTests(unittest.TestCase):
    def assert_credit(self, screen, credit=FULL):
        lines = screen.splitlines()
        self.assertEqual(len(lines), 32)
        self.assertNotIn(credit, lines[-1])
        self.assertFalse(lines[-3].strip())
        left, text, right = lines[-4].partition(credit)
        self.assertEqual(text, credit)
        self.assertGreaterEqual(len(left.strip()), 4)
        self.assertGreaterEqual(len(right.strip()), 4)
        self.assertLessEqual(abs(len(left.strip()) - len(right.strip())), 1)
        return len(left) + 1, len(lines) - 3

    def click_credit(self, terminal, screen, credit=FULL):
        x, y = self.assert_credit(screen, credit)
        return terminal.press(f'\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m'.encode())

    def test_six_tabs_review_and_help(self):
        terminal = Terminal(self, 100, [], no_color=True, ascii_icons=True)
        terminal.settle()
        for key in b'123456':
            screen = terminal.press(bytes([key]))
            self.assert_credit(screen)
            self.assertTrue(screen.isascii())
        terminal.press(b'2a')
        screen = terminal.press(b'x')
        self.assertIn('Review cleanup', screen)
        self.assert_credit(screen)
        screen = self.click_credit(terminal, screen)
        self.assertIn('maclean 1.1.0', screen)
        screen = terminal.press(b'?')
        self.assert_credit(screen)
        self.assertIn('maclean 1.1.0', self.click_credit(terminal, screen))
        terminal.send(b'q')
        self.assertEqual(terminal.wait(), 0)

    def test_width_fallbacks(self):
        for width, credit in ((70, FULL), (57, FULL),
                              (53, 'Crafted by Abdelrahman Yasser'),
                              (43, 'Crafted by Abdelrahman Yasser'),
                              (40, 'by Abdelrahman Yasser')):
            with self.subTest(width=width):
                terminal = Terminal(self, width, [], no_color=True, ascii_icons=True)
                screen = terminal.settle()
                self.assert_credit(screen, credit)
                self.assertTrue(all(len(line) <= width for line in screen.splitlines()))
                self.assertIn('maclean 1.1.0', self.click_credit(terminal, screen, credit))
                terminal.send(b'q')
                self.assertEqual(terminal.wait(), 0)
        terminal = Terminal(self, 32, [], no_color=True)
        self.assertNotIn('Abdelrahman Yasser', terminal.settle())

    def test_loading_credit_click_is_dropped(self):
        terminal = real_terminal(self, 100)
        screen = terminal.until(loading)
        x, y = self.assert_credit(screen)
        screen = terminal.until(lambda s: 'You can free about' in s,
                                f'\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m'.encode())
        self.assert_credit(screen)
        self.assertNotIn('Source code', screen)
        terminal.send(b'q')
        self.assertEqual(terminal.wait(), 0)


if __name__ == '__main__':
    unittest.main()
