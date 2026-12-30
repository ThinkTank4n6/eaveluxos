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
finish() {
  code=$?
  xcrun simctl io "$id" screenshot shots/iphone-last.png || true
  xcrun simctl spawn "$id" log show --last 10m --predicate 'process == "EaveLuxOS"' > shots/iphone-log.txt || true
  [ $code = 0 ] || { echo "On the screen:"; shots/read shots/iphone-last.png || true
    grep -E "Traceback|Error|File \"|eaveluxos|couldn.t" shots/iphone-log.txt | tail -40 || true; }
}
trap finish EXIT
refused() {
  for _ in $(seq 40); do
    code=$(curl -s -m 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8787/api/settings || true)
    if [ "$code" = 403 ]; then return 0; fi
    sleep 3
  done
  echo "Expected 403 from the app, got $code."; return 1
}
cat > shots/read.swift <<'S'
import Vision
let r = VNRecognizeTextRequest()
try VNImageRequestHandler(url: URL(fileURLWithPath: CommandLine.arguments[1])).perform([r])
for o in r.results ?? [] { print(o.topCandidates(1)[0].string) }
S
xcrun --sdk macosx swiftc shots/read.swift -o shots/read
shows() {
  for _ in $(seq 20); do
    xcrun simctl io "$id" screenshot "$1" 2> /dev/null
    shots/read "$1" > shots/text.txt
    if grep -q "Get started" shots/text.txt; then return 0; fi
    sleep 3
  done
  echo "The setup page didn't show. On the screen:"; cat shots/text.txt; return 1
}
xcrun simctl launch "$id" "$app"; refused; shows shots/iphone-setup.png; cat shots/text.txt
xcrun simctl launch "$id" com.apple.Preferences; sleep 20
xcrun simctl launch "$id" "$app"; refused; shows shots/iphone-back.png

# A secret saved readable by the first test version is encrypted at the next
# start, and can still be read at the one after.
data=$(xcrun simctl get_app_container "$id" "$app" data)
db=$(find "$data" -name eaveluxos.db); [ -n "$db" ]
stop() { xcrun simctl terminate "$id" "$app"; sleep 2; }
again() { xcrun simctl launch "$id" "$app"; refused; shows shots/iphone-again.png; }
stop; python3 check-secrets.py plant "$db"
grep -rl readable-1234 "$data" > /dev/null || { echo "The readable secret wasn't put in."; exit 1; }
again; stop; python3 check-secrets.py check "$db"
if grep -rl readable-1234 "$data"; then echo "Still readable there."; exit 1; fi
again; sleep 5
line=$(xcrun simctl spawn "$id" log show --last 3m --predicate 'process == "EaveLuxOS"' | grep -o "Saved secrets: .*" | tail -1); echo "$line"
[[ "$line" =~ Saved\ secrets:\ ([1-9][0-9]*),\ encrypted:\ ([0-9]+),\ readable\ here:\ ([0-9]+) ]]
[ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[2]}" ] && [ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[3]}" ]
echo "iPhone: the page shows, other programs are refused, it comes back, and secrets are encrypted."
