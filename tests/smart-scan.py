"""Smart Scan combines caches with project dependencies and exact cleanup review."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import Terminal, ROOT

class SmartScanTests(unittest.TestCase):
    def terminal(self):
        def seed(home, config):
            self.project=(home/"Projects"/"smart-dependencies").resolve()
            (self.project/"node_modules").mkdir(parents=True)
            self.marker=self.project/"node_modules"/"keep.bin"
            self.marker.write_text("keep until approved")
            (self.project/"package.json").write_text('{"name":"smart-dependencies"}')
            (self.project/"package-lock.json").write_text("{}")
            (config/"config.zsh").write_text(f'PROJECT_SCAN_ROOTS=("{self.project.parent}")\n')
        return Terminal(self,120,[],no_color=True,ascii_icons=True,fixture=seed)

    def smart(self, terminal):
        terminal.frame()
        terminal.send(b"s")
        for _ in range(4):
            screen=terminal.frame()
            if "smart-dependencies" in screen:
                return screen
        self.fail(screen)

    def test_smart_scan_displays_dependencies_and_tool_caches(self):
        terminal=self.terminal()
        screen=self.smart(terminal)
        self.assertIn("node_modules",screen)
        self.assertIn("Measured targets",screen)
        self.assertIn("smart-dependencies",screen)
        terminal.send(b"q")
        self.assertEqual(terminal.wait(),0)
        self.assertTrue(self.marker.exists())

    def test_dependency_review_is_available_and_blocked_before_deletion(self):
        terminal=self.terminal()
        self.smart(terminal)
        terminal.send(b"x")
        deadline=time.monotonic()+10
        while b"Press Enter to return" not in terminal.output and time.monotonic()<deadline:
            terminal.read(.1)
        self.assertIn(b"dependency cleanup blocked",terminal.output)
        self.assertIn(b"Press Enter to return",terminal.output)
        self.assertTrue(self.marker.exists())
        terminal.send(b"\r")
        self.assertIn("Smart Scan",terminal.frame())
        terminal.send(b"q")
        self.assertEqual(terminal.wait(),0)

    def test_legacy_scan_json_contract_is_preserved(self):
        terminal=self.terminal()
        result=subprocess.run([str(ROOT/"maclean"),"scan","--json"],
            env=dict(os.environ,HOME=str(terminal.home),XDG_CONFIG_HOME=str(terminal.home/".config"),
                     MACLEAN_DEMO="1",NO_COLOR="1"),capture_output=True,text=True,timeout=15)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(set(json.loads(result.stdout)),{"version","free_kb","targets"})

if __name__=="__main__":
    unittest.main(verbosity=2)
