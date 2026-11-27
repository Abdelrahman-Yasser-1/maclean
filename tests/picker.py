"""Exercise the picker key loop with the demo fixtures and a real PTY."""
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import Terminal


class PickerTests(unittest.TestCase):
    def test_hidden_selection_is_reviewed_and_executed_in_dry_run(self):
        terminal = Terminal(self, 80, ["pick", "--dry-run"], no_color=True)
        self.assertIn("Cleanup Targets", terminal.frame())

        def key(value):
            terminal.send(value)
            return terminal.frame()

        self.assertIn("Selected: 1", key(b" "))
        self.assertIn("Search:", key(b"/"))
        for char in b"docker":
            key(bytes([char]))
        filtered = key(b"\r")
        self.assertIn("Selected: 1", filtered)
        self.assertNotIn("DerivedData", filtered)

        self.assertIn("DerivedData", key(b"\r"))
        terminal.send(b"y")
        self.assertEqual(terminal.wait(), 0)
        self.assertRegex(terminal.output, rb"would run\s+derived\s+")

    def test_refresh_keeps_selected_leftover_by_path(self):
        terminal = Terminal(self, 80, ["pick", "--dry-run"], no_color=True)
        terminal.frame()
        terminal.send(b"G")
        terminal.frame()
        terminal.send(b" ")
        self.assertIn("Selected: 1", terminal.frame())
        terminal.send(b"r")
        for _ in range(3):
            refreshed = terminal.frame()
            if "Cleanup Targets" in refreshed:
                break
        self.assertIn("Selected: 1", refreshed)
        terminal.send(b"\r")
        self.assertIn("TrialTool", terminal.frame())
        terminal.send(b"y")
        self.assertEqual(terminal.wait(), 0)
        self.assertIn(b"would move to Trash", terminal.output)


if __name__ == "__main__":
    unittest.main()
