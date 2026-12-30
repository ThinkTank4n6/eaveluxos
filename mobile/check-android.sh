#!/usr/bin/env bash
# Installs the test file on the running simulated phone and checks that the
# app shows its page, before and after a stay in the background.
set -eu
app=com.thinktankforensics.eaveluxos_mobile
mkdir -p shots
trap 'timeout 60 adb exec-out screencap -p > shots/android-last.png || true; timeout 60 adb logcat -d > shots/android-log.txt || true; grep -E "python|AndroidRuntime|chromium" shots/android-log.txt | tail -40 || true' EXIT
timeout 120 adb wait-for-device
timeout 300 adb shell 'while [ "$(getprop sys.boot_completed)" != 1 ]; do sleep 2; done'
echo "The phone started."
timeout 300 adb install -r dist/*.apk
shows() {
  for _ in $(seq 40); do
    adb shell rm -f /sdcard/ui.xml      # a failed look would leave the last one
    timeout 30 adb shell uiautomator dump /sdcard/ui.xml > /dev/null 2>&1 || true
    if adb shell cat /sdcard/ui.xml 2> /dev/null | grep -q "Get started"; then return 0; fi
    sleep 3
  done
  echo "The setup page didn't show. On the screen:"
  adb shell cat /sdcard/ui.xml | grep -o 'text="[^"]\+"' | head -30; return 1
}
start() { adb shell monkey -p "$app" -c android.intent.category.LAUNCHER 1 > /dev/null; }
start; shows; adb exec-out screencap -p > shots/android-setup.png
adb forward tcp:18787 tcp:8787
code=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18787/api/settings || true)
[ "$code" = 403 ] || { echo "Another program on the phone got $code, not 403."; exit 1; }
adb shell input keyevent HOME; sleep 20; start; shows

# A secret saved readable by the first test version is encrypted at the next
# start, and can still be read at the one after.
in_app() { adb shell "run-as $app $1"; }
db=$(in_app "find . -name eaveluxos.db" | tr -d '\r'); [ -n "$db" ]
pull() { rm -f shots/check.db*; for x in "" -wal; do adb exec-out run-as "$app" cat "$db$x" > "shots/check.db$x"; done; }
stop() { adb shell am force-stop "$app"; sleep 2; }
stop; pull; python3 check-secrets.py plant shots/check.db
in_app "rm -f $db-wal $db-shm"; adb shell "run-as $app sh -c 'cat > $db'" < shots/check.db
in_app "grep -rl readable-1234 ." | grep -q . || { echo "The readable secret wasn't put in."; exit 1; }
start; shows; stop; pull; python3 check-secrets.py check shots/check.db
if in_app "grep -rl readable-1234 ." | grep .; then echo "Still readable there."; exit 1; fi
adb logcat -c; start; shows
line=$(adb logcat -d | grep -o "Saved secrets: .*" | tail -1); echo "$line"
[[ "$line" =~ Saved\ secrets:\ ([1-9][0-9]*),\ encrypted:\ ([0-9]+),\ readable\ here:\ ([0-9]+) ]]
[ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[2]}" ] && [ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[3]}" ]
rm -f shots/check.db*
echo "Android: the page shows, other programs are refused, it comes back, and secrets are encrypted."
