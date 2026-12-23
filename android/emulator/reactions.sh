#!/usr/bin/env bash
# What the cat notices about the phone, on an emulator: checks, pictures and films in shots/.
# usage: reactions.sh path/to/app.apk path/to/stage.apk
. "$(dirname "$0")/tools.sh"
as_root; install "$1" "$2"
battery() { adb shell dumpsys battery "$@"; }
sensor() { adb emu sensor set acceleration "$1" > /dev/null; }

adb shell am start -W -n $PKG/.MainActivity > /dev/null; sleep 2
tap_text "Orange Tabby"; sleep 1.5
battery unplug; battery set level 60

# ---------------------------------------------------------------------------- music
save "skin=orange wander=false breakEvery=0"; turn_on; sleep 1
step; film music 12; stage music
check "it dances to music" 'wait_for "Noticed: MUSIC, now DANCE" 6'
for n in 1 2 3 4; do sleep 0.2; shot 01-dance-$n; done
stage quiet; sleep 2; step; stage music; sleep 3
check "the next song is no news" '! said | grep -q "Noticed: MUSIC"'
stage quiet; filmed

# -------------------------------------------------------------- charger and low battery
save "skin=tuxedo"; turn_on; sleep 1
step; film charger 9; battery set ac 1
check "it eats when the phone charges" 'wait_for "Noticed: CHARGER, now EAT" 5'
sleep 0.4; shot 02-charging; sleep 1.4; shot 02-charging-2; filmed
battery unplug; save "skin=fluffy"; turn_on; sleep 1
step; film battery 12; battery set level 9
check "it lies down when the battery is low" 'wait_for "Noticed: BATTERY_LOW, now SLEEP" 6'
sleep 0.6; shot 03-battery-low; sleep 2.5
check "and sleeps ($(cat_box))" 'cat_box | awk "{exit !((\$3-\$1) > 1.3*(\$4-\$2))}"'
step; battery set ac 1
check "the charger wakes it" 'wait_for "Noticed: CHARGER, now WAKE" 5'
filmed; shot 03-breakfast; battery reset

# ----------------------------------------------------------------------- shaken, light
save "skin=tabby wander=true"; turn_on; sleep 1
step; film shaken 9; sensor 25:15:10; sleep 1.2; sensor 0:9.77:0.81
check "it gets dizzy when the phone is shaken" 'wait_for "Noticed: SHAKEN, now FALL" 5'
sleep 0.8; shot 04-dizzy; sleep 0.8; shot 04-dizzy-2; filmed
check "it was shaken only once" '[ $(said | grep -c SHAKEN) = 1 ]'
save "skin=siamese"; turn_on; sleep 1
step; film light 14; stage light; wait_for "LIGHT_ON|no flashlight" 5
if said | grep -q "no flashlight"; then
  echo "skip  the flashlight: this virtual phone has none"
else
  check "it hunts the flashlight" 'said | grep -q "Noticed: LIGHT_ON, now HUNT"'
  for n in 1 2 3; do sleep 0.3; shot 05-light-$n; done
  step; stage dark
  check "and wonders where it went" 'wait_for "Noticed: LIGHT_OFF" 4'
fi
filmed

# ------------------------------------------------------------------------ switched off
adb shell am start -W -n $PKG/.MainActivity > /dev/null; sleep 1
for n in 1 2 3; do adb shell input swipe $((W / 3)) $((H * 62 / 100)) $((W / 3)) $((H * 12 / 100)) 200; sleep 0.5; done; sleep 1.5; shot 06-settings
tap_text "Notices your phone"; sleep 1
check "it can be switched off" 'prefs | grep -q "senses.*false"'
sleep 20; step; stage music; sensor 25:15:10; sleep 1.5; sensor 0:9.77:0.81; sleep 1.5
check "then it notices nothing" '! said | grep -q "Noticed:"'
stage quiet
finish 60
