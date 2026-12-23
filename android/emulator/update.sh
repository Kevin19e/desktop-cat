#!/usr/bin/env bash
# Installs the published app, and then this version over it, like everybody who already has the cat.
# Only the signed version can do that. usage: update.sh path/to/published.apk path/to/signed.apk
. "$(dirname "$0")/tools.sh"
APK=$2
open() {     # on Android 10 this command can wait for ever, although the app is there
  timeout 20 adb shell am start -W -n $PKG/.MainActivity > /dev/null || echo "      (did not hear that the app is open)"; sleep 2
}
name() { prefs | grep -oE 'name-orange">[^<]+' | cut -d'>' -f2; }
points() { prefs | grep -oE 'points-orange. value=.[0-9]+' | grep -oE '[0-9]+$'; }
version() { adb shell dumpsys package $PKG | grep -m1 -oE 'versionName=[^ ]+' | tr -d '\r'; }

adb install "$1" | tail -1; old=$(version)
adb shell appops set $PKG SYSTEM_ALERT_WINDOW allow
[ "$(adb shell getprop ro.build.version.sdk | tr -d '\r')" -ge 33 ] && adb shell pm grant $PKG android.permission.POST_NOTIFICATIONS
open
tap_text "Orange Tabby"; sleep 1
tap_text ".*Give it a name"; sleep 1; for c in M i m i; do adb shell input text $c; sleep 0.3; done; sleep 1
tap_text "Save" || tap_text "SAVE"; sleep 1
tap_text "Turn on"; sleep 3; adb shell input keyevent KEYCODE_HOME; sleep 3
adb shell input tap $(sitting); sleep 1.5
named=$(name); before=$(points); shot 00-published
check "the published cat has a name and a friend ($old, \"$named\", $before points)" '[ -n "$named" ] && [ "${before:-0}" -gt 0 ]'

check "this version installs over it" 'adb install -r "$APK" | tee /dev/stderr | grep -q Success'
open; shot 00-updated
check "it is the new one ($old, now $(version))" '[ "$(version)" != "$old" ]'
check "the cat keeps its name ($(name))" '[ "$(name)" = "$named" ] && adb shell uiautomator dump /sdcard/ui.xml > /dev/null 2>&1 && adb shell cat /sdcard/ui.xml | grep -q "$named"'
check "and it is still your friend ($(points) points)" '[ "$(points)" = "$before" ]'
tap_text "Turn on"; sleep 3; adb shell input keyevent KEYCODE_HOME; sleep 2; shot 00-walks-again
check "it walks again without asking for anything" '[ -n "$(cat_box)" ]'
adb logcat -d > shots/00-logcat.txt; check "no crash" '! grep -q "FATAL EXCEPTION" shots/00-logcat.txt'
adb uninstall $PKG                       # the next test starts from nothing
exit $fail
