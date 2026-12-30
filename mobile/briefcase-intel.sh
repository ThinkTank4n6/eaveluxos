#!/usr/bin/env bash
# shortcut: on an Intel Mac, Briefcase 0.4.8 looks for Intel parts for the
# phone, which don't exist; take this out when Briefcase is fixed.
set -eu
f=$(python -c 'import briefcase.platforms.iOS.xcode as x; print(x.__file__)')
sed -i '' 's/^            platform = "iphoneos"$/            platform, arch = "iphoneos", "arm64"/' "$f"
grep -q 'platform, arch = "iphoneos", "arm64"' "$f"
