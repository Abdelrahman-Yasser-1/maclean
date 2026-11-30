"""Saved settings through the real PTY, always using a disposable HOME."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import Terminal


class SettingsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='maclean-settings-')
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.config = self.home / '.config/maclean'
        self.config.mkdir(parents=True)
        (self.config / 'config.zsh').write_text('# existing installation\n')
        (self.home / 'Projects').mkdir()
        (self.home / 'Work').mkdir()
        tools = self.home / 'bin'
        tools.mkdir()
        # Only read-only keychain/platform discovery is replaced, never persistence.
        for name in ('security', 'xcrun'):
            f = tools / name
            f.write_text('#!/bin/sh\nexit 1\n')
            f.chmod(0o755)
        opener = tools / 'open-text'
        opener.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$HOME/open-args"\n')
        opener.chmod(0o755)
        self.env = dict(HOME=str(self.home), PATH=f'{tools}:/usr/bin:/bin:/usr/sbin:/sbin',
                        NO_COLOR='1', LC_ALL='en_US.UTF-8', MACLEAN_OPEN=str(opener),
                        MACLEAN_NO_ANIMATION='1')
        self.file = self.config / 'settings.zsh'

    def focus_setting(self, t, name):
        result = subprocess.run([str(Path(__file__).resolve().parents[1] / 'maclean'),
                                 'config', 'list', '--json'], env=self.env,
                                capture_output=True, text=True, check=True)
        names = [row['name'] for row in json.loads(result.stdout)['settings']]
        names.insert(names.index('schedule_profile'), 'schedule')
        return t.press(b'5g' + b'j' * names.index(name))

    def start(self, demo=False, width=150):
        env = dict(self.env)
        if demo:
            env['MACLEAN_DEMO'] = '1'
        t = Terminal(self, width, [], home=self.home, env=env)
        t.settle()
        t.press(b'5')
        return t

    def test_save_restart_list_reset_and_open(self):
        t = self.start()
        self.assertIn('Saved.', t.press(b'\r'))
        t.press(b'j\r')
        # Saving an age re-measures first ("Updating age-based sizes..."); wait for the result frame.
        self.assertIn('Saved: age 14 days.', t.until(lambda s: 'Saved: age' in s.splitlines()[-2], b'14\r').splitlines()[-2])
        self.assertIn('age_days = 14', self.file.read_text())
        # Folders to scan is row 7 (including automatic cleanup).
        t.press(b'jjjjj\r')
        t.press(b't')
        self.assertIn('existing directory', t.press(b'~/missing\r'))
        t.press(b'\x7f' * len('~/missing'))
        t.press(b'~/Work\r')
        self.assertIn('scan_root = ~/Work', self.file.read_text())
        t.press(b'j')
        self.assertIn('Remove', t.press(b'd'))
        t.press(b'y')
        self.assertNotIn('scan_root = ~/Work', self.file.read_text())
        t.press(b'\x1b')
        t.press(b'gx')
        self.assertNotIn('dry_run =', self.file.read_text())
        t.press(b'\r')
        self.assertIn('dry_run = on', self.file.read_text())
        t.press(b'e')
        self.assertEqual((self.home / 'open-args').read_text().splitlines(), ['-t', str(self.file)])
        t.send(b'q')
        self.assertEqual(t.wait(), 0)
        t = self.start()
        screen = t.press(b'j')
        self.assertIn('DRY RUN', screen)
        self.assertRegex(screen, r'Age for "not used" items\s+14')
        self.assertIn('age_days = 14', self.file.read_text())
        t.send(b'q')
        self.assertEqual(t.wait(), 0)

    def test_invalid_number_stays_in_editor_and_escape_cancels(self):
        t = self.start()
        t.press(b'j\r')
        status = t.press(b'0\r').splitlines()[-2]
        self.assertIn('whole number', status)
        self.assertIn('enter Save', status)
        self.assertIn('esc Cancel', status)
        # Saving an age re-measures first ("Updating age-based sizes..."); wait for the result frame.
        status = t.until(lambda s: 'Saved: age' in s.splitlines()[-2], b'\x7f14\r').splitlines()[-2]
        self.assertIn('Saved: age 14 days.', status)
        self.assertIn('x Reset', status)
        self.assertNotIn('enter Save', status)
        self.assertIn('age_days = 14', self.file.read_text())
        t.press(b'\r99\x1b')
        self.assertIn('age_days = 14', self.file.read_text())

    def test_demo_never_writes_even_on_edit(self):
        t = self.start(demo=True)
        self.assertIn('Demo mode: not saved.', t.press(b'\r'))
        t.press(b'j\r14\r')
        t.press(b'e')
        self.assertFalse(self.file.exists())
        self.assertFalse((self.home / 'open-args').exists())

    def test_demo_age_preset_editor_reset_and_open_feedback(self):
        t = self.start(demo=True)
        t.press(b'j')
        for keys in (b'\x1b[C', b'\r21\r'):
            screen = t.press(keys)
            for hint in ('x Reset', 'q Quit'):
                self.assertIn(hint, screen.splitlines()[-2])
            self.assertIn('Demo mode: not saved.', screen.splitlines()[-2])
        self.assertRegex(screen, r'Age for "not used" items\s+21 days')
        screen = t.press(b'x')
        self.assertRegex(screen, r'Age for "not used" items\s+30 days')
        self.assertIn('Demo mode: not saved.', screen.splitlines()[-2])
        self.assertIn('Demo mode: would open settings.zsh in your text editor.',
                      t.press(b'e').splitlines()[-2])
        self.assertFalse(self.file.exists())
        self.assertFalse((self.home / 'open-args').exists())

    def test_number_editor_keeps_save_and_cancel_with_selection(self):
        for width in (100, 70):
            with self.subTest(width=width):
                t = self.start(demo=True, width=width)
                t.press(b'1a')
                t.press(b'5j')
                status = t.press(b'\r').splitlines()[-2]
                self.assertIn('18 selected', status)
                self.assertIn('enter Save', status)
                self.assertIn('esc Cancel', status)
                t.send(b'\x1bq')
                self.assertEqual(t.wait(), 0)

    def test_mouse_row_opens_the_same_number_editor(self):
        t = self.start()
        screen = t.press(b'g')
        x, y = next((line.index('Age for') + 1, row)
                    for row, line in enumerate(screen.splitlines(), 1)
                    if 'Age for' in line)
        t.press(f'\x1b[<0;{x};{y}M'.encode())
        t.press(b'14\r')
        self.assertIn('age_days = 14', self.file.read_text())

    def test_external_file_reload_and_removal_restore_baseline(self):
        t = self.start()
        self.file.write_text('age_days = 19\nmouse = off\n')
        screen = t.until(lambda s: 'Settings reloaded.' in s)
        self.assertRegex(screen, r'Age for "not used" items\s+19')
        self.file.unlink()
        screen = t.until(lambda s: 'Settings reloaded.' in s and '19' not in s)
        self.assertRegex(screen, r'Age for "not used" items\s+30')


if __name__ == '__main__':
    unittest.main(verbosity=2)
