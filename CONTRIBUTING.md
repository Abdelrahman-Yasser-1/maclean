# Contributing

Thanks for helping. `maclean` is one zsh script, so most changes are small.

## Setup

```sh
git clone https://github.com/Abdelrahman-Yasser-1/maclean.git
cd maclean
./maclean scan          # run it straight from the clone
zsh tests/smoke.sh      # tests use a throwaway HOME, never your files
```

Set `MACLEAN_TEST_NETWORK=1` to also test `maclean update` against GitHub.

## Adding a target

1. Add a `target` line to `define_targets` in `maclean`. The fields are described in [docs/extending.md](docs/extending.md).
2. Prefer the tool's own clean command (`npm cache clean`, `brew cleanup`) over `rm -rf`, and pass the tool's name as the required tool so the target hides when it isn't installed.
3. If cleaning removes anything a person would miss (devices, app data, downloads that take a long time), add the ID to `CAREFUL`.
4. Add a size for it to `DEMO_KB` so it shows in demo mode.
5. Document it in [docs/targets.md](docs/targets.md), and add a test in `tests/smoke.sh` if you can.

## Style

- zsh only, no other dependencies. `/usr/bin/python3` is used only to read `simctl` JSON, and targets that need it hide when it's missing.
- Never touch anything outside the user's home folder, and never need `sudo`.
- Messages tell the user what happened and what to do next, in plain words.
- Run `zsh -n maclean` and the tests before opening a pull request.

## Demo GIF

`docs/demo.gif` is recorded with [vhs](https://github.com/charmbracelet/vhs) in demo mode, so it shows made-up sizes, not your own files:

```sh
brew install vhs
vhs docs/demo.tape
```

## Releases

See [docs/releasing.md](docs/releasing.md).
