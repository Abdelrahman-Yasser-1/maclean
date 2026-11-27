#!/bin/zsh
# Point the Homebrew formula at a released tag.
#   Usage: packaging/homebrew/update-formula.sh 1.0.1
# Run it after the v<version> tag is pushed to GitHub.
emulate -R zsh
setopt err_exit pipe_fail

v=${1:?Usage: update-formula.sh VERSION (e.g. 1.0.1)}
v=${v#v}
formula=${0:A:h}/maclean.rb
url=https://github.com/Abdelrahman-Yasser-1/maclean/archive/refs/tags/v$v.tar.gz

print "Downloading $url"
sha=$(curl -fsSL "$url" | shasum -a 256 | awk '{print $1}')
[[ ${#sha} == 64 ]] || { print -u2 "Could not download the archive. Is the tag v$v pushed?"; exit 1; }

sed -i '' -E \
  -e "s|^  url \".*\"|  url \"$url\"|" \
  -e "s|^  sha256 \".*\"|  sha256 \"$sha\"|" \
  "$formula"
print "Updated $formula"
print "  version $v"
print "  sha256  $sha"
