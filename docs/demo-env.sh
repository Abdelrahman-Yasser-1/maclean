# Sourced by the VHS demo shell. Fixtures keep personal data out of recordings.
MACLEAN_DEMO_ROOT=$(mktemp -d -t maclean-demo) || return 1
MACLEAN_DEMO_ROOT=$(cd "$MACLEAN_DEMO_ROOT" && pwd -P) || return 1
export HOME="$MACLEAN_DEMO_ROOT/home"
export XDG_CONFIG_HOME="$HOME/.config"
export XDG_CACHE_HOME="$HOME/.cache"
export PATH="$PWD:$PATH"
export MACLEAN_DEMO=1
export LC_ALL=en_US.UTF-8
unset NO_COLOR HISTFILE
mkdir -p "$HOME/Projects"
for project in web-dashboard mobile-app; do
  mkdir -p "$HOME/Projects/$project/node_modules/example"
  printf '{"name":"%s","packageManager":"npm@10"}\n' "$project" > "$HOME/Projects/$project/package.json"
  printf '{}\n' > "$HOME/Projects/$project/package-lock.json"
  mkfile 2m "$HOME/Projects/$project/node_modules/example/data.bin"
done
maclean_demo_cleanup() {
  if [ -n "$MACLEAN_DEMO_ROOT" ] && [ -d "$MACLEAN_DEMO_ROOT/home" ]; then
    rm -rf -- "$MACLEAN_DEMO_ROOT"
  fi
}
trap maclean_demo_cleanup EXIT
