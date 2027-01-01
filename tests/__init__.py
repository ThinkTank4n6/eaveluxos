# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
import os

# Tests make their own temporary app folders and expect ./data inside them.
# Without this, on Windows they'd use the real %LOCALAPPDATA%\\EaveLuxOS (3.7).
os.environ["EAVELUXOS_PORTABLE"] = "1"

# The real cloud needs a moment after a resync request; the fake one does not.
from eaveluxos.api import TrimlightAPI as _T
_T.resync_wait = 0
_T.read_retry_wait = 0           # 4.3.8

# 4.45.31: the app carries the project's release key, so an update must be
# signed with the owner's private key, which no test has (and none should).
# Tests of updating make their own key or none; the key the app ships with
# is kept here for the tests of that (tests/test_signed44531.py).
import eaveluxos.releasesig as _releasesig
_releasesig.SHIPPED_KEYS = _releasesig.KEYS
_releasesig.KEYS = ()

# Tests never ask GitHub for new versions.
os.environ["EAVELUXOS_UPDATE_CHECK"] = "0"

# Nor do they start phone alerts or game-day fetching.
os.environ["EAVELUXOS_BACKGROUND"] = "0"

# The backup timer waits for two matching readings 2 minutes apart before it
# writes (4.2.1). Tests of everything else write at once; the tests of that
# wait set it back (tests/test_safety421.py).
import eaveluxos.safety as _safety
_safety.SETTLE = 0
_safety.READBACK_PAUSES = (0, 0, 0)    # read again at once (4.3.8)
# The backup timer is paused for everyone in 4.3.9 (safety.PAUSED); its own
# tests still test it. tests/test_review438.py tests the pause.
_safety.PAUSED = False
import eaveluxos.lanlink as _lanlink
_lanlink.GREET_PAUSE = 0               # no half-second pause after each greeting (4.4)
_lanlink.ASK_AGAIN = 0.3               # ask again sooner (4.4.3)
_lanlink.ON_TAKES = 0
_lanlink.GAP = 0                       # no 5 seconds between a question and an on/off (tests/test_gap44541.py tests it)
_lanlink.LONGER = 0
from eaveluxos import localmode as _localmode
_localmode.RECONNECT_WAIT = 0.2         # a short wait, not 12 seconds (4.6); a real gap, as the controller sees one


# 4.34.5: a pattern sent right after "on" is sent again 8 and 16 seconds
# later. Tests of everything else don't wait for that (it would arrive at the
# pretend controller after they end); tests/test_settle4345.py tests it.
import eaveluxos.localmode as _localmode


class _NoTimer:
    def __init__(self, *a, **k):
        self.daemon = True

    def start(self):
        pass


_localmode.Commands.TIMER = _NoTimer
