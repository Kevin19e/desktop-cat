#!/usr/bin/env bash
# Drives the real app on an emulator and takes screenshots into shots/.
# usage: emulator-test.sh path/to/app.apk
set -u
APK=$1; PKG=io.github.kevin19e.desktopcat; fail=0
mkdir -p shots
shot() { adb exec-out screencap -p > "shots/$1.png"; }
check() { if eval "$2"; then echo "ok    $1"; else echo "FAIL  $1"; fail=1; fi; }
tap_text() {   # tap a view by its text
  adb shell uiautomator dump /sdcard/ui.xml > /dev/null 2>&1
  local b; b=$(adb shell cat /sdcard/ui.xml | tr '>' '\n' | grep -m1 -E "(text|content-desc)=\"$1\"" | grep -oE 'bounds="[^"]*"' | grep -oE '[0-9]+' | tr '\n' ' ')
  [ -n "$b" ] || { echo "no view \"$1\""; return 1; }
  set -- $b; adb shell input tap $((($1 + $3) / 2)) $((($2 + $4) / 2))
}
# frames of our overlay windows: "left top right bottom", the smallest (the cat) first
frames() { adb shell dumpsys window windows | tr -d '\r' | awk '/Window #/ {mine = /'$PKG'}/ && !/MainActivity/} mine && / frame=/ {print}' \
  | grep -oE ' frame=\[[-0-9]+,[-0-9]+\]\[[-0-9]+,[-0-9]+\]' | grep -oE '[-0-9]+' | paste -d' ' - - - - \
  | awk '{print ($3-$1)*($4-$2), $0}' | sort -n | cut -d' ' -f2-; }
cat_box() { frames | head -1; }
middle() { cat_box | awk '{print int(($1+$3)/2), int(($2+$4)/2)}'; }

adb install -r "$APK"
adb shell settings put global window_animation_scale 0
adb logcat -c
adb shell am start -W -n $PKG/.MainActivity; sleep 2; shot 01-home
tap_text "Turn on"; sleep 1; shot 02-permission
check "asks for the overlay permission" 'adb shell uiautomator dump /sdcard/u.xml >/dev/null 2>&1; adb shell cat /sdcard/u.xml | grep -q "One permission needed"'
tap_text "Not now" || tap_text "NOT NOW"
adb shell appops set $PKG SYSTEM_ALERT_WINDOW allow
adb shell pm grant $PKG android.permission.POST_NOTIFICATIONS
tap_text "Orange Tabby"; sleep 1
tap_text "Turn on"; sleep 3; shot 03-on
check "cat window exists" '[ -n "$(cat_box)" ]'
adb shell input keyevent KEYCODE_HOME; sleep 4; shot 04-over-launcher
echo "windows:"; frames
check "still there over another app" '[ -n "$(cat_box)" ]'

adb shell input tap $(middle); sleep 1; shot 05-pet
read -r x y <<< "$(middle)"
(adb shell input swipe $x $y 500 900 1500; adb shell input swipe 1 1 1 1 1) & sleep 1.2; shot 06-carry; wait; sleep 0.2; shot 07-fall; sleep 3
W=$(adb shell wm size | grep -oE '[0-9]+x[0-9]+' | tail -1); H=${W#*x}
check "fell to the bottom ($(cat_box) of $W)" '[ "$(cat_box | cut -d" " -f4)" -gt $((H * 85 / 100)) ]'
read -r x y <<< "$(middle)"; adb shell input swipe $x $y $x $y 900; sleep 0.7; shot 08-menu
tap_text "Feed"; sleep 1.5; shot 09-feed; sleep 6
read -r x y <<< "$(middle)"; adb shell input swipe $x $y $x $y 900; sleep 0.7
tap_text "Sleep"; sleep 5; shot 10-sleep
check "asleep the cat stays in place" 'a=$(cat_box); sleep 2; [ "$a" = "$(cat_box)" ]'

# touches next to the cat must reach the app below
adb shell am start -W -n $PKG/.MainActivity > /dev/null; sleep 1
echo "cat at $(cat_box)"
adb shell cmd notification 2>/dev/null | head -1
adb shell cmd statusbar expand-notifications; sleep 2; shot 11-notification; adb shell cmd statusbar collapse; sleep 1

# screen off and on again
adb shell input keyevent KEYCODE_SLEEP; sleep 2; adb shell input keyevent KEYCODE_WAKEUP; sleep 1; adb shell wm dismiss-keyguard; sleep 2
check "survives the screen going off" '[ -n "$(cat_box)" ]'
# sideways: hidden; back: visible
adb shell input keyevent KEYCODE_HOME; sleep 1
adb shell settings put system accelerometer_rotation 0
adb shell am start -a android.settings.SETTINGS > /dev/null; sleep 2
adb shell settings put system user_rotation 1; sleep 3; shot 12-sideways
check "hidden while sideways" '[ -z "$(cat_box)" ]'
adb shell settings put system user_rotation 0; sleep 3
check "back when upright" '[ -n "$(cat_box)" ]'

# power use while the cat sleeps
pid=$(adb shell pidof $PKG)
ticks() { adb shell cat /proc/$pid/stat | awk '{print $14 + $15}'; }
a=$(ticks); sleep 10; b=$(ticks); echo "CPU while asleep: $(( (b - a) / 10 ))% of one core (emulated)"
adb shell dumpsys meminfo $PKG | grep -m1 "TOTAL PSS"

adb shell am start -W -n $PKG/.MainActivity > /dev/null; sleep 1; tap_text "Turn off"; sleep 2; shot 13-off
check "turned off" '[ -z "$(cat_box)" ]'
adb logcat -d > shots/logcat.txt
grep -E "DesktopCat:|FATAL EXCEPTION|AndroidRuntime: |Untrusted touch" shots/logcat.txt | head -40
check "no crash" '! grep -q "FATAL EXCEPTION" shots/logcat.txt'
exit $fail
