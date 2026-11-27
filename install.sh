#!/bin/zsh
# Install maclean.
#   From a clone:   ./install.sh            (or ./install.sh --uninstall)
#   From the web:   curl -fsSL https://raw.githubusercontent.com/Abdelrahman-Yasser-1/maclean/main/install.sh | zsh
# Set PREFIX to install somewhere other than ~/.local/bin.
emulate -R zsh
setopt err_exit pipe_fail

REPO=Abdelrahman-Yasser-1/maclean
BRANCH=${MACLEAN_BRANCH:-main}
PREFIX=${PREFIX:-$HOME/.local/bin}
MANDIR=${MANDIR:-$HOME/.local/share/man/man1}
DEST=$PREFIX/maclean

[[ $OSTYPE == darwin* ]] || { print -u2 "maclean only works on macOS."; exit 1; }

if [[ ${1:-} == --uninstall ]]; then
  rm -f "$DEST" "$MANDIR/maclean.1"
  print "Removed $DEST"
  print "Your settings in ~/.config/maclean were kept. Delete that folder to remove them too."
  exit 0
fi

mkdir -p "$PREFIX" "$MANDIR"
SRC=${0:A:h}
if [[ -f $SRC/maclean && -f $SRC/docs/maclean.1 ]]; then
  cp "$SRC/maclean" "$DEST"
  cp "$SRC/docs/maclean.1" "$MANDIR/maclean.1"
else
  base=https://raw.githubusercontent.com/$REPO/$BRANCH
  curl -fsSL "$base/maclean" -o "$DEST"
  curl -fsSL "$base/docs/maclean.1" -o "$MANDIR/maclean.1" || true
fi
chmod +x "$DEST"
print "Installed $("$DEST" version) to $DEST"

if [[ ":$PATH:" != *":$PREFIX:"* ]]; then
  print "\n$PREFIX is not on your PATH. Add it with:"
  print "  echo 'export PATH=\"$PREFIX:\$PATH\"' >> ~/.zshrc && source ~/.zshrc"
fi
print "Run 'maclean' to start, or 'maclean help' for all commands."
