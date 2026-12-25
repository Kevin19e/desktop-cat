#!/usr/bin/env bash
# The break cat on an emulator: checks, pictures and a film in shots/.
# usage: breaks.sh path/to/app.apk path/to/stage.apk
. "$(dirname "$0")/tools.sh"
as_root; install "$1" "$2"

covers() { [ "$(window_box "Cat break")" = "0 0 $1 $2 " ]; }
gone() { [ -z "$(window_box "Cat break")" ]; }
show() { step; tell show-break; wait_for "Break: $1 cats" 5; sleep 3.5; }           # until everybody sleeps
answer() { adb shell "for y in $(seq $((H * 28 / 100)) 90 $((H * 56 / 100)) | tr '\n' ' '); do input tap $1 \$y; done"; }
call() { adb emu gsm call 5551234 > /dev/null; }
hang_up() { adb emu gsm cancel 5551234 > /dev/null; sleep 1; }
ring_volume() { adb shell "cmd media_session volume --stream 2 --set $1; media volume --stream 2 --set $1" > /dev/null 2>&1; sleep 1; }
ringer() { adb shell dumpsys audio | tr -d '\r' | grep -m1 -oE "mode \(external\) = [A-Z]+" | grep -oE "[A-Z]+$"; }
ringtone() { adb shell settings get system ringtone | grep -q "://"; }          # a new phone looks for it first

# ------------------------------------------------------------- "Show me" in the app
adb shell am start -W -n $PKG/.MainActivity > /dev/null; sleep 2
tap_text "Orange Tabby"; sleep 1
for n in 1 2 3 4 5 6; do ringtone && break; sleep 5; done; ringtone || echo "      (this phone has no ringtone)"
step; tap_text "Show me"; sleep 1.5
check "nothing to show while the cat is off" '! said | grep -q "Break:"'
tap_text "Turn on"; sleep 4; shot 01-app
step; tap_text "Show me"
check "Show me starts it" 'wait_for "Break: 1 cats, 1 min used, trial true" 5'
sleep 0.5; shot 02-growing; sleep 3; shot 02-show-me
check "it covers the whole screen ($(window_box "Cat break"))" 'covers $W $H'
check "the small cat is gone meanwhile" '[ -z "$(cat_box)" ]'
adb shell input tap $((W / 2)) $((H * 85 / 100)); sleep 0.5; shot 03-petted
check "petting it does not end it" '! gone'
check "it goes by itself" 'wait_for "Break is over, rested false" 20'
sleep 0.5; shot 04-small-again
check "then the small cat is back" 'gone && [ -n "$(cat_box)" ]'
check "a try is not counted" '! prefs | grep -q breaksToday'

show 1; answer $((W / 2 + W * 24 / 100))
check "\"Not now\" ends it" 'said | grep -q "Break: not now" && wait_for "Break is over" 3'
show 1; answer $((W / 2 - W * 16 / 100))
check "\"5 more minutes\" ends it" 'said | grep -q "Break: 5 more minutes" && wait_for "Break is over" 3'
show 1; adb shell input keyevent KEYCODE_BACK
check "going back ends it" 'wait_for "Break: not now" 2 && wait_for "Break is over" 3'

# --------------------------------------------- a real one, after a minute of scrolling
# (it stays at the edge: what it says must fit there, too; and it sleeps long enough for a slow virtual phone)
save "breakEvery=1 breakSeconds=20 wander=false"; turn_on
step; begin=$SECONDS; filming=
scroll; sleep 1; shot 05-warning
until said | grep -q "Break: "; do
  used=$((SECONDS - begin)); [ $used -lt 90 ] || break
  [ $used -lt 48 ] || [ -n "$filming" ] || film break 42
  scroll; sleep 2
done
check "it comes after a minute of scrolling ($((SECONDS - begin)) s)" 'said | grep -q "Break: 1 cats, 1 min used, trial false"'
sleep 1; shot 06-break
check "it covers the whole screen again" 'covers $W $H'
check "it goes when the time is over" 'wait_for "Break is over, rested true" 26'
sleep 0.7; shot 07-good-break
check "the break counts" 'prefs | grep -q "breaksToday. value=.1"'
check "it makes friends" 'prefs | grep -q "points-orange. value=.5"'
filmed

# ------------------------------------------------------- nothing may be in the way
show 2; shot 08-two-cats; stage alarm
check "two cats, and an alarm ends it at once" 'wait_for "Break is over" 4'
sleep 0.5; shot 08-alarm; stage quiet
show 2; call
check "a call ends it at once" 'wait_for "Break is over" 6'
sleep 1; shot 09-call; hang_up
ring_volume 0; begin=$SECONDS; show 2; call; sleep 2; shot 09-silent-call     # it only vibrates, as in most pockets
[ $SDK -lt 31 ] || adb shell input keyevent KEYCODE_CALL           # newer phones say nothing before you answer
check "on silent, too, at the latest when you answer ($(ringer))" 'wait_for "Break is over" 4 && [ $((SECONDS - begin)) -lt 14 ]'
sleep 1; shot 09-silent-call-after; hang_up; ring_volume 5
step; tell show-break; sleep 4; tell off; sleep 1.5
check "turning the cat off ends it" 'gone && [ -z "$(cat_box)" ]'
stage quiet; save "wander=true"; turn_on

# --------------------------------------------------------- the phone turns and sleeps
adb shell settings put system accelerometer_rotation 0
show 2; adb shell settings put system user_rotation 1; sleep 2.5; shot 10-sideways
check "sideways it covers the whole screen, too ($(window_box "Cat break"))" 'covers $H $W'
adb shell settings put system user_rotation 0; sleep 2.5; shot 10-upright
check "and upright again ($(window_box "Cat break"))" 'covers $W $H'
check "it goes after turning" 'wait_for "Break is over" 15'
show 2; adb shell input keyevent KEYCODE_SLEEP; sleep 15; adb shell input keyevent KEYCODE_WAKEUP; sleep 1; shot 11-woken
adb shell wm dismiss-keyguard
check "after the phone slept, it wakes up and goes" 'wait_for "Break is over" 8'
sleep 0.5; check "and is small again" 'gone && [ -n "$(cat_box)" ]'

# ----------------------------------------------------------------- the whole family
save "breakEvery=0 breaksToday=4 breaksDay=$(adb shell date +%F | tr -d '\r')"; turn_on
check "breaks off: touches elsewhere are not noticed" '! adb shell dumpsys window windows | awk "/Window #/ {mine = /$PKG}/} mine" | grep -q WATCH_OUTSIDE_TOUCH'
film family 24; show 5; sleep 1.5; shot 12-five-cats
check "after four breaks five cats come" 'said | grep -q "Break: 5 cats"'
check "they go by themselves" 'wait_for "Break is over" 16'
filmed

# ---------------------------------------------- not in the middle of a photo or a call
save "breakEvery=1 wander=false"; turn_on; step; stage photo
if wait_for "The camera is open" 6; then
  sleep 1; scroll; check "it waits while you take a photo" 'wait_for "Break: later" 3'
else
  echo "skip  a photo: $(said | grep -oE "no camera|error.*")"
fi
save "breakEvery=1"; turn_on; step; call; sleep 3; scroll
check "it waits while the phone rings" 'wait_for "Break: later" 3'
hang_up

# ------------------------------------------- a tiny cat, huge letters: still readable
save "breakEvery=1 scale=0.5 skin=fluffy"; turn_on; scroll; sleep 1; shot 13-small
before=$(frames | wc -l); tell off; sleep 1; after=$(frames | wc -l)
check "turned off while it talks, its words go, too ($before windows, then $after)" '[ $before = 2 ] && [ $after = 0 ]'
adb shell settings put system font_scale 2.0; sleep 2; save "breakEvery=0 breaksToday=0"; turn_on
show 1; shot 14-huge-letters; adb shell settings put system user_rotation 1; sleep 2.5; shot 14-huge-letters-sideways
adb shell settings put system user_rotation 0; wait_for "Break is over" 20; sleep 1
a=$(sitting); adb shell input swipe $a $a 900; sleep 1; shot 14-huge-letters-menu
adb shell am start -W -n $PKG/.MainActivity > /dev/null; sleep 1
for n in 1 2 3 4 5 6; do [ -z "$(bounds "20 min")" ] || break; scroll; sleep 1; done
adb shell input swipe $((W / 2)) $((H * 55 / 100)) $((W / 2)) $((H * 40 / 100)) 700; sleep 1; shot 14-huge-letters-app
one=$(bounds Off); two=$(bounds "20 min")                          # the first has one line, the second has two
check "with huge letters all buttons of a row are as tall ($one/ $two)" '[ -n "$one" ] && [ "$(echo $one | cut -d" " -f2,4)" = "$(echo $two | cut -d" " -f2,4)" ]'
adb shell settings put system font_scale 1.0

# ------------------------------- a small old phone: the cats, the card and its buttons
adb shell am force-stop $PKG; adb shell wm size 720x1280; adb shell wm density 320; sleep 3; W=720; H=1280
adb shell am start -W -n $PKG/.MainActivity > /dev/null; sleep 2; shot 15-small-phone-app
save "breaksToday=4"; turn_on; show 5; shot 15-small-phone
adb shell settings put system user_rotation 1; sleep 2.5; shot 15-small-phone-sideways
adb shell settings put system user_rotation 0; sleep 2.5; wait_for "Break is over" 15
show 5; answer $((W / 2 + W * 24 / 100))
check "on a small phone the buttons work, too" 'said | grep -q "Break: not now"'
adb shell wm size reset; adb shell wm density reset
finish 80
