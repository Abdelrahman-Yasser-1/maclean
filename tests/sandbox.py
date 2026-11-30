"""Every process a test starts finds harmless stand-ins before the real system tools.

A throwaway HOME does not isolate maclean: built-in targets call tools that act on
the whole Mac (xcrun simctl runtime delete, brew cleanup, docker system prune,
launchctl bootout, tmutil, sudo ...). Importing this module (dashboard.py does)
puts tests/sandbox-bin ahead of the system directories in PATH for every
subprocess, while fake tools a test adds earlier in PATH still win.
"""
import os
import subprocess
from pathlib import Path

STUB_DIR = str(Path(__file__).resolve().parent / "sandbox-bin")
SYSTEM_DIRS = {"/usr/bin", "/bin", "/usr/sbin", "/sbin", "/usr/local/bin", "/opt/homebrew/bin",
               "/opt/homebrew/sbin", "/usr/local/sbin"}


def guard_path(path):
    parts = [p for p in (path or os.defpath).split(":") if p != STUB_DIR]
    at = next((i for i, p in enumerate(parts) if p in SYSTEM_DIRS), len(parts))
    parts.insert(at, STUB_DIR)
    return ":".join(parts)


_original_init = subprocess.Popen.__init__


def _guarded_init(self, *args, **kwargs):
    env = kwargs.get("env")
    env = dict(os.environ if env is None else env)
    env["PATH"] = guard_path(env.get("PATH"))
    kwargs["env"] = env
    _original_init(self, *args, **kwargs)


if not getattr(subprocess.Popen, "_maclean_sandbox", False):
    subprocess.Popen.__init__ = _guarded_init
    subprocess.Popen._maclean_sandbox = True
os.environ["PATH"] = guard_path(os.environ.get("PATH"))
