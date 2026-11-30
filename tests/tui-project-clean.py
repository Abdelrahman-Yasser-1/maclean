"""Selected TUI dependency cleanup: disposable HOME, real safety engine and PTY.

ps/lsof use the known-idle fixture from project-clean.py. No real project is
scanned or deleted. The harness invokes the helper with cmd_picker's dynamic
terminal locals, leaving dispatch and rendering to their separate owners.
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent)); import sandbox  # noqa: E402  stand-ins for tools that act on the whole Mac
import importlib.util
import os
from pathlib import Path
import pty
import re
import select
import shlex
import signal
import subprocess
import termios
import time
import unittest

spec = importlib.util.spec_from_file_location("project_clean", Path(__file__).with_name("project-clean.py"))
clean = importlib.util.module_from_spec(spec)
spec.loader.exec_module(clean)


class HelperTerminal(clean.ProcessTerminal):
    def __init__(self, case, mode="", dry=False, echo=True):
        self.master, self.slave = pty.openpty()
        if not echo:
            flags = termios.tcgetattr(self.slave)
            flags[3] &= ~termios.ECHO
            termios.tcsetattr(self.slave, termios.TCSANOW, flags)
        self.original = termios.tcgetattr(self.slave)
        self.output = b""

        def own_terminal():
            os.setsid()
            import fcntl
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)

        self.before = case.home / "tty-before"
        self.after = case.home / "tty-after"
        wrapper = 'trap : INT TERM; stty -g > tty-before; /bin/zsh "$@"; code=$?; stty -g > tty-after; exit "$code"'
        self.process = subprocess.Popen(
            ["/bin/sh", "-c", wrapper, "helper-wrapper", str(case.harness), str(clean.ROOT / "maclean"),
             str(case.project), mode, str(int(dry))],
            cwd=case.home, env=case.env, stdin=self.slave, stdout=self.slave,
            stderr=self.slave, preexec_fn=own_terminal,
        )
        case.addCleanup(os.close, self.slave)
        case.addCleanup(self.close)

    def until(self, text):
        deadline = time.monotonic() + clean.TIMEOUT
        while time.monotonic() < deadline:
            self.read()
            if text in self.text:
                return
            if self.process.poll() is not None:
                break
        raise AssertionError(f"Missing {text!r}: {self.text}")

    def acknowledged(self):
        self.until("Press Enter to return")
        self.assert_canonical()
        self.send("\n")
        self.until("HELPER_RETURN")
        self.send("q\n")
        return self.wait()

    def assert_canonical(self):
        flags = termios.tcgetattr(self.slave)[3]
        assert flags & termios.ICANON and flags & termios.ECHO, self.text

    def assert_restored(self):
        assert self.before.read_text().strip(), self.text
        def settings(path):
            fields = dict(field.split("=", 1) for field in path.read_text().strip().split(":")[1:])
            # Darwin may set its transient "reprint pending input" bit when
            # canonical mode resumes. It is not a saved terminal setting.
            fields["lflag"] = int(fields["lflag"], 16) & ~termios.PENDIN
            return fields
        assert settings(self.before) == settings(self.after), self.text


class TuiCleanupTests(clean.ProjectCleanTests):
    def setUp(self):
        super().setUp()
        self.harness = self.home / "helper.zsh"
        self.harness.write_text(r'''script=$1 selected=$2 mode=$3 dry=$4
set -- help
source <(sed '/^# ---* main --/,$d' "$script")
run_helper() {
  local SAVED_STTY=$(stty -g < "$TTY") UI_ENTERED=1 UI_RESIZED=0
  print -r -- "$SAVED_STTY" > tty-before
  local -a PROJECT_SUMMARY=('selected' 'unrelated')
  local PROJECT_CUR=1
  P_PATH=("$selected" "$HOME/unrelated")
  P_NAME=(selected unrelated) P_ELIGIBLE=(0 0) P_REASON=(discovery untouched)
  P_SCAN_MODE=all PALL_OPT=1 DRY=$dry YES=1
  trap 'tui_restore; exit 130' INT
  trap 'tui_restore; exit 143' TERM HUP
  tput smcup
  stty -echo -icanon min 1 time 0 < "$TTY"
  print -rn -- $'\e[?1000h\e[?1006h'
  print -r -- "HELPER_PID=$$"
  tui_project_cleanup 1 "$mode"
  local result=$?
  print -r -- "HELPER_RETURN result=$result mode=$P_SCAN_MODE all=$PALL_OPT count=$#P_PATH selection=$PROJECT_CUR other=$P_PATH[2] reason=$P_REASON[2]"
  IFS= read -r < "$TTY"
  tui_restore
}
run_helper
''')

    def test_tui_cancel_requires_delete_even_with_yes_and_restores_terminal(self):
        terminal = HelperTerminal(self)
        terminal.prompt()
        terminal.assert_canonical()
        terminal.send("no\n")
        self.assertEqual(terminal.acknowledged(), 0, terminal.text)
        self.assertTrue((self.project / "node_modules").is_dir())
        self.assertIn("result=1 mode=all all=1 count=2 selection=1", terminal.text)
        self.assertIn("reason=untouched", terminal.text)
        terminal.assert_restored()

    def test_tui_exact_delete_preserves_sources_other_projects_and_discovery(self):
        other = self.fixture("other")
        before = self.sources()
        terminal = HelperTerminal(self)
        terminal.prompt()
        terminal.send("DELETE\n")
        self.assertEqual(terminal.acknowledged(), 0, terminal.text)
        self.assertFalse((self.project / "node_modules").exists())
        self.assertTrue((other / "node_modules").is_dir())
        self.assertEqual(self.sources(), before)
        self.assertIn("result=0 mode=all all=1 count=2 selection=1", terminal.text)
        terminal.assert_restored()

    def test_tui_preview_and_dry_flag_never_delete(self):
        for mode, dry in (("preview", False), ("", True)):
            with self.subTest(mode=mode, dry=dry):
                terminal = HelperTerminal(self, mode, dry)
                terminal.until("Would remove only dependency directory")
                self.assertNotIn("Type DELETE", terminal.text)
                terminal.acknowledged()
                self.assertTrue((self.project / "node_modules").is_dir())

    def test_tui_review_uses_canonical_echo_then_restores_saved_noecho(self):
        terminal = HelperTerminal(self, echo=False)
        terminal.prompt()
        terminal.assert_canonical()
        terminal.send("no\n")
        terminal.acknowledged()
        terminal.assert_restored()

    def test_tui_protected_and_unknown_process_errors_remain_visible(self):
        for blocked in ("protected", "process"):
            with self.subTest(blocked=blocked):
                self.configure(protected=[self.project] if blocked == "protected" else [])
                self.process_snapshot()
                if blocked == "process":
                    self.snapshot("lsof", "exit 1\n")
                terminal = HelperTerminal(self)
                terminal.until("Press Enter to return")
                self.assertIn("blocked", terminal.text.lower())
                self.assertIsNone(terminal.process.poll())
                self.assertNotIn("Type DELETE", terminal.text)
                terminal.acknowledged()
                self.assertTrue((self.project / "node_modules").is_dir())

    def test_tui_signals_restore_terminal_without_reentering(self):
        for sig, target in ((signal.SIGINT, "group"), (signal.SIGTERM, "group"),
                            (signal.SIGINT, "helper"), (signal.SIGTERM, "helper")):
            with self.subTest(signal=sig, target=target):
                terminal = HelperTerminal(self)
                terminal.prompt()
                if target == "group":
                    os.killpg(terminal.process.pid, sig)
                else:
                    os.kill(int(re.search(r"HELPER_PID=(\d+)", terminal.text)[1]), sig)
                self.assertNotEqual(terminal.wait(), 0, terminal.text)
                self.assertNotIn("HELPER_RETURN", terminal.text)
                terminal.assert_restored()
                # One entry (the harness); never a new alternate screen after signal.
                self.assertEqual(terminal.output.count(b"\x1b[?1049h"), 1)
                self.assertTrue((self.project / "node_modules").is_dir())

    def test_protection_firmlink_identity_and_nonexistent_child(self):
        alias = Path("/System/Volumes/Data") / str(self.project).lstrip("/")
        if not alias.exists() or not os.path.samefile(alias, self.project):
            self.skipTest("APFS data-volume alias unavailable")
        self.assert_ready()
        for protected in (alias, alias / "missing" / "child", alias.parent):
            with self.subTest(protected=protected):
                self.configure(protected=[protected])
                result = self.cli(*self.clean_args(None, "--dry-run"))
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("protect", (result.stdout + result.stderr).lower())
        self.configure(protected=[alias.parent / "unrelated-missing-child"])
        self.assert_ready()


if __name__ == "__main__":
    # The inherited fixture utilities are reused without rerunning the CLI suite.
    names = [n for n in TuiCleanupTests.__dict__ if n.startswith("test_")]
    unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(TuiCleanupTests(n) for n in names)).wasSuccessful() or exit(1)
