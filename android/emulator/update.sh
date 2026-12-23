#!/usr/bin/env bash
# Installs the published app, and then this version over it, like everybody who already has the cat.
# Only the signed version can do that. usage: update.sh path/to/signed.apk
. "$(dirname "$0")/tools.sh"
points() { prefs | grep -oE 'points-orange. value=.[0-9]+' | grep -oE '[0-9]+$'; }
version() { adb shell dumpsys package $PKG | grep -m1 -oE 'versionName=[^ ]+' | tr -d '\r'; }

curl -fsSL --retry 3 -o published.apk https://github.com/Kevin19e/desktop-cat/releases/download/android-v1.0.0/DesktopCat-android.apk || exit 1
adb install published.apk | tail -1; old=$(version)
adb shell appops set $PKG SYSTEM_ALERT_WINDOW allow
[ "$(adb shell getprop ro.build.version.sdk | tr -d '\r')" -ge 33 ] && adb shell pm grant $PKG android.permission.POST_NOTIFICATIONS
adb shell am start -W -n $PKG/.MainActivity > /dev/null; sleep 2
tap_text "Orange Tabby"; sleep 1
tap_text ".*Give it a name"; sleep 1; for c in M i m i; do adb shell input text $c; done; sleep 1
tap_text "Save" || tap_text "SAVE"; sleep 1
tap_text "Turn on"; sleep 3; adb shell input keyevent KEYCODE_HOME; sleep 3
adb shell input tap $(sitting); sleep 1.5
before=$(points); shot 00-published
check "the published cat has a name and a friend ($old, $before points)" 'prefs | grep -q "name-orange.*Mimi" && [ "${before:-0}" -gt 0 ]'

check "this version installs over it" 'adb install -r "$1" | tee /dev/stderr | grep -q Success'
adb shell am start -W -n $PKG/.MainActivity > /dev/null; sleep 2; shot 00-updated
check "it is the new one ($old, now $(version))" '[ "$(version)" != "$old" ]'
check "the cat keeps its name" 'adb shell uiautomator dump /sdcard/ui.xml > /dev/null 2>&1; adb shell cat /sdcard/ui.xml | grep -q "Mimi"'
check "and it is still your friend ($(points) points)" '[ "$(points)" = "$before" ]'
tap_text "Turn on"; sleep 3; adb shell input keyevent KEYCODE_HOME; sleep 2; shot 00-walks-again
check "it walks again without asking for anything" '[ -n "$(cat_box)" ]'
adb uninstall $PKG                       # the next test starts from nothing
exit $fail
