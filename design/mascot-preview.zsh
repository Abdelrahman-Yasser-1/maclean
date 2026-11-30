#!/bin/zsh
# Phase 1 only. No maclean integration. All animation assets are generated once
# into pixel bitmaps + paired semantic color maps; render_frame knows no geometry.
emulate -R zsh
# Width checks require a Unicode locale; use the macOS/POSIX UTF-8 locale if
# launched from a C/POSIX environment. Do not change the caller's environment.
[[ ${LC_ALL:-${LC_CTYPE:-$LANG}} != *[Uu][Tt][Ff]* ]] && export LC_ALL=en_US.UTF-8
setopt extendedglob no_sh_word_split
zmodload zsh/datetime || exit 1
zmodload zsh/mathfunc || exit 1
zmodload zsh/zselect || exit 1

usage() {
  print -r -- 'Usage: zsh design/mascot-preview.zsh [options]
  --concept A|B|C|all          Default: all
  --state idle|scanning|cleaning|all  Default: idle
  --size showcase|large|compact|inline|all    Default: large
  --theme light|dark|auto      Default: auto (COLORFGBG, else dark)
  --color truecolor|256|16|mono      Default: detect terminal
  --mono                      Same as --color mono
  --ascii                     ASCII M, face and broom fallback
  --fps N                     Positive rate, at most 60 (default 10)
  --seconds N                 Positive duration; default until q / Ctrl-C
  --frames                    Labeled static dump of every selected frame
  --check                     Validate ALL concepts, sizes, states; then exit
  --help                      Show this help
NO_COLOR overrides --color. Redirected output defaults to --frames.
Keys: ←/→ state, ↑/↓ size, a/b/c or 1/2/3 concept, t theme, m color,
space pause, q quit. Animation uses the existing terminal background; --theme chooses ink contrast.'
}
fail() { print -ru2 -- "mascot-preview: $*"; exit 2; }
typeset concept=all state=idle size=large theme=auto color=auto
integer ascii=0 frames_mode=0 check_mode=0
float fps=10 seconds=0
while (( $# )); do
  case $1 in
    --concept|--state|--size|--theme|--color|--fps|--seconds)
      (( $# >= 2 )) || fail "missing value for $1"
      opt=$1 value=$2
      case $opt in
        --concept) concept=$value;; --state) state=$value;;
        --size) size=$value;; --theme) theme=$value;; --color) color=$value;;
        --fps|--seconds)
          [[ $value == <-> || $value == <->.<-> ]] || fail "$opt needs a positive number"
          (( value > 0 )) || fail "$opt needs a positive number"
          if [[ $opt == --fps ]]; then
            (( value <= 60 )) || fail '--fps must be at most 60'
            fps=$value
          else
            seconds=$value
          fi;;
      esac
      shift 2;;
    --ascii) ascii=1; shift;; --mono) color=mono; shift;;
    --frames) frames_mode=1; shift;; --check) check_mode=1; shift;;
    --help|-h) usage; exit 0;; *) fail "unknown option: $1";;
  esac
done
[[ $concept == (A|B|C|all) ]] || fail 'invalid concept'
[[ $state == (idle|scanning|cleaning|all) ]] || fail 'invalid state'
[[ $size == (showcase|large|compact|inline|all) ]] || fail 'invalid size'
[[ $theme == (light|dark|auto) ]] || fail 'invalid theme'
[[ $color == (auto|truecolor|256|16|mono) ]] || fail 'invalid color'
if [[ $theme == auto ]]; then
  bg=${COLORFGBG##*;}
  theme=dark
  [[ $bg == (7|15) ]] && theme=light
fi
# zsh/terminfo queries the same capability as `tput colors`, without a child.
if [[ $color == auto ]]; then
  color=16
  if [[ $COLORTERM == (truecolor|24bit) ]]; then
    color=truecolor
  elif zmodload zsh/terminfo 2>/dev/null && (( ${terminfo[colors]:-0} >= 256 )); then
    color=256
  fi
fi
[[ -n ${NO_COLOR+x} ]] && color=mono

# Pixel roles: o border, b mint body, t teal shadow, l highlight,
# k dark teal eyes/brows, w white sclera, q eye glint, m smile,
# h handle, r/s/v three bristle shades, d/f/g fading dust, . transparent.
# Each cell has TWO independent colors. Never discard the lower pixel.
typeset -A fg bgink
local_palette() {
  local -a roles=(o b t l k w q m h r d f g s v)
  local -a rgb indexed basic
  if [[ $theme == dark ]]; then
    rgb=('65;143;137' '183;229;205' '92;178;164' '222;245;224'
      '9;55;60' '241;248;232' '255;255;255' '9;55;60'
      '158;145;123' '220;213;183' '255;255;255' '150;150;150' '65;65;65' '180;158;110' '246;231;179')
    indexed=(66 152 73 194 23 230 231 23 138 187 231 245 238 137 223)
    basic=(36 92 36 97 30 97 97 30 33 37 97 37 90 33 97)
  else
    rgb=('27;103;99' '154;209;184' '60;143;131' '212;235;211'
      '9;55;60' '249;252;241' '255;255;255' '9;55;60'
      '99;84;68' '119;112;89' '49;90;85' '107;133;124' '185;195;190' '95;79;45' '163;145;94')
    indexed=(23 115 66 194 23 230 231 23 59 101 23 66 250 58 137)
    basic=(36 32 36 37 30 97 97 30 33 30 30 36 37 33 33)
  fi
  integer i
  for i in {1..15}; do
    case $color in
      truecolor) fg[$roles[i]]=$'\e[38;2;'$rgb[i]m; bgink[$roles[i]]=$'\e[48;2;'$rgb[i]m;;
      256) fg[$roles[i]]=$'\e[38;5;'$indexed[i]m; bgink[$roles[i]]=$'\e[48;5;'$indexed[i]m;;
      16)
        fg[$roles[i]]=$'\e['$basic[i]m
        bgink[$roles[i]]=$'\e['$((basic[i]+10))m;;
      mono) fg[$roles[i]]=''; bgink[$roles[i]]='';;
    esac
  done
  fg[.]=$'\e[39m' bgink[.]=$'\e[49m'
}
local_palette
typeset reset=''
[[ $color != mono ]] && reset=$'\e[0m'

typeset -A widths=(showcase 40 large 26 compact 14 inline 6)
typeset -A heights=(showcase 16 large 10 compact 5 inline 2)
typeset -A art topmaps bottommaps rasters
# Rounded contours are authored as horizontal pixel spans. The two separate
# lobes join only below the rounded valley; lower spans taper back inward.
typeset -a showcase_spans=(
 '8:11,24:27' '6:13,22:29' '5:14,21:30' '4:15,20:31'
 '4:16,19:31' '3:17,18:32' '3:32' '2:33' '2:33' '2:33'
 '2:33' '2:33' '3:32' '3:32' '3:32' '4:31' '4:31' '5:30'
 '6:29' '6:29' '8:27')
typeset -a large_spans=(
 '5:7,16:18' '4:8,15:19' '3:9,14:20' '2:10,13:21'
 '2:11,12:21' '1:22' '1:22' '1:22' '2:21' '2:21'
 '3:20' '4:19' '6:17')
typeset -a compact_bitmap=(
 '...t......t...' '....o....o....' '...bbb..bbb...'
 '..bbbbbbbbbb..' '.bbbbbbbbbbbb.' '.bbbbbbbbbbbb.'
 '.bbbbbbbbbbbb.' '..bbbbbbbbbb..' '...bbbbbbbb...' '....b....b....')
typeset -A pixels base
typeset -a lines tops bottoms bitmap
typeset -a gaze=(-1 -1 0 1 1 1 0 -1) sweep=(0 1 2 3 3 2 1 0)
integer W H PW PH
put() {
  integer x=$1 y=$2
  (( x>=0 && x<PW && y>=0 && y<PH )) || fail "pixel outside canvas: $x,$y ($PW x $PH)"
  pixels[$x,$y]=$3
}
stroke() {
  integer x1=$1 y1=$2 x2=$3 y2=$4 steps j x y
  local role=$5
  (( steps=(abs(x2-x1)>abs(y2-y1) ? abs(x2-x1) : abs(y2-y1)) ))
  for ((j=0; j<=steps; j++)); do
    if (( steps )); then
      (( x=x1+(x2-x1)*j/steps, y=y1+(y2-y1)*j/steps ))
    else x=$x1 y=$y1
    fi
    put $x $y $role
  done
}
# Small ellipse for bulbs, hands and feet: rounded endpoints, no square pads.
oval() {
  integer cx=$1 cy=$2 rx=$3 ry=$4 x y
  for ((y=cy-ry; y<=cy+ry; y++)); do
    for ((x=cx-rx; x<=cx+rx; x++)); do
      (( (x-cx)**2*ry**2+(y-cy)**2*rx**2 <= rx**2*ry**2 )) && put $x $y $5
    done
  done
}
stamp() {
  integer left=$1 top=$2 x y=0
  local row
  shift 2
  for row in "$@"; do
    for ((x=1; x<=${#row}; x++)); do
      [[ $row[x] != . ]] && put $((left+x-1)) $((top+y)) $row[x]
    done
    (( y++ ))
  done
}
make_base() {
  local c=$1 sz=$2 span part role key
  local -a spans sections
  integer x y start end offset inset edge
  W=$widths[$sz] H=$heights[$sz] PW=$W PH=$((H*2))
  pixels=()
  if [[ $sz == inline ]]; then
    # Broad humps above the eye row keep the cheeks from reading as arms.
    bitmap=('.t..t.' 'bb..bb' 'bkbbkb' '.ttbb.')
    [[ $c == B ]] && bitmap=('.o..o.' 'ob..bo' 'bkbbkb' '.obbo.')
    [[ $c == C ]] && bitmap=('.b..b.' 'bb..bb' 'bkbbkb' '.bbbb.')
  elif [[ $sz == compact ]]; then
    bitmap=("${compact_bitmap[@]}")
  else
    if [[ $sz == showcase ]]; then spans=("${showcase_spans[@]}"); offset=6
    else spans=("${large_spans[@]}"); offset=4
    fi
    for ((y=0; y<${#spans}; y++)); do
      sections=("${(@s:,:)spans[y+1]}")
      for part in $sections; do
        start=${part%:*} end=${part#*:}
        for ((x=start; x<=end; x++)); do put $x $((y+offset)) b; done
      done
    done
    # Nubs overlap the body, including the outlined interpretation.
    if [[ $sz == showcase ]]; then
      stamp 0 17 .bb. bbbb bbbb .bb.
      stamp 32 17 .bb. bbbb bbbb .bb.
      stamp 10 27 .bb. bbbb .bb.; stamp 22 27 .bb. bbbb .bb.
      stroke 11 6 10 4 o; stroke 10 4 8 2 o
      stroke 24 6 25 4 o; stroke 25 4 27 2 o
      oval 7 1 1 1 t; oval 28 1 1 1 t
      put 7 0 l; put 28 0 l
    else
      stamp 0 11 .b. bbb .b.; stamp 21 11 .b. bbb .b.
      stamp 6 17 .bb. bbbb .bb.; stamp 15 17 .bb. bbbb .bb.
      stroke 7 4 6 2 o; stroke 17 4 18 2 o
      oval 5 1 1 1 t; oval 19 1 1 1 t
      put 5 0 l; put 19 0 l
    fi
    # Freeze geometry before coloring, so edge tests never depend on iteration.
    base=("${(@kv)pixels}")
    for key in ${(k)base}; do
      [[ $base[$key] == b ]] || continue
      x=${key%,*} y=${key#*,}
      edge=0
      [[ ${base[$((x-1)),$y]:-.} == . || ${base[$((x+1)),$y]:-.} == . || ${base[$x,$((y+1))]:-.} == . || ${base[$x,$((y-1))]:-.} == . ]] && edge=1
      role=b
      if [[ $c == A ]]; then
        # Offset samples follow the actual curved boundary, not x/y slabs.
        [[ ${base[$((x+2)),$y]:-.} == . || ${base[$x,$((y+2))]:-.} == . ]] && role=t
        if (( y<offset+9 )); then
          [[ ${base[$((x-2)),$((y-2))]:-.} == . ]] && role=l
        fi
        (( edge )) && role=o
      elif [[ $c == B ]]; then
        (( edge )) && role=o
        [[ ${base[$((x-2)),$y]:-.} == . || ${base[$((x+2)),$y]:-.} == . || ${base[$x,$((y-2))]:-.} == . || ${base[$x,$((y+2))]:-.} == . ]] && role=o
      fi
      put $x $y $role
    done
    base=("${(@kv)pixels}")
    return
  fi
  for ((y=0; y<PH; y++)); do
    for ((x=0; x<PW; x++)); do
      role=${${bitmap[y+1]}[x+1]}
      if [[ $sz == compact && $role == b ]]; then
        [[ $c == A && ( $y -ge 8 || $x -eq 12 ) ]] && role=t
        [[ $c == A && $y -eq 3 && ( $x -eq 3 || $x -eq 8 ) ]] && role=l
        [[ $c == B && ( $x -eq 1 || $x -eq 12 || $y -eq 8 ) ]] && role=o
      fi
      [[ $role != . ]] && put $x $y $role
    done
  done
  base=("${(@kv)pixels}")
}
# Convert two vertical pixels to one half-block, keeping both role maps.
# Monochrome cuts dark facial pixels out of the silhouette for legibility.
pack() {
  local row topmap bottommap a b aa bb ch raster=''
  integer x y
  lines=() tops=() bottoms=()
  for ((y=0; y<PH; y+=2)); do
    row='' topmap='' bottommap=''
    for ((x=0; x<PW; x++)); do
      a=${pixels[$x,$y]:-.} b=${pixels[$x,$((y+1))]:-.}
      raster+=$a$b
      aa=$a bb=$b
      if [[ $color == mono ]]; then
        [[ $aa == (k|m) ]] && aa=.
        [[ $bb == (k|m) ]] && bb=.
      fi
      if [[ $aa == . && $bb == . ]]; then ch=' '
      elif [[ $aa == . ]]; then ch=▄
      elif [[ $bb == . ]]; then ch=▀
      elif [[ $aa == $bb || $color == mono ]]; then ch=█
      else ch=▀
      fi
      row+=$ch topmap+=$a bottommap+=$b
    done
    lines+=("$row") tops+=("$topmap") bottoms+=("$bottommap")
  done
  rasters[$frame_key]=$raster
}
# Eye sockets remain fixed; only irises move. The large round socket has
# two separate glints, with a clear body-colored gap below each eyebrow.
eye() {
  integer x=$1 y=$2 look=$3 blink=$4 big=$5 xx yy ix
  local -a socket
  if (( big )); then socket=('...www...' '.wwwwwww.' '.wwwwwww.' 'wwwwwwwww' 'wwwwwwwww' 'wwwwwwwww' '.wwwwwww.' '.wwwwwww.' '...www...')
  else socket=('..www..' '.wwwww.' 'wwwwwww' 'wwwwwww' 'wwwwwww' '.wwwww.' '..www..')
  fi
  if (( blink )); then
    integer mid=$((y+${#socket}/2))
    stroke $x $mid $((x+${#socket}-1)) $mid k
    put $x $((mid-1)) k; put $((x+${#socket}-1)) $((mid-1)) k
    return
  fi
  stamp $x $y "${socket[@]}"
  if (( big )); then
    (( ix=x+1+look ))
    stamp $ix $((y+1)) ..kkk.. .kkkkk. kkkkkkk kkkkkkk kkkkkkk .kkkkk. ..kkk..
    stamp $((ix+1)) $((y+2)) qq qq
    put $((ix+4)) $((y+5)) q
  else
    (( ix=x+1+look ))
    stamp $ix $((y+1)) .kkk. kkkkk kkkkk kkkkk .kkk.
    put $((ix+1)) $((y+2)) q; put $((ix+3)) $((y+4)) q
  fi
}
make_pose() {
  local c=$1 sz=$2 st=$3 role
  integer f=$4 x y blink=0 look=0 swing=0
  pixels=("${(@kv)base}")
  [[ $st == idle && $f -eq 7 ]] && blink=1
  [[ $st == scanning ]] && look=$gaze[f]
  [[ $st == cleaning ]] && swing=$sweep[f]
  if [[ $sz == inline ]]; then
    (( blink )) && { put 1 2 b; put 4 2 b; }
    [[ $st == scanning ]] && { put 1 2 b; put 4 2 b; put $((look>0 ? 2 : 1)) 2 k; put $((look>0 ? 4 : 3)) 2 k; }
    [[ $st == cleaning ]] && put $((swing+1)) 3 t
    pack; return
  fi
  if [[ $sz == showcase ]]; then
    stroke 8 11 10 10 k; put 11 10 k
    stroke 24 10 26 11 k; put 23 10 k
    eye 6 14 $look $blink 1; eye 21 14 $look $blink 1
    put 16 23 m; put 20 23 m; stroke 17 24 19 24 m
    # Breathing is a small shoulder rise; antennae and eye sockets stay fixed.
    [[ $st == idle && $f -ge 3 && $f -le 5 ]] && { put 1 16 b; put 33 16 t; }
  elif [[ $sz == large ]]; then
    stroke 5 6 7 6 k; stroke 16 6 18 6 k
    eye 3 9 $look $blink 0; eye 14 9 $look $blink 0
    put 10 15 m; put 13 15 m; stroke 11 16 12 16 m
    [[ $st == idle && $f -ge 3 && $f -le 5 ]] && { put 1 10 b; put 21 10 t; }
  else
    # Two 2x2 irises, five clear pixels apart. The upper-left white
    # highlight replaces one dark pixel; scanning shifts each square by 1 px.
    for x in 2 9; do
      if (( blink )); then stroke $x 5 $((x+2)) 5 k
      else
        integer ix=$((x+look))
        stamp $ix 4 qk kk
      fi
    done
    put 5 7 m; put 7 7 m; put 6 8 m
    [[ $st == idle && $f -ge 3 && $f -le 5 ]] && put 0 5 b
  fi
  if [[ $st == cleaning ]]; then
    if [[ $sz == showcase ]]; then
      # Handle pivots in the attached right hand; a six-pixel bristle fan.
      local -a tx=(30 32 34 36) ty=(26 27 26 25)
      integer tip=$tx[swing+1] tipy=$ty[swing+1] j age dx dy born origin originy
      stroke 33 16 34 19 h; stroke 34 19 $tip $tipy h
      put 33 19 b; put 34 19 b
      stroke $((tip-1)) $tipy $((tip+1)) $tipy o
      for j in {-2..3}; do
        role=r; (( j<0 )) && role=v; (( j>1 )) && role=s
        stroke $((tip+j/2)) $((tipy+1)) $((tip+j)) $((tipy+3)) $role
      done
      # Six staggered births leave the bristles, then move right/up and vanish.
      for j in {0..5}; do
        (( age=(f+j-1)%8, born=(f-age+7)%8+1, origin=tx[sweep[born]+1], originy=ty[sweep[born]+1] ))
        (( dx=origin+1+age/2+j%2, dx=(dx<PW ? dx : PW-1), dy=originy+2-age-j%2 ))
        role=d; (( age>=2 )) && role=f; (( age>=4 )) && role=g
        (( age<7 && dx<PW )) && put $dx $dy $role
      done
    elif [[ $sz == large ]]; then
      local -a tx=(18 19 21 22)
      integer tip=$tx[swing+1] j age dx dy born origin
      stroke 22 7 22 12 h; stroke 22 12 $tip 16 h; put 22 12 b
      stroke $((tip-1)) 16 $((tip+1)) 16 o
      for j in {-2..3}; do
        role=r; (( j<0 )) && role=v; (( j>1 )) && role=s
        stroke $((tip+j/2)) 17 $((tip+j)) 19 $role
      done
      for j in {0..4}; do
        (( age=(f+j-1)%8, born=(f-age+7)%8+1, origin=tx[sweep[born]+1] ))
        (( dx=origin+1+age/2+j%2, dy=18-age/2-j%3 ))
        role=d; (( age>=2 )) && role=f; (( age>=4 )) && role=g
        (( age<7 && dx<PW )) && put $dx $dy $role
      done
    else
      integer tip=$((11+swing/2))
      stroke 13 5 $tip 7 h
      stroke $((tip-1)) 8 $((tip+1)) 9 r
      role=d; (( f>4 )) && role=f
      put $((12+(f-1)/4)) $((7-(f-1)%3)) $role
    fi
  fi
  pack
}
make_ascii() {
  local sz=$1 st=$2
  integer f=$3
  local eyes='| |' dust=' ' handle='\'
  [[ $st == idle && $f -ge 7 ]] && eyes='- -'
  [[ $st == scanning && $gaze[f] -lt 0 ]] && eyes=': |'
  [[ $st == scanning && $gaze[f] -gt 0 ]] && eyes='| :'
  [[ $st == cleaning ]] && { dust=+; (( f%2 )) && handle='/'; (( f>4 )) && dust=.; }
  if [[ $sz == (showcase|large) ]]; then
    lines=('   `                    ' '     __    __           '
      '    /  \__/  \          ' '   /          \         '
      "  |    $eyes     |        " '  |     \_/    |__      '
      "  |            /  $handle     " "   \___/  \___/    $handle $dust   "
      '      |    |     /###   ' '     _|    |_     ///   ')
  else
    lines=(' /\ /\      ' "| $eyes|_    " ' \_u_/  \   '
      "  | |   #$dust  " ' _| |_ /##  ')
  fi
  while (( ${#lines} < H )); do lines+=("${(pl:W:: :)}"); done
  tops=() bottoms=()
  local line map ch
  for line in $lines; do
    # Pad/clip by display cells (ASCII only); source literals stay readable.
    line=${(r:W:: :)line}
    map=''
    for ch in ${(s::)line}; do
      case $ch in ' ') map+=.;; '#'|'/'|'\\') map+=r;; '.'|'+') map+=d;; *) map+=o;; esac
    done
    tops+=("$map") bottoms+=("${(pl:W::.:)}")
  done
  for ((i=1; i<=${#lines}; i++)); do lines[i]=${(r:W:: :)lines[i]}; done
  # Idle breath is a one-row shoulder change without moving the box.
  if [[ $st == idle && $f -ge 3 && $f -le 5 && $sz == large ]]; then
    line='      __  __'; lines[2]=${(r:W:: :)line}
  fi
}

build_frames() {
  local c sz st key
  integer f
  for c in A B C; do
    for sz in showcase large compact inline; do
      make_base $c $sz
      for st in idle scanning cleaning; do
        for f in {1..8}; do
          frame_key=$c/$sz/$st/$f
          if (( ascii )); then
            if [[ $sz == inline ]]; then
              lines=('o    o' 'M:..:M') tops=('o....o' 'bkkkkb') bottoms=('......' '......')
            else make_ascii $sz $st $f
            fi
          else make_pose $c $sz $st $f
          fi
          art[$frame_key]="${(F)lines}"
          topmaps[$frame_key]="${(F)tops}" bottommaps[$frame_key]="${(F)bottoms}"
        done
      done
    done
  done
}
# Rendering has no geometry: glyph + top/bottom pixel roles -> SGR colors.
typeset -a rendered
render_frame() {
  local key=$1 line row ch a b code previous
  local -a glyphs=("${(@f)art[$key]}") top=("${(@f)topmaps[$key]}") bottom=("${(@f)bottommaps[$key]}")
  integer rownum col
  rendered=()
  for ((rownum=1; rownum<=${#glyphs}; rownum++)); do
    line=$glyphs[rownum] row='' previous=''
    for ((col=1; col<=${#line}; col++)); do
      ch=$line[col] a=${${top[rownum]}[col]} b=${${bottom[rownum]}[col]}
      code=''
      if [[ $color != mono ]]; then
        if (( ascii )); then code="${fg[$a]}${bgink[.]}"
        elif [[ $a == . ]]; then code="${fg[$b]}${bgink[.]}"
        elif [[ $b == . || $a == $b ]]; then code="${fg[$a]}${bgink[.]}"
        else code="${fg[$a]}${bgink[$b]}"
        fi
        if [[ $code != $previous ]]; then row+=$code; previous=$code; fi
      fi
      row+=$ch
    done
    rendered+=("$row$reset")
  done
}
check_frames() {
  local c sz st key line a b
  local -a data top bottom
  integer f row errors=0 count=0 i changed visible
  local reference current previous counts
  for c in A B C; do
    for sz in showcase large compact inline; do
      for st in idle scanning cleaning; do
        counts=''
        for f in {1..8}; do
          key=$c/$sz/$st/$f
          data=("${(@f)art[$key]}") top=("${(@f)topmaps[$key]}") bottom=("${(@f)bottommaps[$key]}")
          (( count++ ))
          visible=0
          for ((row=1; row<=${#data}; row++)); do
            for ((i=1; i<=${#data[row]}; i++)); do
              # Check displayed ink as well as maps: mono can cut dark pixels out.
              if [[ ${data[row][i]} != ' ' && ( ${top[row][i]} != . || ${bottom[row][i]} != . ) ]]; then
                visible=1
                break
              fi
            done
            (( visible )) && break
          done
          if (( !visible )); then
            print -ru2 -- "$key: no non-background pixels"; (( errors++ ))
          fi
          if (( !ascii )); then
            current=$rasters[$key]
            reference=$rasters[$c/$sz/idle/1]
            previous=$rasters[$c/$sz/$st/$((f==1 ? 8 : f-1))]
            changed=0
            for ((i=1; i<=${#current}; i++)); do
              [[ $current[i] != $previous[i] ]] && (( changed++ ))
              # Top antenna band is immutable in every state and frame.
              # Raster order is paired vertical pixels, then x, then cell row.
              if (( i<=widths[$sz]*2 )) && [[ $sz == (large|showcase) && $current[i] != $reference[i] ]]; then
                print -ru2 -- "$key: changed antenna pixel $i"; (( errors++ ))
              fi
            done
            counts+=" $changed"
          fi
          if (( ${#data} != heights[$sz] || ${#top} != heights[$sz] || ${#bottom} != heights[$sz] )); then
            print -ru2 -- "$key: incorrect height"; (( errors++ ))
          fi
          for ((row=1; row<=${#data}; row++)); do
            line=$data[row] a=$top[row] b=$bottom[row]
            if (( ${(m)#line} != widths[$sz] || ${#a} != ${#line} || ${#b} != ${#line} )); then
              print -ru2 -- "$key row $row: width ${(m)#line}, expected $widths[$sz]; maps ${#a}/${#b}"
              (( errors++ ))
            fi
            (( ascii )) && [[ $line == *[^\ -~]* ]] && { print -ru2 -- "$key: non-ASCII glyph"; (( errors++ )); }
            [[ $a$b == *[^obtlkwqmhrdfgsv.]* ]] && { print -ru2 -- "$key: unknown pixel role"; (( errors++ )); }
          done
        done
        (( !ascii )) && print -r -- "$c/$sz/$st changed pixels vs previous (loop):$counts"
        # These states must have a visible change at normal review size.
        if (( !ascii )) && [[ $sz != inline && ${rasters[$c/$sz/$st/1]} == ${rasters[$c/$sz/$st/4]} ]]; then
          print -ru2 -- "$c/$sz/$st: no motion between key poses"; (( errors++ ))
        fi
      done
    done
  done
  (( errors )) && return 1
  print -r -- "Checked $count frames: A/B/C, 40x16 / 26x10 / 14x5 / 6x2, all three states; widths and both pixel color maps OK."
}
build_frames
if (( check_mode )); then check_frames; exit $?; fi

typeset -a concepts sizes states selected
select_frames() {
  concepts=($concept) sizes=($size) states=($state) selected=()
  [[ $concept == all ]] && concepts=(A B C)
  [[ $size == all ]] && sizes=(inline compact large showcase)
  [[ $state == all ]] && states=(idle scanning cleaning)
  for sz in $sizes; do
    for st in $states; do
      for c in $concepts; do selected+=("$c/$sz/$st"); done
    done
  done
}
select_frames
if (( frames_mode )) || [[ ! -t 1 ]]; then
  for key in $selected; do
    for f in {1..8}; do
      print -r -- "$key / frame $f"
      render_frame $key/$f
      if [[ $key == */inline/* ]]; then
        if (( ascii )); then rendered[1]+=' Cleaning... 42%'; else rendered[1]+=' Cleaning… 42%'; fi
      fi
      print -rl -- $rendered
      print
    done
  done
  exit 0
fi

# Reserve one stable area. Selection changes repaint that area, never clear the
# screen or leave stale art. Each row ends in EL to erase the old larger size.
integer cols=$(( ${COLUMNS:-80}-1 )) terminal_rows=${LINES:-24}
integer area=$((terminal_rows-1)) active=0 paused=0 dirty=1
integer tile perrow maxheight rows bands pages page firstband index cell r band
integer frame remaining phase n maxwidth
(( area>=6 && cols>=6 )) || fail 'terminal too small (need 7 rows and 7 columns)'
cleanup() {
  (( active )) || return 0
  print -rn -- "$reset"$'\e[?25h'
  active=0
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP
trap 'exit 0' WINCH
active=1
print -rn -- $'\e[?25l'
for ((n=0; n<area; n++)); do print; done
float started=$EPOCHREALTIME elapsed last=$EPOCHREALTIME now animtime=0 waitfor
local_key=''
while true; do
  now=$EPOCHREALTIME
  (( elapsed=now-started ))
  (( seconds>0 && elapsed>=seconds )) && break
  (( !paused )) && (( animtime+=now-last ))
  # Arithmetic copy preserves subsecond precision; $now rounds epoch floats.
  (( last=now ))
  if (( dirty )); then
    select_frames
    maxwidth=0 maxheight=0
    for sz in $sizes; do
      (( maxwidth=(maxwidth>widths[$sz] ? maxwidth : widths[$sz]) ))
      (( maxheight=(maxheight>heights[$sz] ? maxheight : heights[$sz]) ))
    done
    (( cols>=maxwidth && area>=maxheight+4 )) || fail "selection needs $maxwidth columns and $((maxheight+5)) rows; use a smaller --size"
    (( tile=(maxwidth+2>24 ? maxwidth+2 : 24), tile=(tile>cols ? cols : tile) ))
    (( perrow=cols/tile, rows=(${#selected}+perrow-1)/perrow ))
    (( bands=(area-3)/(maxheight+2), pages=(rows+bands-1)/bands ))
    dirty=0
  fi
  (( page=int(animtime/4)%pages, firstband=page*bands ))
  print -rn -- $'\e['${area}$'A\r'
  integer painted=0
  for ((band=firstband; band<firstband+bands; band++)); do
    typeset -a board
    board=()
    for ((r=1; r<=maxheight+2; r++)); do board+=(''); done
    for ((cell=0; cell<perrow; cell++)); do
      (( index=band*perrow+cell+1 ))
      (( index>${#selected} )) && break
      local_key=$selected[index]
      if [[ $local_key == */idle ]]; then
        (( phase=int(animtime*10)%30 ))
        if (( phase<5 )); then frame=1
        elif (( phase<10 )); then frame=2
        elif (( phase<15 )); then frame=3
        elif (( phase<20 )); then frame=4
        elif (( phase<24 )); then frame=5
        elif (( phase<28 )); then frame=6
        elif (( phase<29 )); then frame=7
        else frame=8
        fi
      else (( frame=int(animtime*10)%8+1 ))
      fi
      render_frame $local_key/$frame
      parts=("${(@s:/:)local_key}")
      for ((r=1; r<=maxheight; r++)); do
        remaining=$tile
        if (( r<=${#rendered} )); then
          board[r]+=$rendered[r]
          (( remaining-=widths[$parts[2]] ))
          if [[ $parts[2] == inline && $r -eq 1 && $tile -ge 20 ]]; then
            board[r]+=' Cleaning… 42%'; (( remaining-=14 ))
          fi
        fi
        board[r]+=${(pl:remaining:: :)}
      done
      label="$parts[1] / $parts[2] / $parts[3]"
      board[maxheight+1]+=${(r:tile:: :)label}
      board[maxheight+2]+=${(pl:tile:: :)}
    done
    for ((r=1; r<=maxheight+2; r++)); do print -r -- "$board[r]"$'\e[K'; (( painted++ )); done
  done
  while (( painted<area-3 )); do print -r -- $'\e[K'; (( painted++ )); done
  footer="$concept | $size | $state | $theme | $color"
  print -r -- "${footer[1,cols]}"$'\e[K'
  footer='←/→ state  ↑/↓ size  a/b/c or 1/2/3 concept'
  print -r -- "${footer[1,cols]}"$'\e[K'
  footer="t theme  m color  space pause  q quit | page $((page+1))/$pages"
  (( paused )) && footer="PAUSED | $footer"
  print -r -- "${footer[1,cols]}"$'\e[K'
  (( waitfor=1.0/fps ))
  keypress=''
  if [[ -t 0 ]]; then
    read -rk 1 -t $waitfor keypress
    if [[ $keypress == $'\e' ]]; then
      prefix='' arrow=''
      read -rk 1 -t 0.05 prefix
      [[ $prefix == ('['|'O') ]] && read -rk 1 -t 0.05 arrow
      local -a cycle
      integer pos=1 step=1
      if [[ $arrow == (C|D) ]]; then
        cycle=(idle scanning cleaning)
        [[ $arrow == D ]] && step=-1
        pos=${cycle[(Ie)$state]}; (( pos<1 )) && pos=1
        (( pos=(pos-1+step+3)%3+1 )); state=$cycle[pos]
      elif [[ $arrow == (A|B) ]]; then
        cycle=(inline compact large showcase)
        [[ $arrow == B ]] && step=-1
        pos=${cycle[(Ie)$size]}; (( pos<1 )) && pos=1
        (( pos=(pos-1+step+4)%4+1 ))
        # A short/narrow terminal keeps its current size instead of clipping.
        candidate=$cycle[pos]
        if (( cols>=widths[$candidate] && area>=heights[$candidate]+4 )); then size=$candidate; fi
      fi
      dirty=1
    else
      case $keypress in
        q|Q) break;;
        a|A|1) concept=A; dirty=1;; b|B|2) concept=B; dirty=1;; c|C|3) concept=C; dirty=1;;
        ' ') (( paused=1-paused ));;
        t|T) [[ $theme == dark ]] && theme=light || theme=dark; local_palette;;
        m|M)
          modes=(truecolor 256 16 mono)
          n=${modes[(Ie)$color]}; (( n=n%4+1 )); color=$modes[n]
          [[ -n ${NO_COLOR+x} ]] && color=mono
          reset=''; [[ $color != mono ]] && reset=$'\e[0m'
          local_palette
          build_frames;;
      esac
    fi
  else
    zselect -t $((int(waitfor*100)+1))
  fi
done
