#!/usr/bin/env bash
# Installs the test file on the running simulated phone and checks that the
# app shows its page, before and after a stay in the background.
set -eu
app=com.thinktankforensics.eaveluxos_mobile
mkdir -p shots
trap 'timeout 60 adb exec-out screencap -p > shots/android-last.png || true; timeout 60 adb logcat -d > shots/android-log.txt || true; grep -E "python|AndroidRuntime|chromium" shots/android-log.txt | tail -40 || true' EXIT
timeout 300 adb wait-for-device
timeout 300 adb shell 'while [ "$(getprop sys.boot_completed)" != 1 ]; do sleep 2; done'
echo "The phone started."
timeout 300 adb install -r dist/*.apk
shows() {
  for _ in $(seq 40); do
    timeout 30 adb shell uiautomator dump /sdcard/ui.xml > /dev/null 2>&1 || true
    if adb shell cat /sdcard/ui.xml | grep -q "Get started"; then return 0; fi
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
echo "Android: the page shows, other programs are refused, and it comes back."
