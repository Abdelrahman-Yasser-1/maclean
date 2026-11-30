# node_modules cleanup

maclean discovers Node.js metadata and measures or removes only its `node_modules` folder; it does not clean Python virtualenvs, Rust `target` folders, or project source files. `maclean projects` remains a compatible alias with unchanged options and JSON fields.

The default scan covers `~/Projects` through six directory levels. Projects stored elsewhere or deeper need an explicit root or a configuration change. The node_modules filter and CLI report the scanned folders and depth. Each root stays on its own filesystem, and directory symlinks are skipped.

## In the app: quick discovery, checks when you select

When the app starts (and on `r`), the node_modules scan runs in the background so the screen never freezes: the
loading screen shows how many projects were found, read and measured, and `q` / Ctrl-C stop it at any time. At this
stage maclean only reads each project's `package.json` and lockfile, applies the cheap structural checks (protected
folders, shared workspaces, symlinks, app bundles, shared stores) and measures `node_modules` sizes, a few at a time.

The expensive checks — programs with files open in the project, Git state and tracked dependencies, recent activity,
hard-linked files and folders on another disk — run when you **select** a project (Space or a click). Until then the
row says **Not checked**; selecting shows `Checking <name>… esc Cancel` and then either selects it or explains why it
can't be removed. These checks run once more, in full, right before the typed `DELETE` step and again after it, so
deferring them never lets anything be removed without a fresh check. The CLI (`maclean node-modules scan`) still runs
every check up front.

## Command line

`maclean node-modules` and `maclean node-modules scan` discover Node projects under
`PROJECT_SCAN_ROOTS` (default `($HOME/Projects)`). Scanning reads metadata and
filesystem/process/Git evidence. Git inspection disables fsmonitor hooks. It never installs packages, executes project
scripts, moves dependencies, or persists scan records.

```zsh
maclean node-modules scan
maclean node-modules scan --root "$HOME/Projects" --type node --json
maclean node-modules scan --path "$HOME/Projects/my-app" --older-than 90
```

In scan mode, `--path` selects a scan root, including nested projects. `--root` also overrides the configured scan roots. In clean mode, `--path` selects an exact project under the configured roots or an explicitly supplied `--root`. Paths must be absolute; roots with symlink components are
rejected. Project and dependency symlinks are never cleanup candidates. A missing
or inaccessible root produces an explicit error rather than an empty success: when the default `~/Projects` (or any
configured folder) does not exist, `maclean node-modules scan` exits 1 and names the folder and how to choose another
(`maclean config` or Settings). In the app the same case is an empty state ("No scan folder yet. Choose where to look
for node_modules in Settings (5)."), not an error. First-run setup preselects only common folders that exist and hold
Node projects (Projects, Developer, Code, src, dev, work, Documents/GitHub, ...); otherwise it opens the folder browser.

Configure these values in maclean's existing config file:

```zsh
PROJECT_SCAN_ROOTS=("$HOME/Projects")
PROJECT_SCAN_MAX_DEPTH=6
PROJECT_INACTIVE_DAYS=60
PROJECT_PROTECTED_PATHS=("$HOME/Projects/important-app")
```

Depth zero examines the root itself; six also examines directories six levels
below it. Depth must be an integer from 0 through 64; day thresholds must be
integers from 0 through 365000. `--older-than` tightens the inactivity threshold;
it cannot lower the configured minimum. Protected paths block overlapping
ancestors and descendants, including resolved symlink aliases.

Discovery stays on each root's filesystem, skips symlink directories, and prunes
`.git`, `node_modules`, `vendor`, and common package store directories. Overlapping
roots do not duplicate projects. Package metadata is retained when dependencies
are missing. A directory with `node_modules` but no valid package metadata appears
as an uncertain orphan. Dependencies below an outer `node_modules` are included
in that outer measurement, never emitted as additional targets. Shared store,
vendor, or dependency ancestry is blocked even with an explicit root.

Names and `packageManager` come from native `plutil` JSON extraction. Lockfiles
identify npm, Yarn, pnpm, or Bun; conflicting locks or declarations block
eligibility. npm JSON lockfiles are parsed as well. Yarn/pnpm/Bun lockfile
contents are not interpreted. Restoration instructions are advisory; package
installation may run lifecycle scripts and is never performed by maclean.
Native `plutil -lint` does not accept JSON on every macOS release; the scanner
validates JSON with `plutil -convert json -o /dev/null`.

Workspace ancestry is detected through `package.json` `workspaces` and
`pnpm-workspace.yaml`, including ancestors outside the scan root. Workspace roots
and members are reported but blocked because shared installation ownership needs
review. The scanner conservatively treats every descendant of a workspace root
as a member; it does not interpret workspace glob expressions.

The activity timestamp is the latest source-file mtime, Git commit timestamp,
the dependency-directory mtime, and selected Git metadata mtimes (including checkout/index/fetch evidence).
Dependency file contents and vendored/store directories do not count as source activity. Source symlinks make activity uncertain.
Unknown activity, future timestamps, recent activity, dirty or unknown Git state,
protected paths, uncertain metadata, missing dependencies, tracked or hardlinked dependencies, filesystem boundaries, and unavailable size
or process inspection block eligibility. Git status covers the complete enclosing
repository, including untracked files, without printing file names or contents.
A project outside Git is labeled `none` and may be eligible when other evidence
is sufficient. Inactivity is an observation, never proof that a project is unused.

One NUL-delimited `lsof` cwd snapshot is bracketed by `ps -axo pid=,uid=,stat=` snapshots per scan. An observed
cwd in a project or dependency subtree blocks it. Only the current user's live processes must be visible: a normal user
cannot read the working directory of root or other users' processes (user projects live in the user's home), and zombies
(state `Z`) have no working directory, so neither needs to be visible. Any cwd `lsof` does report, for any user, still counts: a
project with a visible process inside it is active. A surviving process of the user without a visible cwd record,
and any failed or malformed snapshot, is unknown and blocks cleanup. `lsof` may exit non-zero when it cannot read some
processes; its output is used if it parses, and a failure with no usable output is unknown. When maclean runs as root
every process must be visible. Process visibility is limited by operating-system
permissions; cwd-only inspection cannot detect every open dependency file or a
process starting after the snapshot. The cleanup executor revalidates
immediately before acting and checks filesystem identity again before removal.

## Internal consumer interface

`projects_scan` returns zero for a completed scan, nonzero for invalid config or
roots, and fills parallel one-based arrays:

| Array | Meaning |
| --- | --- |
| `P_PATH`, `P_NAME` | Absolute project path and metadata name (directory fallback) |
| `P_MANAGER` | `npm`, `yarn`, `pnpm`, `bun`, or `unknown` |
| `P_DEP` | Exact absolute `node_modules` path; empty if missing |
| `P_KB` | Allocated KiB estimate; `-1` unknown, `0` when missing |
| `P_ACTIVITY` | Latest observed Unix timestamp; `0` unknown |
| `P_GIT` | `clean`, `dirty`, `none`, or `unknown` |
| `P_WORKSPACE` | `root`, `member`, `none`, or `unknown` |
| `P_PROCESS` | `active`, `clear`, or `unknown` |
| `P_PROTECTED` | `yes`, `no`, or `unknown` |
| `P_RESTORE` | Restoration instructions only |
| `P_ELIGIBLE` | Numeric `1` or `0`; eligibility still requires explicit review |
| `P_REASON` | First conservative blocking reason, or review reminder |
| `P_IDENTITY` | Dependency directory `device:inode`; empty when unavailable |

`P_ROOT` records each row's scan root; `P_ROOT_IDENTITY` records its device/inode. `projects_validate INDEX` compares the
original dependency/root identities and root containment, rejects symlink components and
filesystem changes, refreshes process/Git/activity/protection evidence, and returns
zero only for a currently eligible candidate. Consumers must check its return
status; it can refresh row metadata. It performs no cleanup. No path is passed
through `eval`.

`projects_output` prints a control-sanitized human summary or, when `JSON=1`, an
object with `schema_version: 1`, a `scan` scope object and a `projects` array. The `scan` object contains `roots`, `max_depth`, `cross_volumes` and `follow_directory_symlinks`. JSON keys are `path`,
`name`, `manager`, `dep`, `kb`, `activity`, `git`, `workspace`, `process`,
`protected`, `restore`, `eligible`, `reason`, and `identity`. `kb`, `activity`,
and `eligible` are numbers. All other fields are JSON-escaped strings.

`cmd_projects` accepts empty `ARGS` or `scan`; `clean` performs a fresh scan then
calls `projects_clean`. The CLI owns option parsing, routing,
interactive review, locking, final filesystem safety checks, and execution.


## Reviewed dependency cleanup

Preview one project before approving removal.

```zsh
maclean node-modules clean --path "$HOME/Projects/my-app" --dry-run
maclean node-modules clean --path "$HOME/Projects/my-app"
```

Eligible projects require valid metadata and lock ownership, sufficient inactive activity evidence, a clean or absent Git repository, complete process visibility, and an unprotected dependency path. Workspace roots and members remain blocked while shared ownership cannot be established. Shared hard links, tracked dependencies, source symlinks and nested filesystems block cleanup. Inactivity alone never approves removal.

Real cleanup requires a terminal and typing `DELETE` for the displayed exact dependency directory. `--yes` still requires this approval. JSON cleanup is rejected because execution requires human review. Dry runs preserve the filesystem and create no cleanup records. Restoration commands are instructions and are never executed.

The executor locks `$CONFIG_DIR/locks/project-clean.lock` before approval, validates again after approval, moves the dependency directory into a private temporary directory within its project, verifies identity, and removes that exact directory. Package manifests, lockfiles, source and shared package stores stay outside the removal scope. Successful cleanup appends to the existing history. Reported free-space changes are observed volume changes and may include unrelated activity.

A failed move or removal reports an error and attempts to return remaining dependencies to the original path when it is free. Permanent removals cannot be undone. An interrupted partial removal can require reinstalling dependencies. A forced termination can leave a `.maclean-cleanup.*` directory and a stale lock. Inspect them and confirm no cleanup process remains before manually recovering remaining dependencies or removing the lock. The tool does not automatically break locks or overwrite recovery destinations.

Shell filesystem operations have a gap between validation and execution. Identity checks and private staging constrain ordinary replacement races, while hostile concurrent ancestor renaming cannot be fully prevented with native shell path operations. Missing safety evidence blocks cleanup.


## Scan entire Mac

```zsh
maclean node-modules scan --all
maclean node-modules scan --all --json
```

In Clean up, the **node_modules** filter offers **Search entire Mac**. Press **m** or click it. A worker scans the accessible mounted filesystems, including the system/data volumes, external volumes and custom mount locations. Each root is traversed on its own filesystem. This mode searches for outer dependency directories with no depth limit, while configured scans also retain metadata-only projects.

Directory symlinks, Git internals, vendor trees and package stores are excluded. Nested dependency trees are measured under their outer owner. Device/inode identities deduplicate candidates reached through mount aliases. These measurements are allocated-space estimates, including the filesystem limitations described above.

The progress view displays the current root, the projects found so far and elapsed time. Escape or q stops the search, discards partial measurements and shows the configured folders again. The report lists roots and diagnostics for paths the filesystem could not read. Permission or measurement failures produce a partial status. Up to 100 diagnostics plus a truncation notice are retained, and the total count includes omitted diagnostics. Mounted-volume inventory failures are reported as coverage limitations. Network or unavailable filesystems can take additional time to respond to operating-system requests.

New JSON scan fields include `mode`, `status`, `limited_locations` and `warnings`. Whole-device scans use `mode: "all"` and `max_depth: null`. The limitation count is a diagnostic count, including repeated errors. The existing project records remain under `projects`.

## Selected cleanup from scan results

Whole-device discovery grants no deletion approval; such rows show **Review needed**. In Clean up, Space (or a click) selects a single dependency owner; selecting another one switches to it. Rows that validation blocks show `[–]` and a reason, and **i** explains what to do. The review (**Enter**) lists the project under *Separate approval*; after **y**, a fresh exact-project scan runs with the same validator and cleanup executor as the CLI. Dry run (`d` or `-n`) only prints what would happen.

Review temporarily returns to the ordinary terminal so you can read the complete result and type `DELETE`. `--yes` cannot bypass dependency approval. maclean returns to Clean up after acknowledgement (or quits on q). Interruption restores the original terminal state. A real cleanup attempt marks that row for refresh and preserves other discovered rows.

Application bundles and application-support/container locations are protected from project dependency cleanup. Configured protection also compares device/inode ancestry so APFS firmlink aliases cannot bypass it. Existing activity, process visibility, Git, lockfile, hardlink, symlink and workspace checks still apply. Source, manifests, lockfiles and shared stores stay outside the selected removal scope.

The standalone command `projects clean --all` is rejected. Explicit selected-project review is the cleanup entry point for device-wide discoveries. CLI JSON for the legacy `maclean scan --json` remains compatible. The Clean up list combines cache and dependency results.
