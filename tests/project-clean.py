"""Project cleanup integration tests; run: python3 tests/project-clean.py.

Only HOME fixtures are eligible for deletion. ps/lsof snapshots are the sole
test doubles: sandbox process inspection is restricted and host activity is
nondeterministic. Git, stat, traversal, cleanup, and terminal approval are real.
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent)); import sandbox  # noqa: E402  stand-ins for tools that act on the whole Mac
import errno
import fcntl
import json
import os
from pathlib import Path
import pty
import select
import shlex
import signal
import subprocess
import tempfile
import termios
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]
OLD = 1577836800  # 2020-01-01; safely older than the inactivity threshold.
TIMEOUT = 15


class ProcessTerminal:
    """A controlling terminal with bounded reads and process-group cleanup."""

    def __init__(self, case, args):
        self.master, slave = pty.openpty()
        self.output = b""

        def own_terminal():
            os.setsid()
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)

        try:
            self.process = subprocess.Popen(
                [str(ROOT / "maclean"), *args], cwd=case.home,
                env=case.env, stdin=slave, stdout=slave, stderr=slave,
                preexec_fn=own_terminal,
            )
        finally:
            os.close(slave)
        case.addCleanup(self.close)

    @property
    def text(self):
        return self.output.decode("utf-8", "replace")

    def read(self, seconds=0.05):
        if not select.select([self.master], [], [], seconds)[0]:
            return False
        try:
            chunk = os.read(self.master, 65536)
        except OSError as error:
            if error.errno != errno.EIO:
                raise
            return False
        self.output += chunk
        return bool(chunk)

    def prompt(self):
        deadline = time.monotonic() + TIMEOUT
        while time.monotonic() < deadline:
            self.read()
            if b"DELETE" in self.output and self.process.poll() is None:
                return
            if self.process.poll() is not None:
                break
        raise AssertionError(f"No explicit DELETE prompt: {self.text}")

    def send(self, text):
        os.write(self.master, text.encode())

    def wait(self):
        deadline = time.monotonic() + TIMEOUT
        while self.process.poll() is None and time.monotonic() < deadline:
            self.read()
        if self.process.poll() is None:
            raise AssertionError(f"Process did not exit: {self.text}")
        while self.read(0):
            if time.monotonic() >= deadline:
                raise AssertionError(f"Output did not go quiet after exit: {self.text}")
        return self.process.returncode

    def close(self):
        if self.process.poll() is None:
            os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait(timeout=TIMEOUT)
        os.close(self.master)


class ProjectCleanTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="maclean-project-clean-")
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        self.projects = self.home / "Projects"
        self.projects.mkdir()
        self.config = self.home / ".config" / "maclean"
        self.config.mkdir(parents=True)
        self.tools = self.home / "bin"
        self.tools.mkdir()
        self.env = {
            "HOME": str(self.home), "PATH": f"{self.tools}:/usr/bin:/bin:/usr/sbin:/sbin",
            "TERM": "xterm-256color", "NO_COLOR": "1", "LC_ALL": "en_US.UTF-8",
            "MACLEAN_NO_ANIMATION": "1",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
            "GIT_AUTHOR_DATE": "2020-01-01T00:00:00+0000",
            "GIT_COMMITTER_DATE": "2020-01-01T00:00:00+0000",
        }
        self.process_snapshot()
        self.configure()
        self.project = self.fixture("old-project")

    def snapshot(self, command, body):
        path = self.tools / command
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(0o755)

    def process_snapshot(self, pid=1, cwd="/"):
        # ps -axo pid=,uid=,stat= describes the caller's live processes.
        # lsof -Fpn0 also emits the fd field fcwd on macOS, with NUL field
        # separators and newlines per record.
        self.snapshot("ps", f"printf '%s %s S\\n' {pid} \"$(id -u)\"\n")
        self.snapshot("lsof", "printf '%s\\000\\n%s\\000%s\\000\\n' "
                      + shlex.join([f"p{pid}", "fcwd", "n" + str(cwd)]) + "\n")

    def configure(self, protected=()):
        paths = " ".join(shlex.quote(str(p)) for p in protected)
        (self.config / "config.zsh").write_text(
            f"PROJECT_SCAN_ROOTS=({shlex.quote(str(self.projects))})\n"
            f"PROJECT_PROTECTED_PATHS=({paths})\nPROJECT_INACTIVE_DAYS=60\n"
        )

    def git(self, project, *args):
        return subprocess.run(
            ["/usr/bin/git", "-C", str(project), *args], env=self.env,
            capture_output=True, text=True, check=True, timeout=TIMEOUT,
        )

    def fixture(self, name):
        project = self.projects / name
        project.mkdir()
        (project / "package.json").write_text('{"name":"fixture","version":"1.0.0","private":true}\n')
        (project / "package-lock.json").write_text('{"name":"fixture","lockfileVersion":3}\n')
        (project / "source.js").write_text("console.log('keep source');\n")
        (project / ".gitignore").write_text("node_modules/\n")
        deps = project / "node_modules" / "fixture"
        deps.mkdir(parents=True)
        (deps / "index.js").write_bytes(b"fixture dependency\n" * 256)
        self.git(project, "init", "-q")
        self.git(project, "add", "package.json", "package-lock.json", "source.js", ".gitignore")
        self.git(project, "commit", "-qm", "Old fixture")
        self.age(project)
        return project

    def age(self, project):
        for root, dirs, files in os.walk(project, topdown=False):
            for name in files + dirs:
                path = Path(root) / name
                if not path.is_symlink():
                    os.utime(path, (OLD, OLD))
        os.utime(project, (OLD, OLD))

    def cli(self, *args, input=""):
        return subprocess.run(
            [str(ROOT / "maclean"), *map(str, args)], env=self.env,
            cwd=self.home, input=input, capture_output=True, text=True, timeout=TIMEOUT,
        )

    def clean_args(self, project=None, *extra):
        return ["projects", "clean", "--path", str(project or self.project), *extra]

    def terminal(self, project=None, *extra):
        return ProcessTerminal(self, self.clean_args(project, *extra))

    def sources(self, project=None):
        project = project or self.project
        return {name: (project / name).read_bytes() for name in
                ("package.json", "package-lock.json", "source.js", ".gitignore")}

    def assert_ready(self, project=None):
        """Safety veto tests must first prove the unmodified fixture can clean."""
        result = self.cli(*self.clean_args(project, "--dry-run"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("node_modules", result.stdout + result.stderr)

    def assert_blocked(self, project=None, reason=None):
        terminal = self.terminal(project)
        # Queued approval must not circumvent a safety veto.
        terminal.send("DELETE\n")
        self.assertNotEqual(terminal.wait(), 0, terminal.text)
        if reason:
            self.assertRegex(terminal.text.lower(), reason)
        self.assertTrue((project or self.project).joinpath("node_modules").exists())

    def test_dry_run_preserves_dependency_source_and_lockfiles(self):
        before = self.sources()
        dependency = self.project / "node_modules" / "fixture" / "index.js"
        content = dependency.read_bytes()
        self.assert_ready()
        self.assertEqual(self.sources(), before)
        self.assertEqual(dependency.read_bytes(), content)

    def test_delete_confirmation_removes_only_dependencies(self):
        self.assert_ready()
        before = self.sources()
        terminal = self.terminal()
        terminal.prompt()
        self.assertTrue((self.project / "node_modules").exists())
        terminal.send("DELETE\n")
        self.assertEqual(terminal.wait(), 0, terminal.text)
        self.assertFalse((self.project / "node_modules").exists())
        self.assertEqual(self.sources(), before)
        self.assertEqual(self.git(self.project, "status", "--porcelain").stdout, "")

    def test_yes_still_requires_explicit_terminal_approval(self):
        self.assert_ready()
        terminal = self.terminal(None, "--yes")
        terminal.prompt()
        self.assertTrue((self.project / "node_modules").exists())
        terminal.send("no\n")
        terminal.wait()
        self.assertTrue((self.project / "node_modules" / "fixture" / "index.js").exists())

    def test_noninteractive_yes_and_piped_delete_are_refused(self):
        self.assert_ready()
        for flags in ((), ("--yes",)):
            with self.subTest(flags=flags):
                result = self.cli(*self.clean_args(None, *flags), input="DELETE\n")
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertRegex((result.stdout + result.stderr).lower(), r"terminal|interactive|tty")
                self.assertTrue((self.project / "node_modules" / "fixture" / "index.js").exists())

    def test_symlinked_dependency_is_blocked(self):
        self.assert_ready()
        dependencies = self.project / "node_modules"
        outside = self.home / "outside-dependencies"
        dependencies.rename(outside)
        dependencies.symlink_to(outside, target_is_directory=True)
        self.age(self.project)
        self.assert_blocked(reason=r"symlink|symbolic|unsafe")
        self.assertTrue((outside / "fixture" / "index.js").exists())

    def test_protected_path_is_blocked(self):
        self.assert_ready()
        self.configure(protected=[self.project])
        self.assert_blocked(reason=r"protect")

    def test_tracked_dependency_is_blocked(self):
        self.assert_ready()
        self.git(self.project, "add", "-f", "node_modules/fixture/index.js")
        self.git(self.project, "commit", "-qm", "Tracked dependency")
        self.age(self.project)
        self.assert_blocked(reason=r"track|git|unsafe")

    def test_hardlinked_dependency_is_blocked(self):
        self.assert_ready()
        dependency = self.project / "node_modules" / "fixture" / "index.js"
        external = self.home / "linked-dependency"
        os.link(dependency, external)
        before = external.read_bytes()
        self.assert_blocked(reason=r"hard.?link|link count|unsafe")
        self.assertEqual(external.read_bytes(), before)

    def test_missing_process_evidence_blocks_cleanup(self):
        self.assert_ready()
        for command in ("lsof", "ps"):
            with self.subTest(command=command):
                self.process_snapshot()
                self.snapshot(command, "exit 1\n")
                self.assert_blocked(reason=r"process|lsof|unknown|unavailable|snapshot")

    def test_active_project_process_blocks_cleanup(self):
        self.assert_ready()
        self.process_snapshot(pid=4242, cwd=self.project)
        self.assert_blocked(reason=r"process|active|running|busy")

    def test_existing_cleanup_lock_blocks_another_cleanup(self):
        self.assert_ready()
        # Represent an existing owner's atomic mkdir lock without prescribing
        # whether the cleaner acquires its lock before or after approval.
        lock = self.config / "locks" / "project-clean.lock"
        lock.mkdir(parents=True)
        self.assert_blocked(reason=r"lock|another|progress")
        self.assertTrue(lock.is_dir(), "A competing cleaner must not release the owner's lock")

    def test_scan_does_not_execute_git_fsmonitor_hook(self):
        marker = self.home / "HOOK_EXECUTED"
        hook = self.home / "fsmonitor-hook"
        hook.write_text("#!/bin/sh\ntouch " + shlex.quote(str(marker)) + "\nprintf token\n")
        hook.chmod(0o700)
        self.git(self.project, "config", "core.fsmonitor", str(hook))
        result = self.cli("projects", "scan", "--path", self.project, "--json")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(marker.exists(), "project Git hook executed during scan")

    def test_application_bundle_dependencies_are_blocked(self):
        (self.projects / "Installed.app" / "Contents").mkdir(parents=True)
        project = self.fixture("Installed.app/Contents/Resources")
        result = self.cli(*self.clean_args(project, "--dry-run"))
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex((result.stdout + result.stderr).lower(), r"bundle|application|protect")
        self.assertTrue((project / "node_modules").exists())

    def test_application_support_dependencies_are_blocked(self):
        support = self.home / "Library" / "Application Support"
        support.mkdir(parents=True)
        project = support / "InstalledTool"
        self.project.rename(project)
        with (self.config / "config.zsh").open("a") as config:
            config.write(f'PROJECT_SCAN_ROOTS=("{self.home / "Library"}")\n')
        result = self.cli(*self.clean_args(project, "--dry-run"))
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex((result.stdout + result.stderr).lower(), r"application|protect")
        self.assertTrue((project / "node_modules").exists())

    def test_json_round_trips_special_project_path(self):
        project = self.fixture('quote " slash \\ tab\t newline\n café $(touch INJECTED)')
        result = self.cli("projects", "scan", "--path", self.projects, "--json")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        document = json.loads(result.stdout)

        def strings(value):
            if isinstance(value, str):
                yield value
            elif isinstance(value, dict):
                for child in value.values():
                    yield from strings(child)
            elif isinstance(value, list):
                for child in value:
                    yield from strings(child)

        self.assertIn(str(project), list(strings(document)))
        self.assertFalse((self.home / "INJECTED").exists())
        self.assertTrue((project / "node_modules" / "fixture" / "index.js").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
