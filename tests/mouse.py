"""Independent SGR mouse regressions using demo fixtures and a real PTY.

Run: python3 -IB tests/mouse.py. Coordinates come from rendered ASCII labels,
so a layout change cannot silently make a test click a different control.
"""
import fcntl
from pathlib import Path
import re
import signal
import struct
import sys
import termios
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard
from dashboard import FRAME_END, Terminal, current_tab


def sgr(x, y, button=0, final="M"):
    return f"\x1b[<{button};{x};{y}{final}".encode()


class MouseTests(unittest.TestCase):
    def terminal(self, args=(), width=120, mouse=True):
        def seed(home, config):
            (config / "config.zsh").write_text(
                f'UI_ICONS=ascii\nUI_MOUSE={int(mouse)}\n'
                f'PROJECT_SCAN_ROOTS=("{home.resolve()}/Projects")\n')
            project = home / "Projects" / "mouse-fixture"
            (project / "node_modules" / "dep").mkdir(parents=True)
            (project / "package.json").write_text('{"name":"mouse-fixture"}')
            # A native cache fixture must survive every unapproved interaction.
            cache = home / "Library/Developer/Xcode/DerivedData/mouse-fixture"
            cache.mkdir(parents=True)
            (cache / "keep.txt").write_text("unapproved cleanup must keep this")
        return Terminal(self, width, list(args), ascii_icons=True,
                        no_color=True, fixture=seed)

    def exchange(self, terminal, data):
        terminal.send(data)
        screen = terminal.frame()
        # A resize or modal transition can paint more than once. Consume all
        # completed paints before deriving coordinates for the next action.
        while True:
            if FRAME_END in terminal.pending:
                screen = terminal.frame()
            elif not terminal.read(0.2):
                return screen

    def point(self, screen, label, last=False):
        matches = [(line.index(label) + 1, row)
                   for row, line in enumerate(screen.splitlines(), 1)
                   if label in line]
        self.assertTrue(matches, f"Missing clickable label {label!r}:\n{screen}")
        return matches[-1] if last else matches[0]

    def click(self, terminal, screen, label, last=False):
        return self.exchange(terminal, sgr(*self.point(screen, label, last)))

    def assert_selected(self, screen, count):
        # The bottom margin row is dropped below 16 rows, so the status bar
        # is the last line there and the second to last everywhere else.
        match = re.search(r"(\d+) selected", "\n".join(screen.splitlines()[-2:]))
        self.assertEqual(int(match[1]) if match else 0, count, screen)

    def assert_untouched(self, terminal):
        self.assertEqual((terminal.home / "Library/Developer/Xcode/DerivedData/"
                          "mouse-fixture/keep.txt").read_text(),
                         "unapproved cleanup must keep this")
        history = terminal.home / ".config/maclean/history.log"
        self.assertFalse(history.exists() and history.read_text().strip())
        self.assertNotIn(b"would run", terminal.output)
        self.assertNotIn(b"Freed about", terminal.output)

    def quit(self, terminal):
        terminal.send(b"q")
        self.assertEqual(terminal.wait(), 0)
        self.assert_untouched(terminal)

    def test_exit_restores_mouse_and_terminal(self):
        for key, codes in ((b"q", {0}), (b"\x03", {130, -signal.SIGINT}), (b"\x04", {0})):
            with self.subTest(key=key):
                terminal = self.terminal()
                terminal.frame()
                for mode in (1000, 1006):
                    self.assertIn(f"\x1b[?{mode}h".encode(), terminal.output)
                terminal.send(key)
                self.assertIn(terminal.wait(), codes, terminal.output[-600:])
                dashboard.DashboardTests.assert_restored(self, terminal, codes)
                for mode in (1000, 1006):
                    self.assertGreater(terminal.output.rfind(f"\x1b[?{mode}l".encode()),
                                       terminal.output.rfind(f"\x1b[?{mode}h".encode()))
                self.assert_untouched(terminal)

    def test_tabs_and_filter_chips_open_on_click(self):
        terminal = self.terminal()
        screen = terminal.frame()
        screen = self.click(terminal, screen, "Clean up")
        self.assertEqual(current_tab(screen), "Clean up")
        self.assertIn("DerivedData", screen)
        screen = self.click(terminal, screen, "node_modules ")
        self.assertIn("[node_modules 1]", screen)
        self.assertIn("mouse-fixture", screen)
        self.assertNotIn("DerivedData", screen)
        screen = self.click(terminal, screen, "Certificates")
        self.assertEqual(current_tab(screen), "Certificates")
        self.quit(terminal)

    def test_narrow_tabs_and_status_hints_are_clickable(self):
        terminal = self.terminal(width=52)
        screen = self.click(terminal, terminal.frame(), "2 Clean")
        self.assertEqual(current_tab(screen), "Clean up")
        screen = self.click(terminal, screen, "Keys", last=True)
        self.assertIn("Keys", screen.splitlines()[3])
        screen = self.click(terminal, screen, "Close", last=True)
        self.assertEqual(current_tab(screen), "Clean up")
        screen = self.click(terminal, screen, "Review", last=True)
        self.assertIn("Select something first", screen)
        screen = self.click(terminal, screen, "1 Overview")
        self.assertIn("You can free about", screen)
        self.quit(terminal)

    def test_target_click_toggles_selection_and_review_cannot_approve(self):
        terminal = self.terminal(["pick", "--dry-run"])
        screen = terminal.frame()
        screen = self.click(terminal, screen, "DerivedData (all projects)")
        self.assert_selected(screen, 1)
        self.assertRegex(next(line for line in screen.splitlines()
                              if "DerivedData (all projects)" in line), r"\[[xX]\]")
        screen = self.click(terminal, screen, "DerivedData (all projects)")
        self.assert_selected(screen, 0)
        screen = self.click(terminal, screen, "DerivedData (all projects)")
        stale_review = self.point(screen, "Review", last=True)
        screen = self.click(terminal, screen, "Review", last=True)
        self.assertIn("Review dry run", screen)
        self.assertIn("DerivedData (all projects)", screen)
        # Neither an old Review hitbox nor the displayed keyboard approval hint
        # may approve. An ignored mouse event must leave the review displayed.
        for point in (stale_review, self.point(screen, "y Show what would happen")):
            screen = self.exchange(terminal, sgr(*point) + b"\x1b[H")
            self.assertIn("Review dry run", screen)
            self.assertIsNone(terminal.process.poll())
            self.assert_untouched(terminal)
        screen = self.exchange(terminal, b"\x1b")
        self.assert_selected(screen, 1)
        self.quit(terminal)

    def test_cleanup_review_requires_typed_approval(self):
        terminal = self.terminal(["pick"])
        screen = self.click(terminal, terminal.frame(), "DerivedData (all projects)")
        screen = self.click(terminal, screen, "Review", last=True)
        self.assertIn("Review cleanup", screen)
        screen = self.click(terminal, screen, "y Clean up")
        self.assertIn("Review cleanup", screen)
        self.assertIsNone(terminal.process.poll())
        self.assert_untouched(terminal)
        self.exchange(terminal, b"\x1b")
        self.quit(terminal)

    def test_modal_ignores_stale_target_and_footer_hitboxes(self):
        terminal = self.terminal(["pick"])
        screen = terminal.frame()
        old_target = self.point(screen, "DerivedData (all projects)")
        old_review = self.point(screen, "Review", last=True)
        screen = self.exchange(terminal, b"?")
        title = screen.splitlines()[3]
        self.assertIn("Keys", title)
        for point in (old_target, old_review):
            screen = self.exchange(terminal, sgr(*point) + b"\x1b[H")
            self.assertEqual(screen.splitlines()[3], title)
            self.assertIsNone(terminal.process.poll())
        screen = self.exchange(terminal, b"\x1b")
        self.assert_selected(screen, 0)
        self.quit(terminal)

    def test_wheel_scrolls_targets_without_selecting(self):
        terminal = self.terminal(["pick"])
        screen = terminal.frame()
        point = self.point(screen, "DerivedData (all projects)")
        for _ in range(45):
            screen = self.exchange(terminal, sgr(*point, button=65))
        self.assertNotIn("DerivedData (all projects)", screen)
        self.assertRegex(screen, r">.*Notes Ad Hoc")
        self.assert_selected(screen, 0)
        for _ in range(45):
            screen = self.exchange(terminal, sgr(*point, button=64))
        self.assertRegex(screen, r"> \[ \] DerivedData \(all projects\)")
        self.assert_selected(screen, 0)
        self.quit(terminal)

    def test_release_drag_and_other_buttons_do_not_select(self):
        terminal = self.terminal(["pick"])
        screen = terminal.frame()
        point = self.point(screen, "DerivedData (all projects)")
        for button, final in ((0, "m"), (1, "M"), (2, "M"), (32, "M")):
            with self.subTest(button=button, final=final):
                screen = self.exchange(terminal, sgr(*point, button=button, final=final) + b"\x1b[H")
                self.assert_selected(screen, 0)
        self.quit(terminal)

    def test_malformed_sgr_cannot_inject_shortcuts(self):
        terminal = self.terminal(["pick", "--dry-run"])
        screen = self.click(terminal, terminal.frame(), "DerivedData (all projects)")
        for payload in (b"\x1b[<0;q;1M", b"\x1b[<0;n;1M", b"\x1b[<0;a;1M",
                        b"\x1b[<0;d;1M", b"\x1b[<0;\ry;1M", b"\x1b[<0;-1;4M",
                        b"\x1b[<0;0;0M", b"\x1b[<0;999999999999999999999;4M",
                        b"\x1b[<0;1;4;1M", b"\x1b[<0;1M",
                        b"\x1b[<" + b"1" * 128 + b";nq;1M"):
            with self.subTest(payload=payload):
                screen = self.exchange(terminal, payload + b"\x1b[H")
                self.assertEqual(current_tab(screen), "Clean up")
                self.assertIn("DRY RUN", screen.splitlines()[1])
                self.assert_selected(screen, 1)
                self.assert_untouched(terminal)
        screen = self.click(terminal, screen, "Review", last=True)
        self.assertIn("Review dry run", screen)
        screen = self.exchange(terminal, b"\x1b[<0;y;1M\x1b[H")
        self.assertIn("Review dry run", screen)
        self.assert_untouched(terminal)
        self.exchange(terminal, b"\x1b")
        self.quit(terminal)

    def test_resize_invalidates_old_target_row(self):
        terminal = self.terminal(["pick"])
        screen = terminal.frame()
        _, row = self.point(screen, "DerivedData (all projects)")
        old_target = (screen.splitlines()[row - 1].index("[ ]") + 1, row)
        # Queue an event from the old frame while its terminal dimensions are
        # invalid. Even a still-visible row must not receive this stale click.
        fcntl.ioctl(terminal.master, termios.TIOCSWINSZ,
                    struct.pack("HHHH", 12, 50, 0, 0))
        screen = self.exchange(terminal, sgr(*old_target) + b"\x1b[H")
        self.assert_selected(screen, 0)
        self.assertLessEqual(max(map(len, screen.splitlines())), 50)
        screen = self.click(terminal, screen, "DerivedData")
        self.assert_selected(screen, 1)
        self.quit(terminal)

    def test_details_and_profile_choices_are_clickable(self):
        terminal = self.terminal(["pick"])
        screen = terminal.frame()
        screen = self.click(terminal, screen, "Details", last=True)
        self.assertIn("DerivedData (all projects)", screen.splitlines()[3])
        self.assertIn("Runs", screen)
        screen = self.click(terminal, screen, "Back", last=True)
        self.assertEqual(current_tab(screen), "Clean up")
        screen = self.click(terminal, screen, "Profiles", last=True)
        self.assertIn("Select a profile", screen)
        screen = self.click(terminal, screen, "web")
        self.assertEqual(current_tab(screen), "Clean up")
        self.assertIn("Added the web profile", screen)
        self.assertRegex(screen.splitlines()[-2], r"[1-9]\d* selected|Added")
        self.quit(terminal)

    def test_delayed_packet_tail_cannot_confirm_cleanup(self):
        terminal = self.terminal(["pick", "--dry-run"])
        screen = self.click(terminal, terminal.frame(), "DerivedData (all projects)")
        screen = self.click(terminal, screen, "Review", last=True)
        terminal.send(b"\x1b[<0;")
        terminal.read(0.15)
        screen = self.exchange(terminal, b"y;1M" + sgr(1, 1, button=64))
        self.assertIn("Review dry run", screen)
        self.assert_untouched(terminal)
        self.exchange(terminal, b"\x1b")
        self.quit(terminal)

    def test_ui_mouse_zero_preserves_keyboard_fallback(self):
        terminal = self.terminal(mouse=False, width=52)
        screen = terminal.frame()
        self.assertNotIn(b"\x1b[?1000h", terminal.output)
        self.assertNotIn(b"\x1b[?1006h", terminal.output)
        screen = self.exchange(terminal, b"2")
        self.assertEqual(current_tab(screen), "Clean up")
        screen = self.click(terminal, screen, "DerivedData")
        self.assert_selected(screen, 0)
        screen = self.exchange(terminal, b" ")
        self.assert_selected(screen, 1)
        screen = self.exchange(terminal, b"\x1b[D")
        self.assertEqual(current_tab(screen), "Overview")
        self.assertNotIn(b"\x1b[?1000h", terminal.output)
        self.quit(terminal)


if __name__ == "__main__":
    unittest.main(verbosity=2)
