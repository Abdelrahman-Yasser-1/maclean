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
