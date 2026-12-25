# Helpers for driving the real app on an emulator; used by basics.sh, breaks.sh and reactions.sh.
set -u
PKG=io.github.kevin19e.desktopcat; STAGE=$PKG.stage; fail=0; steps=0
mkdir -p shots
shot() { adb exec-out screencap -p > "shots/$1.png"; }
check() { if eval "$2"; then echo "ok    $1"; else echo "FAIL  $1"; fail=1; fi; }
# the saved settings; a release version does not allow run-as, but a virtual phone has su
prefs() { adb shell "run-as $PKG cat shared_prefs/cat.xml 2>/dev/null || su 0 cat /data/data/$PKG/shared_prefs/cat.xml"; }
bounds() {   # "left top right bottom" of a view, found by its text
  adb shell uiautomator dump /sdcard/ui.xml > /dev/null 2>&1
  adb shell cat /sdcard/ui.xml | tr '>' '\n' | grep -m1 -E "(text|content-desc)=\"$1\"" | grep -oE 'bounds="[^"]*"' | grep -oE '[0-9]+' | tr '\n' ' '
}
tap_text() {   # tap a view by its text
  local b; b=$(bounds "$1")
  [ -n "$b" ] || { echo "no view \"$1\""; return 1; }
  set -- $b; adb shell input tap $((($1 + $3) / 2)) $((($2 + $4) / 2))
}

# ------------------------------------------------------------------------ windows
# frames of the cat's own windows: "left top right bottom", the smallest (the cat) first
frames() { adb shell dumpsys window windows | tr -d '\r' | awk '/Window #/ {mine = /'$PKG'}/ && !/MainActivity/} mine && /(^| )(mF|f)rame=/ {print}' \
  | grep -oE '(^| )(mF|f)rame=\[[-0-9]+,[-0-9]+\]\[[-0-9]+,[-0-9]+\]' | grep -oE '[-0-9]+' | paste -d' ' - - - - \
  | awk '{print ($3-$1)*($4-$2), $0}' | sort -n | cut -d' ' -f2-; }
cat_box() { frames | head -1; }
middle() { cat_box | awk '{print int(($1+$3)/2), int(($2+$4)/2)}'; }
sitting() {   # the same, as soon as it sits still
  local n a
  for n in 1 2 3 4 5 6 7 8; do a=$(middle); sleep 0.4; [ "$a" = "$(middle)" ] && break; sleep 0.8; done
  echo $a
}
# the hold-menu ("Cat menu") and the break ("Cat break") have a title of their own
window_box() { adb shell dumpsys window windows | tr -d '\r' | awk -v title="$1" '/Window #/ {mine = index($0, title)} mine && /(^| )(mF|f)rame=/ {print}' \
  | grep -oE '(^| )(mF|f)rame=\[[-0-9]+,[-0-9]+\]\[[-0-9]+,[-0-9]+\]' | head -1 | grep -oE '[-0-9]+' | tr '\n' ' '; }
# the menu has two rows of three buttons
tap_menu() { local m; m=$(window_box "Cat menu"); [ -n "$m" ] || { echo "no menu"; return 1; }; adb shell input tap $(echo $m | awk -v c=$1 -v r=$2 '{print int($1+($3-$1)*(c-0.5)/3), int($2+($4-$2)*(r-0.5)/2)}'); }

# --------------------------------------------------------------- what the app says
step() { steps=$((steps + 1)); adb shell log -t DesktopCat "step $steps"; }          # `said` tells what came after this
said() { adb logcat -d -s DesktopCat Stage | tr -d '\r' | sed "1,/step $steps\$/d"; }
wait_for() {   # until the app logs this text, for at most so many seconds
  local end=$((SECONDS + $2))
  until said | grep -qE "$1"; do [ $SECONDS -lt $end ] || return 1; sleep 0.3; done
}

# ----------------------------------------------------------------- the time of day
morning() {   # at night the cat sleeps on, so this phone lives where it is ten in the morning now
  local h east zone
  h=$(adb shell date -u +%H | tr -d '\r'); east=$(((34 - 10#$h) % 24)); [ $east -le 14 ] || east=$((east - 24))
  zone=Etc/GMT; [ $east -eq 0 ] || zone=$(printf "Etc/GMT%+d" $((-east)))       # these names count the other way round
  adb shell settings put global auto_time_zone 0
  adb shell su 0 cmd alarm set-timezone $zone > /dev/null
  h=$(adb shell date +%H:%M | tr -d '\r'); echo "On this phone it is $h ($zone)"
  case $h in 1[01]:*) ;; *) echo "FAIL  it should be morning"; fail=1 ;; esac          # 11: a new hour just began
}

# ---------------------------------------------------- for tests that run as root
as_root() { adb root > /dev/null; sleep 1; adb wait-for-device; sleep 1; }
install() {   # the app with everything allowed, and the pretend app
  local apk; for apk in "$@"; do adb install -r -g "$apk" | tail -1; done
  adb shell settings put global window_animation_scale 0
  adb shell appops set $PKG SYSTEM_ALERT_WINDOW allow
  SDK=$(adb shell getprop ro.build.version.sdk | tr -d '\r'); echo "Android API $SDK"
  morning
  W=$(adb shell wm size | grep -oE '[0-9]+x[0-9]+' | tail -1); H=${W#*x}; W=${W%x*}
}
save() {   # "name=5 other=false ...": changes the saved settings, so the app is stopped first
  local pair file=/data/data/$PKG/shared_prefs/cat.xml
  adb shell am force-stop $PKG
  for pair in $1; do
    case ${pair#*=} in
      true|false) pair="<boolean name=\"${pair%%=*}\" value=\"${pair#*=}\" />" ;;
      *[!0-9.]*) pair="<string name=\"${pair%%=*}\">${pair#*=}</string>" ;;
      *.*) pair="<float name=\"${pair%%=*}\" value=\"${pair#*=}\" />" ;;
      *) pair="<int name=\"${pair%%=*}\" value=\"${pair#*=}\" />" ;;
    esac
    printf '%s\n' "$pair"
  done > new.txt
  adb shell cat $file | tr -d '\r' > old.xml
  python3 - << 'EOF'
import re
new = open("new.txt").read().split("\n")[:-1]
lines = open("old.xml").read().split("\n")
names = [re.search('name="([^"]*)"', line)[1] for line in new]
kept = [line for line in lines if not any(f'name="{name}"' in line for name in names)]
end = next(i for i, line in enumerate(kept) if "</map>" in line)
open("cat.xml", "w").write("\n".join(kept[:end] + new + kept[end:]))
EOF
  adb shell "cat > $file" < cat.xml
}
turn_on() {   # the cat walks over the pretend app
  adb shell am start -W -n $PKG/.MainActivity > /dev/null; sleep 1.5
  tap_text "Turn on"; sleep 1.5
  stage dark; sleep 1.5
}
stage() { adb shell am start -W -n $STAGE/.StageActivity --es do "$1" > /dev/null; }     # music, alarm, photo, quiet, light, dark
tell() { adb shell am startservice -a "$1" -n $PKG/.CatService > /dev/null; }           # like its own buttons
scroll() { adb shell input swipe $((W / 2)) $((H * 68 / 100)) $((W / 2)) $((H * 38 / 100)) 250; }
film() {   # a film of so many seconds, in the background; `filmed` waits for it
  adb shell screenrecord --time-limit $2 --size ${SIZE:-720x1600} --bit-rate 6000000 /sdcard/$1.mp4 < /dev/null & filming=$!; film=$1
  sleep 1
}
filmed() { wait $filming; adb pull /sdcard/$film.mp4 "shots/$film.mp4" | tail -1; }

finish() {
  adb logcat -d > shots/logcat.txt
  grep -E "DesktopCat:|Stage *:|FATAL EXCEPTION|E AndroidRuntime|Untrusted touch" shots/logcat.txt | head -${1:-40}
  check "no crash" '! grep -q "FATAL EXCEPTION" shots/logcat.txt'
  exit $fail
}
