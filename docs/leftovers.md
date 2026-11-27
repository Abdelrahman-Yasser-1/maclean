# Leftovers

When you drag an app to the Trash, macOS deletes the app but not its data in `~/Library`. `maclean leftovers` looks for those folders.

## Where it looks

- `~/Library/Application Support`
- `~/Library/Containers`
- `~/Library/Group Containers`
- `~/Library/Caches`
- `~/Library/Saved Application State`

## How it decides

A folder is flagged when its name matches nothing that's installed. `maclean` collects:

1. Every app in `/Applications`, `~/Applications` and `/System/Applications`: its name, its bundle ID (such as `com.github.githubapp`), and the last part of the bundle ID.
2. Every Homebrew formula and cask.
3. Every command on your `PATH`. These only count as a match when the name is exactly the same, because short names such as `test` or `make` would otherwise hide real leftovers.
4. Every name in `~/.config/maclean/keep`.

Folder names are compared in lowercase with punctuation removed. A folder counts as matched when any of these is true:

- It equals a bundle ID, or is a child or parent of one (`com.microsoft.VSCode.ShipIt` matches `com.microsoft.VSCode`).
- An installed app's name contains the folder name (`Code` matches `Visual Studio Code`).
- The folder name contains an installed app's name of 5 or more characters (`github-copilot-sdk` matches `GitHub Copilot`).

Folders that macOS itself or shared frameworks create (anything starting with `com.apple.`, plus names such as `GeoServices`, `CloudKit` and `Google`) are always skipped. Folders under 1 MB aren't shown.

## Limits

This is a guess, and it can be wrong both ways:

- **It can flag something you still use.** For example, a tool that keeps its app somewhere unusual, or a company-managed browser. Add its name to the keep file:

  ```sh
  echo PAB >> ~/.config/maclean/keep
  ```

- **It can miss real leftovers** whose name happens to look like something installed.

That's why leftovers are never deleted. They're moved to the Trash with a timestamp in their name. If something breaks, drag the folder back to its original place in `~/Library`.

## Protected folders

macOS protects app containers in `~/Library/Containers`. Moving one can fail with "Operation not permitted". If that happens, either:

- Delete it in Finder, or
- Give your terminal app Full Disk Access (System Settings → Privacy & Security → Full Disk Access) and run `maclean` again.
