Mascot phase 2 verification — 2026-11-30

Implemented all twelve states, foreground animation, responsive loading/corner/review integration, static cleanup/status/exit marks, settings, flags, environment controls, tests and documentation. The approved idle/scanning/cleaning poses match the source branch digest exactly. No commit was created; PLAN.md and the supplied design files were not edited. All execution and cleanup fixtures used disposable homes.

Changes: `maclean` adds 558 lines and removes 63 (495 net); 397 lines contain the mascot data and engine, below the approximately 700-line target. New tests add 414 lines across mascot.py and mascot.zsh. Existing config fixtures add 7/remove 2; CI adds 4 lines. The data contains 101 distinct poses, reused across 384 state/size/frame combinations.

Fresh independent checks: `zsh -n maclean` and `git diff --check` pass. `zsh tests/mascot.zsh` validates all 384 frames, the approved-pose digest, cancellation outline, state transitions, tick bounds, rendering, settings and clock. `python3 -IB tests/mascot.py EngineTests` passes all 6 tests. `python3 -IB tests/frame.py FrameFixtures` passes all 8 tests.

Performance: five samples per mode on the isolated demo first-frame fixture (including source parsing), median off **24.3 ms**, on **31.6 ms**, difference **+7.3 ms**. The fixture supplies only the TTY-capability predicate; actual PTY startup cannot be measured in this sandbox. The test requires an absolute difference below 100 ms.

PTY suites were attempted, not skipped. Their failing assertions all include `stty: TIOCGETD: Operation not permitted` or the resulting terminal initialization/restore failure. No PTY result is claimed as passing. This prevents local verification of animation-driven terminal restoration, real loading/input interaction and post-quit child-process checks; the workflow includes these tests for a permitted macOS runner. The final TUI cleanup run completed in 170.23 seconds (an earlier attempt reached its 180-second test limit).

VHS was attempted with a disposable HOME and a separate temporary output path. It crashed in `main.randomPort()` while allocating its local port. docs/demo.tape was updated; docs/demo.gif was preserved.

Exact final suite results follow. Failure counts include unittest subtests, so they may exceed the number of test methods. The full frame suite now has only its two PTY failures; its eight fixture tests pass. The full mascot suite has six passing engine tests and eight blocked PTY methods (17 failing subtests).

| Command | Exit | Exact result |
|---|---:|---|
| `zsh -n maclean` | 0 | Syntax passes |
| `zsh tests/about.zsh` | 0 | 45 About CLI checks passed; 0 failed |
| `zsh tests/certs.zsh` | 0 | 111 passed, 0 failed |
| `zsh tests/config.zsh` | 0 | CLI, boundaries, failure safety, concurrency, schedules, settings fixtures and runtime regressions pass |
| `zsh tests/credit.zsh` | 0 | 135 credit checks passed; 0 failed |
| `zsh tests/folder-fixtures.zsh` | 0 | folder and setup fixtures: 0 failures |
| `zsh tests/full-mounts.zsh` | 0 | Mounted volume and warning-limit fixtures passed |
| `zsh tests/full-scan.zsh` | 0 | full-scan native fixtures passed |
| `zsh tests/loading-fixtures.zsh` | 0 | loading fixtures: 0 failures |
| `zsh tests/mascot.zsh` | 0 | 384 frames and engine fixtures pass |
| `zsh tests/mouse-parser.zsh` | 0 | Mouse packet recovery passed |
| `zsh tests/picker.zsh` | 0 | Picker fixture checks passed |
| `zsh tests/project-process.zsh` | 0 | process visibility and root protection passed |
| `zsh tests/projects.zsh` | 0 | projects fixtures passed |
| `zsh tests/ui-style.zsh` | 0 | 4374 checks passed; 0 failed |
| `zsh tests/smoke.sh` | 0 | 36 passed, 0 failed |
| `python3 -IB tests/about.py` | 1 | 3 methods; failures=7; PTY sandbox block |
| `python3 -IB tests/certificates.py` | 1 | 11 methods; failures=12; PTY sandbox block |
| `python3 -IB tests/clean-up-projects.py` | 1 | 6 methods; failures=5; PTY sandbox block |
| `python3 -IB tests/credit.py` | 1 | 4 methods; failures=8; PTY sandbox block |
| `python3 -IB tests/dashboard.py` | 1 | 15 methods; failures=14; PTY sandbox block |
| `python3 -IB tests/folders.py` | 1 | 5 methods; failures=5; PTY sandbox block |
| `python3 -IB tests/frame.py` | 1 | 10 methods; failures=2; PTY sandbox block |
| `python3 -IB tests/full-scan.py` | 1 | 6 methods; failures=4; PTY sandbox block |
| `python3 -IB tests/loading.py` | 1 | 11 methods; failures=14; PTY sandbox block |
| `python3 -IB tests/mascot.py` | 1 | 14 methods; failures=17; PTY sandbox block |
| `python3 -IB tests/mouse.py` | 1 | 13 methods; failures=15; PTY sandbox block |
| `python3 -IB tests/navigation.py` | 1 | 9 methods; failures=11; PTY sandbox block |
| `python3 -IB tests/picker.py` | 1 | 5 methods; failures=5; PTY sandbox block |
| `python3 -IB tests/project-clean.py` | 0 | 15 methods; OK |
| `python3 -IB tests/project-scope.py` | 1 | 2 methods; failures=1; PTY sandbox block |
| `python3 -IB tests/resize.py` | 1 | 5 methods; failures=14; PTY sandbox block |
| `python3 -IB tests/settings.py` | 1 | 7 methods; failures=8; PTY sandbox block |
| `python3 -IB tests/setup.py` | 1 | 5 methods; failures=7; PTY sandbox block |
| `python3 -IB tests/tui-project-clean.py` | 1 | 7 methods; failures=11; PTY sandbox block |

Safety coverage: the standalone project-clean suite passes all 15 tests, including exact DELETE approval, rejected unattended approval, protected paths, identity checks, sources kept, scoped removal and signal behavior. Certificate/Trash fixtures and smoke cleanup tests pass. The UI review y gate and animated signal/restore tests still require a PTY-enabled run.

Reviewer commands: run the workflow in .github/workflows/test.yml on macOS with permitted terminal ioctls. At minimum rerun `python3 -IB tests/mascot.py`, `python3 -IB tests/loading.py`, `python3 -IB tests/frame.py`, `python3 -IB tests/navigation.py`, `python3 -IB tests/resize.py`, `python3 -IB tests/picker.py`, and `python3 -IB tests/tui-project-clean.py`.


Review round 1 fixes — 2026-11-30

1. Warning now raises the inner ends of the eyebrows at showcase, large and compact sizes, with an open-eyed, flat-mouth inline expression. Error has a higher inner brow and a small frown; analyzing uses one raised brow and upward eye highlights. ASCII expressions also distinguish these states. The approved idle/scanning/cleaning raster digest still passes, and loading layout was left intact.
2. Removed the five empty review rows. Review wrapping reserves only the three text rows beside the mascot on each page; text below uses full width. Overview's disk bar leaves the same two-column gap. Narrow/colliding layouts hide the mascot. Trailing styled padding is removed before frame composition so it cannot obscure the mascot.
3. Certificates uses reduced columns in its first five rows and retains full width below. A real cert_render fixture with an unreadable keychain verifies both the warning and compact mascot in the same rows, including truecolor output.
4. Exit places “Nothing changed.” beside the second mark row. Scrollback cleanup results and cancellation summaries use the full two-row mark with their message beside its lower row. The active cleanup indicator and one-row status bar retain one-row prefixes.
5. Reproduced narrow status clipping and made the optional inline mark yield to message text. The Settings demo edit/reset sequence paints 21 days then 30 days correctly in an isolated engine fixture, including complete footer output. The reported Settings PTY failure remains unresolved: terminal ioctl denial prevents reproducing it here. Fresh reviewer PTY results and full failing screens were requested; no new results have been appended to REVIEW.md during this pass. Existing PTY tests were not weakened.

Verification used disposable HOME directories. No UI or cleanup ran against the real home; no commits were made. PLAN.md and REVIEW.md were not edited. Eight engine regression tests were added (120 lines). The complete current maclean worktree diff, including the implementation inherited at task start, is +593/-70 lines.

Fresh results for this pass:

| Suite | Exit | Result |
| --- | --- | --- |
| zsh -n maclean | 0 | Syntax passes |
| git diff --check | 0 | No whitespace errors |
| python3 -IB tests/mascot.py EngineTests | 0 | 14 tests pass; demo first-frame overhead 9.2 ms (off 27.9 ms, on 37.2 ms) |
| python3 -IB tests/about.py | 1 | Ran 3 tests in 1.035s; FAILED (failures=7); sandbox denies PTY ioctls before UI startup |
| zsh tests/about.zsh | 0 | 45 About CLI checks passed; 0 failed |
| python3 -IB tests/certificates.py | 1 | Ran 11 tests in 0.966s; FAILED (failures=12); sandbox denies PTY ioctls before UI startup |
| zsh tests/certs.zsh | 0 | 111 passed, 0 failed |
| python3 -IB tests/clean-up-projects.py | 1 | Ran 6 tests in 1.991s; FAILED (failures=5); sandbox denies PTY ioctls before UI startup |
| zsh tests/config.zsh | 0 | runtime settings regressions: passed |
| python3 -IB tests/credit.py | 1 | Ran 4 tests in 0.680s; FAILED (failures=8); sandbox denies PTY ioctls before UI startup |
| zsh tests/credit.zsh | 0 | 135 credit checks passed; 0 failed |
| python3 -IB tests/dashboard.py | 1 | Ran 15 tests in 0.869s; FAILED (failures=14); sandbox denies PTY ioctls before UI startup |
| zsh tests/folder-fixtures.zsh | 0 | folder and setup fixtures: 0 failures |
| python3 -IB tests/folders.py | 1 | Ran 5 tests in 0.507s; FAILED (failures=5); sandbox denies PTY ioctls before UI startup |
| python3 -IB tests/frame.py | 1 | Ran 10 tests in 2.678s; FAILED (failures=2); sandbox denies PTY ioctls before UI startup |
| zsh tests/full-mounts.zsh | 0 | Mounted volume and warning-limit fixtures passed |
| python3 -IB tests/full-scan.py | 1 | Ran 6 tests in 2.740s; FAILED (failures=4); sandbox denies PTY ioctls before UI startup |
| zsh tests/full-scan.zsh | 0 | full-scan native fixtures passed |
| zsh tests/loading-fixtures.zsh | 0 | loading fixtures: 0 failures |
| python3 -IB tests/loading.py | 1 | Ran 11 tests in 1.340s; FAILED (failures=14); sandbox denies PTY ioctls before UI startup |
| python3 -IB tests/mascot.py | 1 | Ran 22 tests in 3.886s; FAILED (failures=17); sandbox denies PTY ioctls before UI startup |
| zsh tests/mascot.zsh | 0 | mascot fixtures: 384 frames; dimensions, roles, rendering, settings, clock, mono/ASCII passed |
| zsh tests/mouse-parser.zsh | 0 | Mouse packet recovery passed |
| python3 -IB tests/mouse.py | 1 | Ran 13 tests in 1.301s; FAILED (failures=15); sandbox denies PTY ioctls before UI startup |
| python3 -IB tests/navigation.py | 1 | Ran 9 tests in 0.708s; FAILED (failures=11); sandbox denies PTY ioctls before UI startup |
| python3 -IB tests/picker.py | 1 | Ran 5 tests in 0.217s; FAILED (failures=5); sandbox denies PTY ioctls before UI startup |
| zsh tests/picker.zsh | 0 | Picker fixture checks passed |
| python3 -IB tests/project-clean.py | 0 | Ran 15 tests in 21.050s; OK |
| zsh tests/project-process.zsh | 0 | process visibility and root protection passed |
| python3 -IB tests/project-scope.py | 1 | Ran 2 tests in 0.402s; FAILED (failures=1); sandbox denies PTY ioctls before UI startup |
| zsh tests/projects.zsh | 0 | projects fixtures passed |
| python3 -IB tests/resize.py | 1 | Ran 5 tests in 0.937s; FAILED (failures=14); sandbox denies PTY ioctls before UI startup |
| python3 -IB tests/settings.py | 1 | Ran 7 tests in 0.698s; FAILED (failures=8); sandbox denies PTY ioctls before UI startup |
| python3 -IB tests/setup.py | 1 | Ran 5 tests in 0.513s; FAILED (failures=7); sandbox denies PTY ioctls before UI startup |
| zsh tests/smoke.sh | 0 | 36 passed, 0 failed |
| python3 -IB tests/tui-project-clean.py | 1 | Ran 7 tests in 170.430s; FAILED (failures=11); sandbox denies PTY ioctls before UI startup |
| zsh tests/ui-style.zsh | 0 | 4374 UI style checks passed; 0 failed |
