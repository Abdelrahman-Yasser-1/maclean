"""Setup and settings pickers: no LaunchAgent or settings touch the real HOME."""
from pathlib import Path
import plistlib
import sys
import unittest
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings
from dashboard import Terminal


class SetupTests(unittest.TestCase):
    setUp = settings.SettingsTests.setUp
    focus_setting = settings.SettingsTests.focus_setting
    def launch(self, args=(), demo=False):
        env = dict(self.env, MACLEAN_NO_LAUNCHCTL='1')
        if demo:
            env['MACLEAN_DEMO'] = '1'
        t = Terminal(self, 100, list(args), home=self.home, env=env)
        return t, t.settle()

    def test_skip_once_explicit_reopen_and_demo(self):
        (self.config / 'config.zsh').unlink()
        t, screen = self.launch()
        self.assertIn('Where are your node_modules folders?', screen)
        t.press(b'\x1b')
        self.assertIn('setup_done = on', self.file.read_text())
        t.send(b'q'); self.assertEqual(t.wait(), 0)
        t, screen = self.launch()
        self.assertNotIn('Where are your', screen)
        t.send(b'q'); self.assertEqual(t.wait(), 0)
        t, screen = self.launch(['setup'])
        self.assertIn('Where are your', screen)
        t.send(b'\x1bq'); self.assertEqual(t.wait(), 0)
        self.file.unlink()
        t, screen = self.launch(demo=True)
        self.assertNotIn('Where are your', screen)
        self.assertFalse(self.file.exists())

    def test_profile_and_schedule_require_typed_confirmation(self):
        (self.config / 'config.zsh').write_text('profile custom npm yarn\nPROFILE_DESC[custom]="Custom tools"\n')
        t, _ = self.launch()
        self.focus_setting(t, 'schedule_profile')
        screen = t.press(b'\r')
        self.assertIn('Custom tools', screen)
        self.assertIn('npm yarn', screen)
        t.press(b'g\r')
        self.assertIn('schedule_profile = all-safe', self.file.read_text())
        self.focus_setting(t, 'schedule')
        t.press(b'\rj\r')
        plist = self.home / 'Library/LaunchAgents/io.github.abdelrahman-yasser-1.maclean.plist'
        self.assertFalse(plist.exists())
        t.press(b'n')
        self.assertFalse(plist.exists())
        t.press(b'\ry')
        self.assertEqual(plistlib.loads(plist.read_bytes())['StartCalendarInterval']['Hour'], 11)

    def test_finish_setup_and_pick_bypass(self):
        (self.config / 'config.zsh').unlink()
        (self.home / 'Code/a/b/c').mkdir(parents=True)
        (self.home / 'Code/a/b/c/package.json').write_text('{}')
        t, screen = self.launch(['pick'])
        self.assertNotIn('Where are your', screen)
        self.assertFalse(self.file.exists())
        t.send(b'q'); self.assertEqual(t.wait(), 0)
        t, screen = self.launch()
        self.assertIn('chosen', screen)
        self.assertIn('scan_root = ~/Code', self.file.read_text())
        self.assertIn('Clean up automatically?', t.press(b'n'))
        self.assertIn('Mouse in maclean?', t.press(b'\r'))
        t.press(b'j\r')
        text = self.file.read_text()
        self.assertIn('setup_done = on', text)
        self.assertIn('mouse = off', text)
        self.assertNotIn('schedule_profile =', text)
        self.assertFalse((self.home / 'Library/LaunchAgents').exists())

    def test_existing_common_folder_with_node_project_is_suggested(self):
        (self.config / 'config.zsh').unlink()
        (self.home / 'Projects').rmdir()
        (self.home / 'Work').rmdir()
        (self.home / 'Code/app').mkdir(parents=True)
        (self.home / 'Code/app/package.json').write_text('{}')
        t, screen = self.launch()
        self.assertIn('Where are your node_modules folders?', screen)
        self.assertIn('chosen', screen)
        text = self.file.read_text()
        self.assertIn('scan_root = ~/Code', text)
        self.assertNotIn('scan_root = ~/Projects', text)
        t.send(b'\x1bq')
        self.assertEqual(t.wait(), 0)

    def test_missing_common_folders_still_open_the_folder_browser(self):
        (self.config / 'config.zsh').unlink()
        (self.home / 'Projects').rmdir()
        (self.home / 'Work').rmdir()
        t, screen = self.launch()
        self.assertIn('Where are your node_modules folders?', screen)
        self.assertIn('space Choose', screen)
        t.send(b'\x1bq')
        self.assertEqual(t.wait(), 0)

    def test_each_setup_step_owns_keys_and_escape_skips(self):
        titles = ('Where are your node_modules folders?',
                  'Clean up automatically?', 'Mouse in maclean?')
        for step, title in enumerate(titles):
            with self.subTest(step=step):
                t, _ = self.launch(['setup'])
                if step >= 1:
                    self.assertIn(titles[1], t.press(b'n'))
                if step == 2:
                    self.assertIn(titles[2], t.press(b'\r'))
                for key in (b'\t', b'\x1b[Z', b'1', b'2', b'5', b'a', b'd', b'p', b'r', b'x', b'?'):
                    self.assertIn(title, t.press(key))
                if step == 1:
                    self.assertIn('y/n', t.press(b'j\r'))
                screen = t.press(b'\x1b')
                self.assertNotIn(title, screen)
                self.assertIn('setup_done = on', self.file.read_text())
                t.send(b'q')
                self.assertEqual(t.wait(), 0)

    def test_weekly_setup_waits_for_y_and_uses_light(self):
        (self.config / 'config.zsh').write_text('SCHEDULE_PROFILE=web\n')
        t, _ = self.launch(['setup'])
        t.press(b'nj\r')
        plist = self.home / 'Library/LaunchAgents/io.github.abdelrahman-yasser-1.maclean.plist'
        self.assertFalse(plist.exists())
        self.assertNotIn('schedule_profile = light', self.file.read_text() if self.file.exists() else '')
        self.assertIn('Mouse in maclean?', t.press(b'y'))
        self.assertIn('schedule_profile = light', self.file.read_text())
        data = plistlib.loads(plist.read_bytes())
        self.assertEqual(data['StartCalendarInterval']['Weekday'], 1)
        t.press(b'\r')
        self.assertIn('setup_done = on', self.file.read_text())


if __name__ == '__main__':
    unittest.main(verbosity=2)
