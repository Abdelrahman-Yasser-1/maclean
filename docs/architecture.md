# Developer storage toolkit implementation checklist

## Starting point

Baseline commit `01eaa9e` distributed one executable zsh file. The installer, Homebrew formula and release workflow distribute that file. The command router dispatches scan/list/clean, profiles, leftovers, doctor, history, schedule, update and interactive commands. The smoke suite exercises a disposable HOME. On macOS 27.0.1 all 36 offline checks passed. Three scans of an isolated HOME containing one 2 MiB Yarn cache file took 0.65–0.84 seconds fresh (median 0.66) and 0.62–0.71 seconds cached (median 0.62). App and optional tool discovery still run on cache hits.

Registry arrays describe labels, paths, shell actions, required tools, notes and size providers. Trusted local config.zsh and targets.zsh can run zsh code. They cannot serve as parsers for imported rules or manifests. Optional simulator metadata already uses the system Python when available. Measurement starts background jobs and caches KB by target definition and age threshold. build_rows groups visible indexes. The picker and scan share row formatting. resolve expands profiles and run_targets executes selected actions and records tab-separated history. Only the leftover branch moves guessed folders to Trash. The legacy scheduler owns one per-user LaunchAgent and invokes the CLI.

Safety-sensitive legacy behavior includes overlapping all/old targets, tool-defined cleanup commands, unbounded parallel measurement, shared cache temporary filenames, Gradle daemon termination, simulator shutdown, and confirmation lists truncated to the current screen. Future automation and project discovery require independent validation before they can invoke destructive actions. Volume free-space deltas include unrelated activity. Per-target measurements are estimates and may overlap.

## Delivery gates

Each numbered item requires its own implementation, controlled fixture coverage, documentation and user checkpoint before starting the next feature. Introduce shared infrastructure with its first consumer.

1. Dashboard and responsive navigation. Keep existing target selection, make every selected action reviewable, test terminal restoration and the four width bands.
2. Discover dependency owners under explicit roots. Verify manifests, workspaces, links and stores. Gate project removal on protection, process, overlap and approval checks.
3. Verify framework-generated artifacts against project metadata and tracked files.
4. Explain deterministic recommendations after activity, protection and overlap checks exist.
5. Deduplicate approved paths by identity and containment. Revalidate before execution.
6. Capture process evidence once per scan and refresh before cleanup. Represent unknown explicitly.
7. Explore one directory at a time with cancellation and volume boundaries.
8. Find regular files using size, age and type filters. Require review for any move.
9. Compare sizes, identities, full hashes and bytes. Preserve a verified copy.
10. Persist atomic versioned measurement snapshots with private permissions and retention.
11. Compute trends from snapshots and history. Distinguish observed free-space changes from estimates.
12. Assess activity from Git, process and filesystem signals. Protect uncommitted work.
13. Move approved paths into managed quarantine using manifests. Verify moves and reject restore conflicts.
14. Record plan, approval, execution and terminal states atomically. Recover interrupted sessions.
15. Protect project identities, descendants and containing cleanup targets across entry points.
16. Apply threshold conditions, cooldown and hysteresis under a shared execution lock.
17. Extend launchd schedules under unique labels after locking. Preserve the legacy schedule.
18. Parse declarative rules as data. Validate roots, preview and separately authorize automation.
19. Verify official cmux interfaces and add optional workspace-scoped status and notifications.
20. Isolate a local stdio MCP server. Bind expiring one-time local approval to validated plans.
21. Document and test supported agent integrations against structured CLI/MCP contracts.
22. Add an independent Raycast integration consuming the CLI and reviewed plans.
23. Complete commands and lightweight metadata in zsh, Bash and Fish.
24. Build and test a separate native menu bar client using structured CLI arguments.

Keep the current CLI JSON contract and history readable throughout. Use versioned output for new commands. Dependent features may ship read-only until their safety dependencies have passed their own gates.

## Feature 1 delivery status

The dashboard, navigation, Smart Scan target table, history and settings views are implemented. Wide layouts use a sidebar. Compact layouts use a separate navigation menu. Cleanup Targets supports search, filters, sorting, group collapse, inspection and persistent selection across filtering and refresh. The paged review shows all selected warnings before accepting approval. Terminal settings are restored through an always block and signal traps. The interface uses the terminal palette and supports NO_COLOR and ASCII glyphs.

Recommendations, snapshots and growth metrics depend on later features. The current menu exposes implemented sections only. Project counts become available after project discovery. The dashboard uses the largest measured safe cache as an interim estimate because aggregate overlap detection belongs to Feature 5. Selection estimates explicitly disclose overlap.

Local verification on macOS 27.0.1 passed 36 legacy smoke checks, 21 picker fixture checks, 2 picker PTY tests and 8 dashboard PTY tests. PTY coverage includes widths 120, 80, 50 and 49, resize without a keypress, all navigation entries, refresh, ASCII, NO_COLOR, quit, Ctrl-D and Ctrl-C. Tests use disposable homes. Native PTYs required execution outside the sandbox. Darwin's transient PENDIN driver flag is normalized by the restoration assertion.

The existing VHS workflow regenerated docs/demo.gif. Other terminal applications and light-background rendering have not received manual verification. GitHub-hosted CI and network update checks have not been run in this delivery.

The same isolated 2 MiB fixture produced fresh scan times of 1.00, 0.65 and 0.67 seconds (median 0.67), and cached times of 0.63, 0.64 and 0.64 seconds (median 0.64). Baseline medians were 0.66 and 0.62 seconds. These short runs include process scheduling noise and do not establish large-filesystem performance.


## Feature 2 delivery status

Node project discovery, package-manager identification, configured roots, depth limits, volume boundaries, metadata-only records, uncertain orphan records, workspace ancestry and dependency estimates are implemented in the single zsh executable. The Projects dashboard section scans configured roots on demand. JSON has schema version 1. Existing scan JSON and tab-separated history remain compatible.

Dependency cleanup requires one exact project path, complete validation and literal terminal DELETE approval. A private lock serializes project cleanup. Root and dependency identities are retained and rechecked after approval. Tracked dependencies, shared hard links, protected aliases, source symlinks, unknown or active processes, recent activity, uncertain metadata, workspace ownership and filesystem boundary changes block eligibility.

Foundational protection, activity, process visibility, overlap deduplication and locking checks were introduced for this consumer. The full standalone features remain scheduled for their own delivery gates. Protection currently uses PROJECT_PROTECTED_PATHS in trusted local configuration.

Validation covers native discovery and process fixtures, all four package managers, 13 cleanup integration tests, terminal navigation, previous picker/dashboard regressions and 36 legacy smoke checks. Destructive tests use temporary homes. Process-boundary fixtures supply deterministic ps/lsof snapshots. Real host process visibility may be incomplete and therefore block cleanup. Mount-device checks were inspected and fixture-tested through identity changes. No mount was created for testing.

A 20-project fixture with one 4 KiB dependency file per project scanned in 1.749, 1.288 and 1.254 seconds, median 1.288. Legacy fresh scan times were 0.785, 0.656 and 0.658 seconds, median 0.658. Cached scans took 0.623, 0.622 and 0.633 seconds, median 0.623. These short local measurements do not establish large-repository performance.

Workspace roots/members and shared dependency stores remain discovery-only while ownership cannot be established. Yarn, pnpm and Bun lockfile syntax is not fully parsed. Their existence, manager conflicts and symlink ownership are checked. Activity uses available modification and Git evidence. Git metadata inspection disables fsmonitor hooks. Shell path operations retain race limitations documented in projects.md.


## Mouse and keyboard usability refinement

The interactive UI supports SGR mouse reporting, clickable sidebar sections, cleanup rows, project details, profile choices and visible action buttons. Frame-specific hitboxes are invalidated on screen changes and resize. Wheel events scroll without selecting. Modal Back/Previous/Next actions are clickable. Cleanup confirmation requires a typed y after all review pages. Malformed and delayed packets remain separate from keyboard approval input.

Arrow keys open navigation from the dashboard. Enter opens the chosen section. Projects has a selectable list and a read-only details view. Left/Backspace/Escape returns from Cleanup Targets, and q quits. Existing single-key actions remain available. UI_MOUSE defaults to 1 and can be set to 0 for keyboard use. Terminal exit paths disable mouse reporting and restore the saved tty state. Formatted target sizes are cached during measurement for interactive rendering.

Local macOS pseudo-terminal validation passed 13 mouse tests, 3 keyboard navigation tests, 9 dashboard tests, 2 picker tests and the native picker/mouse-packet fixtures. The mouse tests cover stale hitboxes, malformed/delayed packets, resize, wheel scrolling, clickable project/profile details, no click approval and restoration after quit/interruption. These tests exercise terminal input protocols. Manual mouse behavior in each terminal application remains unverified. The final compatibility run also passed all 13 project cleanup integration tests, project/process fixtures and 36 legacy smoke checks. The existing VHS workflow regenerated docs/demo.gif with the visible action buttons and keyboard hints.

## Whole-device discovery and unified Smart Scan

Smart Scan now combines configured-root Node dependency discovery with existing measured cache targets. A separate explicit action searches accessible mounted filesystems without a depth limit. Physical roots use native mount inventory and device/inode deduplication. Each traversal stays on its filesystem, skips directory links and prunes dependency internals and shared stores. Permission failures produce partial results with bounded diagnostics. This search cannot see paths denied by macOS permissions.

The interactive whole-device worker exports versioned NUL-delimited data into a private temporary directory. The parent validates every record before display. Cancellation terminates the known worker tree and discards unpublished results. Scanning never authorizes cleanup. Review selects one exact project, refreshes its safety checks and requires literal DELETE approval. Preview forces dry-run mode. Application bundles and application-managed data are blocked. The existing project lock, protected-path checks and identity revalidation remain mandatory.

Seven implemented menu sections use terminal-palette colors, Unicode icons with ASCII fallbacks, colored selection and warning states, and clickable action buttons. Narrow project views retain visible Menu and Scan entire Mac actions. Unknown and protected projects keep warning colors when focused. The demo uses disposable Node fixtures and the existing simulated cache mode.

The implementation checkpoint passed 60 Python regression tests, 36 legacy smoke checks and native picker, mouse parser, project discovery, process, mount, transport and UI fixtures. Coverage includes actual removal of temporary dependencies after approval, dry runs, refusal, protection, interruption, terminal restoration, deep external-root discovery, partial diagnostics and cancellation. Whole-device traversal was redirected at the find boundary into fixtures. No actual whole-host scan, external mount creation or manual cross-terminal compatibility run was performed.

Final warning-color and narrow-layout refinements passed 36 native UI checks and a fresh run of all six full-scan and three Smart Scan tests. The regenerated GIF was visually inspected.

Paired legacy CLI scans against commit aededd2 used the same isolated 2 MiB fixture with alternating runs. Fresh medians were 1.167 seconds before and 1.196 seconds after. Cached medians were 1.100 and 1.394 seconds. The cached runs included substantial timing variability, including one 5.354-second outlier. These local measurements do not establish full-device performance or isolate a cache-performance regression. Earlier fixture test timeouts were investigated and verified orphaned fixture processes were removed before rerunning the affected tests.

## Interactive app redesign (six screens)

The picker section now renders six screens (`SCREENS`: Overview, Clean up, Certificates, History, Settings, About) through one shell: `shell_header` (tabs with `screen:N` hitboxes and free space), two rules and `shell_status` (selection summary or a one-paint message on the left, priority-ordered key hints on the right; `? Keys`/`q Quit`, or `esc`/`?` in reviews, are never dropped). `ui_layout` sets every width-dependent choice once per frame (tabs, bars, badges, info line, the 38-column details pane at 130+ inner columns, and the too-small notice below 40×10). Lines are composed with `ln_put`/`ln_to`, which clean and clip every piece, so no frame is wider than the terminal.

Clean up builds rows from four sources keyed `c:N` (targets and leftovers), `p:N` (projects with node_modules), `r:N` (stale provisioning profiles) plus `h:group` headings. The selection stays global across filters, screens and refresh (`T_SEL`, `P_SELECTED` with at most one project, `PROF_SEL`). `T_COVERS` (parent includes child) and `T_EXCLUSIVE` (the two simulator cleanups) drive `row_cover`, `kb_nested` and `sel_stats`, so totals, `a`, profiles and the review never count a child twice. Projects map `P_REASON` to a short code (`project_block`) for the badge and the "why / what to do" copy; the CLI still prints the reason text.

Overlays (details, review, help, profiles, scan report) are `picker_pages` loops drawn in the same shell. The review keeps its gates: `y` is accepted only while the last page is on screen, any resize reflows and restarts at page 1, and `y` is never a mouse target. After `y`, `cmd_picker` stays on the alternate screen and calls `tui_run` inside the same enter/restore pair (`always { tui_restore }`); there is no reload loop. `tui_run` splits the approved selection. Caches and leftovers (no `sudo`, see `tui_interactive`) and the selected profiles run in a background worker (`tui_clean_worker`: a subshell with `unsetopt monitor`, `trap '' TTIN TTOU INT`, a temp directory with `current`, `stop`, `done`, `log.N` and `state.N` files, the same shape as the node_modules scan worker). The worker calls `clean_one` (the per-item core that `run_targets` also uses: runs `run_one`, measures freed space, writes the history line) with the command's output going to `log.N`, and `run_profiles` for the profile group (same fresh `certs_collect` and `certs_stale` checks, `certs_trash_one` per profile). The parent only polls those files each tick and draws `tui_clean_render`: a header-less screen like loading (credit and hint kept) with one row per item, `n of N`, and the last lines of the running item's log with escape sequences and control characters stripped, so command output never reaches the terminal directly. `q` and Ctrl-C ask for a stop between items (`stop` file); a second Ctrl-C stops the worker tree with `tui_projects_stop_worker`. Every exit path calls `tui_clean_abort` (stop jobs, forget the changed sizes in the cache, `tui_restore`).

Anything that may prompt (`T_NEED` or command text with `sudo`) and the typed `DELETE` step still run on the normal screen: `tui_restore`, `run_targets`, `tui_project_cleanup` (canonical tty), the Enter/q prompt, then `tui_grow_window` and `tui_enter` bring the app back. They run after the in-app items, and not at all when the user asked to stop.

Re-measure is limited to what changed (`tui_clean_remeasure`, screen still up): the cleaned targets plus the items whose size is nested with them (`T_COVERS`, `T_EXCLUSIVE`), measured with `FRESH=1` through the `MEASURE_HOOK` mechanism. Profiles or the `profiles-stale` target refresh the certificate data (`certs_collect`). A removed `node_modules` is dropped from the project list by `tui_project_forget` instead of scanning again. `cache_drop` marks only the changed cache entries expired, so everything else keeps its cached size, then `build_rows` and `disk_sample` refresh the list and free space. `tui_clean_results` shows the per-item results (`Enter` back, `q` quit) and Clean up opens with `Done. Freed X.` (dry run: `Dry run: nothing was changed.`). `r` still runs the full `tui_refresh`.

`read_key` reads the byte after Esc with a short timeout and only continues a sequence after `[` or `O`; any other byte is kept for the next read. `disk_sample` is the single free-space source for every screen, demo mode included.

Tests: `tests/picker.zsh` and `tests/ui-style.zsh` cover rendering, dedup, badges, hitboxes and the review gate with a scripted terminal; PTY suites cover every screen at widths 150/100/80/60/45/38, NO_COLOR and ASCII, tab switching, Esc handling, mouse safety, the project DELETE flow in a throwaway HOME (`clean-up-projects.py`) and the Certificates screen with fake `security`/`openssl` (`certificates.py`).

The app enters the alternate screen before measuring. `tui_load` runs the steps (`tui_measure`: define, leftovers, sizes; then projects; then certificates) and paints `tui_loading_render` between them. `measure` calls the function named in `MEASURE_HOOK` with `done total` on each pass instead of printing its stderr spinner; the hook reads keys without blocking, and `q` or Ctrl-C call `measure_stop` (kills the `du` jobs) and `tui_restore` before exiting. Startup and `r` use it; after a cleanup only the changed items are measured (see Overlays).


## Shared frame and window lifecycle

`screen_size` reads the outer terminal dimensions, then `frame_area` derives `X0`/`Y0` and the drawable `W`/`H`. Side margins are two columns (one below 60 columns); top and bottom margins are one row (zero below 16 rows). The 40 × 10 minimum is checked against the outer dimensions. Renderers, rules, bars and detail panes use inner dimensions. `paint` offsets all lines and supplies the empty outer rows; `mouse_hit` applies identical offsets to tabs, rows, hints and credit. Frame invalidation still rejects stale hitboxes after a resize.

Loading uses the same geometry without the tab header or selection/free-space status. It measures the rendered block width, centers the block horizontally with left-aligned lines, and centers it vertically above the credit rule and centered `q Quit`. Height pressure removes the tip before the biggest-item line. Startup and refresh use this layout; the Cleaning screen reuses the same frame. Input polling discards every other key and mouse navigation; Ctrl-C and q stop workers and restore the terminal.

The Display schema row `grow_window` defaults on. Before entering the alternate screen, `tui_grow_window` reads `stty size`, asks for the maximum of each dimension and 100 × 30 via `tui_window_size`, and polls for up to about 300 ms. It skips non-TTY stdout, tmux/screen, VS Code and `MACLEAN_NO_RESIZE=1`. Only observed growth sets the restoration flag. Every normal/signal restoration path uses `tui_restore`: leave the alternate screen, restore terminal modes, then restore the saved window dimensions once. Ignored window requests need no recovery; the app uses the actual dimensions. No app-specific automation is involved.

## Mascot engine

States: startup, idle, scanning, analyzing, cleaning, waiting, processing, success, warning, error, cancellation and exit. Every state has eight poses at showcase, large and compact sizes; inline also supports all twelve.

The installed executable contains all mascot data and rendering code. Four approved base bitmaps use semantic pixel roles; sparse per-pose replacements describe 101 distinct poses across twelve states and four sizes. The original idle, scanning and cleaning rasters are checked against an independent SHA-256 digest of origin/feat/mascot-concepts. Showcase, large and compact use A; inline uses C. Two vertical pixels become one terminal half-block, retaining independent foreground/background colors. A lazy cache keys rendered lines by size, state, pose, theme, color depth and ASCII mode.

`mascot_state` replaces the foreground instance, `mascot_size` selects explicit dimensions or auto, and `mascot_frame` derives the pose from EPOCHREALTIME. Active motion uses 100 ms steps; idle, waiting and concerned expressions use a slower 3.2-second loop. Reduced/off return the first pose. `mascot_draw ROW COL` composes through the normal paint buffer, respecting frame margins. `mascot_tick` throttles to at most ten writes per second and uses absolute cursor positions to replace only the reserved rectangle. It emits no clear-screen or erase-to-end sequence. `mascot_off` invalidates the instance when another frame or resize takes over.

No animation process or timer is created. Loading uses its existing measurement callbacks. `read_key` waits up to 100 ms only for a visible animated mascot (or an explicitly polling worker); it calls tick internally without returning an animation event that would repaint the screen. Without animation it retains the caller's existing poll interval, or blocks if no polling was requested. The main loop retains its one-second settings reload/resize check. Settings changes therefore still apply while idle. Escape parsing and pending-key handling remain in the same input reader.

Loading starts with startup, then scanning for discovery/measurement and analyzing for dependency/certificate work. Overview derives warning from Worth-a-look flags; Certificates derives it from actual problem/expiry/stale-profile counts. Review uses waiting. Normal-screen cleanup uses static inline cleaning/result marks and reports failures rather than unconditional success. Signals restore the terminal before printing the static cancellation mark; normal exit prints the inline wave after leaving the alternate screen. Typed canonical prompts never tick. Existing target execution, Trash moves and project approval checks retain ownership of cleanup decisions.

`tests/mascot.zsh` checks the complete frame library and precise tick bounds. `tests/mascot.py` covers policy, responsive rendering, palettes, static input waits, fast keys, startup overhead and controlling-terminal lifecycle. Every harness owns a disposable HOME. PTY coverage requires macOS sandbox permission for stty ioctls.
