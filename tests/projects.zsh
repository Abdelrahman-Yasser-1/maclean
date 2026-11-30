#!/bin/zsh
source "${0:A:h}/sandbox.zsh"  # stand-ins for tools that act on the whole Mac
# Native macOS fixtures. No package runtime required.
emulate -R zsh
setopt extended_glob null_glob pipe_fail
root=${0:A:h:h}
fixture=$(mktemp -d /tmp/maclean-projects.XXXXXX) || exit 1
fixture=${fixture:A}
trap 'rm -rf -- "$fixture"' EXIT
export HOME=$fixture/home
mkdir -p "$HOME"
set -- help
source <(sed '/^# ---* main --/,$d' "$root/maclean")
fail() { print -u2 -- "FAIL: $*"; exit 1; }
(( $+functions[projects_scan] )) || fail 'projects_scan interface missing'
PROJECT_SCAN_ROOTS=("$fixture/root") PROJECT_PROTECTED_PATHS=()
PROJECT_SCAN_MAX_DEPTH=6 PROJECT_INACTIVE_DAYS=60
PROOT_OPT= PPATH_OPT= PTYPE_OPT=node AGE_OPT= JSON=0
mkdir -p "$fixture/root/one/node_modules/nested/node_modules" "$fixture/root/meta" "$fixture/root/orphan/node_modules" "$fixture/root/mono/packages/member/node_modules"
print -r -- '{"name":"one","packageManager":"npm@10"}' > "$fixture/root/one/package.json"
print -r -- '{"name":"metadata-only"}' > "$fixture/root/meta/package.json"
print -r -- '{"name":"mono","workspaces":["packages/*"]}' > "$fixture/root/mono/package.json"
print -r -- '{"name":"member"}' > "$fixture/root/mono/packages/member/package.json"
print -r -- '{}' > "$fixture/root/one/package-lock.json"
ln -s "$fixture/root/one" "$fixture/root/link"
projects_scan || fail scan
(( $#P_PATH == 5 )) || fail "expected five projects, got $#P_PATH"
i=${P_PATH[(Ie)$fixture/root/one]}
(( i )) || fail 'normal project missing'
[[ $P_MANAGER[i] == npm && $P_DEP[i] == "$fixture/root/one/node_modules" ]] || fail 'npm/dependency metadata'
[[ -n $P_IDENTITY[i] ]] || fail 'dependency identity missing'
i=${P_PATH[(Ie)$fixture/root/meta]}
[[ $P_NAME[i] == metadata-only && -z $P_DEP[i] && $P_ELIGIBLE[i] == 0 ]] || fail 'missing dependencies retained'
i=${P_PATH[(Ie)$fixture/root/orphan]}
[[ $P_ELIGIBLE[i] == 0 ]] || fail 'orphan must block'
i=${P_PATH[(Ie)$fixture/root/mono/packages/member]}
[[ $P_WORKSPACE[i] == member && $P_ELIGIBLE[i] == 0 ]] || fail 'workspace member must block'
JSON=1
projects_output > "$fixture/output.json"
plutil -convert json -o /dev/null "$fixture/output.json" || fail 'invalid JSON output'
PPATH_OPT="$fixture/root/one"
projects_scan || fail 'exact path scan'
(( $#P_PATH == 1 )) || fail 'exact path selection'
i=1
mv "$fixture/root/one/node_modules" "$fixture/root/one/original"
mkdir "$fixture/root/one/node_modules"
projects_validate 1 && fail 'replacement directory accepted'
# A controlled process boundary is necessary: sandboxed ps is denied here.
# Discovery, metadata, timestamps, stat, Git, JSON and filesystem remain real.
ps() { print "101 $UID S"; }  # pid uid stat, as ps -axo pid=,uid=,stat=
lsof() { print -rn -- $'p101\0\nfcwd\0n'"${process_cwd:-/}"$'\0\n'; }
PPATH_OPT="$fixture/root/one" AGE_OPT= PROJECT_SCAN_MAX_DEPTH=6
find "$fixture/root/one" -exec touch -t 202001010000 {} +
projects_scan || fail 'stale scan'
[[ $P_ELIGIBLE[1] == 1 ]] || fail "stale candidate blocked: $P_REASON[1]"
projects_validate 1 || fail 'stale candidate validation'
mv "$fixture/root" "$fixture/previous-root"
mkdir "$fixture/root"
mv "$fixture/previous-root/one" "$fixture/root/one"
projects_validate 1 && fail 'replacement scan root accepted'
mv "$fixture/root/one" "$fixture/previous-root/one"
rmdir "$fixture/root"
mv "$fixture/previous-root" "$fixture/root"
PROJECT_PROTECTED_PATHS=("$fixture/root/one/local-child")
projects_scan || fail 'protected scan'
[[ $P_PROTECTED[1] == yes && $P_ELIGIBLE[1] == 0 ]] || fail 'protected descendants'
PROJECT_PROTECTED_PATHS=()
process_cwd="$fixture/root/one/node_modules"
projects_scan || fail 'active scan'
[[ $P_PROCESS[1] == active && $P_ELIGIBLE[1] == 0 ]] || fail 'active cwd'
process_cwd=/
print invalid > "$fixture/root/one/package-lock.json"
touch -t 202001010000 "$fixture/root/one/package-lock.json"
projects_scan || fail 'malformed lock scan'
[[ $P_ELIGIBLE[1] == 0 ]] || fail 'invalid lockfile accepted'
print '{}' > "$fixture/root/one/package-lock.json"
touch -t 202001010000 "$fixture/root/one/package-lock.json"
ln -s "$fixture/root/one" "$fixture/protected-alias"
PROJECT_PROTECTED_PATHS=("$fixture/protected-alias")
projects_scan || fail 'protection alias scan'
[[ $P_ELIGIBLE[1] == 0 ]] || fail 'symlink protection alias accepted'
ln -s / "$fixture/root-alias"
PROJECT_PROTECTED_PATHS=("$fixture/root-alias")
projects_scan || fail 'protected filesystem-root alias scan'
[[ $P_PROTECTED[1] == yes && $P_ELIGIBLE[1] == 0 ]] || fail 'protected filesystem-root alias bypass'
PROJECT_PROTECTED_PATHS=()
PROJECT_SCAN_MAX_DEPTH=0 PPATH_OPT=
projects_scan || fail 'depth zero scan'
(( $#P_PATH == 0 )) || fail 'max depth ignored'
PPATH_OPT="$fixture/root/one" PROJECT_SCAN_MAX_DEPTH=6
JSON=1
projects_json_string $'a"b\\c\n\t\001'
print -r -- "{\"value\":$REPLY}" > "$fixture/escaped.json"
plutil -convert json -o /dev/null "$fixture/escaped.json" || fail 'JSON controls escaping'
PROJECT_SCAN_MAX_DEPTH=6 PPATH_OPT="$fixture/root/one"
# A shared store must never become a target even as an explicit scan root.
mkdir -p "$fixture/store/.pnpm-store/node_modules"
print '{"name":"store"}' > "$fixture/store/.pnpm-store/package.json"
print '{}' > "$fixture/store/.pnpm-store/package-lock.json"
touch -t 202001010000 "$fixture/store/.pnpm-store/"*.json
PROOT_OPT="$fixture/store/.pnpm-store" PPATH_OPT=
projects_scan || fail 'explicit shared-store scan'
[[ $P_ELIGIBLE[1] == 0 ]] || fail 'shared store eligible'
PROOT_OPT= PPATH_OPT="$fixture/root/one"
# Broken source links and shared hardlinks must not establish safe ownership.
projects_scan || fail 'source-link baseline'
ln -s "$fixture/outside-source" "$fixture/root/one/shared-source"
projects_scan || fail 'source-link scan'
[[ $P_ELIGIBLE[1] == 0 ]] || fail 'source symlink uncertainty ignored'
rm "$fixture/root/one/shared-source"
print 'shared dependency' > "$fixture/root/one/node_modules/shared"
ln "$fixture/root/one/node_modules/shared" "$fixture/shared-store-file"
projects_scan || fail 'hardlink scan'
[[ $P_ELIGIBLE[1] == 0 ]] || fail 'shared dependency hardlink eligible'
rm "$fixture/root/one/node_modules/shared" "$fixture/shared-store-file"
# Git dirtiness and checkout metadata remain blockers despite old source mtimes.
git -C "$fixture/root/one" init -q || fail 'git init'
git -C "$fixture/root/one" add package.json package-lock.json
GIT_AUTHOR_DATE='2020-01-01T00:00:00Z' GIT_COMMITTER_DATE='2020-01-01T00:00:00Z' git -C "$fixture/root/one" -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm fixture || fail commit
projects_scan || fail 'Git recent scan'
[[ $P_GIT[1] == clean && $P_ELIGIBLE[1] == 0 ]] || fail 'recent Git evidence ignored'
print 'changed' >> "$fixture/root/one/package.json"
projects_scan || fail 'dirty scan'
[[ $P_GIT[1] == dirty && $P_ELIGIBLE[1] == 0 ]] || fail 'Git dirtiness ignored'
# Even clean tracked dependencies are source-controlled data, never disposable.
git -C "$fixture/root/one" checkout -- package.json
print 'tracked dependency' > "$fixture/root/one/node_modules/tracked.js"
git -C "$fixture/root/one" add node_modules/tracked.js
GIT_AUTHOR_DATE='2020-01-01T00:00:00Z' GIT_COMMITTER_DATE='2020-01-01T00:00:00Z' git -C "$fixture/root/one" -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm tracked || fail 'tracked commit'
find "$fixture/root/one" -exec touch -t 202001010000 {} +
projects_scan || fail 'tracked dependencies scan'
[[ $P_GIT[1] == clean && $P_ELIGIBLE[1] == 0 ]] || fail 'tracked dependencies eligible'
# Unknown process snapshots must never be eligible.
ps() { return 1; }
projects_scan 2>/dev/null || fail 'unknown process scan'
[[ $P_PROCESS[1] == unknown && $P_ELIGIBLE[1] == 0 ]] || fail 'unknown process eligible'
# Every supported manager is identified without invoking its runtime.
PROOT_OPT="$fixture/managers" PPATH_OPT=
mkdir -p "$PROOT_OPT"
for manager in npm yarn pnpm bun; do
  mkdir -p "$PROOT_OPT/$manager/node_modules"
  print -r -- "{\"name\":\"$manager\",\"packageManager\":\"$manager@1\"}" > "$PROOT_OPT/$manager/package.json"
  case $manager in
    npm) print '{}' > "$PROOT_OPT/$manager/package-lock.json" ;;
    yarn) print '# yarn lock' > "$PROOT_OPT/$manager/yarn.lock" ;;
    pnpm) print 'lockfileVersion: 9' > "$PROOT_OPT/$manager/pnpm-lock.yaml" ;;
    bun) print '{}' > "$PROOT_OPT/$manager/bun.lock" ;;
  esac
done
projects_scan 2>/dev/null || fail 'manager discovery'
for manager in npm yarn pnpm bun; do
  i=${P_PATH[(Ie)$PROOT_OPT/$manager]}
  [[ $i != 0 && $P_MANAGER[i] == $manager ]] || fail "$manager not identified"
done
PROJECT_SCAN_MAX_DEPTH=invalid
projects_scan 2>/dev/null && fail 'invalid depth accepted'
print 'projects fixtures passed'
