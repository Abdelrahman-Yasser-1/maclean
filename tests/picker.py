"""Exercise the Clean up key loop with the demo fixtures and a real PTY."""
from pathlib import Path
import re
import sys
import time
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import Terminal, current_tab, TIMEOUT


def selected(screen):
    match = re.search(r"(\d+) selected", screen.splitlines()[-2])
    return int(match[1]) if match else 0


class PickerTests(unittest.TestCase):
    def wait_for(self, terminal, text):
        deadline = time.monotonic() + TIMEOUT
        while text.encode() not in terminal.output and time.monotonic() < deadline:
            terminal.read(0.1)
        self.assertIn(text.encode(), terminal.output)

    def finish(self, terminal):
        # After a run, maclean waits on the normal screen; q quits.
        self.wait_for(terminal, "Press Enter to return")
        terminal.send(b"q\n")
        self.assertEqual(terminal.wait(), 0)

    def test_hidden_selection_is_reviewed_and_executed_in_dry_run(self):
        terminal = Terminal(self, 80, ["pick", "--dry-run"], no_color=True)
        screen = terminal.settle()
        self.assertEqual(current_tab(screen), "Clean up")
        self.assertIn("DRY RUN", screen.splitlines()[1])

        self.assertEqual(selected(terminal.press(b" ")), 1)
        self.assertIn("Search:", terminal.press(b"/"))
        for char in b"docker":
            terminal.press(bytes([char]))
        filtered = terminal.press(b"\r")
        self.assertEqual(selected(filtered), 1)
        self.assertNotIn("DerivedData", filtered)

        review = terminal.press(b"\r")
        self.assertIn("Review dry run", review)
        self.assertIn("DerivedData", review)
        self.assertIn("y Show what would happen", review)
        terminal.send(b"y")
        self.wait_for(terminal, "would run")
        self.assertRegex(terminal.output, rb"would run\s+derived\s+")
        self.finish(terminal)

    def test_refresh_keeps_selected_leftover_by_path(self):
        terminal = Terminal(self, 80, ["pick", "--dry-run"], no_color=True)
        terminal.settle()
        for _ in range(4):
            screen = terminal.press(b"f")
        self.assertIn("[Leftovers 3]", screen)
        terminal.press(b"G")
        self.assertEqual(selected(terminal.press(b" ")), 1)
        refreshed = terminal.until(lambda s: "Measured again" in s, b"r")
        refreshed = terminal.press(b"j")
        self.assertEqual(selected(refreshed), 1)
        review = terminal.press(b"\r")
        self.assertIn("TrialTool", review)
        self.assertIn("Moves to Trash", review)
        terminal.send(b"y")
        self.wait_for(terminal, "would move to Trash")
        self.finish(terminal)

    def test_enter_returns_to_clean_up_with_fresh_measurements(self):
        terminal = Terminal(self, 100, ["pick"], no_color=True)
        terminal.settle()
        terminal.press(b" ")
        terminal.press(b"\r")
        terminal.send(b"y")
        self.wait_for(terminal, "Press Enter to return")
        terminal.send(b"\n")
        screen = terminal.until(lambda s: current_tab(s) == "Clean up")
        self.assertEqual(selected(screen), 0)
        terminal.send(b"q")
        self.assertEqual(terminal.wait(), 0)

    def test_trash_moves_report_moved_not_freed(self):
        terminal = Terminal(self, 100, ["pick"], no_color=True)
        terminal.settle()
        for _ in range(4):
            terminal.press(b"f")
        terminal.press(b" ")
        terminal.press(b"\r")
        terminal.send(b"y")
        self.wait_for(terminal, "Press Enter to return")
        self.assertIn(b"Moved 1 item (928 MB) to the Trash", terminal.output)
        self.assertNotIn(b"Freed about", terminal.output)
        terminal.send(b"q\n")
        self.assertEqual(terminal.wait(), 0)

    def test_nothing_selected_explains_how_to_select(self):
        terminal = Terminal(self, 100, ["pick"], no_color=True)
        terminal.settle()
        screen = terminal.press(b"\r")
        self.assertIn("Select something first", screen)
        self.assertEqual(current_tab(screen), "Clean up")


if __name__ == "__main__":
    unittest.main(verbosity=2)
