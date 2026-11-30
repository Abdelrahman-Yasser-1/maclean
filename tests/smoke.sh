#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Smoke tests for maclean. They run against a throwaway HOME, so nothing on
# your Mac is touched.   Usage: zsh tests/smoke.sh
emulate -R zsh
setopt pipe_fail

ROOT=${0:A:h:h}
BIN=$ROOT/maclean
FAKE=$(mktemp -d -t maclean-test)
trap 'rm -rf "$FAKE"' EXIT
export HOME=$FAKE NO_COLOR=1
unset XDG_CONFIG_HOME

pass=0 fail=0
ok()   { print "  ✓ $1"; (( pass++ )); }
bad()  { print "  ✗ $1"; (( fail++ )); }
check() { local name=$1; shift; if "$@" >/dev/null 2>&1; then ok "$name"; else bad "$name"; fi; }
mkfile2m() { mkdir -p "${1:h}"; dd if=/dev/zero of="$1" bs=1024 count=2048 2>/dev/null; }

# fake data
mkfile2m "$HOME/Library/Developer/Xcode/DerivedData/App-abc/build.o"
mkfile2m "$HOME/Library/Caches/Yarn/v6/pkg.tgz"
mkfile2m "$HOME/Library/Application Support/zz-retired-widget-9x/data.db"

print "maclean smoke tests"
check "syntax"                       zsh -n "$BIN"
check "version"                      zsh -c "'$BIN' version | grep -q '^maclean [0-9]'"
check "help"                         zsh -c "'$BIN' help | grep -q 'Usage'"
check "list shows derived"           zsh -c "'$BIN' list | grep -q derived"
check "scan --json is valid JSON"    zsh -c "'$BIN' scan --json | python3 -I -m json.tool"
check "scan --json finds DerivedData" zsh -c "'$BIN' scan --json | grep -q '\"id\":\"derived\"'"
check "unknown target fails"         zsh -c "! '$BIN' clean no-such-target"
check "unknown option fails"         zsh -c "! '$BIN' --bogus"

"$BIN" clean derived -n >/dev/null 2>&1
check "dry run keeps files"          test -f "$HOME/Library/Developer/Xcode/DerivedData/App-abc/build.o"

"$BIN" clean derived yarn -y >/dev/null 2>&1
check "clean empties DerivedData"    test ! -e "$HOME/Library/Developer/Xcode/DerivedData/App-abc"
check "clean keeps the folder"       test -d "$HOME/Library/Developer/Xcode/DerivedData"
check "clean empties Yarn cache"     test ! -e "$HOME/Library/Caches/Yarn/v6"
check "history records the clean"    grep -q derived "$HOME/.config/maclean/history.log"

check "leftovers finds unknown app"  zsh -c "'$BIN' leftovers | grep -q zz-retired-widget-9x"
mkdir -p "$HOME/.config/maclean"; print "zz-retired-widget-9x" >> "$HOME/.config/maclean/keep"
check "keep file hides it"           zsh -c "! '$BIN' leftovers | grep -q zz-retired-widget-9x"

mkdir -p "$HOME/.config/maclean"
cat > "$HOME/.config/maclean/targets.zsh" <<'EOF'
target "My stuff" my-tmp "My temp folder" "$HOME/my-tmp" 'rm -rf "$HOME/my-tmp/"*'
EOF
mkfile2m "$HOME/my-tmp/junk.bin"
check "custom target is listed"      zsh -c "'$BIN' list | grep -q my-tmp"
"$BIN" clean my-tmp -y >/dev/null 2>&1
check "custom target cleans"         test ! -e "$HOME/my-tmp/junk.bin"

# ---- profiles
check "profiles are listed"          zsh -c "'$BIN' profiles | grep -q android"
check "unknown profile fails"        zsh -c "! '$BIN' clean -p no-such-profile"
check "profile dry run works"        zsh -c "'$BIN' clean -p web -n"
check "bad --older-than fails"       zsh -c "! '$BIN' scan -o abc"

# ---- age-based DerivedData: only the old project goes
DD=$HOME/Library/Developer/Xcode/DerivedData
mkfile2m "$DD/OldApp-aaa/info.plist"; mkfile2m "$DD/NewApp-bbb/info.plist"
touch -t 202001010000 "$DD/OldApp-aaa/info.plist" "$DD/OldApp-aaa"
"$BIN" clean derived-old -y -f >/dev/null 2>&1
check "derived-old removes old project" test ! -e "$DD/OldApp-aaa"
check "derived-old keeps recent project" test -d "$DD/NewApp-bbb"

# ---- size cache: second scan reuses sizes until --fresh
mkfile2m "$HOME/Library/Caches/Yarn/a.bin"
k1=$("$BIN" scan --json -f | python3 -I -c 'import json,sys; print([t["kb"] for t in json.load(sys.stdin)["targets"] if t["id"]=="yarn"][0])')
mkfile2m "$HOME/Library/Caches/Yarn/b.bin"
k2=$("$BIN" scan --json | python3 -I -c 'import json,sys; print([t["kb"] for t in json.load(sys.stdin)["targets"] if t["id"]=="yarn"][0])')
k3=$("$BIN" scan --json -f | python3 -I -c 'import json,sys; print([t["kb"] for t in json.load(sys.stdin)["targets"] if t["id"]=="yarn"][0])')
check "scan reuses cached sizes"     test "$k1" = "$k2"
check "--fresh measures again"       test "$k3" -gt "$k2"

# ---- Android SDK
export ANDROID_HOME=$HOME/sdk
mkfile2m "$ANDROID_HOME/build-tools/34.0.0/aapt"; mkfile2m "$ANDROID_HOME/build-tools/35.0.0/aapt"
mkfile2m "$ANDROID_HOME/system-images/android-35/google_apis/arm64-v8a/system.img"
mkfile2m "$ANDROID_HOME/system-images/android-36/google_apis/arm64-v8a/system.img"
mkdir -p "$HOME/.android/avd/Pixel.avd"
print "image.sysdir.1=system-images/android-36/google_apis/arm64-v8a/" > "$HOME/.android/avd/Pixel.avd/config.ini"
check "unused system image is found" zsh -c "'$BIN' scan --json -f | grep -q '\"id\":\"android-images\"'"
"$BIN" clean android-build-tools-old android-images -y >/dev/null 2>&1
check "old build-tools removed"      test ! -e "$ANDROID_HOME/build-tools/34.0.0"
check "newest build-tools kept"      test -d "$ANDROID_HOME/build-tools/35.0.0"
check "unused system image removed"  test ! -e "$ANDROID_HOME/system-images/android-35"
check "used system image kept"       test -d "$ANDROID_HOME/system-images/android-36/google_apis/arm64-v8a"
unset ANDROID_HOME

# ---- schedule (writes the LaunchAgent file but does not load it)
export MACLEAN_NO_LAUNCHCTL=1
PL=$HOME/Library/LaunchAgents/io.github.abdelrahman-yasser-1.maclean.plist
"$BIN" schedule weekly >/dev/null 2>&1
check "schedule writes a valid plist" plutil -lint "$PL"
check "schedule uses light profile"  grep -q '<string>light</string>' "$PL"
check "schedule status"              zsh -c "'$BIN' schedule status | grep -q Monday"
"$BIN" schedule off >/dev/null 2>&1
check "schedule off removes it"      test ! -e "$PL"
unset MACLEAN_NO_LAUNCHCTL

# ---- doctor and demo mode
check "doctor runs"                  zsh -c "'$BIN' doctor | grep -q DISK"
check "demo mode shows runtimes"     zsh -c "MACLEAN_DEMO=1 '$BIN' scan --json | grep -q runtime-ios-18.0"

# ---- update (needs network; set MACLEAN_TEST_NETWORK=1)
if [[ -n $MACLEAN_TEST_NETWORK ]]; then
  check "update --check reaches GitHub" zsh -c "'$BIN' update --check"
  # With the GitHub API unavailable (rate limit), git's tag list still answers.
  mkdir -p "$FAKE/nocurl" && printf '#!/bin/sh\nexit 22\n' > "$FAKE/nocurl/curl" && chmod +x "$FAKE/nocurl/curl"
  check "update --check works without the GitHub API" zsh -c "PATH='$FAKE/nocurl':\$PATH '$BIN' update --check | grep -qE 'up to date|is available'"
fi

print "\n$pass passed, $fail failed"
(( fail == 0 ))
