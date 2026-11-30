"""Clean up > node_modules: one project's node_modules through the same review, then
a typed DELETE. Runs the real UI (not demo mode) in a throwaway HOME with the
known-idle ps/lsof fixture from project-clean.py and fake security/openssl/xcrun,
so no keychain, simulator or real project is read or changed.
Run: python3 -IB tests/clean-up-projects.py
"""
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import Terminal, ROOT, TIMEOUT, current_tab

spec = importlib.util.spec_from_file_location("project_clean", Path(__file__).with_name("project-clean.py"))
clean = importlib.util.module_from_spec(spec)
spec.loader.exec_module(clean)


class CleanUpProjectTests(clean.ProjectCleanTests):
    def setUp(self):
        super().setUp()
        # Nothing outside HOME is consulted: keychain and simulator tools are fakes.
        for tool in ("security", "openssl", "xcrun"):
            self.snapshot(tool, "exit 1\n")
        self.env.update(MACLEAN_NO_ANIMATION="1", MACLEAN_SECURITY=str(self.tools / "security"),
                        MACLEAN_OPENSSL=str(self.tools / "openssl"))
        self.env.pop("MACLEAN_DEMO", None)

    def ui(self, *args):
        terminal = Terminal(self, 100, list(args), no_color=True, home=self.home, env=self.env)
        terminal.settle(0.5)
        return terminal

    def open_projects(self, terminal):
        terminal.press(b"2")
        for _ in range(3):
            screen = terminal.press(b"f")
        self.assertIn("[node_modules 1]", screen)
        self.assertIn("fixture  ~/Projects", screen)
        return screen

    def wait_for(self, terminal, text):
        deadline = time.monotonic() + clean.TIMEOUT
        while text.encode() not in terminal.output and time.monotonic() < deadline:
            terminal.read(0.1)
        self.assertIn(text.encode(), terminal.output, terminal.output[-800:])

    def history(self):
        path = self.config / "history.log"
        return path.read_text() if path.exists() else ""

    def test_review_then_delete_removes_only_node_modules_and_returns(self):
        before = self.sources()
        terminal = self.ui()
        screen = self.open_projects(terminal)
        # Startup only discovers; the full checks run when the project is selected.
        self.assertIn("Not checked", screen)
        self.assertNotIn("Reinstall later", screen)
        terminal.send(b" ")
        self.wait_for(terminal, "1 selected")
        self.wait_for(terminal, "Reinstall later")
        review = terminal.press(b"\r")
        self.assertIn("Separate approval (node_modules)", review)
        self.assertIn("type DELETE", review)
        self.assertIn("y Continue to the DELETE step", review)
        self.assertTrue((self.project / "node_modules").is_dir())
        terminal.send(b"y")
        self.wait_for(terminal, "Type DELETE")
        self.assertTrue((self.project / "node_modules").is_dir())
        terminal.send(b"DELETE\n")
        self.wait_for(terminal, "Press Enter to return")
        self.assertFalse((self.project / "node_modules").exists())
        self.assertEqual(self.sources(), before)
        self.assertIn("project-dependencies", self.history())
        terminal.send(b"\n")
        screen = terminal.until(lambda s: current_tab(s) == "Clean up")
        self.assertNotRegex(screen.splitlines()[-2], r"\d+ selected")
        terminal.send(b"q")
        self.assertEqual(terminal.wait(), 0)

    def test_anything_but_delete_keeps_dependencies(self):
        terminal = self.ui()
        self.open_projects(terminal)
        terminal.press(b" ")
        terminal.press(b"\r")
        terminal.send(b"y")
        self.wait_for(terminal, "Type DELETE")
        terminal.send(b"delete\n")
        self.wait_for(terminal, "Press Enter to return")
        self.assertTrue((self.project / "node_modules").is_dir())
        self.assertNotIn("project-dependencies", self.history())
        terminal.send(b"q\n")
        self.assertEqual(terminal.wait(), 0)

    def test_interrupt_at_delete_prompt_restores_terminal_and_keeps_files(self):
        terminal = self.ui()
        self.open_projects(terminal)
        terminal.press(b" ")
        terminal.press(b"\r")
        terminal.send(b"y")
        self.wait_for(terminal, "Type DELETE")
        os.killpg(terminal.process.pid, signal.SIGINT)
        self.assertNotEqual(terminal.wait(), 0)
        self.assertTrue((self.project / "node_modules").is_dir())
        self.assertGreater(terminal.output.rfind(b"\x1b[?1049l"), terminal.output.rfind(b"\x1b[?1049h"))
        self.assertGreater(terminal.output.rfind(b"\x1b[?1000l"), terminal.output.rfind(b"\x1b[?1000h"))

    def test_blocked_project_cannot_be_selected(self):
        self.configure(protected=[self.project])
        terminal = self.ui()
        screen = self.open_projects(terminal)
        self.assertIn("! Protected", screen)
        screen = terminal.press(b" ")
        self.assertIn("can't be removed", screen)
        screen = terminal.press(b"x")
        self.assertIn("Select something first", screen)
        screen = terminal.press(b"i")
        self.assertIn("Can't remove right now", screen)
        terminal.send(b"\x1bq")
        self.assertEqual(terminal.wait(), 0)
        self.assertTrue((self.project / "node_modules").is_dir())
        self.assertEqual(self.history(), "")

    def test_dry_run_never_deletes(self):
        terminal = self.ui("--dry-run")
        self.open_projects(terminal)
        terminal.press(b" ")
        review = terminal.press(b"\r")
        self.assertIn("Review dry run", review)
        terminal.send(b"y")
        self.wait_for(terminal, "Would remove only dependency directory")
        self.wait_for(terminal, "Press Enter to return")
        self.assertNotIn(b"Type DELETE", terminal.output)
        terminal.send(b"q\n")
        self.assertEqual(terminal.wait(), 0)
        self.assertTrue((self.project / "node_modules").is_dir())

    def test_legacy_scan_json_contract_is_preserved(self):
        result = subprocess.run([str(ROOT / "maclean"), "scan", "--json"],
            env=dict(self.env, MACLEAN_DEMO="1"), capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(set(json.loads(result.stdout)), {"version", "free_kb", "targets"})


if __name__ == "__main__":
    # The inherited CLI fixture tests run in project-clean.py; run only these.
    names = [n for n in CleanUpProjectTests.__dict__ if n.startswith("test_")]
    ok = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(CleanUpProjectTests(n) for n in names)).wasSuccessful()
    sys.exit(0 if ok else 1)
