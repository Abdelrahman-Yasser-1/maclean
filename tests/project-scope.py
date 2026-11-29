"""Project scan scope and failed-rescan display regressions."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard import Terminal, ROOT

class ScopeTests(unittest.TestCase):
    def seed(self, home, config):
        self.scope = (home / "Projects").resolve()
        project = self.scope / "scope-fixture"
        (project / "node_modules").mkdir(parents=True)
        (project / "package.json").write_text('{"name":"scope-fixture"}')
        (config / "config.zsh").write_text(f'PROJECT_SCAN_ROOTS=("{self.scope}")\nPROJECT_SCAN_MAX_DEPTH=2\n')

    def test_json_reports_actual_roots_and_depth(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            config = home / ".config/maclean"
            config.mkdir(parents=True)
            self.seed(home, config)
            result = subprocess.run([str(ROOT / "maclean"), "projects", "scan", "--json"],
                env=dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / ".config")),
                text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            scan = json.loads(result.stdout)["scan"]
            self.assertEqual(scan["roots"], [str(self.scope)])
            self.assertEqual(scan["max_depth"], 2)

    def test_scope_is_visible_and_failed_rescan_clears_old_projects(self):
        terminal = Terminal(self, 120, [], fixture=self.seed)
        terminal.settle()
        settings = terminal.press(b"5")
        self.assertIn("Folders to scan", settings)
        self.assertIn(str(self.scope.name), settings)
        self.assertRegex(settings, r"How deep\s+2 folders")
        terminal.press(b"2")
        for _ in range(3):
            screen = terminal.press(b"f")
        self.assertIn("scope-fixture", screen)
        self.assertIn("up to 2 folders deep", screen)
        self.scope.rename(self.scope.with_name("MovedProjects"))
        screen = terminal.until(lambda s: "Measured again" in s, b"r")
        self.assertIn("No scan folder yet. Choose where to look for node_modules", screen)
        self.assertNotIn("scope-fixture", screen)
        overview = terminal.press(b"1")
        self.assertIn("Choose where to look for node_modules", overview)
        self.assertNotIn("Couldn't", overview)

if __name__ == "__main__":
    unittest.main(verbosity=2)
