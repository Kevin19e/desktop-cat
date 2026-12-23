#!/usr/bin/env bash
# Films of everything new, for people to look at. A smaller screen makes them smoother: an emulator
# without a graphics card draws every pixel by itself.
# usage: films.sh path/to/app.apk path/to/stage.apk
. "$(dirname "$0")/tools.sh"
as_root; install "$1" "$2"
adb shell wm size 576x1280; adb shell wm density 224; W=576; H=1280; SIZE=${W}x$H
adb shell settings put secure suppress_auto_battery_saver_suggestion 1
adb shell settings put secure low_power_warning_acknowledged 1
demo() { adb shell am broadcast -a com.android.systemui.demo -e command "$@" > /dev/null; }        # a tidy status bar
adb shell settings put global sysui_demo_allowed 1
demo enter; demo clock -e hhmm 1030; demo notifications -e visible false; demo battery -e level 100 -e plugged false
battery() { adb shell dumpsys battery "$@"; }
sensor() { adb emu sensor set acceleration "$1" > /dev/null; }
to_middle() { adb shell input swipe $(sitting) $((W * 56 / 100)) $((H * 80 / 100)) 700; sleep 2.5; }
adb shell am start -W -n $PKG/.MainActivity > /dev/null; sleep 2; shot 1-app
tap_text "Orange Tabby"; sleep 1.5

# the break cat: a warning, a minute of scrolling, the break
save "breakEvery=1 breakSeconds=10 wander=false"; turn_on; to_middle
step; film warning 10; sleep 1.5; scroll; begin=$SECONDS; filmed
while [ $((SECONDS - begin)) -lt 44 ]; do scroll; sleep 3; done
film break 32
until said | grep -q "Break: "; do scroll; sleep 1.6; [ $((SECONDS - begin)) -lt 90 ] || break; done
sleep 5; shot 2-break; check "the break came" 'said | grep -q "Break: 1 cats"'
filmed
save "breakEvery=0 breaksToday=4 breaksDay=$(adb shell date +%F | tr -d '\r')"; turn_on; to_middle
film family 23; step; tell show-break; sleep 8; shot 3-family; filmed

# what it notices, with a large cat
battery unplug; battery set level 60
save "scale=1.0"; turn_on; to_middle; film music 12; stage music; sleep 6; shot 4-music; filmed; stage quiet
save "skin=tuxedo"; turn_on; to_middle; film charger 14; battery set ac 1; sleep 3; shot 5-charger; filmed
battery unplug; save "skin=fluffy"; turn_on; to_middle; film battery 12; battery set level 9; sleep 4; shot 6-battery; filmed; battery reset
save "skin=siamese wander=true"; turn_on; sleep 2; film light 14; stage light; sleep 4; shot 7-light; filmed; stage dark
save "skin=tabby wander=false"; turn_on; to_middle; film shaken 10; sensor 25:15:10; sleep 1; sensor 0:9.77:0.81; sleep 1; shot 8-shaken; filmed
finish 60
