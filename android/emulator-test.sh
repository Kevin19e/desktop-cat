#!/usr/bin/env bash
# Drives the real app on an emulator and takes screenshots into shots/.
# usage: emulator-test.sh path/to/app.apk
set -u
APK=$1; PKG=io.github.kevin19e.desktopcat; fail=0
mkdir -p shots
shot() { adb exec-out screencap -p > "shots/$1.png"; }
check() { if eval "$2"; then echo "ok    $1"; else echo "FAIL  $1"; fail=1; fi; }
# the saved settings; a release version does not allow run-as, but a virtual phone has su
prefs() { adb shell "run-as $PKG cat shared_prefs/cat.xml 2>/dev/null || su 0 cat /data/data/$PKG/shared_prefs/cat.xml"; }
tap_text() {   # tap a view by its text
  adb shell uiautomator dump /sdcard/ui.xml > /dev/null 2>&1
  local b; b=$(adb shell cat /sdcard/ui.xml | tr '>' '\n' | grep -m1 -E "(text|content-desc)=\"$1\"" | grep -oE 'bounds="[^"]*"' | grep -oE '[0-9]+' | tr '\n' ' ')
  [ -n "$b" ] || { echo "no view \"$1\""; return 1; }
  set -- $b; adb shell input tap $((($1 + $3) / 2)) $((($2 + $4) / 2))
}
# frames of our overlay windows: "left top right bottom", the smallest (the cat) first
frames() { adb shell dumpsys window windows | tr -d '\r' | awk '/Window #/ {mine = /'$PKG'}/ && !/MainActivity/} mine && /(^| )(mF|f)rame=/ {print}' \
  | grep -oE '(^| )(mF|f)rame=\[[-0-9]+,[-0-9]+\]\[[-0-9]+,[-0-9]+\]' | grep -oE '[-0-9]+' | paste -d' ' - - - - \
  | awk '{print ($3-$1)*($4-$2), $0}' | sort -n | cut -d' ' -f2-; }
cat_box() { frames | head -1; }
# the hold-menu has its own window title; two rows of three buttons
menu_box() { adb shell dumpsys window windows | tr -d '\r' | awk '/Window #/ {mine = /Cat menu/} mine && /(^| )(mF|f)rame=/ {print}' \
  | grep -oE '(^| )(mF|f)rame=\[[-0-9]+,[-0-9]+\]\[[-0-9]+,[-0-9]+\]' | head -1 | grep -oE '[-0-9]+' | tr '\n' ' '; }
tap_menu() { local m; m=$(menu_box); [ -n "$m" ] || { echo "no menu"; return 1; }; adb shell input tap $(echo $m | awk -v c=$1 -v r=$2 '{print int($1+($3-$1)*(c-0.5)/3), int($2+($4-$2)*(r-0.5)/2)}'); }
middle() { cat_box | awk '{print int(($1+$3)/2), int(($2+$4)/2)}'; }

adb install -r "$APK"
adb shell settings put global window_animation_scale 0
SDK=$(adb shell getprop ro.build.version.sdk | tr -d '\r'); echo "Android API $SDK"
adb logcat -c
adb shell am start -W -n $PKG/.MainActivity; sleep 2; shot 01-home
tap_text "Turn on"; sleep 1; shot 02-permission
check "asks for the overlay permission" 'adb shell uiautomator dump /sdcard/u.xml >/dev/null 2>&1; adb shell cat /sdcard/u.xml | grep -q "One permission needed"'
tap_text "Not now" || tap_text "NOT NOW"
adb shell appops set $PKG SYSTEM_ALERT_WINDOW allow
[ "$SDK" -ge 33 ] && adb shell pm grant $PKG android.permission.POST_NOTIFICATIONS
tap_text "Orange Tabby"; sleep 1
tap_text ".*Give it a name"; sleep 1; for c in M i m i; do adb shell input text $c; done; sleep 1;   # in one go the letters can swap places
  shot 02b-name; tap_text "Save" || tap_text "SAVE"; sleep 1
check "the name is kept" 'prefs | grep -q "name-orange.*Mimi"'
tap_text "Turn on"; sleep 3; shot 03-on
check "cat window exists" '[ -n "$(cat_box)" ]'
adb shell input keyevent KEYCODE_HOME; sleep 4; shot 04-over-launcher
echo "windows:"; frames
check "still there over another app" '[ -n "$(cat_box)" ]'

adb shell input tap $(middle); sleep 1; shot 05-pet
read -r x y <<< "$(middle)"
adb shell input swipe $x $y 500 900 1500 & sleep 1.2; shot 06-carry; wait; sleep 0.2; shot 07-fall; sleep 3
W=$(adb shell wm size | grep -oE '[0-9]+x[0-9]+' | tail -1); H=${W#*x}
for n in 1 2 3 4 5; do box=$(cat_box); b=${box##* }; [ "${b:-0}" -gt $((H * 85 / 100)) ] && break; sleep 1; done
check "fell to the bottom ($box of $W)" '[ "${b:-0}" -gt $((H * 85 / 100)) ]'
hold() {   # wait until it sits still; if it ran away all the same, try again
  local n a
  for n in 1 2 3 4 5 6; do
    a=$(middle); sleep 0.4; [ "$a" = "$(middle)" ] || { sleep 1; continue; }
    read -r x y <<< "$a"; adb shell input swipe $x $y $x $y 900; sleep 0.7
    [ -n "$(menu_box)" ] && return
    adb shell input keyevent KEYCODE_HOME; sleep 2
  done
}
hold; shot 08-menu
check "holding opens the menu" '[ -n "$(menu_box)" ]'
tap_menu 1 1; sleep 1.5; shot 09-feed
check "choosing closes the menu" '[ -z "$(menu_box)" ]'
sleep 6; hold; tap_menu 3 1; sleep 5; shot 10-sleep
check "asleep it lies flat ($(cat_box))" 'cat_box | awk "{exit !((\$3-\$1) > 1.3*(\$4-\$2))}"'
check "asleep it stays in place" 'a=$(cat_box); sleep 2; [ "$a" = "$(cat_box)" ]'

# Stay: it does not walk any more. Focus: it naps until the time is over.
hold; tap_menu 1 2; sleep 5
check "stay is chosen" 'prefs | grep -q "wander.*false"'
a=$(middle); a=${a% *}; sleep 15; b=$(middle); b=${b% *}
check "in stay mode it stays ($a, then $b)" '[ $((a > b ? a - b : b - a)) -lt 40 ]'
check "petting and feeding make friends" 'prefs | grep -qE "points-orange. value=.[4-9]"'
hold; tap_menu 2 2; sleep 4; shot 10b-focus
check "it naps while you focus" 'cat_box | awk "{exit !((\$3-\$1) > 1.3*(\$4-\$2))}"'
adb shell cmd statusbar expand-notifications; sleep 2; shot 10c-focus-timer; adb shell cmd statusbar collapse; sleep 1

# A tap beside the cat must reach the app below, also while hearts float there.
adb shell am start -W -n $PKG/.MainActivity > /dev/null; sleep 1
read -r x y <<< "$(middle)"; adb shell input swipe $x $y $((${W%x*} * 86 / 100)) $((H / 2)) 700; sleep 3
adb shell input swipe 300 1500 300 300 200; sleep 2
adb shell uiautomator dump /sdcard/ui.xml > /dev/null 2>&1
read -r l t r b <<< "$(adb shell cat /sdcard/ui.xml | tr '>' '\n' | grep -m1 'content-desc="Sounds"' | grep -oE 'bounds="[^"]*"' | grep -oE '[0-9]+' | tr '\n' ' ')"
adb shell input tap $(middle); sleep 0.4; echo "switch $l $t $r $b, windows:"; frames; shot 11-tap-beside
adb shell input tap $(((l + r) / 2)) $((t + 12)); sleep 1
check "a tap beside the cat reaches the app" 'prefs | grep -q "sound.*false"'
adb shell cmd statusbar expand-notifications; sleep 2; shot 12-notification; adb shell cmd statusbar collapse; sleep 1

# screen off and on again
adb shell input keyevent KEYCODE_SLEEP; sleep 2; adb shell input keyevent KEYCODE_WAKEUP; sleep 1; adb shell wm dismiss-keyguard; sleep 2
check "survives the screen going off" '[ -n "$(cat_box)" ]'
# sideways: hidden; back: visible
adb shell settings put system accelerometer_rotation 0
adb shell am start -W -n $PKG/.MainActivity > /dev/null
for turn in 1 2 3; do
  adb shell settings put system user_rotation 1; sleep 4; [ $turn = 1 ] && shot 13-sideways
  check "hidden while sideways ($turn)" '[ -z "$(cat_box)" ]'
  adb shell settings put system user_rotation 0; sleep 4
  check "back when upright ($turn)" '[ -n "$(cat_box)" ]'
done

# half an hour later: break time
adb root > /dev/null; adb wait-for-device; sleep 2
adb shell cmd alarm set-time $((($(adb shell date +%s | tr -d '\r') + 1800) * 1000)); sleep 6; shot 13b-break
check "wakes you for a break" 'adb shell dumpsys notification --noredact | grep -q "Break time"'

# power use at rest
pid=$(adb shell pidof $PKG)
ticks() { adb shell cat /proc/$pid/stat | awk '{print $14 + $15}'; }
a=$(ticks); sleep 10; b=$(ticks); echo "CPU at rest: $(( (b - a) / 10 ))% of one core (emulated)"
adb shell dumpsys meminfo $PKG | grep -m1 "TOTAL PSS"

adb shell am start -W -n $PKG/.MainActivity > /dev/null; sleep 1; tap_text "Turn off"; sleep 2; shot 14-off
check "turned off" '[ -z "$(cat_box)" ]'
adb logcat -d > shots/logcat.txt
grep -E "DesktopCat:|FATAL EXCEPTION|E AndroidRuntime|Untrusted touch" shots/logcat.txt | head -40
check "no crash" '! grep -q "FATAL EXCEPTION" shots/logcat.txt'
exit $fail
