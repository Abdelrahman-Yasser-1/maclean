# Source first in every zsh/sh test: harmless stand-ins for tools that act on the
# whole Mac come before the system directories (see tests/sandbox.py).
typeset -g MACLEAN_SANDBOX_BIN=${${(%):-%x}:A:h}/sandbox-bin
path=(${path:#$MACLEAN_SANDBOX_BIN})
() {
  local i
  for (( i=1; i<=$#path; i++ )); do
    [[ ${path[i]} == (/usr/bin|/bin|/usr/sbin|/sbin|/usr/local/bin|/opt/homebrew/bin|/opt/homebrew/sbin|/usr/local/sbin) ]] && break
  done
  path[i,i-1]=($MACLEAN_SANDBOX_BIN)
}
export PATH
