#!/usr/bin/env bash
# Starts the built app on a simulated iPhone and takes its picture. A
# simulated iPhone shares the Mac's network, so its page can be asked for here.
set -eu
app=com.thinktankforensics.eaveluxos-mobile
mkdir -p shots
id=$(xcrun simctl list devices available -j | python3 -c "
import json, sys
print(next(d['udid'] for k, v in json.load(sys.stdin)['devices'].items() if 'iOS' in k for d in v if 'iPhone' in d['name']))")
xcrun simctl boot "$id"; xcrun simctl bootstatus "$id" > /dev/null
xcrun simctl install "$id" "$(find build -name '*.app' -path '*iphonesimulator*' | head -1)"
trap 'xcrun simctl io "$id" screenshot shots/iphone-last.png || true; xcrun simctl spawn "$id" log show --last 5m --predicate "process == \"EaveLuxOS\"" > shots/iphone-log.txt || true' EXIT
refused() {
  for _ in $(seq 40); do
    code=$(curl -s -m 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8787/api/settings || true)
    if [ "$code" = 403 ]; then return 0; fi
    sleep 3
  done
  echo "Expected 403 from the app, got $code."; return 1
}
xcrun simctl launch "$id" "$app"; refused; sleep 15
xcrun simctl io "$id" screenshot shots/iphone-setup.png
xcrun simctl launch "$id" com.apple.Preferences; sleep 20
xcrun simctl launch "$id" "$app"; refused; sleep 5
echo "iPhone: it runs, other programs are refused, and it comes back. See the picture for the page itself."
