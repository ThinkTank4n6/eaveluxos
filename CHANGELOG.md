# Changelog

## 4.45.41: room between a question and "on" or "off", "on" last, and a page that waits for the controller

**Fixed (sixth test version; to be tried on the owner's controller before
release): "on" and "off" lost next to a question.** The first test version
of 4.45.41, tried on Dec 30 at 6:21 PM, didn't cure it: Flyers lit on the
first press in 4 rounds of 10, and one Off was enough in only 2. Its network
capture, with the four before it and the log, shows the larger cause. The
app asks the controller what it has after each on and off, and that question
also sets its clock:

- an on or off sent within a second of a question never took, 0 of 25.
  Every automatic retry went out 0.6 seconds after one, so no retry could
  work, in this version or before;
- "on" sent 3 seconds or more after the last question took 7 times of 7;
  sooner, 0 of 7;
- the first test version asked 2 seconds after each press (5 before), and
  "off" failed more often: three times with no question before it.

Why the controller does this isn't known. What changes:

- **At least 5 seconds between a question and an on or off, either way**,
  for a press, the schedule, the retries and Trimlight's cloud as the last
  resort (7 seconds after an answer since the sixth test version). A press
  right after a question waits for it. A
  waiting question lets a press go first, and a newer press ends the wait.
- **It is asked 5 seconds after each on or off** (2 in the first test
  version), and sent again 7 seconds after an answer that disagrees.
- **Fewer questions.** The pattern sent again at 8 seconds uses the answer
  from the 5 second check, and each answer also updates what the app knows
  of the patterns saved on the controller, so a press seldom has to ask.
- **"Checking" stays until the retry has had its chance.** "Lights on? Not
  confirmed" came up as the retry was on its way, and asked for a second
  press.
- The bottom of the page and the log say **test version 6**, as every test
  version is 4.45.41. The builder refuses to make a release that still says so.

**Changed in the sixth test version.** The owner tried the fifth on Jan 1,
2027, 1:23 to 2:00 PM. "On", three music shows and a countdown worked. "Off"
had to be pressed again in 5 rounds of 9:

- **5 seconds after an answer was too soon.** In all the captures together,
  an on or off sent 5.4 to 5.8 seconds after an answer was refused 19 times
  of 29, and one sent 6.4 to 10 seconds after it 0 times of 21. The retries
  always went at 5.5. They, and a press, now wait 7 seconds after an answer.
  The wait before a question stays 5.
- The refusals after a music show (Dec 31) were at 5.6 seconds as well, so
  "on" no longer goes through the cloud first after a show (added in the
  fourth).

**Changed in the fifth test version.** The owner's New Year's Eve countdown,
on the third (the fourth wasn't tried), showed four things:

- **A refused "on" left a whole countdown in the dark.** "On" was refused at
  11:50 PM, three times, and the later steps sent patterns only. Now the
  next pattern (a countdown's, a flash's or any other) sends "on" with it
  for as long as the controller says its lights are off. Why it refused
  isn't known: it was 11 hours after the last music show, so a show isn't
  the whole cause.
- **The lights went off 17 seconds before the last 10.** The last step of the
  build-up was meant to hold for 50 seconds, and ended after 32 (since
  4.41). There is one more step there now.
- **Midnight came 3 seconds late.** The third test version sent "on" again
  with each of the last seconds. They are colors only now. And a countdown
  read the time in whole seconds, so each step was up to a second late, and
  didn't count the time a step took to send.
- A countdown's patterns leave 0.75 seconds early over the home network, the
  time they take to get there.

**Changed in the fourth test version.** The owner tried the third on Dec 31,
12:12 to 12:31 PM, with a network capture. In the rounds without music every
on and off took the first time it was sent. Two things were left:

- **The last pattern came on first, for about 9 seconds.** The controller
  ignored each live pattern sent while its lights were off (4 of 4), so the
  "on" after it brought back the one before. The third test version was
  built on the belief that it keeps such a pattern, which was wrong. With
  the lights off, the app now sends "on", then the pattern about 2 seconds
  later, then "on" again, the order that lit them 5 times of 5 on Dec 30.
  With the lights already on it is the pattern, then "on".
- **After a show from this computer the controller refused "on"** in 2
  rounds of 3, twice each, with no question near. Trimlight's cloud lit it
  both times, but the app turned to it only after about a minute. The first
  "on" after a music show now goes through the cloud as soon as the
  controller says it is still off, and over the home network again if the
  cloud can't be reached. (Taken out again in the sixth.)
- **The last pattern stayed for 23 seconds after a late "on"** (the owner's
  camera, 12:27:01 to 12:27:24 PM). The right one was sent again 8 seconds
  after the controller said on; that is now 8 seconds after the "on" that
  took, so at once when the controller has already had that long.
- **The controller isn't asked twice** when a page has just read it, so a
  press soon after Stop waits less.

**Changed in the third test version.** A review of the second, before it was
tried on the owner's controller, found these in it:

- **A page opened just as "on" was being sent could still put the lights
  off.** The controller's saved patterns and Test connection waited their 5
  seconds, then for the connection, and asked at once when they got it,
  even if an "on" had gone in the meantime. They look again now.
- **"Checking" stayed for about 40 seconds** when the lights didn't answer
  to "on", as the page was never told that the retry had failed. It now
  says **Lights on? Not confirmed** as soon as the retry has failed.
- **The page could count a retry that was never sent**, when the controller
  didn't answer the first question.
- **Studio shows ran at about half speed**: each look sent "on" again, and
  waited 5 seconds for it. Only the first look switches the lights on.
- **A flash, or the schedule coming back, within 5 seconds of "on"** sent
  its live pattern right after it, which can put the lights off. "On" goes
  once more after it.
- **Off or a pattern on Home during Music zones or My pattern** went only
  through Trimlight's cloud. The show is ended first, as with a show from
  this computer since 4.45.39, and the press goes over the home network.
- A pattern changed or deleted here on the controller is looked up again
  before it is shown by its number, and a controller that doesn't answer no
  longer counts as one that hasn't got the pattern.
- Lights that go off a second time after "on" are now in Activity.
- **An on or off through Trimlight's cloud keeps the same 5 seconds** from
  the app's questions as one over the home network.
- **The first press of an evening doesn't ask first.** It asked which
  patterns the controller holds, then waited 5 seconds before "on".
- **A music show asks the controller first**, so one started within 5
  seconds of an on or off waits. Off pressed while a show is connecting no
  longer has the show switch the lights on after it.
- Back to the schedule within 5 seconds of "on" doesn't fade.

Not covered: a music show that starts with the lights off, which asks and
switches on in one connection, as before; a pattern split over controllers
or chosen for one of several, where "on" still goes first; the Trimlight app or its cloud
asking the controller at the same moment.

**Fixed: Off, then a pattern, and the lights stayed dark.** The owner's report, Dec 30: Off, then
Flyers colors, and nothing lit, while a pattern saved on the controller lit
it every time. Three network captures and his log from Dec 24 to 30 show
why. Counted in that log, lights off and then "on":

- followed by a live pattern (one of the app's own): refused 30 times of 45;
- followed by a pattern saved on the controller, shown by its number:
  refused 0 times of 13.

In the captures every "on" that didn't last had a live pattern between it
and the controller's next answer, and "on" alone lasted each time, for this
app and for Trimlight's. The app sent the live pattern right after "on",
then again 8 and 16 seconds later, and once more with each retry, so it kept
undoing its own "on". (The bytes themselves are the same as Trimlight's
app sends; the order is what differed.) What changes:

- **"On" is the last thing sent, after the live pattern.** (The first three
  test versions sent the pattern, then "on"; the fourth sends an "on" before
  it too, see above.)
- **While the controller says off, only "on" is sent again**, never the
  pattern.
- **The pattern sent again 8 and 16 seconds after "on"** (4.34.5: a
  controller can bring back its last pattern as it starts) goes only if the
  controller, asked just before on the same connection, says it is on. It
  is asked once more at 24 seconds. If it had said on and now says off,
  "on" goes once more by itself, with no pattern after it.
- A pattern saved on the controller, a split pattern and a fade in from
  dark go in the same order as before.

Not covered: a controller that says on while its lights are dark; and a fade in from
dark, where the pattern still follows "on" (if that is refused, "on" alone
now follows).

**Fixed: the page and the log said "on" for what was only sent.**

- The header and Home's headline say **Checking** after a press, and
  **Lights on** or **Lights off** only once the controller has said so. If
  it says otherwise: **The lights may not be on**. If it couldn't be asked:
  **Lights on, not confirmed**. The same line is on Schedule and Quick.
- While a check runs the page reads the answer every 2 seconds (it waited
  up to half a minute on Home and a minute elsewhere). Only the words
  change; the page isn't redrawn.
- Pressing a pattern or Off on Home, or Run the schedule, now updates the
  header too; it kept its old words until the next regular read.
- The log says *sent "lights on"* and Activity *Sent: lights on (…)*. The
  log's *confirmed its lights are on* is the controller's own answer.

## 4.45.40: evidence when the controller refuses "on", and typing that survives a redraw

**Not fixed, and now measured: the controller that refuses "on".** The
owner's log, Dec 29, 3:20 to 3:23 PM, on 4.45.39: after the first music
show of the afternoon, "on" was sent 13 times over the home network and
twice through Trimlight's cloud, and each time the controller answered
that its lights were off. The same happened on Dec 25 (4:42 to 5:27 PM).
It happened a third time that evening (6:30 PM), and that one was
caught in a network capture of everything between the app and the
controller. What is known from the three:

- It needs no update and no music show before it. The evening one had
  neither: "off" by hand, then Run the schedule 7 seconds later. (The
  first note of this, that an update restart came before each, was
  wrong.)
- The "on" reached the controller (its connection answered before and
  after it), and it then reported its lights off 22, 30, 44 and 57
  seconds later. Those reports are the same as a well
  controller's, byte for byte, but for the on/off byte and the clock. So
  the cause isn't in what the controller says of itself.
- Both of Dec 29's began when "on" followed "off" within seconds, just
  after the app had also told Trimlight's cloud "off" (6 and 18 seconds
  before). At 3:25 PM "on" followed "off" by 20 seconds with nothing
  told to the cloud, and was confirmed. That is a lead, not a cause.
- All three ended when a music show was started and stopped.

The cause isn't known, and nothing is sent on a guess. What changes is
what is recorded:

- The log's "While refusing" line, added in 4.45.35 for exactly this,
  was never written: it asked the controller again for its report, and
  a refusing controller left that one read unanswered each time (0
  bytes; Dec 25 twice, Dec 29 at 3:22:06 PM). But every "it says off"
  was itself a full report, read and dropped for its one switch byte.
  That answer is now kept, and the log describes it: once at the first
  sign ("While saying otherwise"), and again when the round ends in a
  refusal.
- The report shows all of what follows the patterns, up to 256 bytes
  (96 before; a well controller of his holds 190 there).
- The header went on saying "Lights on" for those three minutes. It now
  says "Lights on? Not confirmed" (or "Lights off? Not confirmed") from
  the moment the controller answers otherwise until it agrees.
- 4.45.39's own fix held that afternoon: three shows, a pattern before
  "off" each time, and Trimlight's cloud could read the controller after
  every one.

**Fixed: what was being typed was lost when the page redrew itself.**
Pages redraw when something is saved or an answer arrives. A box being
typed in at that moment came back with its old value (4.45.39 found
this on the Create page; a sound clip's length was lost the same way in
a test). The box that has the cursor is now found again in the redrawn
page and gets the typed text and the cursor back. Only while typing:
after Enter, Tab, a tap elsewhere or a change, the page shows what it
holds, as before. Not if the page's own value for that box changed
meanwhile, never a password box, and only a box that can be told apart
from every other (by its id or data- attributes). A box that was typed
in and then left, with nothing saved yet, is not covered by this; the
Create page keeps those since 4.45.39.

**Fixed (a second program's review of 4.45.39, EL39-03): the pattern
shown after a music show could depend on Trimlight's cloud.** A pattern
saved on the controller is shown by its number, which the app learns
from the cloud, and after a restart that lookup is the one thing that
can fail at that moment. Tonight's pattern is still tried first; if it
can't be looked up, the first pattern the app holds in full is shown in
its place.

**Changed (the same review, EL39-02): a release is built only when Tests
passed on that commit.** The release workflow tested on Linux only, and
4.45.38 was tagged while its browser test was failing on a real fault.
Its build now waits for a job that asks GitHub whether the Tests
workflow (Windows, Mac, Linux, browser) has passed on the very commit
being released, and stops with instructions if it hasn't. Security
scans are not part of the gate: on Dec 29 GitHub's own code-scanning
status failed on a clean scan.

## 4.45.39: the controller is left in a pattern after a music show

**Fixed: after a music show that ended with the lights going off,
Trimlight's cloud could not read the controller.** Four shows of four in
the owner's log: Dec 25 at 12:45 PM, Dec 27 at 11:34 AM and 12:02 PM, and
Dec 28 at 3:29 PM on 4.45.38. Each time "Controller can't be read" (code
12006, "unable to identify effect boundary") came within a minute of the
show ending, and lasted until the lights next came on.

- 4.45.38 asked which of two causes it was. The Dec 28 show switched the
  lights on first and the cloud still lost the controller 30 seconds
  after it ended. So it is not music mode started on a switched-off
  controller. It is the show ending with "off" and nothing else, which
  leaves the controller in music mode.
- "Off" alone never cleared it: seven more that afternoon did nothing. A
  pattern did, every time (Dec 27 at 11:59 AM; each sunset; Dec 28 at
  4:45 PM, 45 seconds after the "on" and pattern).
- Now, when the lights go off after a music show, the app first shows the
  pattern the On button would show, then sends "off". It goes live over
  the home network, as every pattern of this app's does: nothing is saved
  on the controller and nothing goes through the cloud. The pattern shows
  for about a second. If it can't be shown, "off" is sent as before. A
  controller the app had switched off and left off (a second controller
  the show wasn't on) gets no pattern.
- Off, or a pattern, chosen on Home during a show from this computer was
  sent while the show still held the one connection the controller
  takes, so it went through Trimlight's cloud and left music mode on. The
  show is now ended first and the change goes over the home network.
- A second program's review of this fix (EL39-01, confirmed here): when
  that pattern couldn't be shown at the moment the show ended, "off" was
  sent all the same and the app forgot the controller was still in music
  mode, so nothing tried again. It is now remembered for each controller
  by itself until a pattern does reach it over the home network: the
  next "on" does, and so does the next "off" (Off pressed again, or Run
  the schedule), which shows the pattern first. Nothing is tried later by
  itself, so lights that are off never flash minutes afterwards, and an
  Off is never held up or undone. The log says when it is waiting.
  tests/repro_min_music_recovery_forgotten.py.
- Not yet proven on a controller: that a pattern followed at once by
  "off" clears music mode as a pattern left showing does. One daytime
  show on 4.45.39 tells.
- tests/repro_min_music_mode_left_on.py; tests/test_music44539.py.

**Fixed: a second new device within a minute got no alert.** 4.45.38 held
new-device alerts to one a minute for an account. That limit was meant
for a device that doesn't say which it is (it looks new at every
sign-in), and it also swallowed the alert for a second, different device
signing in right behind the first. The limit now applies only to devices
that don't name themselves. Every sign-in is still in the log and the
audit log.

**Fixed: Start automatically on a Raspberry Pi started outside a login.**
John's Pi (Dec 28) ran the app from boot, outside his login, and ticking
the box failed with "Failed to connect to user scope bus". The app now
points systemctl at the login's own folder (/run/user/NUMBER) when it is
there and the environment doesn't name it. With no such folder (no login
and lingering off) systemd's message is shown as before, and the manual
says what to run.

**Audit: what stays on the server, and what the browser keeps** (asked
for by the owner, Dec 28).

- Every address the app answers (147) was asked as an Administrator, an
  Editor, a Viewer and from the app computer, with made-up secrets saved
  first. None of these came back to anyone: the Trimlight client secret,
  the AI key, the camera's address and password, the MQTT password, the
  calendar's private address, any password hash, another account's
  session. That is now a test that runs with every build.
- Three things are shown, to an Administrator only, because they have to
  be copied somewhere: the webhook address, the phone-alert topic and
  the Trimlight Client ID. An Editor or Viewer never gets them.
- The browser keeps 13 kinds of thing. One is sensitive: the sign-in
  token. The rest are conveniences (theme, folded sections, sort order,
  this browser's name for the new-device check). No cookie, no
  sessionStorage, no IndexedDB, and the offline copy never keeps an
  answer from the app. A test now fails when a new one is added.
- Not changed: where the sign-in token is kept. That is a decision for
  the owner, laid out for him separately.

**Fixed: Create could wipe a description as it was typed.** The Create
page asks, after it opens, whether there is an AI key and whether there
is a house photo, and redraws itself when each answer comes. The
description and the "Use AI" and "Design it for my house" boxes were
only remembered at Make it, so anything typed or ticked before a late
answer was wiped, and Make it then said "Describe the pattern first."
On a fast computer the answers come before anyone can type. On GitHub's
test machine they came in between, which failed the browser test on
Dec 27 (4.45.38) and Dec 29. The first time was put down to a slow
machine; that was wrong. What is typed and ticked is now kept across
the redraw, and the cursor stays in the box. The test now forces the
redraw at the worst moment.

**Ended: the Intel Mac download** (`EaveLuxOS-macOS-Intel.dmg`, 4.10.1 to
4.45.38), by the owner's decision.

- The encryption package has had no ready-made build for Intel Macs
  since 49.0.0, so that one download was built with 48.0.1, which has
  three published faults (GitHub's alerts 1 to 3). They are in parts this
  app doesn't use, but every release carried them. All downloads are now
  built with 50.0.1.
- A copy already installed on an Intel Mac keeps working. It is told when
  a newer version is out and sent to the release page; it is never
  offered the Apple silicon file. From source the app still runs on an
  Intel Mac.
- The Apple silicon download (`EaveLuxOS-macOS.dmg`) is unchanged.

**Housekeeping.**

- The tests also run every night on GitHub (06:17 UTC), so one that
  depends on the hour (4.45.37's failed only after sunset) shows within a
  day.
- Seven pieces of code nothing used were removed: controller.touch_override,
  schedule.load_config, lanlink.same_record, store.end_user_sessions,
  store.end_other_sessions, store.forget_devices, vault.MAX_FILE.
- tests/test_sound49.py's page test failed here about one run in eight
  ("never: length saved"): it typed the clip's length before the page
  had redrawn itself after saving the start. It now waits for the redraw.
- tests/test_audit44537.py ran six of its tests twice (two names left in
  the module); it no longer does.

## 4.45.38: a music show in daylight, and three sign-in safeguards

**Fixed: "Music from this computer" lit nothing when the lights were off.**
The owner started it on Dec 27 at 12:02 PM, with the schedule's lights off
(on 4.45.37). Home never said on and his camera showed no show. The app
sent the controller its music settings and never switched it on. Music
zones has sent "on" first since 4.34.1; this show was missed then.

- The show now asks the controller what it has, as it always did on
  opening, and when the controller doesn't say its lights are on, sends
  "on" before the music settings, on the show's own connection. The log
  says "the lights were off, so they were switched on for the show". On
  an ordinary evening, with the lights on, the show opens exactly as
  before: nothing more is sent.
- The "on" is noted like any other sent over the home network, so the
  schedule's "off" when the show ends is sent and checked.
- `tests/repro_min_music_show_lights_off.py` prints BUG, or OK with
  `--fixed`; `tests/test_music44538.py` has the rest.

What his three shows that day also showed, and what this version does
not claim:

- Each time the show ran with the lights off (Dec 25 at 12:45 PM, Dec 27
  at 11:34 AM and 12:02 PM), Trimlight's cloud could not read the
  controller within a minute of the show ending ("Controller can't be
  read", code 12006), until the next command over the home network.
  Three times of three.
- It is not known whether that came from music mode being started on a
  switched-off controller (which this version ends) or from the show
  ending with "off" and no pattern, which leaves the controller in music
  mode (which this version does not change). One daytime show on
  4.45.38 tells which.
- It is not the cause of the "on" a controller refuses (4.45.33). On
  Dec 27 the cloud couldn't read the controller for 4 hours 39 minutes
  and the sunset "on" was confirmed in 5.6 seconds. That fault is still
  unexplained.

**New: a sign-in from a new device is reported.** Each browser makes a
random name for itself the first time it signs in and keeps it; the app
keeps only its SHA-256, per account (50 at most). When an account signs
in from a browser it hasn't used before:

- the log and the audit log say so, with the kind of browser ("Safari on
  iPhone", worked out from what the browser calls itself, never shown
  raw) and its address;
- a phone alert goes out when alerts are on, from a thread of its own
  (a sign-in never waits for the alert server), at most once a minute
  for an account.

A browser that sends no name (an older page still open, a script) counts
as new every time, and nothing is kept for it. Signing in at the app
computer itself is remembered, not reported. The device an invite is
taken up on is known from then on. After updating, the first sign-in
from each device you already use is reported once.

**New: hours for Editors and Viewers** (Setup › Accounts & access, off
by default). Outside them an Editor or Viewer can't sign in (told why,
only after a right password, and not counted as a wrong try), and one who
is signed in is signed out at their next request. Administrators, the
app computer and API tokens are never held to them. The lights don't
change: what was set keeps running. The hours are kept with the other
sign-in settings and come back with an encrypted backup.

**Changed: more of what is hard to undo asks a phone for the password
again.** 22 changes already did. Added: `/api/device/update` (the
controller's LED chip, color order and ports through Trimlight's cloud),
`/api/local/ports`, `/api/local/address`, `/api/musiclink/address` (where
commands are sent), `/api/alerts/settings` (where alerts, now including
the one above, go), `/api/update/settings`, `/api/backups/restore`,
`/api/history/restore`, `/api/local/delete`. As with the others, the app
computer isn't asked, and **an API token can no longer do these nine**
(it never could do the 22).

**Tests**

- The Mac job on GitHub skipped every test with two pretend controllers:
  a Mac has only 127.0.0.1, and the second one listens on 127.0.0.2
  (about 60 tests, seen in the owner's log of Dec 26). A new job,
  `mac-two-controllers`, adds the addresses and runs everything once
  more. It has never run, so for now it can fail without failing the
  run; that line comes out when it has passed.
- Correction to 4.45.37's entry below: the on/off tests failed after
  **sunset in Philadelphia** (the tests' made-up location; 4:43 PM that
  day), not "after 5 PM". GitHub's Mac job failed on them at 4:52 PM.
- In two of this version's own test files a loop variable left in the
  module made the test loader run one class twice; it is removed there.

**Name and logo.** `TRADEMARKS.md` says the MIT License covers the code
and not the EaveLuxOS name or logo; the README and the manual's License
section point to it.

Not tried on a controller, a Mac or Windows before this was packaged.

## 4.45.37: a second program's audit of 4.45.36

A second program read 4.45.36 and listed ten findings (EL36-01 to
EL36-10); it ran twenty of this project's tests and none of the rest, no
hardware and no browser. Each finding was read against the code here
before anything was changed. Six are fixed in this version, four are not.

Fixed:

- **EL36-01 (was EL32-01): my own new password undid an Administrator's
  change.** Changing your own password saved the whole account again from
  what was read when the request arrived. An Administrator who turned
  that account off, or changed its role or name, in the moment the new
  password was being worked out had that undone: an account switched off
  came back on. The password is now changed on its own, in one step with
  the checks that the account still exists, is still on, and still has
  the password that was just checked.
- **EL36-02 (was EL32-02): a photo saved over a restore that couldn't be
  finished.** If a backup being put back was cut off and clearing it up
  failed (a full disk, a file held open), a house photo could still be
  saved or deleted. The next start then finished the old restore over it:
  the new photo was replaced by the one from before, or deleted. Saving
  and deleting a photo are now refused until the restore is cleared up,
  with what to do. Deleting a photo never tried to clear it up at all.
- **EL36-03 (was EL32-03): the record of a restore under way.** It was
  rewritten in place, so a write cut off part-way (the disk filling,
  which is also how a photo gets stuck) left half a record, and a record
  that couldn't be read was deleted. It is now written beside the old one
  and moved into place, so the old one stays whole if the new one can't be
  written (it names every photo, and the next start puts back each one
  that still has its copy from before). One that can't be read is kept
  under another name in the photos folder, not deleted.
- **EL36-04 (new): the on/off check and a show the schedule starts.** The
  check added in 4.45.33 kept out of a show started with the Music button
  and shows from this computer. A music show from the schedule, a paused
  schedule and settings that can't run a schedule are hands-off as well,
  by another route, and a check queued a few seconds before one of them
  began could send "on" again, and through the cloud, into it. The check
  now asks what the lights should be before each question and before
  each thing it sends, and stepping back ends every check under way.
- **EL36-05 (new): a Music zones show on one controller stopped the check
  for every controller.** It counts for its own controller. (While any
  music show runs the whole house is hands-off, so in practice nothing
  was being sent to the other controllers either.)
- **EL36-06 (new), in part:** Home says **Not confirmed by the
  controller** when the lights were set and the controller couldn't be
  asked. It said nothing. Not done: showing, for each controller, what was
  wanted beside what it last reported and when.

- **Fixed: tests that passed or failed by the time of day.** The tests of
  the on/off check (4.45.33 on) began from a schedule that turns the
  lights on at 5 PM. Run after that, the pretend controller was already
  "on", and the tests about a controller that ignores "on" failed. Every
  full run until now happened to be earlier in the day; this version's
  own run crossed 5 PM and six tests failed. They now begin from "off, by
  hand" at any hour. Nothing in the app was wrong; a push made in the
  evening would have failed the Tests workflow for no reason.

Not in this version, and why:

- **EL36-07 (release checks).** A release is built when a tag is pushed,
  and the tag is pushed by hand after the Tests workflow is green on all
  four jobs. The build itself doesn't check that. Making it wait for the
  same commit's Tests and Security scans is the next change to the
  workflows; it can't be tried from where this is written, so it goes in
  on its own.
- **EL36-08 (what a support report and a Viewer can see).** Both depend on
  each event being marked private where it is made. Changing that to a
  list of what may be shown is a design change across the report, the
  Activity list and the automations; it gets its own version and tests.
- **EL36-09 (cameras, secrets, limits).** Camera certificates still aren't
  checked (cameras sign their own); remembering a camera's certificate is
  a feature that has been on the list since EL-08. The cap on how much of
  a cloud answer is read, and the rest, go with it.
- **EL36-10 (splitting the large files), which the owner asked for in
  particular.** Not now, for three reasons. The audit itself puts it last,
  "only after regression coverage establishes behavior". Moving code
  changes nothing a user can see, so anything it breaks is pure loss, and
  three of the last five versions had a fault that only GitHub's Windows
  run or the owner's own lights showed. And none of 4.45.33 to 4.45.37 has
  yet run for a week on a real controller. The first piece to move, when
  it is done, is the on/off check itself: it is new, it is about 240
  lines inside a 2,900-line file, and some 75 tests already pin down what
  it does.

## 4.45.36: from the first CodeQL run

The Security scans workflow added in 4.45.35 ran on GitHub for the first
time on December 26: the package check passed, both CodeQL jobs completed,
and CodeQL raised 11 alerts (7 High, 4 Medium). Each was read against the
code. **None can be used against the app.** Four are changed anyway, so
that what makes them safe is where the scanner (and a reader) looks; seven
are left as they are, with the reason.

Changed:

- **Alerts 6, 7, 8 (path from a request, `server.py`).** A page file's path
  was built from the request, resolved, and only then checked to lie
  inside the app's `static` folder. The check held (thirteen ways around
  it were tried on December 25, twenty in this version's test; all "not
  found"), but the path a stranger typed reached the file system before it
  was judged. Now the folder is listed and the name is looked up in that
  list: nothing a request says is used as a path. Listed again when the
  folder changes. Two small differences: a name is matched exactly (on
  Windows `/APP.JS` used to be served), and `/x/../app.js` is "not found"
  where it used to be served as `app.js`. No page asks for either.
- **Alerts 9, 10 (TLS version, `homeassistant.py`, and a test's server).**
  Python 3.10 and later already refuse anything below TLS 1.2 by default,
  and the app needs 3.11, so nothing changes in what is accepted. Every
  place that makes an encrypted connection now says TLS 1.2 or newer
  outright (seven in the app, two in tests), and a test keeps it so.
- **Alert 1 (tags in a heading, `markdown.js`).** One pass of removing
  tags from a heading could leave one behind (`<<b>i>` leaves `<i>`). No
  markup could come out: the next step drops every character that isn't a
  letter, a digit, a space or a hyphen. Tags are now removed until none is
  left. The Manual's links are the same as before.

- **Fixed: what kind of file a page file is no longer comes from the
  computer's own table.** Python's table reads the Windows registry, where
  another program can have set `.js` to `text/plain`. The pages are sent
  with `nosniff`, so a browser would then refuse every script and the app
  would open to a blank page. Found when GitHub's Windows test of this
  version's first upload answered `application/javascript` where Linux and
  Mac answer `text/javascript`. The app's own table now says it, the same
  on every computer; nothing has to be changed on a computer where the app
  already works.
- This version was uploaded once before this entry was complete, and its
  Windows test failed twice, both in the new tests: the file type above (a
  real difference, now fixed in the app), and a test that set a folder's
  time to 1 and then 2 nanoseconds, which Windows keeps as the same time
  (the test's fault; it now sets them seconds apart).

Left as they are:

- **Alert 2 (text from the page used as HTML, `app.js`).** CodeQL's path
  starts at the "Listen to" menu, whose choice is saved and read back.
  Every value read back is checked to be a number, one of a fixed set, or a
  color before it reaches the page, or is escaped; the menu's own value is
  only compared, never printed.
- **Alert 11 (response splitting, `server.py`).** Every content type the
  server sends is a fixed text or comes from Python's own table of file
  types, never from the request. (With alerts 6 to 8 changed, the request
  no longer reaches that table either.)
- **Alerts 3, 4, 5 (listening on all network interfaces).** Two are the
  broadcast that finds controllers on the home network; one tests whether
  a port is free on the address the app is set to use. Answering on the
  home network is how a phone reaches the app.

Whether CodeQL closes alerts 1 and 6 to 10 by itself is seen on this
version's own run; this was written without being able to run CodeQL.

## 4.45.35: a controller that refuses "on", Music zones, and security scans

From the owner's log and camera, December 25, on 4.45.34.

**What happened.** At 4:42 PM the scheduled "on" went over the home
network. Seven seconds later the controller said its lights were off; the
camera agrees. The app sent "on" twice more and once through Trimlight's
cloud, and did that in nine rounds until 5:23 PM: about 36 commands, and
the controller refused every one. At 5:27 PM the owner started and stopped
a Music zones show; the next "on" took, and every one since. Earlier that
day, from about 12:55 PM to 4:48 PM, Trimlight's cloud could not read the
controller (the "Controller can't be read" alert, 1:10 PM); that began
while music shows were being run with the schedule's lights off.

**The cause is still not known**, and this version does not cure it. Two
things said in 4.45.33's notes were wrong: the cloud step was not a
backstop (it failed all nine times), and "nothing is sent over and over"
was true only within one round. What this version does is make the next
occurrence say more, stop the useless repeats, and fix two collisions with
Music zones.

- **New: what a refusing controller reports about itself is in the log.**
  At the end of a refused round: *While refusing, (name) reports: switch
  0, says N patterns and holds M, start …, after the patterns …*; and once
  each run, 30 seconds after a confirmed "on": *For comparison, with its
  lights on and well, …*. Its switch, its pattern count, its first 23
  bytes and the part after the patterns (timers, effects, clock). No
  pattern names or colors. These reads are single questions that never
  count as a failure of the home network.
- **New: what Trimlight's cloud answers when it can't read a controller is
  in the log**, when it starts and when the reason changes, and a line when
  it can be read again. On December 25 that answer was never written down,
  for four hours.
- **Changed: after a refused round, the next ones only ask.** The regular
  check still puts the lights back every five minutes and the controller
  is asked each time, but the command isn't sent three more times and
  through the cloud again. The full round is tried again after half an
  hour, or at once when someone presses a pattern or Run the schedule. One
  warning in Activity, not one a round. When the controller obeys again
  the log says so, with since when it had refused.
- **Fixed: commands over the home network ran into Music zones shows**
  (`tests/repro_min_pattern_again_into_music_zones.py`). December 25,
  5:29:35 PM: a show was started 6 seconds after an "on". The pattern that
  is sent again 8 seconds after "on" (4.34.5) waited for the show to finish
  starting, then opened a second connection to a controller that takes
  one: no answer, and the home network was set aside for five minutes.
  December 24's two collisions (fixed for the on/off check alone in
  4.45.34) had this same root: the home-network commands knew about music
  from this computer but not about Music zones. Now nothing is sent to, or
  asked of, a controller while a Music zones show holds it: not by the
  schedule, the on/off check, the pattern sent again, or the Setup pages.
  Other controllers aren't affected.
- **Fixed: the on/off check could make the app skip the pattern it sends
  again after "on".** A controller now and then ignores a question on a new
  connection. The check then held the connection for a second try 12
  seconds later, and the pattern due 8 and 16 seconds after "on" gave up
  waiting after 3 seconds (since 4.45.33; not seen in the owner's log).
  The check's first two questions are now asked once each and asked again
  at the next step, and the pattern waits up to 7 seconds for the
  connection.
- **Fixed (a second program's audit of 4.45.32, EL32-04):** the lights'
  state file was remembered as saved before it was written. After one
  failed write (a full disk, a file held by a virus scanner) the same
  state was never tried again, and a restart could read an older one.
- **Fixed (the same audit, EL32-09):** an answer from Trimlight's cloud
  that was cut off part-way went out as Python's own error, not as a
  network error, so nothing that waits and tries again, or falls back to
  the home network, saw it as one.
- **Fixed (the owner's OWASP ZAP scan, December 25; this project's own
  probes):** every answer told anyone on the network the app's and
  Python's exact versions in its `Server` header. It says `EaveLuxOS`.
- **Fixed: new connections were reset when more than five arrived at
  once.** The server let only five wait to be taken up (Python's default).
  A page opens six at a time for its scripts, so a few phones opening Home
  together could overflow it. Found by this project's own test of 24
  sign-ins at once, which lost 2 of them to "connection reset" on a busy
  machine. Now 128.
- **New: security scans on GitHub** (`.github/workflows/security.yml`):
  pip-audit on the pinned packages, CodeQL on the Python and JavaScript,
  and OWASP ZAP's full scan against a throwaway copy started on the runner
  (Mondays and on demand; the report is a file on the run). ZAP's own image
  is run directly instead of the `zaproxy/action-full-scan` action, which
  wraps the same script: that way the scan reaches the copy on the runner,
  and nothing is written to the repository's issues, where findings would
  be public. **These three jobs could not be run from where this was
  written; their first run on GitHub is their test.**
- **The ZAP report of December 25**, alert by alert: `Server` version
  (fixed above); CSP `style-src 'unsafe-inline'` (true: the pages carry 309
  inline style attributes; scripts are locked to the app's own files; not
  changed in this version); Strict-Transport-Security not set (on purpose:
  that header applies to a host on every port, so setting it for
  `localhost` would force HTTPS on every other local program for a year,
  and lock out anyone who later turns the app's HTTPS off); Private IP
  disclosure (the example addresses in input hints); Suspicious comments
  (the word "from" in license comments); Cache-control (`no-store` is
  already sent). That scan fetched 35 pages and scripts and none of the
  API, as ZAP's ordinary spider doesn't run the page's JavaScript.
- **Package advisories, as of December 24:** Pillow 13.0.0,
  GHSA-rr9w-vmjp-9cg9 (ImageMath on a crafted TIFF; no fixed release
  exists; the app never calls ImageMath and opens photos as JPEG, PNG or
  WebP only), and three for cryptography 48.0.1, which only the Intel Mac
  build uses (certificate chains and PKCS#7, none of which the app uses;
  49 and later have no Intel Mac build). The others have none.
- A test from 4.34.7 stood in for the command sender with a function that
  didn't take the new "how long to wait" setting. It failed inside its own
  thread and still passed; it now takes it, and checks that the part it
  stands in for did run.
- Not in this version: the rest of that audit (EL32-01, 02, 03, 05, 06,
  07, 10, 11), the camera address check, and the CSP change.

## 4.45.34: the on/off check keeps out of music shows

Found in the owner's log from the first day of 4.45.33 (December 24).

- **Fixed: 4.45.33's check ran during a Music zones show.** At 3:57 PM and
  4:12 PM a Music zones show was started a few seconds after an "on". The
  show holds the controller's one connection. The check only knew about
  music from this computer, not Music zones, so it asked the controller
  anyway, got no answer, set the home network aside (14 and 33 minutes,
  until the next command after the five-minute wait), logged three
  warnings and sent "on" through Trimlight's cloud in the middle of the
  show. 4.45.33's notes said nothing is asked during a music show; that
  was wrong for Music zones. Now, during any music show (the Music
  button, music from this computer, Music zones, or a job that holds the
  home network), nothing is asked and nothing is sent, before the read,
  before a command is sent again and before the cloud is told. A show that
  starts while the controller is being asked no longer counts as a failure
  of the home network. When the show ends the schedule sets the lights
  again, and that is checked (`tests/repro_min_check_during_music_zones.py`).
- **What that same log shows about 4.45.33 otherwise:** 14 on/off commands
  were each confirmed by the controller about 5 seconds later (among them
  off at 11:00 PM, on at 6:00 AM, off at 7:21 AM); none had to be sent
  again. So the controller reports "on" within 5 seconds of the command.
  Whether the lights matched each time is for the owner's eyes; the log
  can't see them.
- Still not known: why the controller ignored four "on" commands between
  December 19 and 24. It hasn't happened since.

## 4.45.33: on and off over the home network are confirmed

From the owner's log and what he saw, four times: December 19 (10:05 PM),
December 23 (8:08 PM), December 24 (8:43 AM and 8:49 AM). Each time the
log said "Over the home network: lights on", Home said the lights were
on, and the lights were dark until he pressed **Run the schedule**.

**The cause is not known.** The same command, sent the same way, worked
minutes later each time, and on every ordinary sunset for weeks. 4.45.32
blamed Trimlight's cloud still being in Timer mode; that was a guess, and
December 24 disproved it as the whole story: the 8:43 AM failure happened
with the cloud not in Timer mode, and an off-then-on test at 9:14 AM lit
at once without the cloud being told. What the log does show: at 8:44 and
8:49 AM the regular check found the lights off (two readings in a row),
with no line saying the controller failed to answer over the home
network, so the controller itself very probably reported "off" while the
app's log said "on".

- **Fixed: "lights on" in the log only meant the command had been written
  to the connection.** The controller doesn't answer an on or off, and
  nothing asked it afterwards; the regular check needed two readings five
  minutes apart to notice. Now, whatever the cause, about 5 seconds after
  every on or off sent over the home network the controller is asked what
  it has (`tests/repro_min_on_written_never_checked.py`):
  - it agrees: one log line, *confirmed its lights are on*, and nothing
    else is sent;
  - it says something else: the same command again, and it is asked again
    11 seconds after the first; once more the same; still wrong 20 seconds
    after the first, the on or off goes through Trimlight's cloud as well
    (the switch only, as since 4.29.1), and it is asked a last time 10
    seconds later;
  - it doesn't answer at all (asked twice, 12 seconds apart): through
    Trimlight's cloud at once;
  - the lights came on late: the pattern is sent again too (it went to a
    controller that was still off), at most twice in ten minutes;
  - nothing worked: a warning in Activity, and Home says **A controller
    says otherwise**. Nothing is sent over and over.
  Home says **Checking with the controller…** until the answer is in. A
  newer on or off, Quit's hand-over to the controller's own timers, a
  switch through the cloud and stopping the app each end a check under
  way, and nothing is asked during a music show from this computer.
- **Fixed (a second program's audit of 4.45.32, EL32-08):** when the list
  of controllers was read again, what Trimlight's cloud had for each
  switch kept its older value. The newer one is used.
- **Not tested on a real controller.** Everything above was run against
  this project's pretend controller, which now keeps its own switch and
  can take in an on/off and do nothing with it. Two things only the real
  one can show: how soon after "on" it reports on (if it lags, the log
  will show one extra "sent it again" at sunset, and the wait gets
  longer in the next version), and whether asking it 5 seconds after
  "on" disturbs it as it starts. Run it for an evening before tagging.
- **A side effect to know about.** A controller that takes commands over
  the home network but doesn't answer when asked (none is known) would
  now get each on/off through Trimlight's cloud as well, and the app
  would use the cloud for five minutes after each, with a warning in the
  log. The lights still follow the schedule; the log says why.
- Three older tests relied on the pretend controller saying "on" whatever
  it was sent; it now says what it was last told, and they say so too.
- The rest of that audit (EL32-01 to EL32-11) is gone through in the next
  version, one finding at a time.

## 4.45.32: lights that stayed off after the app was started again

From the owner's log, December 23: the app was quit at 8:01 PM (with
"hand the lights to the controller's own timers" on) and 4.45.30 was
started at 8:08. It sent "on" and the Christmas pattern over the home
network within three seconds and logged "Lights on". The lights stayed
off until **Run the schedule** was pressed at 8:12.

- **Fixed: the first command after a start didn't tell Trimlight's cloud
  that the controller had left Timer mode.** A switch over the home
  network never reaches the cloud, and a cloud that still has Timer mode
  puts the controller back on its own timers at its next read (4.29.1).
  So the app also tells the cloud, when it knows the cloud has Timer
  mode. It only learned that from its five-minute read. A start more
  than half an hour after the last change sets the lights at once,
  before any read, so the cloud wasn't told; Run the schedule, four
  minutes and one read later, did tell it ("it still had them in Timer
  mode"), and the lights came on. The list of controllers read at every
  start already says what the cloud has for each; it is used now, so the
  very first command knows (`tests/repro_min_start_after_quit_stays_off.py`).
- **Fixed, in two tests only** (they failed once each on GitHub's Linux
  machines, on the first push of this version): both read the server a
  moment before the page or the server had finished the step before. The
  app is unchanged by this.
- This is not new in 4.45.30: 4.45.15 does the same. It needs a Quit
  that handed over, then a start later the same evening, which is what
  installing an update by hand looks like.
- What the log can't show is the controller itself: that it went back to
  its timers between 8:08 and 8:12 is the explanation that fits every
  line (the two reads right after the start that got no answer
  included), not something that was seen.

## 4.45.31: updates are signed

- **Changed: the project's release key is in the app** (the second
  audit's EL-02; the checking was built in 4.45.23 and waited for the
  key). The owner made the key on his own computer; its public half,
  `SNxSUDin8Dr/bKceI5UkR/5PG6oC1FMq9IVmUrCRWDQ=`, is listed in `eaveluxos/releasesig.py`. From this version, a
  copy of the app installs an update only if that release's
  `SHA256SUMS.txt.sig` verifies with that key, for that exact version.
  Someone who gets into the project's GitHub account can publish a
  release; without the key file and its passphrase they can't sign one,
  and no copy from 4.45.31 on will install it.
- A copy of 4.45.30 or older carries no key and installs 4.45.31 the old
  way. It asks for signatures from then on.
- A release that isn't signed yet is not an error: nothing is downloaded,
  Updates says "This release isn't signed yet", and it is tried again at
  the next check.
- `.gitignore` now leaves out `*release-key*`, `*.pem` and a downloaded
  `SHA256SUMS.txt`, so the key can't reach GitHub through "git add -A"
  if a copy is ever saved in the project's folder.
- Not covered by this: the Docker image (it is pulled from GitHub's
  registry, not installed by the app), and a copy run from source (it
  updates with `git pull`).
- **What can't be undone:** a copy that carries this key can only ever be
  updated by a release signed with it. If the key file or its passphrase
  is lost, those copies stop updating, and each has to be replaced by
  hand with a fresh download.

## 4.45.30: what the tests on GitHub's Mac found

4.45.29's tests passed on Windows, on Linux and in the browser job (its
first run on GitHub), and failed twice on the Mac.

- **Fixed: an HTTP error whose text couldn't be read wasn't reported as
  an HTTP error.** When Trimlight's cloud (or anything in its place)
  answers with an error and closes the connection, reading the answer's
  text can fail. That failure went out in place of the error itself, as
  something that isn't an answer from Trimlight at all. Linux and Windows
  read the text as empty, so only the Mac showed it. The error is
  reported with no text now. (The scheduler has caught anything
  unexpected since 4.45.23, so the lights carried on; what was lost was
  the right message and the right wait before trying again.)
- **Fixed: saving the Home Assistant settings could log an error.** The
  connection is closed and opened again with the new settings. If that
  landed between two reads, it was taken for a fault in the app: a
  traceback in the log, and "an error in EaveLuxOS" on the panel until it
  reconnected. It is the closed connection it always was. (It passed its
  test; the traceback was in the Mac's log.)
- **Changed: the browser tests now count** (the second audit's EL-10).
  The job that runs every page test in a real browser passed its first
  run on GitHub, so a failure there now turns Tests red, as on the three
  systems.
- **Fixed, in a test only: the music test that waits for the pace to
  drop.** Its pretend controller lagged above 3.5 frames a second; the
  Mac runner sent 3.2 for the whole 30 seconds, so nothing ever lagged.
  It lags from 1.5 now. The app is unchanged there.

## 4.45.29: the packages the app is built with

The versions the downloads and the Docker image are built with were
looked up against PyPI's published security advisories (2026-12-23).
They had stood where they were pinned in late 2024.

| Package | Was | Published faults in it | Now |
|---|---|---|---|
| Pillow (house photos) | 11.0.0 | 56, among them memory corruption from a crafted Photoshop file | 13.0.0 |
| cryptography | 44.0.0 | 6, two of them in the OpenSSL built into it | 50.0.1 (Intel Mac: 48.0.1) |
| tzdata (Windows, Docker) | 2024.2 | none; two years of time-zone changes behind | 2026.6 |
| certifi | 2026.10.19 | none | 2026.11.20 |
| PyInstaller | 6.11.1 | none | not changed |

- **Fixed: an uploaded photo was handed to whichever of the image
  library's readers claimed it.** It has some forty, and nearly all its
  published faults are in the ones for old and rare kinds of picture
  (Photoshop, TIFF, BMP, FITS, fonts). An Editor or Administrator
  uploading a crafted file reached them, the Photoshop reader's memory
  corruption included, on the version the downloads were built with. Only
  JPEG (and the two-picture kind some phones save), PNG and WebP are read
  on this computer now; anything else gets the answer a photo it couldn't
  read always got, and the browser shrinks it. The camera check reads
  JPEG and PNG only, the two kinds it already let through
  (`tests/repro_min_any_picture_reader.py`).
- **Changed: the versions above.** They are in one file now,
  `packaging/requirements-release.txt`, which says why each. Every test
  in this project was run with Pillow 13.0.0 and cryptography 50.0.1 on
  Linux. **Not tried anywhere: building the Windows, Mac and Linux
  downloads with them.** "Build executables" (step 9) is that test; if a
  job there goes red, the release is not made and nothing is lost.
- **Changed: the step that publishes the downloads is held to one exact
  commit** (softprops/action-gh-release v3.1.0, what "v3" meant today).
  It is the one step in the release written by someone outside GitHub,
  and "v3" is a label its author can point at different code at any time;
  it last moved six days ago. GitHub's own steps (checkout, setup-python,
  the artifact ones) stay by version: they come from the same company
  that runs the build.
- cryptography stopped making a ready-made build for Intel Macs at
  49.0.0, so the Intel Mac download is built with 48.0.1, the last that
  has one. Its three published faults are in PKCS7 decryption and in
  checking a chain of certificates; this app does neither.
- Pillow 13.0.0 has one fault still open (ImageMath dividing), in a part
  this app doesn't use.
- What was open in the old cryptography and didn't reach this app: the
  faults were in TLS with raw public keys, public keys loaded from
  outside, certificate name limits and PKCS7. The app uses it to encrypt
  its own secrets and backups, make its own certificate and check a
  release's signature.

## 4.45.28: privacy, and what the app takes from the network (the second audit, finished)

- **Fixed (EL-06): a Viewer was told when someone came home.** Since
  4.45.16 a Viewer is sent nothing about who's home. But while an
  automation started by an arrival ran, its name ("Welcome home") and
  its pattern ("Welcome home · Porch") were in the lights' status, which
  a Viewer is sent. A Viewer now sees "An automation". Editors and
  Administrators see what they did, and a flash nobody's arrival started
  (a goal, the security flash) is shown to everyone as before
  (`tests/repro_min_viewer_sees_welcome_home.py`).
- **Fixed (EL-07): the report for support kept some addresses.** "Every
  address" covered the 1.2.3.4 kind. The longer kind (fd12:3456::99), a
  network adapter's own address, and this computer's folders and user
  name (in an error about a file) went out as they were. They are left
  out now. The report also says what it keeps: the names you gave
  patterns, rules, automations and zones, where an event mentions one;
  the button and the manual no longer say "no names".
- **Fixed (from EL-12): the camera's password could go to a proxy.** With
  a proxy set for the computer (HTTP_PROXY), the camera check went
  through it, user name and password included. It goes straight to the
  camera.
- **Fixed (from EL-12): 2 MB was read from anyone.** Someone not signed
  in sends a name and a password, an invite link or a webhook; 64 KB is
  read from them now. A request with two lengths, or a length that isn't
  plain digits, or one cut short, is refused.

### The audit's findings that were not changed, and why

- **EL-02 (updates aren't signed).** True, and already built in 4.45.23:
  the check starts when the project's public key is in the code. Only
  the owner can make that key, on his own computer; one made anywhere
  else would be a key someone else holds. Turning updates off until then
  (the audit's stopgap) would leave every house with no way to be sent
  the signed version.
- **EL-08 (the camera's certificate isn't checked).** A camera's
  certificate is its own, signed by nobody, for no name. Checking it the
  usual way refuses every camera. Remembering the first one seen is a new
  feature with a new way to fail (cameras make a new one on a firmware
  update), and most cameras here are plain http, which it wouldn't touch.
  Not changed during a freeze on features.
- **EL-10 (the browser tests don't stop a release).** True. That job has
  never run on GitHub (the main branch there is still 4.45.17). Made
  mandatory before it has been seen to pass once, it could turn Tests red
  for reasons that have nothing to do with the app. To be made mandatory
  in the build after its first green run. The browser tests do run on
  the machine these builds are tested on (1 test skipped of 2,000; the
  audit's machine had no Chromium and skipped 92).
- **EL-11 (secrets stored unencrypted without the cryptography
  package).** Not silent: the app shows a warning on Home at every
  start until it is installed. The downloads and the Docker image include it; only a
  copy run from source without it is affected. Refusing to start instead
  would lock those houses out of their lights, and the key is kept beside
  the database either way.
- **EL-12, the rest** (a calendar or camera name looked up twice; a
  total limit on bytes being read). Looking a name up once and holding
  the connection to that address means replacing how every outside
  request is made, which can't be tested here against the real services.
  It takes an Administrator adding a hostile calendar address to matter.
  Left, and said.
- **The audit's one failing test** (`test_phone_session_is_a_header_not_
  a_cookie`, HTTP 502) passes here; its own report puts it down to its
  test machine's network.

## 4.45.27: putting a backup back (the second audit, continued)

The two findings about restoring; both were reproduced here first.

- **Fixed (EL-04): a restore that failed twice said "Nothing was
  changed".** Putting a backup back swaps the house photos in, and swaps
  them back if anything fails. When a photo couldn't go in and a photo
  from before couldn't go back either (a full disk), the record of what
  to undo was removed all the same: the backup's photo stayed, the answer
  was "Nothing was changed", and the next start had nothing to go by. The
  record now stays, naming the photos still to go back; the answer says
  what happened; and the next start, the next photo saved or the next
  restore puts them back first. Saves made in between no longer make an
  undone restore look finished
  (`tests/repro_min_rollback_fails_nothing_changed.py`).
- **Fixed (EL-09): a house photo changed after the look was written
  over.** "What this backup would replace" was checked against the
  settings, passwords and accounts, not the photos. A photo added,
  replaced or removed since the look now stops the restore with "Look
  again", like any other change.

## 4.45.26: signing in (a second program's audit of 4.45.25)

A second program audited 4.45.25 and listed twelve findings (EL-01 to
EL-12). Each was tried here against the code before anything was
changed. This build fixes the three about signing in, all of which held:

- **Fixed (EL-01): a sign-in begun with the old password could finish
  after the password was changed, and be given a session.** A password
  check takes about a tenth of a second and is done without holding the
  accounts still. The session is now made only if the account is still
  there, still turned on, and still has the password that was checked.
  The same for an account turned off or deleted during the check.
  Getting in this way took knowing the old password and signing in during
  that tenth of a second (`tests/repro_min_old_password_after_reset.py`).
  Two more of the same kind, found while fixing it: an older (pre-3.3)
  password being upgraded at sign-in could be written back over a
  password changed at that moment; and "change my password" could write
  over a password an Administrator had just reset. Both now apply only
  over the password that was checked.
- **Fixed (EL-03): any number of passwords were checked at once.** Each
  check takes 32 MB of memory, on purpose. Wrong tries were counted only
  after each was checked, so of 24 sign-ins sent together from one
  address, 18 were checked at the same moment (576 MB; the container is
  given 256). Tries under way now count toward the ten per address, and
  two passwords are checked at a time whoever sends them; the rest wait
  up to 8 seconds, then are answered "try again in a moment" (503).
- **Fixed (EL-05): a backup could put back an Administrator nobody can
  sign in as.** A password digest cut short, or written in capital
  letters, was taken as usable and matched no password. An account with
  no id was taken too, and its sign-in led nowhere. Names, ids and
  passwords longer than the app keeps were cut to fit and stored as
  something else. All are refused now, before anything is changed.

## 4.45.25: the pages and every dialog

**Pass 3 of reading every line:** the pages (`app.js`, 6,900 lines, and
the 24 other scripts, 3,500). **This pass was done with tools and a
browser, not by eye**; 10,400 lines of page code were not read one by
one. What was done instead:

- every place the pages put text into the screen (the 2,948 values in
  HTML templates, and every `innerHTML`, dialog and confirm box) was
  listed with a JavaScript parser; the ones a program couldn't show to be
  escaped were read by hand;
- every button on every screen was pressed in a browser (Chromium, with
  the pretend Trimlight cloud), with HTML in the names of patterns, rules,
  weather rules, dates, landmarks, zones and the controller: 23 screens
  and tabs, 459 buttons pressed, 104 dialogs opened, and 197 buttons and
  lists inside those dialogs. Watched for: an error in the page, a name
  drawn as HTML, a dialog with no name for a screen reader, and an error
  page from the server. Four errors, all the first finding below; none of
  the other three kinds;
- every screen opened in a phone-sized window (390 and 320 wide) and
  measured against the screen's width;
- all the scripts through ESLint, and every address the pages ask for
  checked against the server (all 138 exist).

Found, most serious first:

- **Fixed: in Create, the moving preview of a Solid fade pattern could
  stay blank.** A preview's first frame can be stamped a few thousandths
  of a second before the preview started; Solid fade then looked up the
  color before the first one, failed, and nothing asked for the next
  frame. "Recreate with my colors" on Rainbow Gradual and Rainbow Jump
  showed it in the test browser. The same code draws the
  preview on the house photo (`tests/repro_min_solid_fade_preview_stops.py`).
- **Fixed: "Is that the right controller?" showed the controller's name
  as HTML.** The question is asked when an address is saved for a
  controller whose ports don't match (two or more controllers). The app
  forbids scripts in its pages, so a name could draw markup there, not
  run anything (`tests/repro_min_name_as_html_in_a_box.py`).
- **Fixed: a share code or a community pattern holding Infinity got an
  error page.** It gets the "isn't valid" message. Share codes and the
  community library are read with the strict reader from 4.45.23.
- **Fixed: a pattern's key could be anything**: empty, 5,000 characters,
  or `__proto__`. It is 1 to 200 characters of text. The pages make keys
  from a pattern's name, so none of theirs is refused.
- **Fixed: on a phone, the manual was wider than the screen**, by its
  widest table, so the whole page slid sideways. Each table scrolls in
  its own box now.
- **Hardened: the settings merge in the page** skips a part named
  `__proto__`, which could otherwise have been followed into the
  browser's own objects.

Not covered by this pass, said plainly: buttons that only appear after
another button (a second level) beyond the Patterns tabs and what is
inside a dialog; the built-in patterns list past its first 110 buttons
(the other 450 are the same three buttons per pattern); the Community tab
with a library in it and the Phone screen (neither can be reached from
the test machine); pressing the buttons in a phone-sized window (the
screens were only opened and measured there); a Viewer's or Editor's view
of each button (their screens were checked for 4.45.22); Firefox and
Safari; a real controller.

## 4.45.24: the rest of the server read line by line

**Pass 2 of reading every line:** all of `server.py` (6,100 lines; the
part every request passes through was read for 4.45.22, the other 5,300
now). Found, most serious first:

- **Fixed: with the backup timer paused, one button still set timers
  through Trimlight's cloud.** The backup timer has written nothing
  through that cloud since 4.3.9, because each "can't read the
  controller" (12006) came minutes after it did. "Turn them off" (the
  Trimlight app's daily timers) still wrote through it. The button shows
  only where an older version left its note that those timers are on,
  which is on the houses that used the backup timer then. It now says to
  turn them off in the Trimlight Edge app
  (`tests/repro_min_paused_but_writes.py`).
- **Fixed: settings of the wrong shape, once saved, kept the app from
  starting.** Two kinds of error from reading them weren't expected at
  startup. The app starts, says what is wrong, and the scheduler keeps
  the last settings that worked.
- **Fixed: in a container, some times were shown in UTC**: when updates
  were last checked, the audit log's download, an export's time and when
  the schedule was paused from Home Assistant. They are the home's time
  now. (A backup's file name still carries the computer's time.)
- **Fixed: requests of the wrong shape got an error page**: ports that
  aren't a list of ports, an import whose patterns aren't patterns, zone
  and side names that aren't text, hours that aren't a number. They get a
  message.

Read and left as they are: a controller's name, chip type and ports are
still set through Trimlight's cloud when they can't go over the home
network (not a pattern, not a timer); and "this computer" can set any
account's password without the old one, which is how a forgotten
password is recovered, and since 4.45.22 no other website's page can ask
for it.

## 4.45.23: signed updates; the scheduler and controller read line by line

**Signed updates** (the change asked for after the 4.45.22 audit). An
update was checked against a list published beside it, so whoever could
publish a release could run a program on every computer with automatic
updates on. The list can now be signed (Ed25519) with a key that lives on
the owner's computer and nowhere on GitHub; the app carries the public
half and installs an update only if `SHA256SUMS.txt.sig` is in the
release and checks out. The version is signed with the list, so an old
version's signed list can't be offered again under a new number.

- `EaveLuxOS-cli release-key new` makes the key (encrypted with a
  passphrase, never written over); `release-sign VERSION SHA256SUMS.txt`
  signs a release. CONTRIBUTING.md has the steps.
- **It is not on yet.** No key is listed in this version, because the key
  has to be made on the owner's computer. Until one is listed, updates
  are checked as before. The version that lists it is the first that
  refuses an unsigned update.
- What it can't do: a build the owner signs without looking is signed;
  and a lost key can't be replaced by an update.

**Pass 1 of reading every line:** `controller.py`, `schedule.py`,
`localmode.py`, `lanlink.py`, `safety.py`, `api.py` and `commandgate.py`
(7,200 lines), read in full. Settings were also tried in 2,400 wrong
shapes against the checks. Found, most serious first:

- **Fixed: a request holding NaN was saved, and no screen could load
  after it.** Python reads NaN, Infinity and 1e999 as numbers; JSON has
  none of them, and a browser refuses a document with one. So one such
  request (from a program using the API; the app's own pages never send
  one) left the app sending its page settings that weren't JSON. They are
  refused now, in requests and in backups, and one saved by an older
  version is sent as null so the page still opens
  (`tests/repro_min_nan_breaks_every_screen.py`).
- **Fixed: names and labels of any kind were taken.** A list, a number or
  5,000 characters as a pattern's label or a rule's name was saved and
  shown everywhere, and two rules named 3 and "x" stopped the scheduler
  on a house with two controllers (it sorts their names). They must be
  text, up to 200 characters; a pattern's colors must be a list.
- **Fixed: a file could carry in settings the app couldn't run with**: a
  port of -1, an address that isn't text, and a check interval so long
  the schedule was looked at about never (now at most every 5 minutes).
- **Fixed: something unexpected while the schedule was being sent** left
  the scheduler trying again every few seconds, a page of error in the
  log each time and nothing on Home. It waits like any other failure and
  says so.
- **Fixed: settings of the wrong shape** (a location that is a word,
  zones that are a number) got an error page; they get a message.
- **Fixed: Trimlight's cloud was followed to another address**, signed
  headers and all, had it ever answered "go there". It never has; a
  redirect is now an error.
- **Fixed: reading what the controller sent during a music show had no
  upper end.**

Read and left as it is: the backup timer writes timers through Trimlight's
cloud, and has been paused since 4.3.9 (`PAUSED`); nothing in this pass
turns it on.

## 4.45.22: an audit of the whole program

Asked for: a review of every line, feature and screen, security first.
What was done, and what was not, so nobody reads more into it than is
there:

- **Run over all 25,000 lines of Python:** ruff's security, bug and
  date rules (263 remarks; the security, closure and date ones were each
  read, the 85 about how errors are caught and re-raised were not), and
  mypy (455 remarks, the ones that could be real faults read: none was).
- **Read line by line:** the part every request passes through
  (`server.py`'s handler: who is asking, what they may do, sizes, hosts,
  sign-in, invites, webhooks, the audit log, HTTPS), the updater's
  download and unpacking, the secret store's encryption, the Dockerfile,
  `compose.yaml` and both GitHub workflows.
- **Tested against the running app:** all 147 addresses under `/api/`,
  not signed in, as a Viewer, an Editor and an Administrator, looking for
  answers that shouldn't come and for secrets in them; and 20 screens
  with names made of HTML put into patterns, rules, landmarks, zones,
  countdowns, the controller's name, the activity log, the audit log and
  a session's label, looking for any that the page treated as HTML (none
  did).
- **Not read line by line:** the scheduler, the controller's protocol
  code, the rest of `server.py` (some 4,500 lines of features) and
  `app.js`. Those were covered only by the tools and tests above, and by
  the reviews of 4.45.16 to 4.45.21. Dialogs were not part of the HTML
  test.

What it found, most serious first:

- **Fixed: a page of another website, open in a browser on the app
  computer, could make the app read the controller as often as it
  liked.** "This computer" is trusted without a sign-in (the default), so
  its requests were answered. The page could not read the answers, and
  could not change anything (changes need a header it can't send). But
  `/api/local?fresh=1` and `/api/safety/timers?fresh=1` read the
  controller over the home network on every request, and this controller
  has stopped answering after long runs of reads before (Nov 17). The app
  now answers only its own page, an address typed or bookmarked, and
  programs that aren't browsers (`tests/repro_min_other_site_reads.py`).
- **Fixed: the six-digit setup code could be worked through.** Wrong
  tries were counted per address, so someone on the home network with
  many addresses could have tried all million codes over a few days of a
  house left half set up, and the setup session is an Administrator. The
  code is now replaced after 20 wrong tries in all; the new one is in the
  log.
- **Fixed: a Viewer could list who lives here.** The names are kept from
  Viewers in the settings and under Who's home, but Setup › This phone
  still sent them.
- **Fixed: every job of the release build could write to the
  repository**, including the ones that install and run other people's
  packages. Only the job that makes the release can now.

Left as they are, for the owner to decide:

- **An update is checked against a list published beside it.** That
  catches a damaged download, not a release someone else published: with
  automatic updates on, whoever can publish a release on the project's
  GitHub account can run code on every computer that runs the app. The
  cure is a signature made with a key kept off GitHub, or two-step
  sign-in plus a rule that releases come only from the build. This is the
  largest risk left in the program.
- The build uses other projects' steps by their version name
  (`softprops/action-gh-release@v3`), which their owners can move. Naming
  the exact revision is safer and needs a look each time they update.
- The container's packages are fixed at versions from late 2024
  (cryptography 44.0.0, Pillow 11.0.0) and nothing prompts for newer
  ones.
- In a container whose clock is on UTC, a few labels show UTC, not the
  home's time: when updates were last checked, when the backup timer
  stopped, the times in the audit log's download and in backup file
  names. The schedule itself uses the home's time zone and is right.
- A proxy on the app computer that adds none of the usual headers would
  make everyone it serves count as "this computer". Tailscale Serve,
  Caddy and nginx add them. "Require the password on this computer too"
  closes it.

## 4.45.21: a button doesn't wait out the controller's 12 seconds

The second program made its own "4.45.20" (again not this project's: same
number, different code). Its notes say what was and wasn't run: 1,881
tests, four that failed first and were "corrected", no browser ("Chromium
unavailable") and no controller. About 5,900 lines changed from its own
4.45.19, most of them `app.js` cut into seven files. That split was never
opened in a browser, so none of it is taken. Its findings were checked one
by one against this code; what held is fixed here, each with a test that
fails without the fix.

- **Fixed: a button pressed while the app waited to ask the controller
  again waited up to 12 seconds, and the older order went out first.**
  The controller often ignores the first request on a new connection
  ("0 bytes came" 360 times in one mini PC's log). The answer since 4.6 is to wait 12
  seconds and ask again, and nothing could cut that wait short: not a
  button, not a newer scheduled change. The same wait in the scheduler's
  read-back held a button press the same way (4.45.20 let the read-back
  give way only *between* controllers: with one controller, never), and
  in the home-network check it held the one connection to the controller.
  These waits now end the moment something newer is asked for
  (`eaveluxos/newer.py`, `tests/repro_min_button_waits_12s.py`). Only
  between two whole tries: a message being sent, the backup timers and
  anything a page asks for run exactly as before. This is the second
  program's idea; it had it right, and 4.45.20 here had missed it. Its
  own version checks at some thirty points and shortens the cloud's
  time limit from 15 to 8 seconds; neither is taken, since a cloud that
  answers in 10 seconds would then count as down.
- **Fixed: a screen still loading could appear over the one opened after
  it.** Open Lights while the controller is slow, give up, open Home:
  when Lights' answer came, Lights drew itself over Home, buttons and
  all, under Home's tab. Lights, Date and time, Accounts, App, Manual and
  House all did it; so did a screen drawing itself again after a save or
  a command. Every screen now gets a `<main>` of its own, and a screen's
  function does nothing unless its screen is showing. The sign-in, the
  first-run steps and "The app has stopped" are covered the same way.
  The second program guards each screen by hand (well over a hundred
  checks across its files); this is two places.
- **Fixed: a screen that couldn't be opened said nothing.** The screen
  before it stayed up under the new tab's name. It now says what went
  wrong, with **Try again**. "Opening…" shows only when a screen takes
  longer than a moment.
- **Fixed: after signing out and in as someone else, an answer still on
  its way for the first person could be kept for the second**, and a late
  "not signed in" for the old session signed the new one out. Answers
  asked before a sign-in or sign-out are dropped.
- **Fixed: a pattern share code entered from Studio or Alerts drew the
  Patterns screen under the other tab's name.** It opens Patterns.
- With a keyboard, the first Tab offers **Skip to the main content**, and
  each dialog is named by its heading for screen readers (both from the
  second program).
- GitHub runs the page tests too, in a new `browser` job on Linux (from
  the second program, which ran one test class; this runs all of them).
  It can't fail the run yet: these tests have never run on GitHub.

- **Fixed in the tests: one page test failed about one run in twenty**
  (`test_landmark4458`: 4 of 70 runs on 4.45.20, 0 of 90 now). It typed
  into a box a moment before the page redrew it. The app was right.

Not taken: the split of `app.js` into seven files and its settings-queue
file (not run in a browser); a check for a newer request before every
message; the 8-second cloud limit; its per-screen guards. Its
"synchronize controllers" and "deferred pattern" findings were already
handled here (4.34.5, 4.45.19).

## 4.45.20: quick changes are saved as shown; a button isn't written over

The second program made its own "4.45.19" (again not this project's: same
number, different code). Read beside this one, it is broader: it checks
for a newer request at some fifteen points inside every send, rebuilds
the page's save queue as a new file, and adds pattern search. It still
had not been run in a browser or against the stand-in controllers in
full. This one is narrower and every line of it is tested and was opened
in a browser. So its findings were checked one by one, and the ones that
held were fixed here in the smallest way that fixes them.

- **Fixed: a box ticked and unticked quickly was saved ticked.** The page
  compared each click with the settings as last saved, which only changed
  when a save came back. A second click while the first save was on its
  way looked like "no change", so nothing more was sent: the box showed
  one thing and the other was saved. The page now goes by a change at
  once and falls back to what is saved if a save is refused
  (`tests/repro_min_quick_reversal.py`). This replaces nothing: it is the
  save queue from 4.0.1 with one more thing remembered.
- **Fixed: a button pressed while a fade was being tried was written
  over.** Schedule › Fades › Try it fades, then shows the pattern. Off (or
  another pattern) pressed during the fade ended the fade, and then the
  pattern being tried was shown over that choice. A Studio show's next
  step had the same gap, a moment wide. Both now ask "has anything been
  asked of the lights since?" and act in the same step.
- **With more than one controller, a newer button press no longer waits
  for the rest of an order it replaced.** Between controllers (never
  part-way through one) the older order stops and the newer one goes to
  them all.
- **The read-back gives way between controllers** when a button press is
  waiting. It only reads, so nothing is left half-done; it runs again on
  the next pass.
- **A list of controllers kept from another Trimlight account isn't used
  when the cloud is down.** The list is kept for running over the home
  network without internet; after the Trimlight keys were changed it
  still named the old account's controllers. It's now kept with the
  account it came from. A list kept by an earlier version is used as
  before (the other version dropped those, which would have left a home
  without lights if the cloud was down at the first start after
  updating). A list that arrives after the keys were changed is dropped.
- **Home's "All patterns" and "Activity" stay open** when the page draws
  itself again (every half minute, and after each button).
- **"Who wins tonight"**: pick one night and then another before the
  first has answered, and the first answer no longer lands on top.

**From that version, and not taken**

- Checks for a newer request before every single message inside a send:
  the two places where it matters (between controllers, and before a
  fade's pattern) are done; the rest would stop a controller part-way
  through its own on-and-pattern pair, which this app never does.
- Yielding part-way through the backup-timer copy: that one writes to the
  controller. It finishes what it starts.
- The save queue as a new file, pattern search and a pinned-only filter,
  Home and Health in files of their own: features and a rewrite, not
  fixes. Pattern search is worth having; say so and it's built.

## 4.45.19: buttons first, a look before a backup goes back, a report for support

The second program went on from its own 4.45.17 to its own "4.45.18" (not
this project's 4.45.18: same number, different code, and without the
network-check and backup fixes made here). Its code was read beside this
one again. It had not been run in a browser there and three of its tests
failed, so nothing was copied in as it stood; what follows was rebuilt
here, tested, and opened in a browser.

**The lights**

- **Fixed: a button pressed while a send was failing waited 30 seconds or
  more.** Pressing a button clears the wait before the next try. If the
  scheduler's own send was failing at that moment (Trimlight's cloud
  timing out), it then set the wait again when it gave up, and your choice
  sat behind a send it had already replaced
  (`tests/repro_min_stale_failure_delay.py`).
- **Buttons go first** (`eaveluxos/commandgate.py`). Everything that talks
  to a controller took one plain lock, which has no order. The scheduler's
  read-back and backup-timer copy (a dozen requests to Trimlight's cloud)
  ran inside the same turn as its send, so a button pressed meanwhile
  waited behind all of it. Now the read-back is a turn of its own, and
  turns go to a button press first, then the schedule, then the
  housekeeping. Nothing running is ever interrupted (a message to a
  controller can't be taken back half-sent), and a turn that has waited 30
  seconds goes first whatever it is.
- **A read-back from before a change isn't judged against the lights after
  it**, even when the same choice has come round again in between.

**Backups**

- **New: what a backup would replace, shown before it's put back.**
  **Put it back** now opens and checks the backup first and shows what it
  holds: how many patterns, rules and automations (and how many are here
  now), whether its accounts replace the ones here, its photos, and
  whether its Trimlight keys replace yours. Counts only; no secret, name
  or photo leaves the app computer. If the settings, a password or key,
  or an account here changes between looking and confirming, it asks you
  to look again.
- **Fixed: a second copy of the app beginning to start could undo a
  restore under way** (found there in the recovery added in this
  project's 4.45.18). Finishing a cut-off restore now waits until this
  copy holds the web port, which only one copy can. The record of a
  restore is forced onto the disk before any photo moves.
- Two photos whose names differ only in capitals are refused (they are one
  file on Windows and a Mac).

**The page**

- **Fixed: Esc on a "Continue?" box left the button that opened it greyed
  out for good.** Esc closed the box without an answer, and whatever was
  waiting for one never got it. Esc now means Cancel.
- **Fixed: "Who wins tonight" showed times in the time zone of the phone
  or computer showing the page**, not the lights' own: wrong when you
  look from somewhere else.
- **New: Download a report for support** (Setup › Controller health,
  Administrators). Version, system, firmware, how each controller has been
  answering, the last network check and recent events, as a file to send
  to whoever is helping. Left out: keys, passwords, addresses, controller
  names and numbers, the names of the people who live here, and every
  event about who's home.

**From that version, and not taken**

- **Its new Home page, pattern-designer buttons and set-up wording**, and
  **Home and Controller health moved into files of their own**: a rewrite
  of the two most used screens that had never been opened in a browser.
  Worth doing as a design to look at first, one screen at a time.
- **Keeping this computer's camera, Home Assistant and calendar when a
  backup is put back**: a reasonable option; not built yet.
- Its lock across programs for the restore record: holding the web port
  first does the same job with nothing new to go wrong.

## 4.45.18: a second review of the network check and of backups

Another program reviewed 4.45.17 and made its own fixes. Its code was read
beside this one, each finding checked first. All twelve of its findings
held; its fixes are used here, some as written and some done another way. Two things it only recommended are built too.

**The network self-check (4.45.17)**

- **Fixed: it never started when the app couldn't get the list of
  controllers.** Only requests that name a controller were reported to it,
  and the list names none. That is the request the app makes first, and
  keeps making, when it starts with no network
  (`tests/repro_min_list_failure_unseen.py`).
- **Fixed: a check asked for with the button and one started by itself
  could run together**, each with its own lock, the later answer replacing
  the earlier. They share one place now, and the half-hour wait.
- **It says what it saw as clues, not blame.** A router or a controller
  can be set not to answer a ping, and a connection that opens doesn't
  prove the service behind it works. Each result now says what was seen
  and what that usually means; what to do next stays ("Restart EaveLuxOS,
  not the computer"). The other version's wording ("TCP probes", "IPv4
  route") wasn't taken: this app speaks in plain words.
- **New result: the internet works but a controller didn't answer.**
- **"Different networks" is said only for a controller that didn't
  answer**, and as "look like": a home whose router joins two networks
  (VLANs, a Firewalla, a VPN) reaches across them.
- An answer from Trimlight, even an error, ends the run of failures: the
  network carried it. A name lookup that never returns can't pile up
  threads (four at most), and a connection looks the name up first, since
  the system's own lookup isn't held to the timeout. The half-hour wait
  uses a clock that doesn't jump when the computer's time is set.
- The controllers to ping come from what is saved, with no request to the
  cloud and without needing the scheduler's live list (empty when the app
  started during the outage).
- A check that breaks says so (503) and no longer shows the answer from
  before as if it were new.
- **Setup › Controller health**: the network panel comes first; **Check
  now** is **Check controllers**; the network button says **Checking…**
  while one runs, by hand or by itself; its answer is drawn in its own
  panel, so a camera setting being typed below isn't wiped; an answer that
  arrives after you've moved to another tab is dropped. Opening the page
  no longer asks Trimlight for the list (it hung there during an outage).
  "Can't reach the lights" on Home has a **What's wrong?** link to it.

**Backups**

- **Fixed: a restore could write over a save made while it ran.** It's
  made from the settings as they were when it began; the revision is
  checked when it commits.
- **One backup, restore or photo change at a time.** A second restore, or
  a photo upload, in the middle of one could leave a mix of photos.
- **Fixed: a restore that had worked could be reported as failed**, and
  not applied, when a leftover file couldn't be removed afterward.
- **A restored account must have a password that can be checked**
  (recommended there, built here). Any text was accepted, so a damaged
  backup could put back an Administrator nobody can sign in as, or one
  whose sign-in asked for gigabytes of memory.
- **A restore cut off by a power failure** (recommended there, built
  here). Between swapping the photos in and saving the settings there is
  a moment where a power cut left new photos with old settings. The
  restore now writes down what it is about to do, and the next start
  finishes it or puts the photos from before back, and says which.
- A backup is made from settings, secrets and accounts of the same
  moment. `[]` no longer passes as "no secrets" or "no photos"; a photo
  must be a JPEG; the passphrase limit applies when opening one too.

**Its other recommendations, and what was decided**

- *A queue for all commands to a controller* and *splitting app.js*:
  sound, and each is weeks of work that touches everything. Not in a
  bug-fix release.
- *A preview of what a backup will replace* and *a report for support
  with private details removed*: both worth building; offered next.
- *A new Home dashboard*: On, Off and the schedule are already on every
  page's header; the rest is a redesign to look at as a mockup first.
- Its finding that mismatched addresses were claimed for reachable
  controllers was right. Its fix of counting an unanswered ping as "may
  simply block ping" in every line was not taken as written: a Trimlight
  controller answers ping, so that hedge would only blur the one result
  that points at the controller.

## 4.45.17: a network self-check, and a second set of the review's fixes compared

- **New: the app says what's wrong when everything times out.** On Dec 18
  and Dec 22 the controller on the home network, Trimlight's cloud and the
  sports schedule all timed out together for hours on the author's mini
  PC. Both times the computer was restarted, which cures a dropped network
  and a stuck app alike, so the log couldn't say which it was. Now, after
  two network errors in a row from Trimlight's cloud, the app checks (once,
  then at most every half hour): this computer's address, its router,
  Trimlight's name, a connection to Trimlight and to GitHub, and one
  `ping` each to the router and the controllers. `ping` is another
  program, so it shows what the computer can reach apart from this app.
  The answer is one line in the log ("Network check: …") and a panel on
  **Setup › Controller health**, with **Check the network now**
  (`eaveluxos/netcheck.py`, `tests/repro_min_which_one_failed.py`).
  **It finds out which it is; it doesn't fix it.** The cause of the two
  outages is still not known. Every part is tested with stand-ins; the real
  `ping` and `route` commands haven't been run on Windows from here.
- **A controller saved on another network is said in plain words** (the
  computer at 10.140.1.129, the controllers saved at 192.168.1.134, as on
  a reader's computer on Dec 22), as part of the same check.
- **Fixed: Home listed a schedule under "The schedule isn't running".**
  When the settings can't run a schedule (4.45.16), "Lights off in 4 h 45
  min" and the week's times from the settings before were still shown.
  Found by opening the page in a browser, which 4.45.16 hadn't done; the
  Viewer's Away mode panel and that Home screen are now opened by a test.

### Compared with a second version of the 4.45.16 review fixes

The same review was also given to another tool, which made its own
4.45.16 from 4.45.15. The two were read side by side. They fix the same
ten things and don't conflict, but that one doesn't have this 4.45.16's
"not a gzip file" or dated-timers fixes, so it can't be used in place of
it. Where its way was better, it is used here:

- **Privacy, missed in 4.45.16: the export.** A Viewer can download an
  export, and it still held automations such as "when Sam arrives". Those
  are left out for a Viewer now.
- **A Viewer is sent none of the recent events and none of the
  automations' history.** 4.45.16 left out the lines marked private; an
  arrival also shows in lines nobody marked ("Welcome home started"). All
  or nothing can't be forgotten at the next new line.
- **Deleting the last pattern is refused while the schedule runs**, with
  what to do ("add the new pattern before deleting the last one").
  4.45.16 let it through and then left the lights as they were. Stepping
  back stays for the ways round it (the Trimlight keys removed, a backup
  put back). Not taken as written: that version refused any save the
  scheduler couldn't use, which would stop a home from repairing settings
  that are already broken; here only what setup needs is refused, and only
  when the settings in use work.
- **A panel's password and its settings are one save.** Camera, Home
  Assistant and calendar: 4.45.16 checked first but still saved the
  password and the settings one after the other.
- **A photo that can't be put in place undoes the whole restore.** The
  photos are swapped in as the last step before the database commits; if
  one fails, the database and the photos already swapped go back.
- **More of a backup is checked first**: secrets of the wrong kind, the
  same account twice, a photo list that isn't one.
- **The container (256 MB) makes and takes backups up to 24 MB**, since a
  backup is held several times over while it's opened.
- A passphrase is at most 256 characters; "replace everything" on import
  checks the revision.

Kept from this 4.45.16 where it was the better of the two:

- **128 requests at once**, not 32 (8 in the container). A browser keeps
  up to six connections open to the app, each holding a place for up to 30
  seconds; two phones and a laptop would be turned away at 8.
- **The memory limit on unlocking a backup** (64 MB), not "exactly the
  numbers this app writes today". Both stop the 2 GB file; an exact match
  would also refuse the app's own older backups the day those numbers are
  raised.
- **Automations that have nothing to do with who's home** stay visible to
  a Viewer; that version hid them all, and birthdays with them.
- The revision check lives in the store, so the saves that don't go
  through the app's own `save_settings` are covered too.

## 4.45.16: privacy, backups and data safety; "not a gzip file" on Linux; dated timers

Two reports from Dec 22, then ten fixes from an outside review of 4.45.15.
Every finding in the review was checked against the code before anything
was changed; all seven it called confirmed were real.

- **Fixed: "The update couldn't be prepared: not a gzip file"** (a Raspberry
  Pi copy from the .tar.gz). The download chosen for a Linux computer was
  always the .deb first, whatever the copy was installed from, and
  **Install now** then tried to open the .deb as a .tar.gz. So in-app
  updates never worked on Linux, and the tests of 4.45.13 missed it: they
  used stand-in programs and never asked which file would be downloaded.
  Now a copy from the .tar.gz is given the .tar.gz (the **Download** button
  too), a copy from the .deb the .deb, and a download this copy can't put
  in place is refused before anything is fetched
  (`tests/repro_min_wrong_download.py`). **Copies on 4.45.15 and earlier
  have the fault in their own updater, so this one update is done by hand**
  (Manual, section 21). Not yet tried on a real Pi.
- **A controller with dated (calendar) timers that also says one pattern
  more than it holds** ("declared 37 and candidate 36", code 12006 from
  Trimlight's cloud) couldn't be read over the home network. After its
  patterns a controller sends one byte that was 0 in the captures this app
  was built from; on this controller it is 4, followed by four ten-byte
  entries that match its dated timers (pattern number, start and end date,
  start and end time). They are now stepped over, only when every entry is
  laid out that way, so the daily timers after them are found and such a
  controller is read as any other with its count off: shown and backed up,
  on and off, nothing changed on it (4.45.3). Worked out from one
  controller's answer (`tests/repro_min_dated_timers.py`). The count itself
  is the controller's, and only Trimlight can put it right.

### From the review, most serious first

1. **Privacy: a Viewer account was sent who's home.** `/api/presence` has
   been refused to Viewers since 4.18.1, but the same was in what every
   signed-in account is sent: the settings (who lives here, away mode and
   the day you're back), the recent events ("Sam left.") and the
   automations' history. The server now leaves all of it out for a Viewer
   account or Viewer token, with any automation that starts on an arrival
   or depends on who's home. The Away mode panel says so in place of "Off"
   (`tests/repro_min_viewer_sees_whos_home.py`).
2. **A backup that was refused part-way had already changed things.**
   Settings and secrets were saved before the accounts and photos were
   looked at, so "The backup has no Administrator account that's turned
   on" came after this copy's settings and secrets were replaced. Now
   everything is checked first; settings, secrets and accounts go in as one
   database transaction; photos are written beside the old ones and
   swapped in after it. A refused backup changes nothing.
3. **Importing patterns changed your own split patterns.** When an imported
   pattern had the same key as one of yours, it was added as `mine_2`, and
   then every split pattern was pointed at `mine_2`, yours included. Only
   the patterns the import added are touched now.
4. **A running scheduler kept using deleted patterns.** If a save left the
   settings unable to run a schedule (the last pattern deleted, the
   Trimlight keys removed), the scheduler carried on with the patterns and
   rules from before until the next restart, and then ran nothing. Now it
   steps back at once, as when paused: the lights are left as they are and
   Home says why. A fault that isn't about setup keeps the last settings
   that worked, and says so in the log once.
5. **A backup's camera address, camera password and Home Assistant (MQTT)
   password weren't put back**, though the screen said restored. A test now
   reads the source for every secret name, so a new one can't be left off.
6. **A save made from an overtaken copy wrote older settings back.** The
   panels' own saves (camera, Home Assistant, home-network choices, and
   others) didn't check the revision. They do now; the rare loser of two
   saves at the same moment is told to make the change again.
7. **Camera settings**: the address and password were saved before the
   other fields were checked. Everything is checked first.
8. **A backup could be made that this app wouldn't take back.** Photos are
   encoded twice, so 60 MB of them made a 107 MB file against a 100 MB
   limit. The photo limit is 50 MB, and the finished size is checked.
9. **A made-up backup file could ask for 2 GB of memory to unlock**, enough
   to stop a Raspberry Pi or the 256 MB container. Anything over 64 MB is
   refused before it's tried (this app's own backups take 32 MB).
10. **Requests at once** are limited to 128; there was no limit.

### Looked at and not changed, and why

- **Signed releases.** The SHA-256 list comes from the same GitHub release
  as the download, so it guards against a damaged file, not against
  someone who can publish a release. Signing needs a private key kept off
  GitHub and a decision about where; that is the owner's call, not a code
  change.
- **Secrets when the `cryptography` package is missing.** The downloads
  include it; a copy run from source without it has said so on Setup since
  4.17. Refusing to save in that case would lock those copies out.
- **Ruff, Bandit, pip-audit, coverage, Hypothesis in the test run.** Not
  added blind: this build was made without access to install them, and a
  checker that has never been run here would fail the test run on its
  first findings. Each should be added on its own, its findings read.
- **Splitting server.py and app.js.** Worth doing a part at a time with
  the tests green after each; not in a release that changes ten behaviors.

## 4.45.15: the Windows and Mac test runs

Nothing changes in how the app runs your lights. 4.45.14's tests passed on
Linux and failed on Windows and on the Mac, one test each, both about
updates under the Linux start-up service (4.45.13).

- **Windows.** A copy installed from the .deb (under `/opt` or `/usr`) is
  told to install the new package the same way. The check read the path as
  text, and Windows writes that path with backslashes, so on the Windows
  test run the check missed and a different reason came back. Only a Linux
  copy is ever asked this, so no one's computer was affected. The check now
  reads the path the same way everywhere (`tests/repro_min_windows_path.py`).
- **Mac.** The test that runs a stand-in program through a real update
  under a stand-in service failed once on the Mac run ("last answer None,
  2 starts"). It kept nothing that said why, and it passes on Linux, alone
  and six at a time on a busy computer. The cause on the Mac is **not
  known**. The app refuses this kind of update on a Mac, so the test now
  runs on Linux only, where the feature exists. It also waits 60 seconds in
  place of 40 and, when it fails, shows what each program wrote and the
  update record, so a next failure explains itself.

## 4.45.14: "Invalid parameter [mode]", and a restored backup ran every controller

Two reports from GitHub.

- **Fixed: "Can't reach the lights right now: …effect/preview failed: code
  12000 (Invalid parameter [mode])"** (issue #7). The six newer animations
  (Full strobe, Twinkle, Firework, Inside out, Dissolve, Juggle) go over
  the home network with their own numbers; Trimlight's cloud lists only the
  first 17, so through the cloud the closest of those is sent. Since 4.23
  the code that makes the swap looked for a kind of pattern this app never
  makes, so it never ran: a pattern using one of the six, sent through the
  cloud, was refused at every check and the lights didn't change. It also
  stopped the safety net from copying such a pattern, and a New Year
  countdown's fireworks. The swap now happens for every pattern of your own
  colors. A pattern shown as its stand-in still counts as "what this app
  sent", so it isn't sent again and again. `tests/repro_min_cloud_mode.py`.
  The tests passed before because they used the same wrong kind; the
  stand-in cloud they run against now refuses a wrong number as the real
  one does.
- **Fixed: a backup put back on a new computer ran every controller**
  (issue #8, from John Elsbree, moving from Windows to a Raspberry Pi).
  Putting an encrypted backup back keeps where this computer runs the app
  (its address and port). It kept that whole part of the settings, which
  also holds **Controlled by this app**; on a new install that list is
  empty, and empty means every controller in the account. So a controller
  left out on purpose was run after the restore. Only the address and port
  stay now; which controllers are run, and how often the app checks them,
  come from the backup. `tests/repro_min_restore_controllers.py`.
- **If you restored a backup before this version:** look at Setup › Lights
  & controller › Controlled by this app and untick any controller this
  app shouldn't run.
- 12 new tests (`tests/test_issues44514.py`); putting a backup back had
  none.

## 4.45.13: a Raspberry Pi can install updates from the app

Asked by John Elsbree, who runs it on a Pi with no screen.

- **The Linux download (.tar.gz) now installs new versions from the app
  when Start automatically runs it.** Before, **Install X now** was refused
  for any copy run by a start-up service, so on a Pi it was Start
  automatically or the button, never both. The service that Start
  automatically makes starts the app again whenever it closes and ends
  whatever the app started, so there the update works a little differently:
  the new version is started and watched as before; once it has answered as
  the new version and kept answering for 20 seconds, it's closed, this copy
  closes, and the service starts the new version. If the new version
  doesn't start, the previous one is put back and the service starts that.
  The app restarts twice, about a minute apart, and the lights pause each
  time. **Go back to X** works the same way.
- Every release already has the Pi's file, `EaveLuxOS-Linux-aarch64.tar.gz`.
  The manual's install tables now list it, with how to move from the
  package: copy `~/.local/share/eaveluxos` to the new folder's `data`
  folder before the first start.
- **The package (.deb) is unchanged:** it lives where the app can't write,
  so it still updates with `sudo apt install ./eaveluxos_…_arm64.deb`.
- Review #1 (`tests/repro_min_service_gone.py`): what a copy may do was
  worked out once, when it started. With Start automatically turned off
  since then, the update would have closed the only copy with no service
  left to start another. The service's file is looked at again right
  before anything is changed, and the update (or going back) is refused
  with what to do.
- A service that isn't the one Start automatically makes, or that doesn't
  restart the app, is refused the same way, as is a Mac's.
- **Not yet run on a real Raspberry Pi or under systemd.** The tests use
  real programs with a stand-in for the service that starts the program
  again whenever it closes (`tests/test_service_update44513.py`, 15 tests).
  The first install on a Pi is the real test; if it goes wrong, the
  previous version is beside the program as `eaveluxos.previous`.

## 4.45.12: the newer firmware is 1.17.79

- **Corrected a version number.** The README's and the manual's note on
  firmware, the Lightning and Snowflake section, the 4.23.1, 4.23.2 and
  4.45.1 entries here, and notes in the code and two tests called the newer
  Trimlight Edge firmware "4.17.79". It is **1.17.79**: the author's
  controllers run 1.17.77, and the Trimlight Edge app offers 1.17.79 as
  their update. The number came from an owner's report in November and was
  never read from a controller by this app. Nothing in how the app works
  changes.
- A test keeps the wrong number from coming back.

## 4.45.11: five more holidays, from John Elsbree; seasons rank under the days inside them

- **Five more holidays**, written by John Elsbree (johnelsbree on GitHub, pull
  request #6), the project's first outside contribution: **Advent** (from
  the first Sunday after November 26 through Christmas Eve, 22 to 28
  nights), **Election Day** (the first Tuesday after November 1),
  **Epiphany** (January 6), **Lent** (Ash Wednesday through the Thursday
  before Easter, 44 nights) and **Pentecost** (49 days after Easter). Each
  comes with a starter pattern. His change also names the months and
  weekdays in the holiday table and adds tests for the date math.
- **Fixed: a season hid the holidays inside it.** Every picked holiday
  ranked 210, and on a tie the first on the list wins, so Lent added before
  St. Patrick's Day showed purple on March 17, and Advent did the same to
  Christmas Eve and Hanukkah. Advent and Lent now rank **208**: under the
  single holidays, above another country's public holidays (205) and your
  own dated rules (200). `tests/repro_min_season_hides_holiday.py`.
- **Fixed: Advent showed no length** in Schedule › Holidays. Its length
  changes by year, and the panel was sent the rule instead of a number. It
  now reads "26 nights this time" for the coming Advent.
- On a season's mornings the log and Home say "It's Lent: tonight's lights
  are…" where they said "Today is Lent".
- README has a **Thanks** section for people whose work is in the app.
- 8 new tests (`tests/test_seasons44511.py`), one in a browser.

## 4.45.10: game-time lights can ask first; they end with the game again

- **Ask me first** (Schedule › Game-time lights, for each team). With it
  ticked, Home asks on game day: "Flyers game at 7:00 PM. Show the team's
  colors from 6:45 PM to 10:30 PM (or the final score)?" with **Yes, show
  them** and **Not tonight**. The team's colors show only after a yes;
  **without an answer the usual schedule runs.** Either answer can be
  changed until the game's lights would end, on Home's card or in the
  team's panel, and the lights follow within seconds. The answer is for
  that game only and is kept in the data folder (`game-answers.json`), so a
  restart during the game doesn't forget it. Editors and Administrators can
  answer; Viewers see the question. Coming up lists such a game as
  "game-time lights, if you say yes".
- With phone alerts on, **one message for each game** goes out when its
  lights would start within the hour and nobody has answered (Alerts ›
  Phone alerts has a box for it, ticked to start). The message says to
  answer on Home; it can't carry the buttons, because the phone would need
  to sign in to this computer from the notification.
- Score celebrations and lights for a win keep their own switches: "Not
  tonight" is about the game-time lights only.
- **Fixed: game-time lights didn't end with the game.** The schedule
  remembers each rule's window for a date, and the scheduler asks during
  the game, so the window it kept was the one that runs until the longest
  a game could last (3¼ hours for hockey, 4 for the NFL). The final score
  never shortened it unless the settings happened to be saved in between,
  so the team's colors stayed on past "15 minutes after the end" (55
  minutes past the final in the repro's example). A game rule's remembered window now goes with the final
  score and the answer it was worked out from. The tests since 4.25 asked
  the rule directly, past the memory, which is why they passed.
  `tests/repro_min_game_end_cached.py` shows it in 20 lines.
- 17 new tests (`tests/test_ask44510.py`), one of them in a browser.

## 4.45.9: a review of the roofline and painter code

`roofline.js` and `painter.js` (adapted from Trimlight Home Studio in 3.4
and 3.5) hadn't had a review of their own. Four findings, three fixed.

- **Auto-detect roofline traced the strongest edge in the photo, wherever
  it was,** and called it "strong". Its preference for higher edges was 0.7
  against edge strengths in the hundreds. On a night photo of Chris's house
  it traced the lit porch roof; on a drawn house, the lawn, or a wire
  across the sky. Now an edge counts only as far as the picture really
  changes across it (medians of 5 rows above and below, which a wire or a
  string of bulbs 1-2 rows thick doesn't move), and an edge with a clear
  change above it in its column gives way to that one. The same night photo
  now follows the gables and says "needs a careful look" where the roof
  can't be told from the sky; a second photo lost a dip into an attic vent.
  A wire alone in the sky is no longer suggested. Repro:
  `tests/repro_min_roofline_topmost.py`. Tested on two real photos (both
  at night) and nine drawn scenes; no daylight photo was on hand.
- **Patterns refused for "too many slots" on controllers that take 60
  bulbs a slot.** A pattern arrives cut at 90 (100 red = 90 + 10), and each
  piece was cut again: 60 + 30 + 10, three slots where 60 + 40 does. The
  app (`split_runs`) and the page's count (`Painter.slotsAt`) now treat
  neighbors that differ only in their count as one run first. Looks the
  same on the house; 15 colors of 100 bulbs now fit (30 slots, it was 45).
- **The page's roofline check** (`validSection`) said it applied the
  server's rules but didn't check the wire-only list or the bulbs; a bad
  one passed there and was refused only on saving. It checks both now.
- Compared with Trimlight Home Studio as it stands (github.com/tomtcs/
  trimlight-home-studio, last changed Nov 11): its detection is the one
  this app had, so there was no newer version to take; its painter cuts
  whole runs at the controller's limit, as this app now does.
- New: [CONTRIBUTING.md](CONTRIBUTING.md): how to report a problem, what a
  change needs (a test, a repro, the changelog, the manual), and the rules
  that protect owners' controllers and data.
- For contributors (John's list, Dec 14): `requirements-dev.txt` and the
  README's Notes for developers say what running every test takes
  (Playwright and its Chromium, PyYAML, Jinja2, OpenCV, Node.js); without
  them those tests are skipped, as before.
- Not changed: the flat diagram draws every photo in one shape (it says
  "not to scale"), and deleting a point between a lit stretch and a
  wire-only one leaves the joined stretch wire-only.

## 4.45.8: landmarks at a bulb you type

- **GitHub issue #4** (batterbob): "I have the top right identified (bulb
  1) and I want to add top left (bulb 92) but the button only says 'bulb
  1' and I can't figure out how to drop a pin." A landmark was saved at
  whichever bulb the bulb finder was on, and nothing said so. House ›
  Landmarks now has a **Bulb** box beside the name and a **Save landmark**
  button; the box follows the finder until a number is typed in it, and a
  number outside 1 to the total is refused. A note under it says so, and
  that a section with a start and an end (the garage) is a zone. Repro:
  `tests/repro_min_landmark_bulb.py`.
- The manual's Landmarks and Zones steps say where each control is.
- The Windows test run of 4.45.7 failed on one test: its new repro's
  stand-in error, `OSError(10053, ...)`, is turned into
  `ConnectionAbortedError` by Python on Windows, so the "before" half
  printed OK. The stand-in has no error number now. The fixes themselves
  held there: no "closed database" and no 10053 messages in that run.

## 4.45.7: a contributor's Windows test run

A programmer running the tests on Windows (Dec 12) reported two errors and
a lot of tracebacks beside passing tests.

- **A client that goes away, on Windows.** There it is
  `ConnectionAbortedError` (WinError 10053); only broken pipe and reset
  were expected when sending an answer, so each one was logged as "GET ...
  failed" with a traceback, and failed again sending the 500. This is in
  the app, not only the tests: a phone closing the page did it too. Any
  `ConnectionError` now just ends that connection. Repro:
  `tests/repro_min_client_gone_windows.py`.
- **"Cannot operate on a closed database."** The camera check and the Home
  Assistant link read settings from their own threads, and tests close the
  settings database while those run. Closing it now tells them to stop
  first, and one caught mid-read ends quietly. A real failure is still
  logged (tested). The running app was never affected: it doesn't close
  the database until it quits.
- **The two .dmg tests** made a real symlink, which Windows allows only to
  an Administrator or with Developer Mode on (GitHub's runner is one, so it
  passed there). They no longer need one.
- Expected on Windows, unchanged: `test_leftover_temp_file_doesnt_loosen_the_key`
  (POSIX permissions) and `test_on_a_real_mac` are skipped.

## 4.45.6: score celebrations you can see

- **Chris's Flyers goals** (Dec 11): four "Flyers scored!" celebrations
  logged, sent over the home network, answered by the controller, and not
  one seen. A doorbell camera at 9:13 PM showed the Christmas pattern run
  on through all 20 seconds. A celebration was forced to Chase forward,
  speed 230 and brightness 255; the same Flyers pattern as saved (speed
  100, brightness 220), flashed the same way (`/api/action` flash, no
  "lights on" first) at 9:49 PM, showed. A celebration now shows the
  team's pattern exactly as saved. Which of the three the controller
  (firmware 1.17.77) refused isn't known. Repro:
  `tests/repro_min_celebration_as_saved.py`.
- Not the cause, checked: the firmware (1.17.77 in both apps), the 4.44
  soccer changes (the celebration path is unchanged since 4.43.1; the
  Eagles' on Dec 6 were sent identically), a missing "lights on" (the
  9:49 PM flash had none), or a stale copy after an update (each update
  starts a new copy; the goals were detected).
- The manual's "the game game's colors" typo is fixed, and it suggests
  giving a team pattern some motion if goals should stand out from
  game-time lights in the same colors.

## 4.45.5: Snowflake back on Jeff's front controller

- 4.45.4 refused Snowflake on a controller whose byte before the effects
  lists is 01, guessing from that byte that its firmware offered only
  Lightning. Wrong: Jeff's front controller offers both in its Trimlight
  app (Jeff, Dec 10). The refusal is gone, and a Snowflake pair is read on
  such a controller (4.45.4 would have refused to read the effects again
  the moment one was set). Seen so far: 03 (Chris, both set), 01 (Jeff,
  Lightning only), 0F and 11 (newer firmware, both set); what it means
  isn't known.
- Lightning's bit is still required: tried without it, the count of the
  first list passed for this byte and a tail with two Lightning patterns
  read three ways (the fake controller's, now a test).

## 4.45.4: controllers that offer only Lightning

- **Jeff's front controller** (Dec 10, on 4.45.3): "effects: the effects
  lists aren't laid out as seen on other controllers". The ending of its
  answer is laid out as everyone's: four patterns with Lightning (#1, #11,
  #7, #18), no Snowflake, 00, the clock. But the byte before the lists, read
  since 4.23.1 as the effects offered, is 01 where every controller seen had
  03 or 0F, and 03 was required. Now only Lightning's bit is required; a
  pair still needs its own kind's bit. Repro:
  `tests/repro_min_lightning_only.py`.
- On such a controller Snowflake isn't set from here ("This controller
  doesn't list Snowflake among its effects"): whether it would take one
  isn't known. Lightning, and taking an effect off, work as before.
- Two older tests of that byte passed without testing it (their samples
  were too short to be read at all); they hold enough now.

## 4.45.3: a controller that counts one pattern too many

- **Issue #3** (BencazTrimlight, Dec 7, on 4.43.4): "28 patterns said, room
  for 27 ... isn't laid out like any seen so far, twice". Its `lan-unread`
  copies (five, all alike) hold 27 patterns, one of them a built-in effect
  in the 32 bytes 4.43.3 reads, then the usual ending (daily timers,
  Lightning #21, #7, #26 and Snowflake #10, 01, the clock). The count says
  28. Trimlight's cloud refuses the same controller with code 12006,
  "invalid recovered effect boundary, declared 28 and candidate 27", so the
  controller's count is off, not the reader; 4.45.1 didn't change this.
- Such a controller is now read in full, but only when everything after
  the patterns is exactly the usual ending (daily timers, effects, the byte
  before the clock, the clock), and only for one too many. Reading, backups
  and on/off work; saving, deleting, Lightning and Snowflake, and ports
  over the home network are refused with a message that says why and to
  send Trimlight support the 12006 message, since how its firmware would
  add or delete a pattern with its count off isn't known. Setup › Local
  mode and Find controllers show the same message. Repro:
  `tests/repro_min_count_one_over.py`.
- The Windows test run (Dec 8) failed twice: the 4.45.2 library-path fix
  split `LD_LIBRARY_PATH` with `os.pathsep`, which is `;` on Windows; it's
  a Linux setting, always `:`, and is split that way now (the downloads
  themselves weren't affected: only Linux sets it). And a photo-upload test
  read the refusal of an upload too large while Windows was cutting the
  connection; it accepts that now, as it already did for a refused upload.

## 4.45.2: Start automatically on a Raspberry Pi

- **The first Raspberry Pi owner** (Raspberry Pi OS, Dec 8): checking
  *Start automatically* said "Couldn't register with systemd: systemctl:
  /tmp/_MEI.../libcrypto.so.3: version `OPENSSL_3.4.0' not found". The Linux
  download carries its own copies of some system libraries and points
  `LD_LIBRARY_PATH` at them so it can start; every program it started
  (systemctl, the sound players, tailscale) inherited that and loaded the
  download's older OpenSSL instead of the computer's own. The download now
  puts back the computer's own library path as it starts (PyInstaller keeps
  it in `LD_LIBRARY_PATH_ORIG`), dropping any older copy's folder an update
  left in it. The app itself is unaffected: a program reads that path only
  when it starts. Repro: `tests/repro_min_frozen_library_path.py`.

## 4.45.1: one more controller read in full

- **A 4.45.0 owner's controller** (Dec 8: "53 patterns said, room for 50 ...
  isn't laid out like any seen so far") sent its `lan-unread` copy. Its 53
  patterns (5 built-in effects, in the 32 bytes 4.43.3 reads) and its
  effects (Lightning #7, #6, #30; Snowflake #9, #57, #13) are laid out as
  Len's, but the byte just before the controller's clock is 01, where every
  controller seen until then had 00, and the reader required 00. Either is
  accepted now, nothing else; the byte is only read, never written (setting
  Lightning and Snowflake sends just the pairs). Its meaning isn't known.
  Repro: `tests/repro_min_byte_before_clock.py`.
- Seen in the same copy: a daily timer can run past midnight (22:01 to
  05:00, every day), noted for the backup timer over the home network.

## 4.45.0: the controllers' own timers, read over the home network

The backup timer has been paused since 4.3.9: every "can't read the
controller" (12006) came within minutes of it writing calendar timers
through Trimlight's cloud. A safer one would use the controller's two
**daily** timers, set over the home network and repeating every day. The
message that sets one (0x13) is known only as "number, the same seven
bytes, then the date", never captured byte for byte, so 4.45 writes nothing:

- **`nighttimer.py`**: what the two daily timers would hold tonight, from
  the nights the backup timer already plans, using only patterns saved on
  the controller (the two longest stretches; a pattern only in this app is
  named and left out), and what writing that would change.
- **The controllers' own timers, read twice a day** over the home network
  (the read Local mode does; nothing is changed). Setup › Lights &
  controller › Backup timer shows them, tonight's plan and the changes,
  paused or not, with **Read them now**.
- **When a controller's own timers are on** beside this app's schedule, the
  controller can turn the lights on or off by itself in Timer mode (one way
  lights came back on late at night, 4.29.1). The panel, Controller health,
  the log and a new phone alert say so.
- **The capture kit** has steps for a daily timer and decodes message 0x13
  ("set daily timer 1: on, pattern #5, every day, 18:00–23:00", then the
  bytes after it, and a date when they read like the clock message), so one
  short capture settles it.
- Review #1: the alert fired for owners who set the timers on purpose for
  **When EaveLuxOS is quit, hand the lights to the controller's own timers**
  (4.29.1), whose own help says to, every 6 hours. Not then; the panel says
  why. Repro: `tests/repro_min_own_timers_handoff.py`.
- Review #2: **Read them now** and the twice-daily check could read the
  controller at the same time; one at a time now.
- Review #3: the warning shows on Controller health too, not only in the
  Backup timer panel; times read 12-hour throughout; a plan cut at midnight
  says so; the paused notice points to the new section.

## 4.44.0: soccer on game day

- **MLS and every other soccer league on ESPN** (a request on Dec 7:
  "Please add MLS ... soccer/usa.1 in the ESPN feed", and "all the leagues
  listed on ESPN"). 29 leagues and cups in the list, each code checked
  against ESPN that day: MLS, NWSL, USL Championship, U.S. Open Cup, Leagues
  Cup, Concacaf Champions Cup and Gold Cup, Liga MX, the Premier League,
  EFL Championship, FA Cup, Carabao Cup, LALIGA, Bundesliga, Serie A, Ligue
  1, Eredivisie, Primeira Liga, Scottish Premiership, the Champions, Europa
  and Conference Leagues, the EURO, the World Cup, Women's World Cup and
  Club World Cup, Brazil Série A, Argentina's Liga Profesional and
  Libertadores. **Another ESPN soccer league…** takes any other by its code
  (eng.3), checked on both ends (letters, digits and _ between dots).
  The leagues are grouped *US sports* and *Soccer*. The Union are a
  ready-made team; soccer games show ⚽ under Coming up.
- What ESPN does differently for soccer, all seen in its answers on Dec 7:
  teams are found by number only (the Union's schedule by "phi" lists no
  games, by 10739 all 37), so soccer teams are saved by number; a schedule
  asked for season type 2 or 3 lists none, so it's asked for without one
  (regular season and playoffs); and a game decided on penalties ends level
  on goals with the winner marked, so the win lights and automations' "won"
  follow ESPN's winner. A game can run 180 minutes (as asked: extra time
  and penalties). Every goal is celebrated; a shootout's kicks aren't goals.
- Review #1: **a goal ruled out by VAR kept the highest score**, so the
  team's next real goal wasn't celebrated (EaveLuxOS doesn't celebrate a
  score twice when a review restores it). A score taken back and not
  restored within 5 minutes now stops counting; restored sooner, it's still
  not celebrated twice. For every sport (an overturned touchdown too).
  Repro: `tests/repro_min_var_goal.py`.
- Celebration sounds accepted only team numbers of up to 6 digits, so a
  college team with a 7-digit number couldn't have one; up to 7 now, and
  the soccer leagues' names.

## 4.43.4: tested on one set of controllers, said up front

- **The manual and README say what EaveLuxOS was tested on**: mostly the
  author's own controllers (firmware 1.17.77), with newer firmware (such as
  1.17.79) checked in places only through owners' reports. They ask owners
  to report what doesn't work, and say what may be asked for (the version,
  the controller's firmware, eaveluxos.log and lan-unread files) and where
  each is on Windows, a Mac, Linux and in a container.
- The manual's title line said "Version 4.34.0" for nine releases; it says
  the current version again, and a test keeps it so.

## 4.43.3: newer controllers' built-in effects, read in full

- **Len's "5 short" solved** from the copy his controller's answer left
  (`lan-unread-….bin`, Dec 6). Newer firmware (offered 0F) keeps a pattern
  that is a built-in effect in 32 bytes, with no color slots; patterns of
  their own colors stay 182. EaveLuxOS read every record as 182 bytes, so
  his 39 patterns (7 built-in effects, 7 x 150 bytes) ran out of answer
  "5 short", however many he deleted. Now each record is read by its kind,
  and his 39 patterns, Lightning (#34) and Snowflake (#23), and the daily
  timers all read. Lightning and Snowflake, pattern backups, Local mode and
  Find and match work on such controllers. Older firmware (03) is read
  exactly as before.
- Review: a newer controller with only one built-in effect had enough bytes
  for the old layout, which then read garbled patterns after it (likely the
  4.9.1 "54 of them, nameless or with garbled names"); saving a new pattern
  over the home network chose a free number from that list. The new layout
  is used only when every record is a pattern numbered 1-60, each once, and
  the controller's clock ends the answer; otherwise it's read as before and
  kept as unreadable. Repro: `tests/repro_min_compact_records.py`.
- The 4.43.1 advice ("some controllers always send 5 fewer") is gone: that
  was this. The message is now for an answer that still can't be laid out.

## 4.43.2: "The device is offline" in plain words

- **Code 12003** ("/v1/oauth/resources/device/get failed: code 12003 (The
  device is offline)", a new user on Dec 6, with the lights on) now says
  what it means: Trimlight's cloud can't reach the controller, though its
  lights may still be on. It says what to try: the Trimlight Edge app with
  the phone's Wi-Fi off, unplugging the controller for 30 seconds, the
  Network Connected light and STA/AP, 2.4 GHz Wi-Fi, and ticking only the
  controllers in use.
- **A published Docker image.** Every release is now also an image at
  `ghcr.io/thinktank4n6/eaveluxos` (`:<version>` and `:latest`), for amd64
  and arm64, built on GitHub's own machines for each (no emulation) after
  the downloads are built, so the two never differ (a user, Dec 6: "update
  both at the same time"). `compose.yaml` runs it (`docker compose up -d`;
  update with `docker compose pull`); `--build` still builds from source.
  `EAVELUXOS_TAG` in `.env` picks a version. In a container, Setup › App ›
  Updates shows the pull commands. The manual says how to find controllers
  from a container (Docker's network hides them from the search). The first
  package is private on GitHub: make it public once.
- Review #1: **one controller the cloud calls offline stopped the check of
  every controller.** The read-back that puts the lights back if they're
  wrong stopped for the whole house, and the offline controller was never
  marked offline, so the Controller offline alert never came; only a debug
  line in the log said so. Now it's marked offline and the others are
  checked as usual; with none answering, it's as before (the home-network
  check takes over). Repro: `tests/repro_min_one_offline_stops_check.py`.

## 4.43.1: the right advice for a short pattern list

- **A controller that sends fewer patterns than it says** no longer gets the
  advice to delete patterns. Len deleted patterns on Dec 6 and his House
  controller stayed exactly 5 short every time (54 said and 49 sent, then
  45 and 40, then 39 and 34; Jeff's said 45 too), so it isn't a size limit.
  The message says that, that nothing was changed, to set Lightning and
  Snowflake in the Trimlight Edge app for now, and where the copy of the
  answer (`lan-unread-….bin`) is kept. The error is now `ShortList` in the
  code, not `TooManyPatterns`.

## 4.43.0: a zone for each port

- **House › Zones › Make a zone for each port.** Port 1, Port 2, ... as
  zones, from the bulb numbers each controller's ports already have
  (Setup › Lights & controller), so **Create › Combine patterns by zone**
  can give each port its own pattern or turn one off (Jon, Dec 6: "port 1
  Independence Day, port 2 off, port 3 warm white"). With two or more
  controllers, each gets its own; with one chosen above the finder, only
  its ports. It asks first, listing the zones; it never replaces or renames
  a zone, and leaves out ports with no bulbs, ports that read 1-600 because
  they were never set up, and ports with the same bulbs as a zone already
  there.
- **A controller that sends a shortened pattern list** (Len, Dec 5: "54
  patterns said, room for 49"; Jeff's, Nov 30) no longer says to close the
  Trimlight app. It says the controller itself sent the list short, which
  has happened on controllers with many saved patterns, and what to do:
  delete saved patterns that aren't used, or set Lightning and Snowflake in
  the Trimlight Edge app. Nothing is changed on such a controller, as before.
- **Find and match my controllers** still tells such a controller apart: its
  ports and first pattern names come at the start of the list, so it's
  matched to its controller (and Save its address no longer warns that it
  couldn't be read), with a note on what won't work on it.
- Review: the first build gave up on a shortened list without asking again;
  whether a controller always sends it short isn't known yet, so it's asked
  for once more on a fresh connection, as any failed read is
  (`tests/repro_min_cut_short_no_retry.py`). The zones are worked out from a
  fresh read of the controllers' ports, and the message counts the zones
  really saved. Ports with no bulbs are counted in one line instead of
  listed one by one.
- Tests: the season recap's browser test failed before noon (a store made
  that morning has no night to show yet, correctly); it now starts from an
  older install.

## 4.42.0: the season recap

The last of the Dec 5 list.

- **Home › Your season › Watch the recap.** The season so far, night by
  night, on the house photo (its traced roofline) with the lights in each
  night's colors and motion, chapters for runs of the same pattern, the
  nights, hours and most-loved pattern at the end; about a minute. A drawn
  house stands in without a traced photo.
- **Save as a video**: the browser records the same picture (MP4, or WebM)
  to the downloads, on the device; nothing is uploaded.
- **What showed each night** is kept from now on (`nights.json`: the
  pattern names and minutes, noon to noon, 400 nights), whatever showed it;
  earlier nights come from the schedule's plan. November to January: the
  holiday season so far; February and March: the season just ended; April
  to October: the last 90 nights.
- Review: the nights before the record were filled in from the plan even
  before EaveLuxOS was installed (a house that began Nov 20 saw "26 nights
  lit" from Nov 1); now only from the day it was installed, recorded once
  (`tests/repro_min_recap_before_install.py`). A check interval longer than
  two minutes undercounted the minutes; the cap follows the interval. The
  drawn house spreads every bulb the lights have.

## 4.41.0: countdowns

The sixth of the Dec 5 list.

- **Schedule › Special days › Countdowns.** The lights build up to a moment
  (midnight on New Year's Eve, every year, or a date and time of yours):
  every 30 seconds a step, the colors chasing faster and brighter; the last
  10 seconds one color a second (over the home network); at the moment a
  celebration in many colors (a firework over the home network) for 5 to 60
  minutes; then back to the schedule. It runs whatever the schedule says,
  on internet time (4.39); **Try it (30 s)** plays it all at once. A
  countdown's flash outranks automations' (not the security flash), and
  its steps aren't each noted in Activity.
- **Calendar: birthdays and anniversaries.** With the new choice ticked, an
  event titled for one ("Jim Smith's birthday", "Birthday: Mom", "Happy
  anniversary") shows the pattern named Birthday or Anniversary, no
  "Lights:" needed.
- Review: "birthday" anywhere in a title counted, so "Buy birthday present
  for Jim" lit the house; only the occasion's own event does now
  (`tests/repro_min_calendar_birthday_words.py`). Each countdown step
  logged "Lights on" (about 30 lines); the start and end only now.
  `timedelta` is imported once in server.py (it was imported inside six
  functions, and the countdown's clock would have failed without it).

## 4.40.0: welcome home

The fifth of the Dec 5 list.

- **Alerts › Who's home › Welcome home.** When someone arrives (anyone, or
  one person; only after dark, to start with), a zone lights up bright for
  1 to 30 minutes in a warm white or another color, and the rest of the
  house stays as it was: its colors held still at their own brightness, all
  fitted into the controller's 30 color slots. If the lights were off, only
  the zone lights. Then everything goes back, including a pattern chosen by
  hand. A porch-like zone is chosen for you.
- **A new automation action, Welcome home**, for any automation; the Welcome
  home template uses it (it was a whole-house flash).
- **Arrivals through Home Assistant**: with EaveLuxOS connected (4.37), Home
  Assistant can say who arrives or leaves over that connection
  (`eaveluxos/<id>/presence/set`), no webhook needed; the automation to
  paste is under Who's home.
- Review: a zone's bulb numbers belong to its own controller, but the
  welcome went to every controller, so the Deck lit its bulbs 5-14 for the
  Front porch (`tests/repro_min_welcome_device_zone.py`); such a zone now
  lights on its controller alone, out of that controller's own bulbs.

## 4.39.0: street shows

The fourth of the Dec 5 list.

- **Street show** (Studio, and a rule's editor): a show's turns count from a
  moment every house shares (midnight UTC, Jan 1 1970) instead of from
  tonight's start, so every house playing the same show (shared with
  **Share**) shows the same look at the same moment, changing on the
  minute, whatever time each house's night began. No server: each house
  works it out from the time. While one plays, the scheduler wakes on the
  minute so the change goes out at once. A shared code keeps the choice;
  Schedule › Rules marks such a rule.
- **Internet time.** Windows sets its clock from internet time about once a
  week and drifts seconds between, so two houses changed looks seconds
  apart (`tests/repro_min_street_clock.py`). EaveLuxOS now asks an internet
  time server (SNTP: Cloudflare, then pool.ntp.org, Google, Microsoft) how
  far this clock is off, at start and every 6 hours, and street shows
  correct for it; the Street show choice says how far off it is. A clock
  more than 10 minutes off isn't corrected but said.

## 4.38.0: the camera check

The third of the Dec 5 list.

- **Setup › Controller health › Camera check** (Administrators). A camera's
  still picture, taken every 15 minutes to 2 hours while the lights should
  be on, is looked at along the line of lights traced on it once (a click
  at each corner). It says when the lights look **off**, when a **stretch is
  dark** (with the bulb numbers) and when the **colors** aren't the
  pattern's. Optionally, lights seen off twice in a row are set again.
- Snapshot addresses on the home network only (refused on the internet, no
  redirects elsewhere), Basic and Digest sign-in, the address and password
  stored encrypted. Pictures stay in memory for the page, never saved or
  sent. Daytime pictures are too bright to judge and are only said.
- Review: most cameras turn black-and-white at night, when it looks, so
  every lit bulb looked white and red-and-green said "other colors" every
  night; a black-and-white picture now checks lit or not, and says the
  colors couldn't be checked (`tests/repro_min_camera_nightvision.py`). A
  camera aimed elsewhere (or a line traced off the lights) saw them "off"
  every time and set them again all night: once now, then it says so.
  "Check now" with the lights off says what the camera sees, not "looks
  right". The panel's text boxes (and Home Assistant's) are styled like the
  rest.

## 4.37.0: Home Assistant

The second of the Dec 5 list.

- **Setup › App › Home Assistant.** EaveLuxOS connects to Home Assistant's
  MQTT broker (the Mosquitto add-on) and announces itself, so Home Assistant
  lists it by itself as one device: **House lights** (on, off, each saved
  pattern as an effect), a light for each controller, a **Schedule** switch,
  a **Run the schedule** button and a **Now showing** sensor. Through Home
  Assistant, Alexa, Google Home and Apple Home can switch them.
- A small MQTT client is built in (no extra packages): QoS 0, retained
  discovery and state, a last will so Home Assistant shows EaveLuxOS
  unavailable when it stops, keep-alives, and reconnecting by itself (5
  seconds, then longer). Announced again when Home Assistant restarts, and
  when patterns or controllers change (a removed controller's light goes).
- Commands are checked: size-limited, ON/OFF or JSON, a pattern only by an
  exact name from the list sent. Settings are for Administrators, the
  broker password is stored encrypted, asks for the app password again and
  is never exported.
- Review: a connection that died without a word (a Wi-Fi drop) took the
  pings without complaint, so EaveLuxOS thought itself connected while Home
  Assistant showed it unavailable; silence from the broker for 45 seconds
  now drops it and connects again (`tests/repro_min_mqtt_halfopen.py`). An
  unexpected error in the bridge no longer ends it for good. A pattern
  split by controller is offered on House lights only.

## 4.36.0: a check that works without the internet

The first of the Dec 5 list. The cloud check (every 5 minutes) can't run
while the internet or Trimlight's servers are down, and nothing else
noticed the lights being changed then.

- **The controllers themselves, over the home network.** While Trimlight's
  cloud can't be read, each controller is asked every 10 minutes whether
  it's on or off (only the switch: reading it more often once made a
  controller stop answering, Nov 17). Two wrong answers in a row set the
  lights again, as for the cloud check. Not while the controller's own
  timers run the lights or a music show is on. Setup › Controller health
  shows the last answer; Home's "cloud can't be reached" note says so.
- **The switch from a cut-short answer.** The switch is now read from the
  head of the controller's answer alone, so a controller whose pattern
  list comes back cut short (Jeff's, 44 patterns) still tells it, here
  and where the cloud's report is double-checked.
- Review: the check asks on its own thread (a controller that connects but
  never answers held the scheduler about 9 seconds a read: two held the
  11:00 PM off ~18 seconds; `tests/repro_min_lanwatch_stall.py`); answers
  for lights that changed while it asked are dropped; and wrong answers
  are counted per target, so one from before a change can't count toward
  a restore after it.

## 4.35.0: AI that knows your house

GitHub issue #2 (batterbob): "Are landmarks and the house photo passed to AI
so they can design patterns with these in mind? It would be nice if this
were an option." They weren't: Use AI sent only the words typed. Now it's
an option.

- **Create › Describe it › Design it for my house** (with Use AI, once the
  House tab has zones or landmarks). Claude gets the zones and landmarks of
  the controller being designed for (names and bulb numbers) and answers
  with a color per zone, accents at landmarks and a background; EaveLuxOS
  paints that onto every bulb and opens it in Paint bulbs (Whole house) to
  adjust before saving. Names not on the House map are left out, and said.
- **and its photo:** the front of the house goes too (shrunk to 1024 pixels
  on this computer), and Claude is told where each landmark pin sits on it.
  Offered once a house photo is saved; refused, with nothing sent or
  counted, when there isn't one.
- Nothing about the house is sent unless the box is ticked. A house design
  counts toward the same AI limits (6 a minute, 100 a day), and the reply is
  data: checked color by color, bounded (accents up to 15 bulbs, at most 60
  zones and landmarks), and the system prompt says to ignore instructions in
  the description, the names or the photo.

## 4.34.8: easier to read, harder to slip

Chris, Dec 4: build in the usability ideas from the 4.34.7 review.

- **Pattern cards** have Turn on, Edit and **More**; Folder, Share and
  Delete are in More's menu (it closes with a click elsewhere, Escape or a
  choice). Five buttons a card were a crowd, with Delete one slip from Edit.
- **Schedule › Coming up › Month:** a rule's days in a week are one bar,
  named once where the run starts (or the week does), instead of "Chri…" in
  every day.
- **Who wins tonight** says tonight on its row, like the others: the games
  of the teams you follow and their start ("Flyers 7:30 PM"), then the
  evening's lights and times.
- **Setup's sections** are in two groups that wrap, *The lights* and *This
  app*; on a phone, one **Section** list (the row scrolled sideways, out of
  sight).
- **Make invite link** says up front, and is grayed out, until an
  Administrator account exists (it said so only after the tap).
- **Local mode:** the controller's patterns show without Delete until
  **Edit list** (then **Done**), so a stray tap can't start a delete.

## 4.34.7: a whole-app review

Chris, Dec 3: review every module, screen, checkbox and button as a senior
engineer, and look at the app as a user. Every screen was opened in a real
browser and every button, checkbox, list and fold on it used (321 controls
on 20 screens, and each Patterns tab): no script errors. Found and fixed:

- **Two pages pressing Start together streamed twice.** In Music from this
  computer, both pages got past "a show is already running" while their
  connections opened (about a second), so two connections sent every frame
  for the whole show, and the first page was never told. The show is now
  claimed before connecting: the second page is told another page has it,
  and a Stop pressed while it connects is kept. Repro:
  `tests/repro_min_zones_two_starts.py`.
- **An Off could be followed by the pattern it replaced.** The 4.34.5
  "send it again once the controller has started" checked that nothing
  newer had been sent, then waited for the connection; an Off that got the
  connection first was followed by the old pattern. It's checked again on
  the connection. Repro: `tests/repro_min_settle_off_race.py`.
- **Copy said "Copied" when it hadn't.** Two Copy buttons (an alert's
  topic, the Tailscale command) caught a refusal the wrong way: the
  browser's refusal arrives later, so the page said "Copied" and logged an
  error. On a phone's page the clipboard can be missing altogether. They now
  say to select and copy it by hand when it didn't work.
- **The Music tab said "The lights follow the schedule now" while the
  schedule was paused** or a pattern was set by hand. It says which, and
  when the schedule takes over.
- **A grayed-out Start said nothing.** Music from this computer and Mood
  follow now say why under the button (no address yet, a show already on,
  the three patterns not chosen, a page that can't hear sound).
- Studio: **Lay it out** with nothing typed asks for a description instead
  of sending it and showing the server's refusal.

## 4.34.6: game-time lights on every game night

Chris, Dec 3: "I have game time lights turned on.. but the pattern is not
showing ... the Flyers start at 7:30. Game time lights does not show in who
wins tonight either."

- **Game-time lights only worked for some start times.** A team gets one
  game-time rule per start time (6:45, 7:15, 7:45 PM...), and they share
  one order. The schedule remembers each rule's window for a night under
  (order, date), so the first of a team's rules asked about a night
  answered for all of them: the 6:45 PM rule's "no game tonight" hid the
  7:15 PM one, and Christmas season showed instead, also in Coming up and
  Who wins tonight. Since 4.25, for every team with game-time lights. The
  windows are now remembered by the rule itself. Repro:
  `tests/repro_min_gametime_shared_order.py`.
- Tests: the house tools' page test waits up to 20 seconds (not 8) for a
  zone to be saved; under a full run's load it sometimes took longer.

## 4.34.5: the right pattern at sunset

Chris, Nov 30 and Dec 2 to 3: "Just got home and 0-Security is running."

- **The morning's pattern came back at sunset.** On weekdays 0-Security
  (saved pattern 14) is shown by its number at 6 AM. At sunset EaveLuxOS
  switched the lights on over the home network and sent Christmas 1.5 to
  4.5 seconds later; the controller took it, and then, still starting,
  brought back the last pattern it had shown by number. Nothing reported
  the difference (the controller and the cloud both said Christmas), so it
  stayed until Run schedule. Now a pattern sent within 20 seconds of "on"
  is sent again 8 and 16 seconds after "on", once the controller has
  finished starting, unless anything else was sent to that controller in
  between (another pattern, "off", the controller's own timers, or
  anything through Trimlight's cloud). Repro:
  `tests/repro_min_last_saved_after_on.py`.

## 4.34.4: a cut-short answer kept to look at

- **A controller whose answer holds fewer patterns than it says** (Jeff,
  Nov 30: 45 patterns on his Deck controller; every read, and so Save to
  controller for its ports, stopped with "shorter than its pattern count
  says"). It's still refused (nothing is written from half an answer), but
  now the log says how many patterns it said and how many it held, and the
  answer is kept in the data folder (`lan-unread-*.bin`) so it can be looked
  at. The message says the same numbers. (A guess to check with it: an
  answer over 8 KB, about 44 patterns, may be cut by the controller.)
  Repro: `tests/repro_min_short_answer_not_kept.py`.
- **Manual:** the backup timer section says it's paused in this version (it
  still said "Tick On").

## 4.34.3: the Windows tests

GitHub's Windows tests failed on 4.34.2 (Chris, Nov 29).

- **The library's issue check on Windows:** `issue_pattern.py` writes its
  answer with ✅ and ❌, which a Windows console's code page can't write
  (`UnicodeEncodeError`). It now writes UTF-8 whatever the console.
  (GitHub runs it on Linux, where it worked; the Windows test runs it too.)
  Repro: `tests/repro_min_console_checkmark.py`.
- **The calendar stopped reading for good after one failure:** reading the
  settings was outside the calendar thread's error handling, so a moment's
  failure there ended the thread, and shared calendars weren't read again
  until a restart (it showed in the same log as tracebacks, after a test
  closed its database). It's now tried again in 5 minutes; a closed
  database (the app stopping) ends it quietly.

## 4.34.2: Music on a Mac, and sharing without a fork

- **Safari can't share a tab's sound** (macOS or iPad: it shares the
  picture only). Choosing Music playing in a browser tab in Safari ended,
  after picking a tab, in "No sound was shared", which reads as a mistake
  in picking. Safari is now told up front (as Firefox is): the option says
  Edge or Chrome only, and Start says Safari can't, with what works there
  (Chrome or Edge for a tab; a music file or the microphone).
- **On a Mac, the notes are a Mac's:** the Stereo Mix steps (a Windows
  setting) give way to what a Mac has.
- **macOS's Local Network permission:** the Mac app now gives macOS its
  reason when macOS 15 asks to reach devices on the home network
  (`NSLocalNetworkUsageDescription`), and the manual's troubleshooting
  table says where to turn it on if it was refused (Find, Test connection
  and Music from this computer can't reach the controller without it).
- **Sharing to the community library with an issue, not a fork** (Jeff,
  Nov 29: "You need to fork this repository to propose changes"; an owner
  before him couldn't fork at all). **Open GitHub** now opens the library's
  **Share a pattern** issue form with the pattern filled in: anyone signed
  in to GitHub can submit it. In the library, the new **Pattern from an
  issue** workflow checks it exactly as a pattern file is checked and
  answers on the issue; the owner's `/approve` comment adds it, rebuilds
  `index.json` and closes the issue (`tools/community-library/issue_pattern.py`,
  `.github/workflows/from-issue.yml`, `.github/ISSUE_TEMPLATE/`). The
  issue's text is untrusted: it reaches Python only through an environment
  variable, is only parsed as JSON, and the only file ever written is
  `patterns/<checked name>.json`. A pattern too long for an address still
  gets the file page.
- **Video tutorial 52:** Music from this computer on a Mac, in Chrome
  (sharing a tab) and in Safari.

## 4.34.1: My pattern on the real lights

Chris, Nov 29, 11:18 to 11:23 AM: "when I start a music show from My
patterns, it shuts the lights off ... no pattern is showing."

- **Live frames while the lights were off** (the first try): the schedule
  had the lights off, and a zones or My pattern show sent its frames without
  switching them on, so nothing could show. A show now switches the lights
  on first, on its own connection, before the first frame; the app notes
  that it did, so the schedule's "off" afterward is sent, not skipped.
  Repro: `tests/repro_min_zones_lights_off.py`.
- **Too dim to see, and not dancing** (the second and third tries, lights
  on, in daylight): quiet bits were a quarter of the corrected colors
  (Christmas's green, `#00C000`, went out as `#002200`), and steady loud
  music kept the brightness near full, so at 4 to 8 pictures a second
  nothing seemed to move (a beat's flash fades in a tenth of a second,
  between two pictures). Now each beat is a full-brightness picture and it
  rests at 40% to 75% between beats, with the loudness: a pump on every
  beat. While nothing has been heard for 3 seconds (no sound reaching the
  page, a gap between songs) it shows at full brightness
  (`MusicZones.showLevel`).
- Manual: if the lights don't move with the music, the page isn't hearing
  it (the meters); which Listen to to choose on a computer with no
  microphone.
- **The log says what went out:** the first frame of each zones or My
  pattern show (its colors and the brightest channel).
- **"Changed outside" says whose word it was** (Chris's log, Nov 28 to 29:
  "before off; now on" every 12 minutes from 11 PM to 12:24 AM and 6:19 to
  6:56 AM): Trimlight's cloud's switch, and the controller's own over the
  home network, so the log shows whether the lights really came on.
- **Updates:** with Install new versions by themselves on, the note no longer
  says nothing is installed by itself.
- **Video tutorials 50 and 51:** updating on a Mac and on Windows.
- Tests: two page tests waited with a string that the page evaluates, which
  the app's Content Security Policy refuses when it has to try again (a
  failure about one run in eight); they poll instead.
- Manual: the weather looks section said the controller's Lightning and
  Snowflake "aren't used yet" (true before 4.22); it now says how to use
  them in a weather rule.

## 4.34.0: your own pattern to the music

Asked for by Chris and several users: a pattern of their own in Music from
this computer instead of the controller's music patterns. Those 18 are in
the controller's firmware; music mode only picks one by number, so they
can't be changed or added to.

- **Music › Music from this computer › The lights follow › My pattern:** any
  pattern of your own colors (Create, Teams or community; up to 30 colors),
  shown live with the zones engine (4.13: speed test, the newest frame only,
  slowing down when the controller lags, ending when it stops answering).
  Its brightness follows the music (a quarter at the quietest, full on a
  beat, in 8 steps); **On each beat** it steps along the roofline by its
  shortest color block, or stays put. The pattern and On each beat can be
  changed during a show.
- `static/musiczones.js`: `patternFrame` (the pattern from any point along
  it: a block split in two when it starts partway, by whole blocks when the
  pattern already uses all 30; blocks of more than 90 bulbs split),
  `beatStep` and `level`, tested with Node.
- My pattern's frames get the color correction your patterns get (unless
  the pattern is set to exact colors), and then the music's brightness, on
  the app computer: dimming first would have made the quiet bits nearly
  dark. My zones' frames are unchanged.
- Code review (4.34): stopping a My pattern show (Stop, or closing the page)
  told the controller's music mode instead of the frames engine, so the show
  would have run on in the app computer until it timed out (20 seconds);
  `beatStep` of an empty pattern gave Infinity; the color correction above.
- Manual: the music patterns can't be changed; My pattern (section 15).
- Tests: `tests/test_mypattern434.py` (frames: as saved, brightness, stepping,
  a full pattern, long blocks and odd input; correction then brightness,
  zones unchanged, checked; in the browser with a fake microphone: choose,
  speed test, frames reach the controller, it steps on beats, Stop ends it
  in the app).

## 4.33.1: lights off tells the cloud too

Chris's log, Nov 28 (still on 4.28.2): after a Quit at 11:53 PM and a
restart at 11:57, the lights came back on at 12:00, 12:12, 12:18 and 12:30
AM, and the new log line said "Trimlight's cloud reported: before off; now
on". 4.29.1 tells the cloud the switch while it still has Timer mode; in this
cycle it also had a plain "on".

- Turning the lights off over the home network now also tells Trimlight's
  cloud when it still has them on or in Timer mode (the switch only, never a
  pattern or a timer). An "off" can't race a pattern sent over the home
  network; an "on" the cloud hasn't heard of is still left alone, as before.
- Tests: `tests/test_timerloop4291.py` (off tells a cloud that still has
  them on) and `tests/repro_min_cloud_on_loop.py` (prints BUG, OK with
  --fixed).

## 4.33.0: colors from a photo

Asked for: pick colors from a photo, a sunset, a team jersey or your front
door, and get 2 to 8 main colors as a pattern (one of the features other
lighting apps have).

- **Patterns › Create › From a photo…** with the number of **colors** (2 to
  8): the photo is drawn small on a canvas in the browser and its main colors
  become the pattern's colors, the most used first, each covering bulbs by
  its share of the photo (2 to 10), named after the file. Adjust, try, save.
- `static/palette.js` (tested with Node): k-means on up to 6000 sampled
  pixels, seeded the same way every time (the same photo, the same colors);
  nearly black and see-through pixels left out; groups that look alike
  merged with their shares added (a jersey's green in light and shadow is
  one green); colors kept as in the photo.
- The photo never leaves the device: nothing is uploaded or kept.
- Code review (4.33): a big photo gives at most 6000 samples (rounding let
  a few more through); colors aren't pushed to full strength (a dark team
  green had turned bright cyan); merged colors keep their share; files over
  40 MB, unreadable files and all-dark photos each say so.
- Tests: `tests/test_photo433.py` (a sunset, a jersey in light and shadow,
  how many, nothing to find, the pattern, big pictures; in the real page:
  choose a photo, three colors, named after it, nothing sent).

## 4.32.0: team patterns

Asked for: a ready-made pattern for every pro team, two per team (one of the
features other lighting apps have).

- **Patterns › Teams:** every team in the leagues game day follows (NFL,
  NBA, MLB, NHL, WNBA, and NCAA football, basketball and hockey), from
  ESPN's team list (kept a day, as for the game-day team picker), each with
  two patterns in its own colors: **colors** (standing still) and **chase**.
  **Try** shows one for 15 minutes; **Add both to my patterns** saves them
  in the **Teams** folder. Search by name; 60 at a time.
- `static/teams.js` (tested with Node): the colors for the lights, upper
  case, without black or near-black (a dark gap on the lights) or two
  colors alike, with white added to a team left with one, three at most;
  and the two patterns, with the same key game day uses for a team's colors,
  so a team is never added twice.
- Code review (4.32): "too dark" goes by a bulb's strongest channel, not
  how bright a color looks (pure blue, Trimlight's #0000FF, was dropped);
  adding never replaces a pattern you have; Viewers see no buttons; a slow
  list can't draw into another tab.
- Tests: `tests/test_teams432.py` (colors, the two patterns, each a valid
  pattern; in the real page: the league list, finding, trying, adding,
  no black).

## 4.31.0: calendar-driven lights

Asked for: an event in a shared Google or iCloud calendar sets a look, so
birthdays, parties and team nights need no trip into the app (a feature none
of the other lighting apps has).

- **Schedule › Calendar** (Administrators set it up; everyone sees it): the
  calendar's private iCal address (webcal:// works), the word event titles
  start with (Lights), and the hours for all-day events (sunset to 23:00).
  An event titled "Lights: Eagles colors" shows that pattern for its hours,
  on its date; an all-day one, on each of its days. The next two weeks are
  listed, each with the pattern it names or "No pattern named …".
- `eaveluxos/calfeed.py`: reads the calendar every 15 minutes on the app
  computer, standard library only: folded lines, escaped text, dates and
  date-times (UTC, floating, TZID, Outlook's Windows zone names), alarms
  ignored, repeats (daily, weekly with days, monthly by day, yearly;
  INTERVAL, COUNT, UNTIL, EXDATE) and single changed or canceled
  occurrences. What it can't read is skipped, never guessed. An event's
  lights last 20 hours at most (the schedule's longest window).
- Calendar events are rules at priority 230: above birthdays (220) and
  holidays (210), below game days (250). They show in Coming up.
- Privacy and safety: only events titled with the word are kept
  (calendar.json: title, date and times); the address is a secret
  (encrypted, in encrypted backups, never in settings, exports or the log;
  Administrators see a hint, others nothing), set only by an Administrator
  (the password again from a phone; never an API token), https only, at
  most 4 MB in 20 seconds, and never an address on this computer or the
  home network (redirects, as iCloud uses, are checked the same way). A
  calendar that can't be read keeps the events already read.
- Code review (4.31): a repeat that began years ago (daily since 2015) is
  found (the repeats used to be walked from the first one, 2000 at most); an
  event with a date-time start and a date end is skipped instead of
  stopping the read.
- Tests: `tests/test_calendar431.py` (reading: UTC, TZID, floating and
  Outlook zones; only titled events; folded, escaped and alarms; all-day and
  several days; repeats; changed and canceled occurrences; what isn't read;
  20 hours at most; the address; the reader keeping events when the
  calendar is down; a damaged file; the server: set, read and the rule on
  its date, checks before saving, removing the address, who may; the
  Schedule tab panel in a browser; the review fixes) and
  `tests/repro_min_old_repeat.py`.

## 4.30.0: video tutorials and What's new

Asked for: a What's new screen after an update, with the tutorials (one of
the features other lighting apps have), now that there's a one-minute video
for every feature.

- **Video tutorials** (`static/tutorials.js`): the 50 videos, in the order of
  the EaveLuxOS playlist on YouTube (00 to 49), grouped by tab, with **Find a
  video** and **All on YouTube**. From **▶ Video tutorials** in the Manual,
  and the search box ("video"). Each opens on YouTube in a new tab by its
  place in the playlist; nothing is embedded or loaded from YouTube by the
  app, so the page's security rules are unchanged. The playlist is one
  setting at the top of the file.
- **What's new:** after an update, each phone or computer shows a note under
  the header once. **What's new** lists the changes since it last looked
  (newest first), each with **▶ Watch how** when a video shows it; **Got
  it** hides it until the next update. A device opening the app for the
  first time, or after going back a version, isn't shown one. Kept in the
  browser (per device), so nothing is added to the app computer.
- Manual: how to find the videos (How to use this manual, What's new).
- Code review (4.30): versions compare as numbers (4.9 before 4.10); a
  browser without storage simply never shows the note; every text and link
  in the note is escaped; the list of changes must include this version
  (a test checks it at every release).
- Tests: `tests/test_tutorials430.py` (the list and links, version order,
  what's new since, finding a video; in the real pages: a new device isn't
  told, an updated one once with Watch how, the tutorials page and the
  search box); `tests/test_search421.py` also checks the views in
  `tutorials.js`.

## 4.29.1: no lights on late at night after a Quit

Chris's log, Nov 27: lights off at 11 PM, then "Trimlight was changed outside
this app" at 11:11, 11:17, 11:23, 11:30 and 11:36 PM, and the lights came on
by themselves twice more (he pressed Run the schedule at 11:39 and 11:51).
The same on Nov 24 after 12:41 AM and Nov 26 after 11:26 PM: each time after
EaveLuxOS had been quit and had handed the lights to the controller's own
timers.

- **Why:** the hand-over puts the controller in Timer mode, and Trimlight's
  cloud has that. When EaveLuxOS takes the lights back over the home
  network, the cloud never hears of it and keeps Timer mode, and its reads
  every few minutes (which also set the controller's clock) put the
  controller back into Timer mode, where its own timers or calendar turned
  the lights on. EaveLuxOS turned them off again each time, and the cloud
  put them back.
- **Fix:** while the cloud still has Timer mode, switching the lights over
  the home network tells the cloud the switch too: on or off only, never a
  pattern or a timer. An on or off the cloud hasn't heard of otherwise is
  normal and left alone, as before; a cloud that can't be reached doesn't
  stop the lights.
- **The log** now says, when the lights are put back, what the cloud and the
  controller itself (over the home network) each reported, and when the
  cloud was told the switch.
- Tests: `tests/test_timerloop4291.py` and `tests/repro_min_timer_loop.py`
  (prints BUG, OK with --fixed).
- `tests/test_share421.py`: the browser test went on to Setup › App right
  after the "Added" message, before the app itself had gone on to Alerts;
  under load it sometimes ended on Alerts. It now waits for Alerts first.

## 4.29.0: invite links

Asked for: invite a family member with a link instead of creating their
account yourself (one of the features other lighting apps have).

- **Setup › Accounts & access › Accounts › Invite someone** (Administrators):
  who it's for (optional), what they can do (Viewer or Editor) and how long
  the link works (1, 2 or 7 days). The link is shown once, with a Copy button
  and a QR code: one for at home and, with Away from home set up, one for
  anywhere (Tailscale). **Waiting** lists the links not used yet, with
  **Cancel**.
- Opening the link shows who it's for and what they'll be able to do; they
  choose their own user name and password and are signed in. The
  Administrator never knows their password.
- A link works once (also when two people open it at the same moment), runs
  out, can be canceled, and stops working if the Administrator who made it
  is removed, disabled or no longer an Administrator, or when accounts are
  put back from an encrypted backup. An Administrator is never made from a
  link. At most 20 wait at a time.
- The invite is after "#" in the link, so it never reaches a server log or
  another site; only its hash is kept. A wrong or used link counts as a
  failed sign-in (10 in 10 minutes from one address, then a wait). Making a
  link from a phone asks for the password again; API tokens can't make one.
  The audit log lists who made each link and who joined with one.
- Code review (4.29): invites only once an Administrator account exists (from
  setup, a link would have made a Viewer the first and only account); when
  no home-network address is found, the link uses the address the page is
  on; restoring accounts from a backup ends the links made before.
- Tests: `tests/test_invites429.py` (the whole way, in the real pages too;
  hash only; checked choices; role from the link; taken names; cancel and
  expiry; links dying with their Administrator; admins only, never a
  token; the password again from a phone; failed tries; odd requests; the
  limit; one account when four open a link at once; the review fixes) and
  `tests/repro_min_invite_without_admin.py`.

## 4.28.2: no needless re-sends after a change

Chris's log, Nov 27: lights on at 4:48 PM, then "Trimlight was changed outside
this app (power blip or the Trimlight app). Restoring it." at 4:54, 5:20,
5:27 and 5:46 PM, each about 6 minutes 40 seconds after the app had sent
something; also 6:07 and 11:01 AM, and three times on Nov 26 between 11:29
and 11:47 PM with the lights off. No power blip: the lights were sent again
for nothing, which restarts their motion.

- **The cloud catching up isn't a change.** A pattern sent over the home
  network reaches Trimlight's cloud late, and the cloud describes it its own
  way (an id of -1, fewer details, all 30 slots with the empty ones as a
  count of 0). The 4.16.6 short-power-cut check compared that report with
  what was sent exactly, so the cloud catching up looked like a change from
  outside. Now a report that can only be the pattern sent (the same kind
  and animation, no other saved pattern) counts as caught up. Another saved
  pattern, another animation, no pattern reported at all, or another
  switch state is still put right.
- **Empty slots don't count** when two patterns are compared (also for the
  backup timer's copy).
- **While the lights are off,** only on and off are checked: the pattern
  isn't showing and is sent again when they come on.
- **When it does send them again,** the log says what the cloud reported
  before and after and what was sent, to tell a real change from another
  way of reporting.
- Tests: `tests/test_lanresend4282.py` and
  `tests/repro_min_lan_resend.py` (prints BUG on 4.28.1, OK with --fixed).
- `tests/test_show419.py`: the weather-looks test used whichever schedule
  window was open at the time it ran, and failed late at night; it uses a
  fixed evening now.

## 4.28.1: one Alerts section in the manual

Asked for: merge the three Alerts sections of the manual.

- **Manual:** sections 14 (automations and weather), 15 (security flash) and
  21 (webhooks and Home Assistant) are now one section, **14. Alerts**, in the
  order of the Alerts tab. **Phone alerts** moved there too from Setup ›
  Accounts & access, and App, where a short pointer stays. The sections after
  it are renumbered (Music shows is now 15, Update, move or uninstall is 21,
  License is 25), and every cross-reference, the Contents and the app's two
  "Manual, section ..." notes follow.
- Tests: `tests/test_manual4281.py` (one Alerts section, sections and
  Contents in order, every reference and link exists) and
  `tests/repro_min_manual_alerts_split.py` (prints BUG on 4.28.0, OK with
  --fixed on 4.28.1).

## 4.28.0: games on the calendar, game time by default

Asked for: show game-time lights and score celebrations under Coming up;
set the game times automatically (15 minutes before and after); videos.
Reported: the Mac build failed with "hdiutil: create failed - Resource busy".

- **Coming up** (Schedule): each game of a team followed with game-time
  lights or score celebrations shows with its sport and start time ("Time
  TBD" until ESPN sets it): a chip on the Month calendar, and a line in the
  day's details and in List, saying which of the two is on. The game-time
  lights' own window shows as before, now in a color none of your own rules
  use (it was Christmas orange). /api/upcoming gives "games" per day.
- **Game time by default:** a team saved without a choice (every team added
  before 4.25, like the Eagles and Flyers here) now lights from 15 minutes
  before the start to 15 minutes after the final when **Use game-time
  lights** is on, instead of all evening. **All evening** stays when chosen.
- **Adding a first team** ticked **Celebrate scores** as well as **Use
  game-time lights**: without its own switch saved, celebrations followed the
  old single switch. Now only game-time lights are turned on.
- **Mac build:** the .dmg step tries again (up to 6 times, 10 to 50 seconds
  apart, detaching a leftover volume) after GitHub's Mac machines answer
  "Resource busy". All the tests had passed; only the packing had failed.
- Two videos: gametime-lights.mp4 and celebrate-scores.mp4.
- Tests: test_gametime428.py (with browser checks), test_dmg428.py; older
  game-day tests now say "All evening" when they test it.
  tests/repro_min_gametime_default.py (prints BUG on 4.27.0, OK with
  --fixed on 4.28.0).

## 4.27.0: control from anywhere, and power-cut alerts

Asked for: control from anywhere (other systems are cloud apps), and an alert
when a controller goes offline. Reported: "ntfy never sends me anything, only
the test."

- **Away from home with Tailscale** (Setup › Accounts & access › Away from
  home): a checklist that checks itself: Tailscale installed, connected,
  pointed at EaveLuxOS with Tailscale Serve (the one command to run is shown,
  with Copy), then the phone's https://NAME.ts.net address and a QR code.
  Serve gives a real certificate, so phones install nothing extra. The app
  only reads Tailscale's status; it never changes Tailscale's settings. This
  computer's own Tailscale name is accepted as a host name; requests through
  Serve arrive with X-Forwarded-For and are treated as from away, as before.
- **"EaveLuxOS was off" alert:** on Nov 26 the app computer lost power twice
  (7:21 to 7:28 PM, and 8:41 to 10:24 PM) and nothing said so. While the
  computer is off nothing can be sent, so now, when the app runs again after
  5 minutes or more off without Quit, one alert (and a line in Activity) gives
  the times. Quit isn't reported. data/alive.json holds the last sign of life.
- **Controller offline** alerts come after 10 minutes (were 15), and a
  "back online" message follows, as before.
- **Sent lately** (Phone alerts): the last 20 messages, with a ✓ when the
  ntfy server took them or the reason it didn't, plus what to check on the
  phone. About the report: the log showed 12 "New version" alerts taken by
  ntfy.sh since Nov 17 (the last at 10:26 PM on Nov 26); nothing else was
  wrong long enough to alert. So the messages reached ntfy, and the phone
  side is what to check (the steps are on the page and in the manual).
- Review #1: Quit's "quit" mark and the minute's "still running" mark are
  written under one lock, so the second can't land after the first and make
  the next start look like a power cut. An empty Tailscale name never counts
  as an allowed host.
- test_startlink4222 polled the page while it reloaded itself, and could fail
  on "execution context was destroyed"; it now waits for the page instead.
- Tests: test_alerts427.py, test_remote427.py (with browser checks);
  tests/repro_min_power_cut_no_alert.py (prints BUG on 4.26.3, OK with
  --fixed on 4.27.0).

## 4.26.3: a cleaner manual

Reported: tables in the manual looked sloppy ("Hom e", "Patte rns"), and so
did section 4.

- **Tables** in the manual viewer break only between words. Names such as
  "Home" and file names such as `EaveLuxOS-macOS-Intel.dmg` no longer split
  mid-word.
- **Bold addresses** such as **http://localhost:8787** broke the line: the
  closing `**` went into the link, so the link pointed to the wrong place and
  the rest of the line (sometimes the next item too) turned bold. Nine places
  in the manual did this.
- **Lists:** a table inside a list item (the account roles in section 20)
  showed as raw `| Role | Can |` text, and each line of a paragraph inside a
  list item was its own paragraph (broken sentences in "Add a rule" and
  elsewhere). Both now render properly, and so do code blocks in a list.
- **Section 4, Download and start the app**, rewritten: numbered steps, one
  table for what to download and one for how to install it, the
  ThinkTankForensics.com download page beside GitHub, the download check as
  copyable commands, the Mac troubleshooting in its own part, and **Where
  your data is kept** as its own short section with a table.
- README: ThinkTankForensics.com is listed as a download page too.
- Review: tests/repro_min_bold_link.py (prints BUG on 4.26.2, OK with
  --fixed on 4.26.3).

## 4.26.2: a held-back score celebration logs the real reason

Reported: celebrations seemed not to work for the Flyers (Nov 25) or the
Eagles (Nov 26). The log showed every score was seen:

- **Flyers, Nov 25:** all three goals were held back because a **High Wind
  Warning** weather alert was showing, and weather alerts outrank score
  celebrations. But each one also logged "no celebration because the lights
  are off", which wasn't true and hid the real reason. That second line is
  gone; the log now gives only the real reason (lights off, a weather alert,
  a music show, a pause).
- **Eagles, Nov 26:** the field goal (5:49 PM) was celebrated: 20 seconds of
  Eagles colors, then back to Fall. Scores come from ESPN's scoreboard, which
  can trail a TV broadcast by up to a minute.
- Review: tests/repro_min_score_note_lights_off.py (prints BUG on 4.26.1, OK
  with --fixed on 4.26.2).

## 4.26.1: community files in the library's layout

Reported: the Fall file from Share to the community library looked different
from the patterns already in the library.

- The file now uses the library's own layout, as in `candy-cane.json`: one
  field per line, with `tags` and `pattern` each on a single line, and
  `label` first in the pattern. The contents were already the same; only the
  line breaks differed. The library's check accepted both.
- Review: tests/repro_min_share_layout.py (prints BUG on 4.26.0, OK with
  --fixed on 4.26.1).

## 4.26.0: share to the community library

Asked for: how to put a pattern in the community library, with a video to
share with owners. It meant writing a JSON file by hand and opening a pull
request on GitHub.

- **Share › Share to the community library…** on any of your color or
  built-in patterns: give it a name, your name or handle, a description and
  tags, press **Next**, then **Open GitHub**. GitHub opens with the file
  written in the library's format; **Commit changes…**, **Propose changes**
  and **Create pull request** finish it. EaveLuxOS sends nothing itself.
- The file holds only the pattern (never its folder or anything about the
  home) and is checked with the library's own rules first, so the pull
  request's check passes.
- **Download the file** instead, for a library that isn't on GitHub.
- New `POST /api/community/share` (Editors), which only builds the file.

Review (tests/repro_min_library_rejects_juggle.py is #1):

1. **The library refused the newer animations.** Since 4.23 a pattern can
   use Full strobe to Juggle (17-22), but the library's check
   (tools/community-library/build_index.py) still allowed 0-16, so sharing
   one failed. Now 0-22. Copy the updated build_index.py and README.md into
   the eaveluxos-patterns repository.

## 4.25.0: game-time lights

Asked for by an owner: the team colors only while the game is on, not all
evening. **Game-day lights** are now **Game-time lights**.

- **Lights on: During the game** (new teams): from a little before ESPN's
  start time (0 to 60 minutes; 15 to start) until a little after the final
  score (0 to 60; 15). The end comes from ESPN's live scoreboard, which now
  follows these teams during their games even without score celebrations;
  if it can't, the lights end when that sport's longest games usually would.
- **Day games** light up only once it's dark, and only while still on,
  unless **Day games too** is ticked.
- **All evening** is still a choice for each team (On and Off, as before);
  teams added before 4.25 stay on it until changed.
- The panel lists the next games with their start times. The search finds it
  as game time or game day.
- A game whose start time ESPN hasn't set yet gets no lights until it has
  one.

Review (tests/repro_min_lights_all_evening.py is #1):

1. **Team colors all evening.** An 8:20 PM kick-off on a December Sunday lit
   the house from 4:40 PM, 3 hours 40 minutes early. Game time starts 15
   minutes before.
2. A day game over before dark lights nothing, and one still on at sunset
   lights from sunset to the final score.
3. Known limit: in an MLB doubleheader the lights end with the first final.

## 4.24.1: the Mac test run

GitHub's macOS tests failed on 4.24.0 (the app itself was fine): in
test_music413's "slows down when the controller lags", the busy Mac sent
too few frames for the test controller to lag at first, so after the test's
0.6 seconds of quick answers the music-zone pace rose to 5 frames a second,
as designed, and the test checked before it came back down.

- That test now holds the speed-up off (it has its own test) and waits up
  to 30 seconds for the slow-down.

## 4.24.0: college sports and the WNBA on game day

Asked for: NCAA football, basketball and ice hockey (men's and women's) and
the WNBA, alongside the NFL, MLB, NBA and NHL.

- **Six new leagues** for game-day lights and score celebrations, on the
  same ESPN feed: WNBA, NCAA football, NCAA men's and women's basketball,
  NCAA men's and women's hockey.
- **A team picker.** Choose the league, type a few letters of the name and
  pick the team from ESPN's list; it gets a pattern in its own colors.
  Typing ESPN's code (or a college's team number) still works.
- **Colleges are saved by ESPN's team number**, since their codes can hold
  "-" or "&" (M-OH, TA&M) and aren't always unique.
- **College scoreboards** are asked for by division (ESPN lists only ranked
  games otherwise): Division I basketball; football FBS, then FCS only if
  the team wasn't found.
- What counts as a score: football as the NFL, basketball 3-pointers as the
  NBA, every hockey goal.

Review (tests/repro_min_college_by_number.py is #1):

1. **A college saved by number wasn't found on the scoreboard**, which lists
   teams by their letters. The board now carries each team's number too, and
   the game is matched either way.
2. The team list is kept for a day and ESPN is asked at most once a minute
   per league if it fails; the last list is kept on an error.
3. Women's college hockey is the least covered on ESPN; if its schedule
   can't be found, the panel says so, as for any team.

## 4.23.2: the newer firmware, confirmed

The Mac owner set Snowflake on "snowflake test" (#16) and Lightning on
"lightning test" (#17) in the Trimlight app, and his new backup reads back
exactly that with 4.23.1. His firmware (1.17.79) still offers only those two
effects, so 4.23.1's guess that its 0F meant more effects was wrong: what that
byte means isn't known. The reading doesn't depend on it (only its two lowest
bits are required), so nothing changes in how the app works.

- The manual and the code's notes say so, without the guess.
- His backup is now one of the tests.

## 4.23.1: Lightning and Snowflake on newer controller firmware

From the Mac owner's backup (Nov 24, 7:25 AM; controller firmware 1.17.79):
his controller sends 0F before its effects lists where Chris's sends 03.
Both lists were there (empty), but 4.22 required exactly 03, so the Effect
choice was hidden and Local mode said the lists weren't laid out as seen.

Review (tests/repro_min_newer_firmware_offered.py is #1):

1. **That byte lists the effects the controller offers**, one bit each, it
   seems: 03 is two (Lightning and Snowflake), 0F four. Any value that
   includes Lightning and Snowflake is now read, and a pair may use any kind
   the controller offers.
2. **Effects this app doesn't know yet are kept.** They show as "Another
   effect (set in the Trimlight app)" in Local mode and as a ✨ Effect badge
   on Patterns, and a change to another pattern's effect leaves them as they
   are. Choosing Lightning, Snowflake or None for that pattern replaces it.
3. Everything else stays strict: the clock, the 00 after the lists, numbers
   1-60, exactly one way to read it.

## 4.23.0: all 23 Trimlight animations

From Chris's patterns A1-A8, backup and capture (Nov 24, 2026), each
animation's number on the controller, confirmed both ways (the saved
pattern and the Trimlight app's preview):

| Trimlight app | Number | Before 4.23 |
|---|---|---|
| Twinkle fade | 5 | "Stars" |
| Fade | 6 | "Breath" |
| Full strobe | 17 | missing |
| Twinkle | 18 | missing |
| Firework | 19 | missing |
| Inside out | 20 | missing |
| Dissolve | 21 | missing |
| Juggle | 22 | missing |

- **Create, Studio, Combine and words** offer all 23, named and ordered as
  in the Trimlight Edge app. Old names (Stars, Breath) in saved Studio looks,
  share codes and words still work.
- **Previews** draw the six new ones (close approximations).
- **Over the home network** they're sent as they are. **Trimlight's cloud**
  documents 0-16 only, so the cloud is never sent 17-22: a pattern shown
  through the cloud (when the home network can't be used) uses the closest
  older animation until it can (Full strobe as Strobe, Twinkle and Firework
  as Twinkle fade, Inside out as Chase middle to out, Dissolve as Solid
  fade, Juggle as Chase forward).
- Words: "fireworks", "juggle" and "dissolve" pick those animations.

Review (tests/repro_min_new_animation_clamped.py is #1):

1. **Copies were clamped to Solid fade.** Patterns › In the Trimlight app ›
   Add to my patterns on *A8 Juggle* (22) gave a copy with animation 16, Solid
   fade, because the app knew 0-16. Now the copy keeps its number. A number
   beyond those known is kept as the saved pattern itself, shown by its
   number and never changed.
2. Create says when an animation is one of the newer ones and what happens
   through the cloud.
3. The manual has a table of all 23 (section 11, Animations).

## 4.22.7: the Windows test run

GitHub's Windows tests failed on 4.22.6 (the app itself was fine): the
4.22.5 repro script printed a lightning-bolt sign, which Windows' console
(cp1252) can't print, so the script stopped and printed nothing.

- The repro scripts print plain ASCII.
- A new test runs every standalone repro (tests/repro_min_*.py, both ways)
  with an ASCII-only console, so this is caught on Linux before a release.

## 4.22.6: when Lightning and Snowflake can't be read, say why

Reported from a Mac (Apple silicon, macOS 27.2.1): Setup › Local mode showed
each pattern with only **Delete**, no Effect choice. This app reads the
effects from the end of the controller's answer, and only when it's laid out
exactly as seen on a real controller (Chris's, every backup from Nov 16 to 23,
with and without effects, reads correctly). That owner's controller answers
differently, and the app left the choice out without a word.

Review (tests/repro_min_fx_hidden_silently.py is #1):

1. **Hidden without a reason.** Local mode now says **Lightning and
   Snowflake aren't available for this controller yet**, why (for example,
   "no clock at the end (the controller's time may not be set)"), and that
   nothing is shown or sent.
2. **Copy details.** The last 48 bytes of the controller's answer (its daily
   timers, effects lists and clock; no pattern names), with the version, to
   send so that layout can be added. The same line goes in the log, once per
   controller each time the app runs.
3. Still nothing is guessed or written to a controller the app can't read.

## 4.22.5: Lightning and Snowflake badges

Asked for: show a pattern's Lightning or Snowflake on Patterns › In the
Trimlight app and on My patterns.

- **In the Trimlight app:** each saved pattern with an effect shows a
  **⚡ Lightning** or **❄️ Snowflake** badge. When the list comes from
  Trimlight's cloud instead (the home network didn't answer, or for Editors
  and Viewers), the badges come from the last home-network read, by number.
- **My patterns:** the same badge on each of your patterns that the
  controller shows by a saved pattern's number, so the effect plays with it:
  a pattern added from the Trimlight app and left as it was, or one that uses
  a saved pattern by name. It's worked out the same way the app chooses what
  to show (the same name first among look-alikes, 4.22.3), so a badge means
  the effect really plays. Changed copies, shown live, get none.
- New read-only `GET /api/patterns/fx`, for anyone signed in. It uses the
  last read of the controller (at most 5 seconds old) and changes nothing.

Review (tests/repro_min_card_hides_effect.py is #1):

1. **The effect was read but dropped.** Since 4.22 the home-network read
   of the controller included each pattern's effect, but the card was built
   without it, so *Test Lightning* showed as plain "Custom · Static".
2. A badge's tip says when the effect plays only over the home network
   (Local mode's sending switched off).
3. Badges load after the page, so the list never waits for the controller.

## 4.22.4: the Effect choice is back

Reported: Lightning and Snowflake didn't show in Setup › Local mode.

Review (tests/repro_min_effects_lists_disagree.py is #1):

1. **The Effect choice was hidden on Chris's controller.** The controller
   keeps two effects lists. While the Trimlight app set Lightning and
   Snowflake, the first always repeated the second's Lightning numbers, and
   4.22 required that before showing the choice. After the test patterns
   were deleted (Nov 23, 11:35 PM), the first list still named #20 and the
   second didn't, so the app refused to read them and hid the choice. The
   lists are now read for what they are, without requiring them to agree.
2. **Deleting a pattern takes its effect off first.** 4.22.0 took it off
   after the delete; the controller then kept the number in its first list.
   Now the effect is removed while the pattern is still there, checked, and
   only then is the pattern deleted. If taking the effect off doesn't work,
   nothing is deleted.
3. **Leftovers.** Your controller still lists #20 (Lightning) and #21
   (Snowflake) for patterns that are gone. Local mode now says so, and new
   patterns are saved under other numbers first so they don't pick the
   effect up. Putting a pattern back from a backup still uses its old number.
4. The stricter checks stay: a valid clock after the lists, the 03 before
   them, kinds 0 or 1, numbers 1 to 60, and exactly one way to read it.

## 4.22.3: the manual, refreshed

**The manual**
- **What's new** at the top: every feature from 4.18 to 4.22, each linked
  to its section.
- **Where things are** brought up to date for all seven tabs (it described
  version 4.0), and a sentence that read "the backup timer is now the backup
  timer" now says it was called the safety net.
- **Lightning and Snowflake** have their own section under Patterns: what
  each does, how to add one, when it plays on the lights, and tips. Local
  mode links to it.
- The **Contents** lists the main new sections under their chapters, and
  shows in two columns on a wide screen.
- **Tip**, **Note** and **Important** boxes, in color in the app and on
  GitHub (GitHub's own `> [!TIP]` boxes, now shown the same way in the
  app's manual).
- Headings ending in a version, like *Studio (4.20)*, show it as a small tag.
- Home: On and Off were described as grayed out; since 4.21.1 the matching
  one is dimmed but still works.
- Search features finds **Lightning and Snowflake**.

Review (tests/repro_min_same_look_wrong_effect.py is #1):

1. **The wrong one of two look-alike patterns.** Found while writing the
   manual. EaveLuxOS shows its own copy of a controller pattern by that
   pattern's number. Two saved patterns can now look exactly alike and still
   differ on the house (one with Lightning), and the app always showed the
   lower number: a copy of *Test w/o lightning* (#22) showed *Test
   Lightning* (#20), with Lightning. Now the one with the same name wins;
   otherwise the one without an effect; otherwise the lowest number.

## 4.22.2: Start EaveLuxOS from its icon

Reported on Windows: after Quit, the EaveLuxOS icon on the desktop (the
browser's installed app, from **Open in app**) only said "Can't reach
EaveLuxOS", and starting again meant finding the program or downloading it
again.

Review (tests/repro_min_icon_cant_start.py is #1):

1. **Nothing on that page could start the program.** A web page can't start
   a program, but it can open a link this computer knows. Each time
   EaveLuxOS starts it now registers `eaveluxos://start` for this user (no
   administrator rights): Windows in the user's registry, Linux with a
   hidden .desktop entry, and the Mac app carries it in its Info.plist. The
   **Can't reach EaveLuxOS** page on the app computer, and the page shown
   after **Quit**, have a **Start EaveLuxOS** button; the browser asks first.
2. The link never passes anything to the program (no `%1`), so a web page can
   at most start EaveLuxOS.
3. Those pages show where the program is, in case the button does nothing,
   and open the app by themselves once the program answers. After Quit they
   wait until it has really stopped first.
4. The offline page phones see has the link too, for the app computer.
5. The registration follows the program: a copy moved elsewhere takes it
   over the next time it starts. Nothing is written when it's already right.
6. The log now names the version each time the program starts ("EaveLuxOS
   4.22.2 is running"). From the log alone it wasn't possible to tell which
   version ran after an update that was interrupted by Quit.

## 4.22.1: a Mac app that didn't come back after a restart

Reported from an Intel Mac: after a shutdown the app didn't start again and
nothing could reach it. Both Mac downloads (Apple silicon and Intel) had
the same problem.

Review (tests/repro_min_mac_translocated.py is #1):

1. **Start automatically saved a place that disappears.** A Mac app opened
   where it was downloaded runs from a temporary copy macOS makes ("App
   Translocation"); one opened straight from the .dmg runs from the disk
   image. Start automatically saved that place, so after a restart launchd
   tried to start a copy that no longer existed. Now it refuses there and
   says to move the app into Applications.
2. Home shows the same warning when the app runs from such a place, and
   **Setup › App** shows it under Start automatically.
3. A start-at-login entry pointing at a copy that's gone is flagged, and is
   switched over to this copy when it's opened from Applications (never
   toward another temporary copy).
4. Setup › App says that on a Mac it starts at login (a Mac waiting at the
   login screen, as with FileVault, starts it once someone logs in).
5. The manual: install steps, section 7 and the troubleshooting table.
6. **The manual page could freeze.** Found while writing this: a line
   starting with `|` that isn't part of a table (say, a table split by a
   note) made the manual viewer loop forever, freezing that browser tab.
   Such a line is now shown as text. (The manual never had one; the test
   caught it before release.)

## 4.22.0: Lightning and Snowflake

From Chris's backups A to D and the phone capture of Nov 23, 2026: the
Trimlight Edge app's Pattern Library sets Lightning and Snowflake with one
request (sub 0x1b) carrying the whole list of (effect, pattern number)
pairs, and the controller reports the same list at the end of its state.

- **New: Setup › Local mode › Effect** on each saved pattern: None,
  Lightning or Snowflake. Backed up first, sent over the home network,
  read back and checked, like every other change on that page. It plays
  whenever the pattern is shown by number, from this app, the Trimlight
  app or the controller's timers.
- Nothing is guessed: if the controller's list isn't laid out exactly as
  seen (a valid clock after it, and its Lightning list agreeing with the
  pairs), the choice isn't shown and nothing is sent.
- Firework isn't offered; it wasn't in the capture.

Review (tests/repro_min_effect_outlives_pattern.py is #1):

1. **A deleted pattern's effect stayed behind.** The list is kept by
   pattern number, so the next pattern saved under that number would
   have flashed or snowed. Deleting a pattern now also takes its entry
   off the list (only if the controller still lists it), checked by
   reading back; a failure there is logged and doesn't undo the delete.
2. Entries left on numbers with no pattern are tidied the next time an
   effect is chosen.
3. Choosing what's already set sends nothing.
4. A write the controller ignores is caught by the read-back and reported.
5. Usability: the choice is a small select beside Delete, disabled while
   it's sent, and goes back to what it was if the send fails; it fits a
   phone without sideways scrolling.

## 4.21.3: a music-zones frame sent twice on a slow computer

GitHub's Mac run of 4.21.2 failed one test (Music zones: "the same frame
is sent once"; it sent it twice). Two causes, both fixed:

- **The app:** while a music-zones frame was being sent, the same frame fed
  again was queued and sent a second time, because the frame was marked as
  the last one sent only after the send finished. On a slow computer (or
  Wi-Fi) that's a wasted frame now and then. It's marked as it's taken now.
- **The test:** it counted the frames right after the last red one was fed,
  while that red frame could still be on its way. It now waits until
  nothing more arrives before counting.

## 4.21.2: a test that depended on the time of day

Only a test changed; the app is the same as 4.21.1.

- GitHub's run of 4.21.1 failed one test on all three systems: *Try a fade*
  (tests/test_show419.py). It ran at 5:44 PM Eastern, when the test's
  schedule was already showing the very pattern the test faded to, and a
  fade to the same colors (rightly) sends nothing. Earlier in the day it
  passed. The test now sets what the lights show first, and also checks
  that trying the pattern already showing sends no fade.
- Checked: the newer test files (4.18 to 4.21.1) now pass at 6:30 AM, noon,
  5:44 PM, 7:30 PM and 11:30 PM.

## 4.21.1: the Off button always turns the lights off

Reported from an Intel Mac: "Off doesn't turn the lights off". Nothing in
the Off button's way differs by computer (no Mac, Intel or Apple-silicon
code in it; a test checks that), so these are the ways it could fail on any
computer. Each fixed; the first has a 20-line standalone repro,
tests/repro_min_off_greyed.py, and the rest tests against the real code
(tests/test_off4211.py).

1. **Off was greyed out whenever EaveLuxOS itself wanted the lights off**,
   so lights turned on outside it (the Trimlight app, the controller's own
   timer, power coming back in Timer mode, as on Nov 21 at 4:53 PM) couldn't
   be turned off with it. On and Off now always work; the one matching what
   the app wants is only dimmed (and marked for screen readers).
2. A pattern or On chosen by hand sent only the pattern when the app
   believed the lights were already on, so lights turned off outside it
   stayed off. A choice by hand now always sends the on/off too.
3. Off during a flash (the security flash, a score celebration, an
   automation's flash) waited for the flash to end, up to 10 minutes. Off
   now ends it at once.
4. Off pressed twice within the same second (because the first didn't seem
   to work) wasn't sent the second time. A choice by hand is always sent.

## 4.21.0: sharing and energy

- **Sharing shows and automations** (marketplace.py): share codes carry a
  Studio show (opened in the other person's Studio) or an automation
  template with its patterns (nothing about your home; added turned off).
  **Share** in Studio and next to each automation; **Open a share code**
  in Studio and under Automations too.
- **The community library** lists Studio shows and automations as well as
  patterns, with a filter (Everything, Patterns, Studio shows,
  Automations); each is checked like a pasted code.
- **Sports extras:** lights for a win (a pattern for 15 minutes to 4 hours
  after a game the team wins, without score celebrations if you like), and
  each team's own celebration length.
- **Controllers started together:** **Start them together** on Home
  restarts every controller's pattern at the same moment over the home
  network, so moving patterns line up.
- **Energy estimates** (energy.py, Lights usage): now, the next 30 nights
  (hours, kWh, dollars) and your brightest patterns, from the patterns'
  colors and brightness, your number of bulbs and the watts of one bulb.

Code review (each fixed; the first has a 20-line standalone repro,
tests/repro_min_win_skipped.py, and a test against the real code):

1. When the winning goal's own celebration was still flashing at the final
   horn (an empty-net goal), the win lights were skipped as "something more
   important is showing", though a flash goes back to what's chosen under
   it. A score or automation flash now lets the win lights follow it; a
   weather warning, a music show, a pause or the security flash still
   doesn't.
2. Saving the cost estimate under Lights usage replaced the whole usage
   setting, which would have dropped the new number of bulbs and watts per
   bulb; it keeps them now.
3. **Make it an automation** used the length for every team, not the
   team's own.
4. A community item whose file holds a different kind than its entry says
   (a "show" whose code is an automation) is refused.

## 4.20.0: Studio, the advanced effect editor

- **Patterns › Studio** (studio.py, studio.js): shows built from keyframes
  on a timeline, each look for its minutes, with fades between them.
- **Layers and gradients:** a base of one color or a gradient through up to
  6 colors (optionally there and back), and up to 4 layers on top (accents
  every N bulbs, bands), with motion, speed and brightness. Composed into
  what the controller plays: at most 30 colors, each over 1 to 90 bulbs (a
  long gradient's in-between shades merged, layers kept).
- **A stronger designer in words:** a whole show from one description
  ("warm white for 30 minutes, then fade to candy cane, then deep blue"),
  laid out as keyframes with their minutes and the fade.
- **Play, then approve:** plays the show on the lights (quickly, with its
  fades), showing which look is on; approved, the looks become your
  patterns and a rule plays them in turn each night (fades turned on if
  they were off).

Code review (each fixed; the first has a standalone repro,
tests/repro_min_show_overrides_press.py, and a test against the real code):

1. A button pressed during the fade between two looks of a playing show was
   overridden a moment later by the next look. The show now ends there, and
   the button's choice stays.
2. The timeline's bar used a class name another screen already used, which
   changed that screen's layout and hid the bar; renamed.
3. On a phone, a keyframe's long color strip pushed the page wider than the
   screen; it now stays inside its card.

Usability:

- Which look is playing ("Look 2 of 3"), next to Play.
- **Copy** a keyframe, to make a variation of it.

## 4.19.0: show and effects

- **Fades between patterns** (Schedule): 2 to 8 seconds, when the schedule
  changes the pattern, and in and out when it turns the lights on and off.
  Over the home network, as still frames from the old colors to the new
  (transitions.py); only this app's own patterns; never the cloud, never
  saved on the controller. **Try it** fades to a pattern now.
- **The weather on the lights** (Alerts › Weather): **Add the weather
  looks** adds rain, snow, thunderstorm (lightning flashes), windy and fog
  patterns with their weather rules (weatherlook.py), and **Temperature
  colors**, the temperature as a color from deep blue to red, a new one
  every 5 °F. Any weather rule can show the temperature instead of a
  pattern.
- Not yet: the controller's own Lightning, Snowflake and Firework effects,
  which wait for the pattern backups captured with and without them.

Code review (each fixed; the first has a 20-line standalone repro,
tests/repro_min_fade_blocks_press.py, and a test against the real code):

1. A fade holds the controller for its whole length, for each controller in
   turn, so a button pressed during one waited for all of it (an 8-second
   fade on three controllers: 24 seconds before **Lights off** went out). A
   press now ends the fade at the next frame.
2. With several controllers, each faded for the full length, one after
   another, so the last changed many seconds after the first. They now
   share the fade's length (at least a second each).
3. The same colors sent again (a night-curve step of a moving pattern, a
   rotation between patterns with the same colors) "faded" from a color to
   itself, stopping the pattern's motion for the fade's length. No fade
   then.

Usability:

- **Try it** on the Fades panel, so you can see a fade before choosing it.
- Weather rules that show the temperature say so in the list
  ("→ the temperature as a color").

## 4.18.3: a Mac test that waited for the wrong lookup

Only a test changed; the app is the same as 4.18.2.

- GitHub's Mac run of 4.18.2 failed one test (Phones and tablets: this
  computer's addresses). The app looks up the computer's own name in the
  background and waits a second for it. On the Mac runner a real lookup
  from an earlier test was still running (it takes many seconds there), so
  the test waited for that one instead of starting its own with the
  pretend answer. The test now starts its own lookup and allows a slow
  runner 10 seconds.

## 4.18.2: set up a phone, and the usability suggestions from the review

- **Set up a phone or tablet** (Setup › App › On your phone, and the phone
  bar's **How**): the app computer shows a code to scan; the phone gets one
  page, in order: trust the app's certificate (a **Download the
  certificate** button and the steps for that device, with its
  fingerprint), the home-screen icon, and who's home (who this phone is,
  **I'm home** / **I'm away**, and the Shortcuts recipe with the name
  filled in). The app finds mkcert's root certificate itself and offers it
  only if it signed the app's certificate; never its key. With HTTPS on,
  `/trust` and `/ca.crt` are the only things sent over plain http.
- **Who's home on Home**, under the state line (Editors and
  Administrators).
- **Arrive/leave settling:** after someone's change, another within 2
  minutes (0 to 30, on the Who's home panel) is noted but starts no
  automations, so a phone at the edge of the Wi-Fi doesn't repeat the
  welcome flash. Marking by hand is never ignored.
- **Birthdays & anniversaries:** up to 6 patterns in turn (with the minutes
  each, and **↑** to reorder), **Preview** on the lights, and **Today** /
  **Lights tonight** badges in the list.
- **Automations in groups** (People, Games, Weather, webhooks, Times and the
  schedule) once there are seven or more.
- tests/repro_min_cloud_catchup.py: the 4.18.1 Review #1 (the false
  "changed outside this app") as a 20-line script that runs by itself
  (`--fixed` shows the fix).

Code review (each fixed; the first has a repro script):

1. The installed app kept the answer to any page opened in it as "the app's
   page" for when the app computer can't be reached. Opening the new
   certificate download, or the manual's file, replaced it: away from home
   the app would open as a certificate or a text file. Only the app's own
   page is kept now (tests/repro_sw_keeps_download.py).
2. Home redraws every few seconds and asked who's home each time; at most
   every 20 seconds now (and at once after you mark someone).

## 4.18.1: code review of 4.18, and today's log

A full review of 4.18 (bugs, edge cases, races, and the screens as a user
sees them), plus what Chris's log for Nov 22 showed. Each fixed; the first
has a repro script.

1. **A false "changed outside this app" every evening.** The lights came on
   over the home network at 4:40 PM, and at 4:48 the app said Trimlight was
   changed outside it and sent everything again. Nothing had changed: the
   cloud doesn't hear about home-network commands, so its first report
   after one still showed the old state, and its catching up with what was
   sent counted as a change. A report that matches what this app sent is
   now never a change from outside (tests/repro_cloud_catches_up.py).
2. On the days before or after a birthday (with *days before/after*), Home
   and the morning note said "Today is Chris's birthday". They now say
   "Tonight: the lights for Chris's birthday (in 2 days)".
3. A pattern used only by a birthday, or by an automation, showed as unused
   on Patterns, and deleting it then failed with "Chris: choose 1 to 6 of
   your patterns." Both are listed under *used by* now.
4. Viewer accounts and Viewer API tokens could read who's home, which
   says when the house is empty (as private as away mode). Now Editors and
   Administrators only.
5. Two quick reports (arrive, then leave) could run their automations in
   the wrong order, each in its own request. One change and its
   automations now run at a time.
6. Marking someone home or away by hand was in the audit log without who
   or which; it now says "Marked someone home or away · person: Chris,
   state: home".
7. The iPhone recipe used **Arrive**, which runs down the street, before the
   phone is back on the home Wi-Fi, so it couldn't reach the app. It uses
   **Wi-Fi › When Joining** your network now, and the panel has a **Copy
   token** button.
8. The automation builder offered Someone/Nobody is home, and the templates
   that need people, before anyone was added, and saving then failed. They
   wait for people now (and the templates update when someone is added).
9. The template picker made the Automations panel wider than a phone; it
   has its own line.
10. Removing someone kept their last state in presence.json until the next
    arrival or departure; it's removed now.
11. "Remove O'Brien?" showed `O&#39;Brien` (escaped twice); a date's on/off
    box had no name for screen readers.

## 4.18.0: triggers and calendar

From the list: the adaptive holiday and event calendar (your own dates),
geofencing, voice assistants and motion-triggered lighting.

- **Birthdays and anniversaries** (Schedule › Special days): a name, a
  birthday, an anniversary or another date, an optional year (*turns 47*,
  *25th anniversary*), a pattern, times and up to 7 days around it. Every
  year without setting it up again, ranked 220 (above holidays, below game
  days); Home announces it that morning like a holiday; February 29 shows on
  February 28 in other years. Never in a shared or exported file.
- **Who's home** (Alerts): the people who live here, and whether each is
  home, from a phone's webhook (`POST /api/hook/presence {"person",
  "state"}`) sent by an iPhone Shortcuts automation or Home Assistant, or
  set by hand. Only home or away is kept (presence.json), no location.
  Recipes for both on the panel.
- **Automations:** new events **Someone arrives home** (anyone or one
  person, optionally only the first one back) and **Someone leaves home**
  (optionally only the last one out), and conditions **Someone is home** /
  **Nobody is home**.
- **Templates:** Motion lights, Welcome home, Motion while nobody's home,
  Doorbell, Everyone left.
- **Siri, Alexa and Google** (Alerts › Webhooks): Siri Shortcuts recipes for
  on, off, back to the schedule, the security flash and an automation by
  name; a Home Assistant `rest_command` for Alexa and Google. Motion: the
  camera and sensor recipe.
- **Pausing the schedule** now holds automations too (the reason says "the
  schedule is paused", not "a music show is on").

Code review (each fixed; the first has a repro script):

1. With two people on the list and only one phone heard from, that one
   leaving counted as "everyone has left" and **Nobody is home** was true,
   although the other may be home (an "Everyone left: lights off"
   automation would have turned the lights off on them). Now both wait
   until every person's phone has reported
   (tests/repro_everyone_left_too_soon.py).
2. "Beats a manual choice" let an automation change the lights while the
   schedule was paused.
3. The Everyone left template checked "after 11 PM" (today only), so
   leaving after midnight didn't count; it is 11 PM to sunrise now.
4. Who wins tonight listed a birthday as a holiday; it says birthday or
   anniversary.
5. The new page script reused a name another script already had (MONTHS),
   which stopped it loading; renamed, and the browser test loads every page
   script together.

Manual: installing is now download-first (section 4: the ready-made app
from GitHub's Releases page, which includes Python, with the fingerprint
check; Python only for the source code). Section 8 is now *Phones and
tablets*: finding the address, HTTPS with mkcert step by step on Windows,
Mac and Linux, and trusting the certificate and installing the app on an
iPhone, an iPad, an Android phone and an Android tablet (with the
Private Wi-Fi Address fix for a device that times out).

Tests (GitHub's Mac run of 4.17.0 failed two; the app itself was fine):

- The live-preview speed test ran each rate for 1.2 seconds, so at 6 a
  second only the last keep-alive could lag, and one late answer is
  forgiven: a slow Mac runner passed 6. Each rate now runs 2.4 seconds.
- A backup too big for an API token is refused before it's read; macOS
  reports that as a broken pipe while still sending instead of the 413.
  Both count as refused.

## 4.17.0: local-first and security

From the "more ambitious" list: authenticated access for programs,
encrypted configuration backups, an audit log, help for remote access, and
the lights running without the internet.

- **API tokens** (Setup › Accounts & access): a named token per program
  (Home Assistant, a script) with a role (Viewer, Editor, Administrator) and
  an end date, sent as `Authorization: Bearer elx_...`. Shown once and kept
  only as a SHA-256 fingerprint, revocable, with when and from where it was
  last used. Whatever its role, a token never manages accounts or tokens,
  the Trimlight connection, updates, Quit, imports or backups, and never
  sees the account's secrets.
- **Audit log** (Setup › Accounts & access): who changed what and from
  where (people, API tokens, webhooks, automations), refused attempts
  marked, a year kept, search and CSV download. Never a password, secret or
  token in it; sliders and previews aren't listed each time.
- **Encrypted backups** (Setup › App): settings, Trimlight account details,
  accounts and optionally the house photos, sealed with a passphrase
  (scrypt, AES-256-GCM; vault.py). Putting one back replaces the settings
  (the old ones stay in Version history) and keeps this app's own port.
- **No internet:** with on/off and saved patterns going over the home
  network, the lights keep running when the internet or Trimlight's cloud
  is down, also when EaveLuxOS starts during the outage (the controllers it
  listed last are kept in controllers.json). Home says so.
- **Hand over to the controller's own timers on Quit** (Setup › Local
  mode): Quit (or Ctrl+C) sends Timer mode (2, decoded Nov 21) so the
  controller's two daily timers run the lights while EaveLuxOS is stopped.
- **Away from home** (Setup › Accounts & access): use a VPN (the router's
  own, for example WireGuard on a Firewalla, or Tailscale), never a
  forwarded port; a checklist of passwords and HTTPS.
- Code review:
  1. An Administrator API token could read Accounts & access's data,
     including the webhook token and the Trimlight Client ID; tokens now get
     what an Editor sees (tests/repro_token_reads_secrets.py).
  2. Brightness and speed sliders would have filled the audit log, one
     line per move; they aren't logged.
  3. An encrypted backup with photos was bigger than any request the app
     accepts (2 MB); Administrators (signed in, not by token) can now send
     one of up to 100 MB, and photos are capped at 60 MB.
  4. "Cloud can't be reached" only for network errors, not, say, wrong
     account details.

## 4.16.6: a short power cut is noticed; pause the schedule; Timer mode

- **Fixed: a short power cut was never noticed** (Chris's test, Nov 21:
  Christmas chosen by hand, the controller unplugged from 4:46:00 to
  4:47:17). It came back in its own Timer mode, dark, and at 4:53 showed its
  own Fall; EaveLuxOS never put Christmas back. The outage fell between two
  read-backs (every 5 minutes), so the controller was never seen offline,
  and with the switch and the pattern sent over the home network the app
  ignored Trimlight's cloud report. A restarting controller reports its
  state to the cloud again, though: the app now notes that report, and when
  it changes twice in a row (checked again a minute after the first) while
  the app hasn't sent anything, it sets the lights again
  (tests/repro_short_power_cut.py). One odd report isn't enough, and the
  cloud catching up costs one extra send at most.
- **The controller's own Timer mode** (Trimlight app › Settings › Timer)
  decoded from the Nov 21 capture: the on/off command takes 0 (Off), 1
  (Manual) or 2 (Timer). A controller found in Timer mode over the home
  network now counts as "not what was sent" (before, only on and off were
  understood). The capture tool calls it "Timer mode".
- **Pause the schedule** (Schedule › Right now): stops everything automatic
  (schedule, weather rules, holidays, game days, automations) until resumed;
  the lights stay as they are. By hand and the security flash still work;
  Run the schedule resumes too. Kept out of shared settings.
- **Back up now** in Setup › Pattern backups (it was only in Local mode),
  also when there are no backups yet.
- **On the app computer itself**, the "Can't reach EaveLuxOS" page now says
  the program isn't running and how to start it, instead of the Wi-Fi
  advice meant for phones (Chris, Nov 21: the Chrome-installed app after a
  Quit).

## 4.16.5: http:// goes on to https://

- **Fixed: "localhost didn't send any data"** after turning on HTTPS
  (Chris, Nov 20, after the in-app update to 4.16.4, which itself worked).
  Starting EaveLuxOS while it was already running opened
  `http://localhost:8787`, and a plain http:// request to the HTTPS port got
  no answer at all. The app now opens its https:// address when HTTPS is
  on, and any plain http:// request (an old bookmark, a typed address) is
  sent on to the same address on https:// (a temporary redirect, so turning
  HTTPS off later doesn't leave browsers stuck). Only the address and path
  are carried over; an odd host name goes to localhost
  (tests/repro_http_to_https.py).
- **Quit is in the log** ("Quit from this computer's page: the schedule
  stops until EaveLuxOS starts again"). Before, a quit left the log quiet,
  which looked like a crash (Nov 20, 10:25 PM: the lights then stayed on
  past their 11:00 PM off time until the app was started again at 11:14,
  when it turned them off at once).
- Music and Mood follow name this computer's address with the page's own
  http:// or https://.

## 4.16.4: no false "changed outside this app" at every start; Find and match; Who wins tonight

- **Fixed: every start of the app resent the pattern** and logged
  "Trimlight's pattern was changed outside this app (power blip or the
  Trimlight app)" when it hadn't been (seen in Chris's log, Nov 20). The
  pattern had gone over the home network, which Trimlight's cloud doesn't
  hear about; after a restart the app (since 4.15) forgot that, compared the
  pattern with the cloud's, and sent it again. It now keeps which way each
  command went with the rest of what was sent
  (tests/repro_restart_resends.py).
- **Find and match** (Setup › Local mode) with one controller whose
  address was saved the original way (one address for all) offered "Use for
  Trimlight" for the address already in use; it now says it's saved. A
  controller with more patterns than are listed says "and 13 more".
- **Who wins tonight** (Schedule) no longer warns that weather rules could
  take over while weather is turned off (Alerts › Weather).
- Manual: where the HTTPS certificate goes on Windows
  (`%LOCALAPPDATA%\EaveLuxOS\tls`), and which mkcert file stays on the
  computer.

## 4.16.3: installing an update from the app on Windows works

- **Fixed: Install from Setup › App left EaveLuxOS without its page**
  (Windows; the Linux .tar.gz could do the same). The download is one file
  that unpacks itself into a temporary folder each time it starts, and
  tells the copy it runs where that is through the environment. The updater
  started the new version with that environment, so the new version used
  the old copy's folder instead of unpacking its own; when the old copy
  closed, it deleted the folder ("Failed to remove temp directory"), and the
  new version was left answering `{"error": "not found"}`. Starting
  EaveLuxOS again then only opened the broken copy. The new version is now
  started as a program of its own (tests/repro_update_borrows_files.py).
  The same went for moving the app to another port (Setup › App), since
  4.8.
- **The updater now checks the page, not just the answer:** a new version
  counts as started only when its page and script load too; otherwise the
  previous version goes back, as for one that doesn't start.
- **Updates started by 4.15.0 to 4.16.2:** each build now carries a note of
  its own version (bundle-version.txt). A copy that finds itself running
  on another version's unpacked files starts itself again, once, on its
  own, and stays until the older copy has handed over. Installing 4.16.3
  by hand is still the safest way from those versions.
- **Fixed: an install closed by hand partway through** stayed "in progress" forever and its download (about 100 MB) was never tidied up; after a few minutes it now counts as interrupted, Setup › App says so, and the download goes.
- The manual says how to recover if an earlier update left the app with no
  page.

## 4.16.2: two more timing tests for GitHub's Mac

No change to the app itself. GitHub's Mac was slower still on 4.16.1's run,
and two music tests that count frames came up short:

- **Slows down when the controller lags** now keeps feeding until the show
  has slowed (up to 12 seconds) instead of stopping at 4; the Mac had sent
  only 13 frames by then, too few to see two late answers in a row.
- **Levels keep going out** after a single feed now asks for at least 2
  frames (the Mac sent 3; the line was "more than 3").

Both were also run with the computer's processors kept busy, along with the
other music, sound and controller tests, and passed.

## 4.16.1: the tests pass on Windows and macOS too

No change to the app itself; 4.16.0 works the same. GitHub's Tests run on
Windows and macOS failed four of 4.16.0's tests, all in how the tests ran:

- **Windows:** the 4.11 weather-warning check ran its script and read the
  output as UTF-8, while Windows wrote it in its own code page; a curly
  quote couldn't be read and the test saw nothing. The review scripts now
  run through one helper (tests/reprorun.py) that has the script write UTF-8
  and reads it the same way.
- **macOS:** only 127.0.0.1 answers on a Mac, so the 4.15 and 4.16 review
  scripts that need a second controller at 127.0.0.2 couldn't start. The
  tests they come from already skip there; now the scripts do too, instead
  of failing.
- **macOS:** a timing test (music levels keep flowing while a keep-alive
  answer is late) counted 18 frames on a busy GitHub Mac against a line of
  20; when it's broken it's under 10, so the line is now 14.

## 4.16.0: calibrate the house with a camera

- **Calibrate with the camera** (House): a phone, propped up at night,
  watches while the controller shows about 16 black-and-white frames (for
  106 bulbs); each bulb's number is spelled out in binary across them, so
  the camera reads every bulb's number and place at once. Each frame is a
  short pattern the controller repeats along its lights, so it fits 30
  color blocks however many bulbs there are, and each is also shown the
  other way round, so the brightness of a bulb or the night doesn't matter.
- The result is saved as a new version of the elevation (**Calibrated**):
  the camera's photo, a line for each run of bulbs, and every bulb found
  pinned where it was seen (missed ones spread evenly between). Worked out
  in the browser; nothing is sent anywhere.
- Mirrored runs show up in both places; other controllers' lights in view,
  even moving patterns, are ignored. Needs the https:// address on a phone
  (browsers allow the camera only on secure pages).
- Review before release (code review of the new code):
  1. A preview on one controller (calibration frames, the bulb finder)
     ended with that controller back on the schedule, losing a choice made
     by hand before it. Previews now remember what they cover, and ending
     one (or its running out) puts it back; the same for previews on every
     controller (`tests/repro_preview_end.py`).
  2. A house with more than 40 runs of bulbs lost the extra runs quietly;
     the result now says how many didn't fit.

## 4.15.0: reliability

- **Who wins tonight** (Schedule): any night, for each controller, what
  shows when, what it beats and why, and what weather could take over, with
  warnings for ties (same priority, listed first wins), rules that never
  show, and the automations that night.
- **Controller health** (Setup): online and firmware; requests today, how
  many worked, typical answer time, 14 days of bars, the last problem, and
  the home-network answer time. **Check now**.
- **Smart recovery**: choices made by hand, slider levels, a security flash
  and a music show come back after the app restarts (unless the schedule
  moved on meanwhile); what was just sent isn't sent again, but checked at
  once.
- **Find and match my controllers** (Setup › Local mode): finds controllers
  on the home network (and, with **Look harder**, knocks on port 8586 across
  the app computer's own network), reads each and matches it to your
  controllers by their ports. **Use all matches**.
- **Updates that install** (Windows and the Linux .tar.gz): download, check
  the SHA-256 against the release's list, keep the version you have,
  restart as the new one, and go back by itself if it doesn't start. **Go
  back to X**, and **Install new versions by themselves, while the lights
  are off** (off unless chosen).
- Review before release (code review of the new code):
  1. A controller that lost power and came back with its lights in another
     state waited for two read-backs, five minutes apart, before the app put
     them back. It's set again as soon as it's back online, and checked every
     minute while offline (`tests/repro_power_back.py`).
  2. A finished update left its download and unpacked copy beside the
     program; they're removed now (the previous version stays).
  3. An unexpected error while preparing an update left "already being
     installed" until a restart.
  4. Setup › Local mode's buttons (Find, Save) did nothing until the
     controller had been read, and Find and match's results vanished when the
     panel redrew.

## 4.14.0: EaveLuxOS on your phone's home screen

- **Installable app** (a Progressive Web App): a maskable icon, full screen,
  and an **Install** bar in a phone's browser (Chrome's install button where
  it's offered; the steps for Safari). **Setup › App › On your phone** shows
  how and whether this phone has it.
- **Quick**, the screen the icon opens: big buttons for On, Off, Back to the
  schedule, Security flash, patterns, scenes and automations (the household
  chooses up to 12 with **Edit**; until then, favorites and scenes), and
  brightness. **Quick buttons** on Home opens it in any browser.
- **Shortcuts on the icon** (press and hold, Android): Lights on, Lights off,
  Back to the schedule, Security flash.
- **Kept on the phone** (https:// addresses and the app computer): the app's
  own files, never anything from the app computer's data, so it opens at
  once and says **Can't reach EaveLuxOS** away from home instead of a browser
  error. Each version replaces the kept files.
- Review before release (code review of the new code):
  1. A shortcut's address opened as an ordinary link (an email, another web
     page) acted at once for anyone signed in, for example turning the
     lights off. Only the installed app's own shortcuts act at once; a link
     asks first (`tests/repro_link_acts.py`).
  2. The first visit after an update could run the kept, older files with
     the new page. The app's files now come fresh from the app computer
     first, and the kept copy only when it can't be reached.
  3. **Try again** on the away-from-home screen did nothing: the page's
     security policy blocks inline handlers.

## 4.13.0: Music sync 2.0

- **The music, analyzed** (Music › Music from this computer): bass, mids
  and treble with an automatic level, beat detection and the tempo (BPM),
  50 to 60 times a second, shown as three bars, a beat dot and the BPM.
- **My zones**: each House-tab zone follows the bass, mids, treble or the
  beat, in its own color, as a **Glow** or a **Meter** (filling from its
  first bulb, or its last if the zone runs the other way), on one controller
  or several. The app draws each moment and shows it live on the controller
  over the home network (the Trimlight app's editing preview; nothing is
  saved on the controller).
- **Safeguards** for that: a **speed test** each controller must pass first
  (2 to 8 frames a second, the most a show will use); only the newest frame,
  only when it changed; a keep-alive every second, slowing down a step when
  answers come late and ending the show, with the schedule back, when the
  controller stops answering.
- **Sound delay** (latency compensation): what you hear is held back to land
  with the lights, for a browser tab's sound and for music files; a
  suggested value from the show, and a **Sync test** (clicks and white
  flashes) to set it.
- **A music file on this computer** as a source: your own MP3, WAV or M4A
  files, played in the page, one after another.
- Review before release (code review of the new code):
  1. One late keep-alive answer (a moment of busy Wi-Fi) slowed a zone show
     for the rest of the show. It now takes two in a row, and the pace that
     lagged is tried again after a quiet minute
     (`tests/repro_zone_hiccup.py`).
  2. One late answer could also fail a whole rate in the speed test.
  3. Stopping a zone show without naming its page stopped any page's show.
  4. After reconnecting during a show, frames went out before a keep-alive;
     the controller ignores requests on a new connection until one comes.

## 4.12.0: the House Mapping Studio

- **Place bulbs** (House view): drag a bulb to where it really sits on the
  photo. It's pinned there, and the bulbs between pins spread out evenly
  again along the line. Tap one to select it, nudge it with the arrow keys,
  and **Light bulb N on the house** to check it. The preview, scenes and the
  whole-house view all use the pins.
- **Line a zone up** (Zones › Edit): light it with its first bulb green and
  its last red; **First**, **Last** and **Whole zone −1 / +1** move the ends
  while the house follows; a picture shows the zone on each elevation photo.
  **Runs the other way** makes Combine patterns by zone lay that zone's
  pattern from its last bulb.
- **Whole house: every elevation at once**: every elevation side by side,
  animating one pattern, **tonight's schedule** (each controller its own;
  drag the time, Now, or Play), or **a pattern for each zone** (with
  **Make it a pattern** into Combine patterns by zone).
- **Elevations**: Front, Right side, Rear and Left side elevations by name;
  add more (several side elevations, a garage) with a kind. Each can have
  **versions** (day and night photos, before and after), each with its own
  photo, rooflines and pins, optionally started from another version's; the
  ★ one is shown in the whole house and the flat diagram.
  **Export this elevation** saves one with its photos to a file, and
  **Import an elevation** brings it back.
- **This side's lights** is now **This elevation's lights**.
- Review before release (code review of the new code):
  1. A version deleted on one device left its photo on disk when the photo
     had been uploaded from another device since the page loaded, and the
     next version with the same name showed that old photo. Deleting now
     removes every version's photo, and new versions never take the name of
     a leftover one (`tests/repro_version_photo_left.py`).
  2. A version of an elevation that isn't there was accepted, and stayed
     hidden where it couldn't be opened or deleted.
  3. The House tab said photos are never exported; an exported elevation
     does include them, and now says so (the Manual too).
  4. Lighting a zone to check it: with the finder's color set to pure red
     or green, the middle looked like an end; and a two-bulb zone had no
     ends marked.
  5. **Make it a pattern** could leave its choices for the next Combine
     patterns by zone if Create didn't open.

## 4.11.0: automations (When · If · Then)

- **Alerts › Automations**: build your own rules. **When** a team scores, a
  game starts or ends (a win, a loss or either), a weather warning starts, a
  webhook event comes, a time or sunrise/sunset (with an offset) arrives, or
  the schedule turns the lights on or off; **if** it's dark, between or
  before or after a time, on certain days or dates, the lights are on or
  off, a rule or pattern is showing, or (for games) the team is home, away,
  winning or losing; **then** flash a pattern, a color or a zone and go
  back, show a pattern for a while, turn off for a while, or play a team's
  sound, on all controllers or one.
- **Priority**, **Cooldown** and **Beats a manual choice** for each one. The
  higher priority goes first when two start together; a lower one doesn't
  cut into a higher one's flash.
- **Try it now**, **Check it now** (each condition, ✓ or ✗) and **Lately**
  (what ran or why it was skipped, also in Activity).
- Webhook events by name: `POST /api/hook/event` with `{"name": "doorbell"}`.
- **Schedule › Game-day lights › Make it an automation** turns a team's score
  celebration into an automation to add conditions to. Celebrations you
  don't convert work as before.
- The scoreboard now notices a game starting and ending, and which team is
  at home.
- Review before release (code review of the new code):
  1. During a weather warning, an automation that showed a pattern, turned
     the lights off or flashed one controller dismissed the warning, as a
     choice by hand does. The warning now stays on top and the automation
     is skipped (`tests/repro_auto_dismisses_alert.py`). A music show isn't
     interrupted either, unless **Beats a manual choice** is on.
  2. **Lately** never loaded: the server didn't send the history it read.
  3. A flash on one controller went back to the schedule afterward instead
     of to the choice it covered (one by hand, for that controller or all).
  4. An automation's own **Show** or **Turn off** counted as a choice by
     hand, so later automations were skipped as if you had set the lights.
  5. **Try it now** started the cooldown, so the real event right after was
     skipped.
  6. A webhook event before setup was a server error, and an automation that
     failed could stop the scoreboard's check; both are handled now.

## 4.10.1: an Intel Mac download

- **`EaveLuxOS-macOS-Intel.dmg`**: the app for Intel Macs, built on GitHub's
  Intel Mac next to the Apple silicon one (`EaveLuxOS-macOS.dmg`). An Intel
  Mac no longer needs Python and Terminal. **Setup › App › Updates** offers
  each Mac its own download.
- The Manual covers the Mac message "could not be executed because you do
  not have appropriate access privileges" for **Start EaveLuxOS.command**:
  `chmod +x` (once), `xattr -c` if needed, and not running it from a USB
  stick or disk image.
- **Start EaveLuxOS.command** updates pip first and installs only the
  ready-made encryption package, so an older Mac no longer stops on "Failed
  building wheel for cryptography"; if none fits, it says so and starts
  without it. The Manual has the two Terminal lines that fix it by hand.
- Review before release: the release workflow's note about how many builds
  must succeed now says five.

## 4.10.0: the House tab with two or more controllers

- **House › Controller**: with two or more controllers, choose which one the
  bulb finder, zone checks and scene previews light. Only that controller
  lights up, along its own bulbs (Front 106, Deck 96); the others keep
  showing what they were. **All controllers** works as before.
- **This side's lights** gives a side of the house to one controller;
  choosing the side then chooses its controller.
- **Zones and landmarks** saved while a controller is chosen are that
  controller's (the lists say whose). One zone name can be used once for
  each controller.
- **Combine patterns by zone** with a zone for one controller makes one
  pattern for each controller, along its own bulbs, and saves them together
  as a **Split by controller** pattern (the parts go in a **Zone parts**
  folder). **Paint by zone** lists the zones for the controller **Bulbs of**
  counts.
- A preview on one controller ends by itself after 10 minutes, like the
  finder always has.
- Review of 4.10 before release: with every controller turned Off by hand
  during a scheduled evening, the finder on one controller turned the others
  back on with the schedule (`tests/repro_finder_wakes_others.py`); the
  others now keep their Off. A scene made for one controller's bulbs no
  longer says it was made for another count.
- Not yet per controller: a weather or webhook alert set to light a zone
  lights those bulb numbers on every controller.

## 4.9.2: Color correction, Local mode and Pattern backups in their own sections

- **Setup** now has buttons for **Color correction**, **Local mode** and
  **Pattern backups** next to **Lights & controller**, instead of folded
  panels at the bottom of it. Each works as before. Local mode and Pattern
  backups are for Administrators, as they were, and their buttons show only
  for them. **Pattern backups** has a **Controller** choice with two or
  more controllers. Links elsewhere in the app, messages, the feature
  search and the Manual point to the new places; the Lights page links to
  them too.
- Review before release: an Editor or Viewer who opens one of the
  Administrator sections by its address is taken to Lights & controller.

## 4.9.1: what a user's screenshots showed, and patterns in folders

- **Slots that aren't patterns are left out.** A user's Front controller
  sent its 2 real patterns and then 54 slots numbered 0 or 255, nameless or
  with garbled names, which Setup › Local mode listed with Delete buttons.
  They're left out of the list now (it says how many), of backups and of
  matching patterns, and nothing deletes a slot that isn't numbered 1 to 60,
  even if asked directly.
- **Create › Bulbs of**: with controllers of different lengths (Front 106,
  Deck 96), choose whose bulbs the preview and Paint bulbs count. Before, it
  always counted the first controller's.
- **Patterns › My patterns**: **Order** (A to Z, the usual; newest or oldest
  first) and **Folder** on each pattern (Christmas, Fourth of July, Easter
  ...), with a button for each folder above the list. Saving a pattern again
  in Create keeps its folder.
- A test meant for Macs compared a file path the Mac way and failed on
  GitHub's Windows (4.9.0); no change to the app.
- Review of 4.9.1 before release: **No folder** didn't work in the first
  try (it used a character browsers change in a page), and a request to
  delete slot 0 or 255 is now refused before anything is sent to the
  controller.

## 4.9.0: a sound when your team scores

- **Schedule › Game-day lights**: a team with celebrations on can play a
  sound when it scores (a goal horn, a fight song) through the speakers of
  the computer EaveLuxOS runs on. Choose an MP3 or WAV file you have (up
  to 15 MB), where it starts and how long it plays (1 to 30 seconds, 20 to
  start). **Listen here** plays it in your browser, **Play on the app
  computer** through that computer's speakers. **Play the sound** turns it
  off without losing the file. The file stays in the app's data folder; the
  app comes with no team sounds.
- Plays through Windows' own media player or the Mac's `afplay`; on Linux
  with `paplay`, `aplay`, `mpg123` or `ffplay`. The part that plays is cut
  without re-encoding, so nothing else is needed.
- Review of 4.9 before release: a second score while the first sound still
  plays now plays it again (on Windows the open file couldn't be rewritten,
  and the error reached the score check); a problem with the sound never
  stops the lights celebrating; and an MP3 with large cover art is taken as
  an MP3.

## 4.8.1: a test that was too strict on Windows

- No change to the app. A test of the short pause after greeting a
  controller over the home network measured 0.297 seconds on GitHub's
  Windows for a 0.3-second pause (Windows' clock ticks about every 15 ms)
  and failed. It now allows for that.

## 4.8.0: each controller on its own

- **A schedule for each controller.** With two or more controllers, a rule
  has **Controllers**: untick the ones it isn't for (all ticked, the usual,
  means every controller). Each controller follows its own rules by the
  usual priorities, so the Deck can go off at 9:00 while the Front runs to
  11:00, or each show its own pattern at its own brightness. Rules saved
  before stay for all controllers.
- **Home's controller cards** say what each controller shows and give it
  its own **On**, **Off** and **Show a pattern…**, until its schedule
  changes (or **Back to schedule**). The top **On** and **Off** still mean
  all of them. The headline lists each controller when they differ, and
  the week and the next 24 hours name whose times they are.
- **Schedule › Coming up** has a controller choice: all controllers'
  nights together, or one controller's own month.
- **Sent safely.** Different patterns go out together the way Split by
  controller already does, and a controller whose own pattern didn't change
  is sent nothing (no restarted motion, no extra commands). A rule for one
  controller never reaches another, also in the first moments after the
  app starts (it learns which controllers there are first). On nights the
  controllers differ, the app runs them itself instead of handing the night
  to their own timers. The 5-minute check expects a controller that's off
  by its own rule to be off, so it's never "restored". The backup timer
  plans each controller's own nights (it stays paused, as since 4.3.9).
- Review of 4.8 before release: while waiting to retry after Trimlight's
  cloud failed, the app no longer asks it for the account's controllers
  every pass; a choice made on a controller the app then stopped running
  waits for it instead of changing how the others' nights are run; and a
  preview (Try, the bulb finder) leaves each controller's own choice in
  place when it ends.

### Also in 4.8.0: fixes from GitHub's first Mac test run

- **Setup, sign-in and Setup › Phones and tablets no longer wait on a slow
  name lookup.** To list this computer's home-network addresses, the app
  looks up the computer's own name. On a Mac whose name the network doesn't
  know, that can take many seconds, and these pages waited for it (on the
  test Mac, past 10 seconds). Now it waits a second at most; the address the
  computer's internet traffic leaves from is still found right away.
- **A computer with a long name gets its phone certificate** (Setup ›
  Phones and tablets › secure connection). A certificate's name holds 64
  characters; with a longer computer name, making it failed. The name is
  shortened there, and the full name is still one the certificate answers
  to.
- A music-sync timing test allows for slower computers (GitHub's Mac).
- Review of these fixes before release: only one name lookup runs at a
  time, and an answer that comes in late is used the next time instead of
  being thrown away.

## 4.7.3: review of 4.7.2

- **Keep awake, turned off and straight back on** (two quick taps, or two
  phones at once) now stays on. Before, the request being let go of could
  take the new one with it: on a Mac, which has one request for the app,
  the Mac could then sleep while Setup › App said it was being kept awake.
  Now the old request is let go of before the new one is made.
- The Mac release is built on macOS 15, the same Mac the tests run on,
  rather than whichever Mac GitHub calls "latest" at the time.

## 4.7.2: Macs stay awake, and get tested

- **Keep this computer awake while the app runs** (Setup › App) now works
  on a Mac too, on by default, the way the built-in `caffeinate -i` command
  does it: the Mac doesn't go to sleep on its own while the app runs; the
  screen can still turn off, and Sleep, the power button and closing a
  laptop's lid still work. `pmset -g assertions` lists it as *EaveLuxOS:
  following the lights' schedule*. Quitting the app lets the Mac sleep again.
- **GitHub tests on a Mac** as well as Windows and Linux (before, the Mac
  build was made but nothing tested it). On the Mac, a test also checks that
  the keep-awake request really appears and goes away.

## 4.7.1: each controller's patterns, and which one is active

- **Patterns › In the Trimlight app** has a **Controller** choice when the
  account has two or more, listing every controller, including ones this
  app doesn't run. Before, it showed only one controller's patterns.
  Administrators get the list read over the home network when the
  controller has an address there (what it holds now), with Trimlight's
  cloud as the fallback; the note says which. **Add to my patterns** names
  a second "Christmas" *Christmas (Front)*.
- **Home › Controllers** marks the controllers this app runs **Active**
  (green) and grays out the others on the account, labeled **Not run by
  this app**.
- Built-in effects saved in the Trimlight app are read as built-in effects
  over the home network. Before, a backup taken over the home network called
  them patterns of their own colors, and putting one back would have
  written a blank pattern by that name (now it's skipped by name, as from
  the cloud). Patterns of their own colors keep their gaps of bulbs left
  off.
- The controller cards under Setup › Lights & controller no longer count
  ports marked as not connected in the bulb total (a deck showed 1500
  bulbs).
- Review of the new code before release: choosing another controller while
  one is still being read works; adding the same pattern twice numbers the
  name; **Try** on a pattern known only by its name says when it can't be
  shown on the controllers this app runs; two different built-in effects are
  no longer taken for the same look.

## 4.7.0: combine patterns by zone

- **Combine patterns by zone** (Create): a different one of your patterns
  along each zone of the house, for example Christmas on the garage,
  Thanksgiving on the main roof and American Flag on the porch, as one
  pattern. Still (each zone stays in place) or moving with a motion of your
  choice; a strip shows the result, then Preview on house, Try and Save as
  for any pattern. When the zones together need more than the controller's
  30 color blocks, the busiest zone's colors are made longer until it fits,
  and the note says which zones and how much. A dimmer pattern's zone is
  darkened to keep its look (a controller has one brightness).
- Review of the new code before release: it uses the controller's own limit
  per color block (60 on some controllers, as scenes do), keeps bulbs that
  are off in a painted pattern dark, says so when the chosen zones are
  outside the lights' bulb count, notes when only some of the patterns use
  exact colors, and fits a phone screen.

## 4.6.1: the month first

- Schedule › Coming up opens as the month, and **Month** comes before
  **List** in its switch.

## 4.6.0: everything over the home network

From the Trimlight app's own traffic, captured on Nov 17, 2026:

- **Patterns of your own colors and built-in effects go over the home
  network** too (with "Send on/off and saved patterns over the home
  network" on), shown live the way the Trimlight app shows a pattern while
  you edit it. Like Trimlight's cloud preview, that isn't saved on the
  controller. Before, only patterns saved on the controller went this way;
  American Flag (brighter here than there), HALLOWEEN, Christmas and the
  rest went through the cloud. The cloud is still used when the controller
  doesn't answer, and for what wasn't seen in the capture: a built-in
  effect with a length other than 30, over 30 colors, or over 255 bulbs in
  one color.
- **Brightness and speed sliders** on Home go the same way, as the
  Trimlight app's sliders do.
- **The controller's daily timers** (its own two, the Trimlight app's) are
  shown in Local mode: on or off, times, repeat and pattern, read from the
  controller. Shown only for now; writing them waits for one more test.
- **Waits 12 seconds before reconnecting** after the controller ignores a
  read. The capture showed the Trimlight app's own read going unanswered
  ("Failed to sync" at 7:20 PM) and its next connection, 12 seconds later,
  answered at once; this app tried again after 1 second.
- Learned, not changed: opening the Trimlight app shows pattern 14 on the
  controller by itself (it did each time it connected), so the lights come
  on. This app notices a changed pattern only when it sent its own through
  the cloud; over the home network it can't tell yet, so after using the
  Trimlight app, tap Run schedule (or wait for the next scheduled change). The
  controller's own pattern rotation isn't needed: this app's rotation
  changes patterns itself, and now each change goes over the home network.
  Renaming the controller stays with Trimlight's cloud: over the home
  network the controller can't confirm it, and it dropped the connection a
  minute after a rename.

## 4.5.1: review of 4.5, the controllers' health first

Nothing in 4.5 saves or deletes anything through Trimlight's cloud, the
cause of the 12006 errors and lost patterns (the backup timer, the only
part that wrote timers there, stays paused). This review looked at
everything that talks to the controllers over the home network:

- **Far fewer reads of the controllers.** With "Send on/off and saved
  patterns over the home network" on, the 5-minute check read each
  controller every time (a full read, which also sets its clock), all
  day and night: about 288 reads a day per controller, even when Trimlight's
  cloud already agreed. On Nov 17 the controller stopped answering reads at
  2:56 AM after hours of them. Now it reads only when the cloud disagrees
  with what was sent (tests/repro_verify_reads.py: 7 reads in half an hour
  before, none now).
- **Ports never go to the wrong controller.** With two or more controllers,
  changing a controller's ports first checks that the controller at its
  address has that controller's ports (as Trimlight's cloud knows them, or
  as this app last set them). If the router gave two controllers each
  other's addresses, nothing is changed and the app says so.
- Saving a controller's address no longer says yes without checking when
  Trimlight's cloud can't be read (12006 or offline): it asks.
- "Send on/off and saved patterns over the home network" can't be turned on
  when the only address is one saved before 4.5 that isn't known to be any
  controller's (nothing would have gone over the home network).
- Search: typing a new search right after picking a result could leave the
  new results hidden (a close left over from the pick, 150 ms later). Seen
  as a test that failed only now and then.
- tests/repro_mixed_paths.py works again (it predated the pattern matching
  of 4.4.2).

## 4.5.0: each controller on its own

- **A home-network address for each controller** (Setup › Lights &
  controller › Local mode), for two, three or more. Before, there was one
  address: with two controllers, saving to the controller, Pattern backups,
  deleting, the Lights tab's ports and the home-network commands all went to
  whichever controller had that address, even with only the other one
  chosen (a user with a Deck and a Front controller saw only the Deck's
  patterns, and couldn't save anything on the Front).
  - **Find controllers** lists every controller answering on the home
    network; **Which is this?** shows one's ports and first pattern names;
    **Use for this controller** saves it.
  - Before an address is saved, the controller there is read and its ports
    compared with what Trimlight's cloud says that controller has; when
    they differ, the app asks first. One address can't be two controllers'.
  - An address saved before 4.5 counts only when the account has one
    controller (nothing changes then). With two or more, the panel asks
    which controller it is, and nothing goes to it until you say.
  - Local mode reads the controller you choose; Delete and Back up now act
    on it; Pattern backups put patterns back on the controller the backup
    came from; the designer's "Also save it on the controllers" saves on
    each controller this app runs that has an address and names any that
    don't; the Lights tab saves ports to that controller's own address.
  - Home-network commands go to each controller's own address, and each
    controller's failures, reads and reminders are its own: one not
    answering doesn't send the others to the cloud.
- **Home lists each controller** on its own card, as the Trimlight app's
  first screen does: name, online or offline, on or off, firmware, and its
  home-network address with whether it answers. The activity log is under
  **Activity**.
- The controller cards on the Lights tab spilled 3 pixels past a phone's
  screen (their Online label took another style's 10-pixel width).
- Search finds the new pieces.

## 4.4.5: house photos from any camera

- A house photo wouldn't upload for a user ("Something went wrong. Details
  are in the log."). Their camera wrote a resolution of 0/0 into the photo's
  hidden camera information (EXIF), and the image library in the Windows
  release divided by zero while turning the photo upright. The app now turns
  photos upright itself without rewriting that information (the saved photo
  doesn't keep it anyway), all eight orientations as before
  (tests/repro_photo_zero_rational.py).
- Anything else the app computer can't handle in a photo now lets the
  browser shrink it instead, as an iPhone HEIC photo already did, and the
  log says why.

## 4.4.4: keep the computer awake

- **Keep this computer awake while the app runs** (Setup › App › Start
  automatically; Windows; on by default). A sleeping computer can't follow
  the schedule: the mini PC slept on its own five times from Nov 14 to 16,
  three of them through sunrise, when 0-Security turns the lights off (Nov
  16: 5:33 to 8:03 AM). The app now asks Windows not to sleep on its own,
  the way a video player does while it plays. The screen can still turn
  off, the power button and Sleep still work, and quitting the app lets the
  computer sleep again. The log says when it's holding. Search finds it.

## 4.4.3: quieter when the controller won't answer

- On Nov 17 from 2:56 to 6:00 AM the controller answered keep-alives but no
  read, and the log got 74 warnings. Now a stretch like that gets one
  warning, a reminder each hour (with the hint about the Trimlight app), and
  "Over the home network works again" when it does. During a stretch, each
  try uses one connection instead of two. As before, commands go through
  Trimlight's cloud meanwhile (the 6:00 AM lights came on that way).
- When nothing at all comes back to a read, the app asks again on the same
  connection after 3 seconds before trying a new one (the controller often
  ignores only the first request). A plain "0 bytes came" is now an
  information line, not a warning; bytes that don't fit still warn.

## 4.4.2: your own patterns over the home network too

- When one of this app's patterns looks exactly like one saved on the
  controller (same colors and bulb counts, motion, speed and brightness), the
  app shows the saved one by its number over the home network instead of
  sending it through Trimlight's cloud. On Nov 16 that covered Fall,
  EVERYDAY, 0-Security and 9-11; American Flag differs in brightness (255
  here, 188 there) and HALLOWEEN in its motion, so they still go through the
  cloud. The controller is read first in the same connection, so a pattern
  that moved to another number is never shown by its old one; a look not on
  the controller isn't read for again for 10 minutes.
- A command over the home network that gets no answer is sent once more on a
  fresh connection before the app falls back to the cloud (the controller
  sometimes ignores the first request: "0 bytes came").

## 4.4.1: review of 4.4

- Each command that goes over the home network is now in the log ("Over the
  home network: lights off."), so you can see it working; before, only a
  failure was.
- With "Send on/off and saved patterns over the home network" on, a rule
  showing a pattern of its own colors turned the lights on over the home
  network but sent the pattern through the cloud, and the app then went back
  to trusting the cloud's on/off. The cloud doesn't hear about changes made
  over the home network, so every check saw "off", warned "changed outside
  this app" and sent everything again. On/off and the pattern are now
  tracked separately, each checked where it was sent
  (tests/repro_mixed_paths.py).
- Home showed the cloud's on/off for a controller switched over the home
  network; it now shows what the controller says.
- A music show from this computer that started while a command waited for
  the connection could be ended by it; the command now goes through the
  cloud instead.
- Anything unexpected going wrong over the home network now falls back to
  the cloud, instead of leaving the lights as they were.
- The checkbox sits under the controller's address and is there even when
  the controller can't be read just then (it only showed after a good read).
- The reachability check no longer counts "busy" as "answers" (a connection
  stuck waiting on a controller that's gone isn't proof); it keeps what was
  known and checks again on the next look.
- Resync with Trimlight's cloud: a second tap within 30 seconds is refused,
  and one controller's trouble doesn't skip the others.

## 4.4.0: local first

- **Send on/off and saved patterns over the home network** (Setup › Lights
  & controller › Local mode, marked *Try it*, off until you tick it): the
  schedule turns the lights on and off, and shows patterns saved on the
  controller, straight over the home network, as the Trimlight app does in
  Local mode. When the controller doesn't answer there, the app uses
  Trimlight's cloud as before for 5 minutes. Patterns of your own colors and
  the built-in effects still go through the cloud (how the controller keeps
  a live preview hasn't been seen yet), Timer mode always does, and nothing
  goes this way during a music show from this computer or a local-mode job.
  A controller set this way is checked with the controller itself, not the
  cloud's copy, which may lag behind.
  After each command the app waits for one answered keep-alive before
  hanging up, so the controller has taken it in.
- **Resync with Trimlight's cloud** (Setup › Lights & controller): asks the
  controller to send the cloud a fresh copy of its data and reads it back,
  what the Trimlight app's sync did. It changes nothing on the controller.
  The "can't read its copy of this controller" (12006) message and the
  backup timer's point to it instead of the Trimlight app, and say not to
  unplug the controller meanwhile.
- After greeting the controller, the app waits half a second before asking
  anything, as the Trimlight app does (asked at once, the controller often
  ignored the first read: "0 bytes came").
- The background check that the controller answers on the home network now
  waits its turn for the connection like everything else (one may have
  dropped a show on Nov 16 at 5:45 PM).
- Search finds both.

## 4.3.13: an answer that says it's longer than it is

- **Fixed:** on Nov 16 at 4:43 PM Pattern backups kept saying "Couldn't read
  the controller: The controller didn't answer", with no warning in the log
  and nothing saved. The likely cause: the controller's answer said it was
  longer than what it sent (the same kind of mismatch as at 3:13 PM, the
  other way round), so the app waited for bytes that never came. When a read
  times out, the app now looks for an answer whose own check fits the bytes
  that did come and reads that; otherwise it logs how much came and saves it
  (lan-unread-*.bin) for a look.
- The message no longer has two periods ("answer..").

## 4.3.12: a controller that goes quiet while storing

- **Fixed:** on Nov 16 at 4:06 PM putting back "American Flag" stopped with
  "the connection failed: The controller didn't answer". Right after taking a
  pattern, the controller can stop answering on that connection for a while.
  Local mode now asks again on a fresh connection after a pause (before and
  after a change), waits longer for a change to show (up to 7 seconds), and
  only then decides; a pattern found already saved isn't sent twice. If it
  still doesn't answer, it stops as before and says to close the Trimlight
  Edge app.

## 4.3.11: the Windows test

- **Fixed:** GitHub's Windows test of 4.3.10 failed ("4 != 5"): Windows'
  clock gave two saved unreadable messages the same microsecond, so one
  overwrote the other. Names are now numbered within the second and never
  reused (as controller backups already were), and a test freezes the clock
  to check it.

## 4.3.10: reading a controller whose own data is off

- **Fixed:** on Nov 16 at 3:13 PM the controller answered a read with 1,940
  bytes whose length field said 1,855 (58 bytes short), so the check failed
  and local mode reported "The controller didn't answer". The same afternoon
  Trimlight's cloud couldn't parse the controller's data (12006: "unable to
  identify effect boundary"). The extra bytes fit the 14 calendar timers the
  backup timer wrote and then tried to take back through the cloud, which
  could no longer reach the controller. When a length doesn't match, the app
  now finds the length the controller's own check fits and reads that.
- Messages the app still can't read are saved in the data folder
  (lan-unread-*.bin, the last 5) for a look, and local backups (Back up now,
  and before every change) keep the controller's whole answer, including the
  timers this app doesn't decode yet.

## 4.3.9: backup timer paused; full review and a browser sweep

- **The backup timer is paused for everyone.** Every time Trimlight's cloud
  stopped being able to read a controller (code 12006), it came within
  minutes of the backup timer writing calendar timers through the cloud:
  Nov 13 17:22 to 17:26, Nov 15 17:52 to 17:56, Nov 16 13:46 to 13:50. Until
  that is understood it writes nothing; the panel says so, a choice to use it
  is kept for when it returns, and the hardware test skips its timer step.
- **Local mode:** a change now reads the controller once more before giving
  up ("Couldn't read the controller first ... didn't answer", Nov 16), and the
  message says to close the Trimlight Edge app if it's open: the controller
  seems to answer one connection at a time.
- **Fixed (most important): the backup timer wrote two timers on one date.**
  Trimlight's calendar won't take two timers on the same date ("The calendar
  schedules cannot be crossed", code 12000, Nov 13), and the backup timer
  already avoided the Trimlight app's own timers for that reason, but with a
  morning and an evening rule it wrote two of its own on every date. That is
  why it has never armed on a real controller: on Nov 15 and 16 all 14
  timers for 7 nights "differed" and it stopped itself. Now one timer per
  date: two stretches with the same pattern become one, otherwise the longest
  is copied and the others are listed as not copied. (Reproduced in
  `tests/repro_calendar_same_day.py`.)
- Its timers are numbered from 1, as the Trimlight app numbers its own.
- A rejected Client ID and Secret (code 10002) now says what to check,
  including this computer's date and time.
- Setup › Location & time no longer sends an empty place-name search.
- A browser sweep of every page (desktop and phone width) with every panel
  open, pressing every button and changing and restoring every checkbox and
  list, found no page errors and no layout overflow besides these.

## 4.3.8: from the first real use of local mode and the backup timer

- **Backup timer:** on Nov 16 it wrote its 14 calendar timers and stopped
  itself at once: "14 entries differed". The safety worked (it took them back
  and wrote nothing more), but every entry differing at once looks like
  Trimlight's cloud not having updated its copy yet. It now reads back again
  after 5 and then 20 seconds before calling it a mismatch, and the log says
  what an entry was written as and what came back, so a real difference can
  be found.
- **Local mode:** on Nov 15, three patterns went back in a row and the fourth
  wasn't on the controller a second later, yet putting it back again minutes
  afterward worked. A read that doesn't match yet is now repeated after a
  pause, and a change that left the controller exactly as it was is sent once
  more. Any other difference still stops.
- **Cloud reads** (the controller list, the controller's details) are tried
  once more after a network hiccup, such as "Network error calling
  /v1/oauth/resources/devices: timed out" on the Lights tab. Changes are
  never repeated.
- The backup timer's status line says "(last copied …)" next to the date, so
  an older date next to a newer message isn't confusing.

## 4.3.7: review fixes (one connection to the controller)

- **Fixed (most important):** reads and changes over the home network took
  turns on the connection, but starting **Music from this computer** didn't.
  A show started while a panel was reading opened a second connection, which
  the controller doesn't answer, so the show could fail with "didn't answer".
  A show now waits its turn too (before the app steps aside for it), and a
  read or change checks for a show once it has the connection. (Reproduced in
  `tests/repro_show_vs_read.py`.)
- **Fixed:** **Back up now** saved the most recent shared read rather than
  its own; a change elsewhere at that moment could make it fail.
- **Fixed:** a read shared between panels (5 seconds) could be of the
  previous controller right after its address was changed.
- Waiting for the connection gives up after 20 seconds (was 30), so a page
  never waits about a minute.
- **Fixed:** with only score celebrations on, a team whose pattern had been
  deleted silently never celebrated. Saving now says to choose its pattern,
  as game-day lights already did.

## 4.3.6: local mode reads reliably, and Back up now

- **Fixed:** Pattern backups could say "Couldn't read the controller: The
  controller didn't answer" while Test connection read it fine. Opening
  Setup › Lights & controller, the Local mode and Pattern backups panels read
  the controller at the same moment on two connections, and the controller
  seems to answer one at a time; a plain read also skipped the keep-alive
  that Test connection sends first. Now there is one connection to the
  controller at a time (music test, reads and changes alike), each starts
  with a keep-alive answered, a read that gets no answer is tried once more,
  and panels opened together share one read.
- Pattern backups still lists the backups when the controller can't be read
  just now (putting back waits until it can), instead of showing only the
  error.
- **Back up now** in Local mode saves what the controller holds (patterns and
  ports) on this computer, lists it under Pattern backups and downloads a
  copy.
- Reading the controller during a music show from this computer says to stop
  the show first, instead of timing out.

## 4.3.5: score celebrations have their own switch

- **Celebrate scores** is now its own switch, separate from **Use game-day
  lights**: celebrations work with game-day lights off (flashing over your
  normal schedule), and game-day lights work without celebrations. Before,
  celebrations only ran while game-day lights were on.
- Each team still has **Celebrate this team's scores**. A team's schedule is
  checked when it has game-day lights or celebrations on.
- Settings from before keep working as they were (the one switch ran both).
- The folded panel's summary says which are on ("lights + celebrations").

## 4.3.4: tests pass on GitHub again

- **Fixed:** the tests' sample controller files (tests/data, new in 4.3.0)
  never reached GitHub: the ".gitignore" line that keeps your private data
  folder out (data/) matched them too, so the local-mode tests failed there on
  Ubuntu and Windows. Only the app's own data folder is ignored now, and a
  test checks the sample files aren't.
- A test of the background services started the real holiday and score
  threads, which then logged "Cannot operate on a closed database" for the
  rest of the run. They're stubbed out like the others.
- After a change over the home network, the app asks the controller to
  update Trimlight's cloud in the background; if the app was closing at that
  moment, that printed an error. It's now only noted in the log.

## 4.3.3: ESPN review fixes

- **Fixed (most important):** since 4.3.2 a game starting after midnight
  counts for the evening before, but on that evening the score watcher only
  asked ESPN's board for that day, which doesn't list the game, so the panel
  said "Not on ESPN's scoreboard today" all evening. It now also looks at
  tomorrow's board for a game starting within 12 hours. (Reproduced in
  `tests/repro_scores_late_game.py`.)
- **Fixed:** the wait before a game was worked out with the computer's clock
  while everything else in the score watcher used its own, so a test clock
  (or a clock change) could make it check too early or too late.

## 4.3.2: game-day lights review fixes

- **Fixed (most important):** the regular season was asked for with no season
  type, so ESPN answered with whatever it calls current. In the preseason that
  is the preseason: preseason games lit up, and the season opener wasn't known
  until ESPN flipped over, often the day before or the day of. The regular
  season and the playoffs are now asked for by name. (Reproduced in
  `tests/repro_gameday_seasontype.py`.)
- **Fixed:** postponed and canceled games still lit up their nights.
- **Fixed:** a game starting after midnight local time (a late West Coast
  start) lit up the night after; it counts for that evening now. A game whose
  time ESPN hasn't set yet uses ESPN's own date.
- **Fixed:** an answer from ESPN listing no games at all (as during its
  rollovers) erased the nights already known. They're kept now, and the panel
  says so.
- **Fixed:** "Check now" and the background check could ask ESPN at the same
  time; one runs at a time.
- **Fixed:** changing the time zone left game nights worked out in the old
  one for up to 12 hours; they're worked out again at once.
- Schedules are checked every 6 hours (was 12), so a game moved on short
  notice (an NFL flex, a playoff date) is picked up sooner.
- **Fixed:** a second score within 45 seconds of a celebration was never
  celebrated; it's celebrated when the 45 seconds are up.
- The panel says "Not checked while game-day lights are off" instead of
  "Schedule not checked yet" when the switch is off.

## 4.3.1: review fixes (local mode)

- **Fixed (most important):** switching a port off over the home network was
  checked by reading back its first and last bulb, but what the controller
  reports for a port that is off has never been seen. If it reports anything
  else (0-0, say), a correct save of your layout (ports 3 and 4 off) would be
  called a failure and stop halfway. An off port's numbers are no longer
  judged; every other port still is. (Reproduced in
  `tests/repro_off_port_readback.py`.)
- **Fixed:** a pattern read back was compared byte for byte, including color
  slots that hold no bulbs. If the controller tidies those, every correct save
  would stop a restore after the first pattern. Now the name, motion, speed,
  brightness and the slots that hold bulbs are compared.
- **Fixed:** reading the controller over the home network sets its clock, and
  that ignored the clock offset in Setup › Location & time (so did Music from
  this computer since 4.1), moving the clock the backup timer's timers run on.
- **Fixed:** two local-mode jobs at once (two pages, or ports and a restore)
  could interleave their changes on two connections. One runs at a time now,
  and a music show from this computer waits for it.
- **Fixed:** a port list naming one port twice could set the wrong port.
- **Fixed:** an answer from the controller shorter than its own header was an
  error page instead of a clear refusal.
- **Fixed:** local mode needed Trimlight's cloud to know which controller it
  was; it uses the controllers it already knows when the cloud is down.
- **Fixed:** saving a pattern with a name over 25 characters cut the name
  short on the controller (so the backup timer, which matches by name,
  couldn't find it). Such names are refused with a clear message.

## 4.3.0: local mode, and no pattern writes through the cloud

- **Local mode** (Setup › Lights & controller, Administrators): the app reads
  and changes the controller straight over the home network, as the Trimlight
  Edge app does when it shows "Local". The panel lists the ports and every
  pattern saved on the controller, read from the controller itself, with a
  **Delete** for each.
- **Nothing saves or deletes patterns through Trimlight's cloud any more.**
  Every 12006 so far followed one, and on Nov 13 deletes by number, sent while
  the cloud's copy was out of step, removed the owner's own patterns (by Nov
  15 the controller held 11 of its 19). Now:
  - **Pattern backups › Put back selected** works over the home network, one
    pattern at a time, each read back. A pattern gets its old number when
    that's free, so the Trimlight app's timers find it again.
  - **Also save it on the controller** in the designer saves over the home
    network.
  - **Delete** checks that the number still holds the pattern of that name.
  - Turning the **backup timer** off no longer deletes old "Auto" patterns; it
    names them, to delete in Local mode.
  - The **hardware test** no longer saves a test pattern; its timer test uses
    one of the controller's own patterns.
- **Ports** are saved over the home network when the controller's address is
  known, where a port marked **Not connected** is really switched off. Saving
  ports works even while Trimlight's cloud can't read the controller.
- How it stays safe: the controller is read and backed up first; changes go
  one at a time, each read back and checked (the change is there exactly,
  nothing else changed, no two patterns on one number); it stops at the first
  difference. The backup timer holds off meanwhile.
- The layout of the controller's own messages (patterns, ports) was decoded
  from captures and checked against its cloud backup byte for byte: the
  owner's patterns encode exactly as the controller held them.

## 4.2.1: feature search, and a backup timer that can't break a controller

- **Search features** at the top of every page. Type a few letters ("backup",
  "eagles", "ports", "sunset") and choose a result, or press Enter for the
  first: the app goes to that page, opens the panel, scrolls to it and
  outlines it. **/** jumps to the box from anywhere; Esc clears it. Works with
  the keyboard and screen readers, and on a phone.
- **Fixed (serious): the backup timer could leave a controller unreadable.**
  On Nov 15, 2026 it saved "Auto 0-Security" and "Auto Fall" through
  Trimlight's cloud; the controller didn't read back as written and the cloud
  answered 12006 ("declared 13 and scanned 13 effect records"). Unplugging the
  controller then reset it to its factory patterns. Now:
  - It **never saves patterns.** Each night uses a pattern already saved on
    the controller with the same name; a night whose pattern isn't there is
    skipped and listed under "Not copied". It only writes its own calendar
    timers.
  - It writes only to a **settled** controller: two readings at least 2
    minutes apart must match (patterns, calendar, daily timers).
  - **No writes during a music show**, local-link use, or the 15 minutes
    after.
  - On a read-back mismatch or a 12006 it removes its timers and **stops
    itself**. It writes nothing more until it is turned off and on again. It
    no longer deletes patterns by number to "repair" a controller (after a
    reset, a number can belong to any pattern).
  - It notices when a night's pattern number now holds a different pattern.
  - Turning it on asks first, and says what it will and won't do.
- **Pattern backups** put patterns back one at a time and read the controller
  back after each, stopping before another save at the first sign of trouble.
- **Fixed:** at the end of a show, **Music from this computer** sent `04 0e`,
  which a new capture showed means "show saved pattern #14", not "leave music
  mode". It sends nothing now; the schedule's next pattern ends the show.
- The capture kit decodes the newly understood messages: show and delete
  saved pattern #N, port pixels, new and saved pattern records (name, mode,
  speed, brightness) and the live pattern preview.

## 4.2.0: music patterns by name, and their color

- **Music from this computer** lists the controller's **18 built-in music
  patterns by name**, in the Trimlight app's order (1. Full Color Rhythm
  Spectrum … 15. Independence Day, 16. Christmas, 17. HeatBeat, 18. Party),
  instead of numbers up to 20 (there are 18).
- **Color** for the seven "Single Color" patterns: a color choice appears
  next to the pattern, is remembered on this computer, and can be changed
  while the show runs. A fourth capture showed the three bytes after the
  pattern number follow the Trimlight app's color bar (red, green, blue);
  until now they were always sent as red.
- The capture kit names the pattern and shows its color in "music settings".

## 4.1.4: review fixes (music from this computer)

- **Fixed (most important):** the keep-alive sent every 5 seconds waited for
  its answer, up to 3 seconds, and no sound levels went out meanwhile: on
  busy Wi-Fi the lights froze to the beat every few seconds (12 level frames
  in 4 seconds instead of about 36), and a late answer could end a working
  show as "connection lost". Keep-alives no longer wait; answers are counted
  as they arrive, and only 15 seconds with no answer at all counts as lost.
  (Reproduced in `tests/repro_keepalive_stall.py`.)
- **Fixed:** two pages starting a show at the same moment could both
  connect, leaving two streams and a thread that couldn't be stopped. A start
  is now claimed before connecting; the second is told one is already
  starting.
- **Fixed:** anything the controller sent that this app didn't understand (a
  newer firmware's message, a damaged frame) counted as a lost connection.
  It's now skipped up to the next message and noted once in the log.
- **Fixed:** the controller's address check let `0.0.0.0` through (which
  reaches this computer itself), and 169.254.x and 240.x. Only home-network
  device addresses (10.x, 172.16-31.x, 192.168.x) are accepted now.
- **Fixed:** the server let a show from this computer start over another
  music show or a show night (only the page's button was off), and stopping
  it then ended the show night too. It now says which show is on.
- **Fixed:** Home's "answering" check could run twice at once, and a slow
  check finishing after **Test connection** replaced its answer.
- **Fixed:** **Stop** could answer before the schedule was back, and a
  stream winding down late could end a show started right after it. Each
  show now has its own ID, and Stop hands the lights back itself.
- The release build shows a warning on its page if building PyInstaller's
  launcher from source fails, so Defender's false alarm can't quietly return.
- **Capture kit:** TCP sequence numbers that roll over, and re-sent pieces
  that overlap differently, no longer cut the decoded stream short.
- The page keeps the input level in memory while listening instead of
  reading saved settings ten times a second.

## 4.1.3: the Music tab stays put; sharing sound

- **Fixed:** the Music tab rebuilt itself every 15 seconds, so the page
  jumped and open menus closed. It now redraws only when the music show
  starts, stops or changes, never while you're using it, and Music from this
  computer no longer blanks while it checks its status.
- **Sharing sound:** the share window now opens on the list of browser tabs:
  pick the tab playing the music and keep "Also share tab audio" on (on by
  default). "Also share system audio" for Entire screen doesn't appear on
  every computer.
- **Firefox and LibreWolf** can't share sound at all; the page now says so
  up front ("Edge or Chrome only") instead of after the share window.
- The page and the Manual explain **Stereo Mix**, which lets any browser
  (LibreWolf included) hear everything the computer plays.
- **Windows Defender false alarm** ("executes commands from an attacker" on
  EaveLuxOS.exe): the Windows build now compiles PyInstaller's launcher from
  source instead of using the ready-made one that countless programs share
  (malware included), and the .exe carries its name, publisher and version
  under Properties › Details. Each release now lists **SHA256SUMS.txt**, so a
  download can be checked against what GitHub built. The Manual's
  Troubleshooting says how to check, restore and report it.

## 4.1.2: the controller's address on Home

- **New:** Home shows the controller's IP address on your home network and
  whether it's answering there, above Controllers and activity. Trimlight's
  cloud doesn't report the address, so it's the one entered under Music ›
  Music from this computer; until then, Administrators see a link to add it.
  The app checks every 5 minutes, in the background, by opening and closing
  a connection (nothing is sent); **Test connection** updates it at once.
  "Not answering" usually means the router handed out a new address.

## 4.1.1: the capture tool on a Windows screen

- **Fixed:** `summarize_capture.py` without `--out` stopped with
  "UnicodeEncodeError: 'charmap' codec can't encode character" on Windows,
  where Command Prompt isn't UTF-8 and the report has characters like "↔".
  It now prints the report as UTF-8 everywhere. (Found by the GitHub tests on
  Windows; the test now runs the tool with a Windows-style console.)

## 4.1.0: music from this computer (experimental)

- **New: Music from this computer** (Music tab). The lights dance to music
  the app computer hears or plays, beat by beat, with no phone. This app now
  talks to the controller directly on the home network, the way the
  Trimlight app does in music mode: the browser measures the music in 16
  bands, about 9 times a second, and the app passes that to the controller.
  Listen through a microphone or line-in, or to the computer's own sound
  (screen sharing with system audio, in Chrome or Edge). Music pattern,
  sensitivity and how long are chosen on the page; it steps aside like any
  music show and hands the lights back when stopped, when the page closes or
  goes quiet, or when the connection is lost. Off until an Administrator
  enters the controller's address; Editors can run shows.
  - Worked out from a capture of the Trimlight app (firmware 1.17.77): the
    app finds controllers on UDP port 8589 and talks on TCP port 8586, in
    "SPTECH" frames with an MD5 of the contents and a one-byte scramble; no
    account or key is involved. See `eaveluxos/lanlink.py`.
  - A second capture showed the rest: lights off and on, and leaving
    Music. A show now ends the way the Trimlight app leaves Music (out of
    music mode), then the scheduled pattern comes back. The greeting is new
    each time, as the app's is.
  - **Test connection** (says hello) and **Read the controller** (sets its
    clock and lists the patterns and timers it holds, as the Trimlight app
    does on opening). **Find** asks the network for controllers.
- **Capture kit:** `summarize_capture.py` now puts Trimlight's messages back
  together and decodes them in plain words ("music settings: input …; music
  pattern 2; sensitivity 14", "sound levels …", "set the controller's
  clock …", "lights off", "back to normal (out of music mode)"), with
  repeats and retransmissions shown once.
- The controller's local address is this home's own: it isn't exported or
  taken from an imported file, and only an Administrator can change it.

## 4.0.3: saving ports ("Invalid parameter [port -> id]")

- **Fixed:** **Save to controller** on Setup › Lights & controller failed
  with "code 12000 (Invalid parameter [port -> id].)" on controllers that
  report their ports as 1–4 (Trimlight Edge firmware 1.17.77). The cloud
  shows those ports as 1–4 but wants them numbered 0–3 when saving. A
  refused save changes nothing, so the app now tries the other numbering
  once, remembers what worked for that controller, logs it, and reads the
  controller back to check every port landed where it was meant to; if one
  doesn't show yet, it says so instead of "Ports saved". Any other refusal
  is reported as before, without a second try. (Reproduced in
  `tests/repro_port_ids.py`.)
- The test cloud now checks a whole save before changing anything, like
  the real one, and can number ports the way firmware 1.17.77 does.
- README: "safety net" is now "backup timer", as in the app, and the
  pattern designer line mentions named colors and describing a pattern.

## 4.0.2: the tidiness test checks the repository

- The test that keeps stray folders out of the project (3.19) now checks
  what's in the repository, not every folder on disk, so a folder of your
  own next to the code doesn't fail it. A folder that is committed by
  mistake still does, with how to fix it.
- `.gitignore` leaves out `Claude outputs/`, so `git add -A` never commits it.

## 4.0.1: review fixes (saving, New pattern, phones)

- **Fixed (most important):** changes made quickly one after another (a few
  clicks on a number field, two settings changed together) kept only the
  first and showed "changed on another device". Saves now wait their turn,
  only what each one changed is put on top of the latest settings, and
  saves waiting together go as one, so version history isn't filled with
  tiny steps. A real change from another device is still caught.
  (Reproduced in `tests/repro_quick_saves.py`.)
- **Fixed:** **New pattern** didn't open the designer. It never had, but
  Create used to have its own tab; in 4.0 it's the way in.
- **Fixed:** on a phone, the Setup section you're in was off the screen.
- **Fixed:** on a phone, the tab bar sat on top of the keyboard while
  typing; it steps aside now.
- **Fixed:** Viewers could change Alerts controls (the change wasn't saved).
- "Coming up" shows the next night once tonight's lights are off; Holidays
  and Game-day lights show what's next ("next: Thanksgiving, Thu, Nov 26").
- Folded panels load when opened, not on every visit.
- The browser's **Back** button returns to the previous tab.
- Folding panels tell screen readers what they open; leftover webhook code
  removed from Setup; where each address goes is in `nav.js` and the save
  merging in `merge.js`, both tested with Node on every machine.

## 4.0.0: a new layout (seven tabs)

Nothing was removed or changed in how the lights run; the app is
reorganized so each tab has one job.

- **Seven tabs** instead of ten: Home, Patterns, Schedule, **Alerts**, Music,
  House and **Setup**. The pattern designer (Create) opens from Patterns
  (**New pattern**, **Edit**, **‹ Patterns** back); the Manual is the **?**
  button at the top of every screen.
- **Schedule** has two parts: **Every night** (rules, Coming up) and
  **Special days** (holidays, game-day lights, away mode).
- **Alerts** (new) gathers everything that reacts: weather rules, severe
  weather alerts, the security flash, webhooks and phone alerts.
- **Setup** has four sections: **Lights & controller** (with the backup
  timer, color correction and pattern backups), **Location & time** (was
  Date & Time), **Accounts & access** and **App** (were Settings).
- **Folding panels** with a one-line summary ("Holidays · 3 holidays",
  "Security flash · Security white for 5 min"); the app remembers which
  ones you keep open. On a phone the Schedule tab went from about 9 screens
  of scrolling to about 3, and Settings' 7 became Setup sections of 2 to 3.
- **On phones the tabs are along the bottom**, all seven always in reach.
- **Saving is consistent**: the security flash and the usual show length
  save as you change them, like the rest of the app.
- **Plainer names**: the safety net is now the **backup timer** (also in the
  event log); Address space is **Bulb numbering**; the screen theme button
  says "Theme" so it isn't mistaken for the lights' automatic mode.
- Old bookmarks still work: `#settings`, `#lights`, `#time`, `#create`.
- The Manual has a "Where things are" guide and renamed chapters to match.

## 3.20.0: named colors (the RGB charts)

- **Color by name or code** (Create): type a name ("crimson", "forest green";
  suggestions as you type) or a code from an RGB chart ("FF1493", "#FF1493",
  "255 20 147", "FF 14 93"), or paste a list or chart rows to use as the
  pattern or add after the selected color.
- **Named colors…**: the 141 standard web color names, grouped like the
  charts, searchable, each with a note on how it looks on LED lights
  (whites and pale colors look white, grays are dim white, browns look
  orange, dark colors are dim versions); a switch shows only the colors that
  show well.
- Colors have names everywhere: the selected color in Create, and any color
  strip when you hold the pointer over it ("#E0A060 · near Sandy Brown").
- **Describe it** knows all the names ("crimson and forest green chase",
  "midnight blue twinkle"); the app's own color words and themes still win,
  and "dim gray" or "dark green" is a color, not a dimmer pattern.
- Crimson is now exactly the standard #DC143C (in Describe it and the
  Thanksgiving and Columbus Day themes).

## 3.19.1: review fixes (share codes, public holidays, holidays)

- **Fixed (most important):** a share code pasted with the rest of a message
  ("Here's my pattern: ELX1:… enjoy!") was often refused as damaged: every
  space was removed to rejoin wrapped lines, which glued the next word on.
  Only line breaks are joined now, and a code must end exactly where its
  data does, so a damaged code is reported, never half-read.
  (Reproduced in `tests/repro_share_message.py`.)
- **Fixed:** checking another country's holidays replaced the chosen
  country's dates; each country is kept separately, and only the chosen
  one can be checked.
- **Fixed:** after choosing a new country, a failed first check wasn't
  retried for a week; it's retried within hours.
- **Fixed:** deleting a pattern a holiday uses gave a confusing error; it now
  says which holiday uses it.
- **Fixed:** big QR codes were wider than a phone screen.
- **Fixed:** Viewers saw Share but were refused; they can make codes now.
- Restarting the app on a holiday no longer announces it twice.
- "Next" says when a holiday season's lights start ("lights from …").
- Dates moved for past years are dropped, so they never pile up.
- Adding several shared patterns is one save; a holiday never clashes with
  your own rule names; the holiday service can't redirect elsewhere; Check
  now works once a minute; the Holidays panel loads faster.

## 3.19.0: holidays that find their own dates, share codes and QR codes

- **Holidays** (Schedule tab): pick holidays and give each a playlist; the
  app works out the date every year and loads the playlist that morning.
  Fixed dates, rules (Thanksgiving, Memorial Day, Mother's Day…), Easter and
  the days from it, Rosh Hashanah and Hanukkah from the Hebrew calendar
  (exact for any year), and Lunar New Year, Holi, Diwali and the Eids from
  published dates through 2035. Days before and after make a season; a date
  can be moved for one year. Each comes with ready-made themed patterns.
  Holidays (priority 210) beat seasons and the everyday schedule; game days
  beat holidays.
- **Another country's public holidays** from the free Nager.Date service
  (weekly, kept in a file, only the country code sent), with one playlist.
- **Share codes and QR codes** (Patterns): share a pattern or up to 8 as a
  playlist as an `ELX1:` code and a QR code drawn by the app. **Open a share
  code** previews before adding; codes are checked like Community patterns
  (only colors and motion get in, size limits before and after unpacking).
  Browsers that can read QR codes can scan one, or read it from a picture.
- Removed a test screenshot folder (`ui3182`) that slipped into 3.18.2.

## 3.18.2: review fixes (mood follow, AI key, night curves, ports)

- **Fixed (most important):** mood follow during a severe weather warning
  dismissed the warning (for up to 7 days), because it went through the same
  path as choosing a pattern by hand. Mood follow now ranks below everything
  you or the house decided: an alert stays on top and isn't dismissed, a
  music show keeps running, and a pattern chosen by hand wins until it ends.
  (Reproduced in `tests/repro_mood_alert.py`.)
- **Fixed:** saving or removing the AI key didn't ask for the app password
  again, as other credentials do.
- **Fixed:** mood follow counted timer ticks to know when 10 seconds had
  passed. Browsers slow timers in background tabs (Chrome to once a minute),
  so reports could stop and the lights went back to the schedule while music
  played. It now goes by the clock, and samples from the audio thread.
- **Fixed:** 30 seconds of quiet (or Stop) ended any pattern chosen by hand,
  not just mood follow's own.
- **Fixed:** two listening pages flipped the lights between them. One page
  listens at a time; closing it hands the lights back right away.
- **Fixed:** a night curve restarted a moving pattern's motion every 10
  minutes; moving patterns now step every 30. A weather pattern keeps its own
  whites (and still dims with the curve).
- **Fixed:** saving only some ports (an older page or the API) marked the
  rest connected again.
- **Fixed:** "warm white and white" gave only warm white.
- **New:** AI ideas are limited to 6 a minute and 100 a day (they cost money
  on your key), and the AI model is a setting, with a clear message when a
  model is retired. Only an Administrator can change it, and files don't
  carry it.
- The note when mood follow ends says so, instead of "Preview ended".
- The "bulbs 1–600" note on the Lights tab no longer shows for ports you
  set up there, and has an **It's really connected** button.
- The hardware test reports a cloud that accepts a port at 0-0 without
  failing when it can't put the port back.

## 3.18.1: ports that aren't connected

- **Fixed:** saving ports with one turned off failed with "code 12000
  (Invalid parameter [port -> start])". The app sent start 0, end 0 to mean
  "off", and Trimlight's cloud has no off for a port. A port marked **Not
  connected** now keeps the numbers the controller already holds (nothing
  invalid is sent), and this app remembers to leave it out of the bulb count,
  the bulb finder and the house tools.
- Ports that read **bulbs 1–600** (how the controller reports a port that was
  never set up) are pointed out on the Lights tab, so the app can count the
  real bulbs instead of 600.

## 3.18.0: describe a pattern, night curves, mood follow

- **Describe it** (Create): type "cyberpunk rainy night" or "slow candy cane
  twinkle" and get colors, motion, speed and brightness to adjust and save.
  Built in (themes, color, motion and speed words; free, on this computer),
  or with Claude through your own Anthropic API key (Settings › AI pattern
  ideas; stored encrypted, never exported; the answer is checked like any
  pattern). **Try another** gives other takes.
- **Night curves** (rules): 2 to 6 points of time, white and brightness; the
  lights change at every 10-minute mark between them. Whites take the
  curve's color temperature, other colors keep their hue. A brightness set
  by hand wins. The safety net copies the opening look. Home shows where the
  curve is.
- **Mood follow (beta)** (Music): the app computer's microphone (a browser
  allows it only on the computer itself) tells calm, lively and party music
  apart every 10 seconds and switches between three of your patterns. The
  mood, not the beat (Trimlight's cloud is too slow for that). Ends by itself
  after 30 seconds of quiet or 3 minutes after the page closes. Sound is
  never recorded or sent; only the mood is.
- The app's pages may now use the microphone (Permissions-Policy
  `microphone=(self)`), for mood follow; other sites still can't.

## 3.17.1: fixes from the code review of 3.17.0

- **Fixed:** a rule's brightness and speed flattened a pattern split by
  controller: a slow, dim twinkle upstairs ran at the garage's speed and
  brightness. Each part now keeps its own speed, and a rule's or the slider's
  brightness scales every part by the same ratio.
- **Fixed:** on a controller that takes only 60 bulbs per color slot, a scene
  that fit at 90 could fail when sent. The scene counter now counts at the
  controller's own limit, and the error says why when a pattern can't fit.
- **Fixed:** a malformed scene (from an imported file, for example) was
  accepted and broke the House view; it's refused now.
- **Fixed:** editing a split pattern dropped the part for a controller the
  app wasn't running at that moment.
- **Fixed:** the House map loaded each photo twice at once, and the second
  load could release the first one's copy, leaving a broken photo.
- House view redraws still scenes and patterns twice a second instead of 60
  times (easier on a phone's battery). Scenes made for a different number of
  bulbs, and line bulb numbers past the last bulb, are flagged. Group buttons
  count the bulbs each group really lights. Scenes can be built by typing
  bulb numbers (`10-12, 40`). The manual explains dimming with color
  correction off. New browser tests cover the scene builder and the split
  dialog.

## 3.17.0: the house photo as a design tool

- **Bulbs on each line:** a traced roof edge on the House map can hold its
  bulb numbers (first and last point, counting up or down). The bulbs are
  spread along it, skipping wire-only stretches.
- **House view: preview on your house.** Any pattern made of colors animates
  on the photo, with a Night view. Create has **Preview on house** for a
  design before it's saved. Create's own preview and the house view now share
  one motion model.
- **Scenes:** tap bulbs on the photo (1 to 9 at a time), light every landmark
  named "window" in one step, use groups with their own color and brightness,
  and save the result as an ordinary pattern with the rest of the house dark.
  A live counter shows the controller's 30 color slots. Saved scenes can be
  edited again.
- **Brightness per zone** in Paint by zone (100% to 10%), done by darkening
  the zone's color, since a controller has one brightness per pattern.
- **Split by controller:** with two or more controllers, one pattern can run
  a different pattern on each (or leave one off), each with its own motion,
  speed and brightness. It works in rules, rotations, game days and the
  safety net, and the live check expects a controller left off to be off.
  Importing patterns keeps a split's parts pointing at the right patterns.

## 3.16.1: fixes from the code review of 3.16.0

- **Fixed:** a short alert ended a longer one: a 15-second package alert
  during a 10-minute alarm ended the alarm. Flashes now have an order (the
  security flash and urgent alerts such as `alarm`, then a severe weather
  warning, then other alerts, then score celebrations). A less important one
  is skipped (the webhook reply says `"flash_started": false`), and a shorter
  one hands back to the longer one it interrupted.
- **Fixed:** a score celebration could cut a security flash short when
  "Only while the lights are on" was off.
- **Fixed:** a flash during a music show left its pattern on for the rest of
  the show (it knocks the controller out of music mode). Only urgent alerts
  show during a show now, and they end it, so the schedule runs afterward.
- **Fixed:** a score celebration replaced a severe weather warning.
- **Fixed:** MLB doubleheaders: the first game listed was followed even when
  it was over, so game 2 never celebrated. The game being played is followed.
- **Fixed:** a dismissed weather warning came back each time the Weather
  Service updated it. It now stays dismissed by name until it's over, also
  after a restart; dismissals older than a week are forgotten.
- **Fixed:** changing the weather alert settings dropped a warning that was
  showing for up to 30 seconds.
- **Fixed:** Off (or any pattern) chosen by hand during a warning did nothing
  when warnings turn the lights on; it now dismisses the warning.
- A team that isn't on ESPN's scoreboard on a game day is reported on the
  Game-day panel. Last night's game is followed only until 4 AM, and a game
  that's over is checked every 3 hours, not every 15 minutes. A game still
  being played after midnight is looked up on its own day. A score taken back
  after a review and restored isn't celebrated twice. Old scores are
  forgotten. Viewers no longer see a Dismiss button they can't use. The
  manual explains zones with more than one controller.

## 3.16.0: lights that react to events

- **Alerts from webhooks:** `flash` now takes a pattern, a length in seconds
  and a zone: `{"effect": "package", "zone": "Front porch", "seconds": 30}`.
  Ready-made alert patterns (package, alarm, doorbell, delivery, severe,
  security) work without adding them to your patterns, or send a plain
  `color`. A zone lights only its bulbs (the rest stay dark, the Trimlight
  app's "X"), with the alert's colors spread over it. **Settings › Webhooks ›
  Try an alert** tests one from the app. Plain `flash` is still the security
  flash.
- **Severe weather alerts** (Schedule tab): National Weather Service warnings
  for your location switch the lights to an alert pattern until the warning
  ends: tornado, severe thunderstorm, winter storm, flash flood, hurricane,
  extreme heat or cold, and high wind. Optionally turns the lights on for a
  warning. Never during a music show; **Dismiss weather alert** on Home (or
  the `dismiss_alert` webhook) puts the lights back.
- **Score celebrations** (Game-day lights): when your team scores, the lights
  flash its colors, moving fast, for 10 to 60 seconds, then go back to what
  was on. Live scores from ESPN's free scoreboard, checked every 20 seconds
  during the game; the panel shows the live score. Only while the lights are
  on unless you change that.
- A short flash now ends on time: the scheduler wakes when a flash ends
  instead of at its next 20-second check, and stops promptly.
- Home, Tonight and the activity list name the flash or alert that's
  showing.

## 3.15.1: fixes from the code review of 3.15.0

- **Privacy:** exported pattern files included away mode, with the date
  you're back, and your usage settings; "Replace mine" took someone else's
  away mode. Both are now this home's own: never exported, never imported.
- **Fixed:** choosing a pattern in the Trimlight app twice within about 10
  minutes could get it "learned" as how the controller reports this app's
  pattern, so it was never undone again, even after a restart. Only a report
  that's clearly the same pattern is learned now (never another saved
  pattern, kind or animation), and the file is written outside the status
  lock.
- **Fixed:** putting patterns back from a backup held the command lock the
  whole time (about 3 s per pattern), so a scheduled on/off could wait
  minutes. It's now held for each pattern's save and its wait for the cloud
  together, and released between patterns.
- **Fixed:** two teams with the same name (two "PHI" teams from different
  leagues, or a rule of your own called "Eagles game day") couldn't be saved.
  Game-day rules now get unique names, and "Another team" is named with its
  league.
- **Fixed:** every settings save fetched every team's schedule from ESPN
  again; now only adding a team does.
- **Fixed:** "Tonight" said "Lights on in 4 h" while the lights were on by
  hand; it now says "On by hand · the schedule takes over at …" (and names a
  security flash or music show).
- A second pattern with the same name in a backup is reported as such, not as
  "already on the controller". Monthly usage follows a changed time zone.
  "Check schedules now" runs in the background. Phone alerts and game days no
  longer depend on the update check's switch (EAVELUXOS_BACKGROUND=0 turns
  off all background services).
- Tests: the "Tonight" heading test read Node's output in the old Windows
  character set on GitHub's Windows machine and failed on the "·"; every test
  that runs Node now reads UTF-8, and a check keeps it that way. No change to
  the app.

## 3.15.0: theme switch, favorites, calendar, away mode, game days, alerts and more

- **Light / Dark / Auto:** a theme button at the top of every screen. Auto
  follows the device; the choice is kept per device and applies before the
  page is drawn, so there's no flash of the other theme.
- **Favorites:** star up to 6 patterns on the Patterns tab; they become big
  one-tap buttons on Home, with the rest folded under "All patterns".
- **Tonight on Home:** the next 24 hours of the schedule (sunset, on, a
  switch to another rule, off) with a countdown worked out on the app
  computer.
- **Month calendar:** Schedule › Coming up has List and Month views. Each
  rule has its own color; tap a day for its times.
- **Away mode:** each night's on and off times move by up to 10-60 minutes
  until the day you're back. The same night always moves the same way (a
  restart can't change tonight), and all rules move together so they still
  meet.
- **Game-day lights:** team colors on game nights, with the Eagles, Phillies,
  76ers and Flyers ready to add (any NFL, MLB, NBA or NHL team works). Game
  dates come from ESPN's public schedule twice a day; if it can't be reached,
  the normal schedule runs. Game nights win over seasonal rules.
- **Pattern backups (Lights tab):** put patterns back on the controller from
  the safety net's backups, for example after a factory reset. Only adds,
  backs up first, waits between patterns so each gets its own number, and
  stops with clear advice if one doesn't.
- **Phone alerts (ntfy):** when the lights can't be reached, a controller is
  offline or unreadable, or a new version is out. Once per problem, again at
  most every 6 hours, then "back to normal". Kept out of settings exports.
- **Lights usage:** hours on per month for a year, with an optional cost
  estimate.
- **Fixed:** about 5 minutes after every start, the app resent the pattern
  ("changed outside this app ... Restoring") because the controller reports
  it back slightly differently, which could make the lights flicker. It now
  learns how the controller reports each pattern, keeps that across restarts,
  and keeps checking against it, so a real change in the Trimlight app is
  still caught.
- The Patterns tab won't delete a pattern a game day uses.

## 3.14.1: fixes from the code review of 3.13–3.14

- **Fixed (could delete your pattern):** while Trimlight couldn't read the
  controller, the safety net's repair deleted by number alone. A pattern you
  made that reused a number the safety net once had could be deleted. Now
  the repair only deletes patterns the safety net saved since the last
  successful read (the only ones that can have caused it). If the copy broke
  another way, or while the app was off, nothing is deleted. Every successful
  read also forgets numbers that no longer hold an "Auto" pattern.
- **Fixed (could leave the controller unreadable):** if Trimlight gave a new
  "Auto" pattern the same number as one of yours, the safety net stopped with
  "It will try again later", which couldn't help. Now it names the pattern to
  delete in the Trimlight Edge app, says so on every check (also when turning
  the safety net off) without deleting anything, and carries on by itself
  once the controller reads normally.
- **Fixed:** a calendar conflict with the Trimlight app's own timers re-ran
  every 30 minutes, writing a controller backup each time (which pushed
  useful backups out) and a warning to the log. It now runs once a day, or
  when you change the schedule or tap Update now.
- **Fixed:** a damaged `updates.json` made the Updates panel and the
  new-version bar fail until the file was deleted. Bad values are now
  ignored.
- While the controller can't be read, routine reads ask Trimlight to resync
  at most every 5 minutes (each one waited 3 seconds holding the command
  lock), and a repair is capped at 3 rounds.
- The new-version bar's Download button says "for the app computer" when
  seen on another device. A moved GitHub project gives a clear message
  instead of "GitHub answered 301". The log notes when a controller numbers
  its ports 1-4.
- Tests: the safety net's partial-write test (3.9) no longer passes without
  doing the partial write.

## 3.14.0: tells you when a new version is out

- Once a day (starting a minute after the app starts) the app computer asks
  GitHub for the latest EaveLuxOS release. When it's newer, a green bar at the
  top of every screen says so, with **What's new** and, for the ready-made
  downloads, a **Download** button for this computer's file. **Not now** hides
  it until the next version.
- **Settings › Updates**: the version you have, the last check, release notes,
  **Check now**, and (Administrators) a switch to turn the daily check off.
- Only reads: nothing is sent about the household, nothing downloads or
  installs by itself. The answer is size-capped, a redirect is refused, links
  are kept only if they point into this project on GitHub, and test releases
  are ignored. Kept in `data/updates.json`.

## 3.13.2: Lights tab showed ports one row off

- **Fixed:** controllers that number their ports 1-4 (Trimlight Edge firmware
  1.17.77 does) showed on the Lights tab one row down: Port 1 "off", each port
  showing the one before it, and port 4 missing. Saving would have written
  that shifted layout. The app now detects how the controller numbers its
  ports, shows them as Port 1-4, and writes them back in the controller's own
  numbers (it reads the controller first if it hasn't yet). The hardware test
  labels ports the same way.
- **Safety net:** when removing or reusing its patterns, it now deletes only
  ones whose name still starts with "Auto". A number alone isn't trusted,
  because Trimlight reuses numbers after a delete.
- **Safety net repair:** why a delete fails is now written to the log.

## 3.13.1: fix "Device data could not be parsed" (code 12006)

- **Fixed:** turning the safety net on could break Trimlight's cloud copy of
  the controller. Two new "Auto" patterns saved back to back could get the
  same number from the cloud. After that, every read of the controller failed
  with code 12006 ("declared 21 and scanned 20 effect records"), on the
  Schedule tab and the Lights tab. The safety net now waits for the cloud to
  catch up after each new pattern, and stops (and cleans up) if a number is
  reused anyway.
- **Repair:** when the controller can't be read and the safety net owns
  patterns on it, it deletes its own "Auto" patterns (never ones that were
  there before this app first wrote to the controller), asks the controller
  to resync, and reads again. Turning the safety net off repairs it the same
  way.
- Every controller read now handles code 12006 by asking the controller to
  resync and trying once more. The message says what's going on and what to
  do.
- **Fixed:** if the Trimlight app's own calendar timers cover the coming
  nights, the controller refuses the safety net's timers ("The calendar
  schedules cannot be crossed"), but patterns had already been saved and were
  left behind. Now nothing is written, earlier "Auto" items are taken back,
  and the message explains the choice.
- **Safety:** while a controller can't be read, the Lights tab shows that its
  port layout is unknown and turns off **Save to controller** and **Save
  controller settings**. Before, it showed every port as off and let you save
  that. The server also refuses a layout with every port off.

## 3.13.0: Run the schedule

- The Schedule tab has a **Right now** box that says what the lights are doing
  (following the schedule, or set by hand) and a **Run the schedule** button
  that's always there. It ends anything set by hand (a pattern, Off,
  brightness or speed, a music show from the Music button, a security flash)
  and sends the scheduled lights to the controller again in full, which also
  undoes changes made in the Trimlight Edge app. Show nights keep running.
- Webhooks: `resume` accepts `{"force": true}` to do the same.
- Manual: new "Run the schedule" part in section 13.

## 3.12.4: manual quick start for the ready-made download

- The top of the manual now says that the downloads on the Releases page
  include Python and everything else, so you skip installing Python and the
  zip steps. It lists each download, how to start it, the first-run security
  prompt, and where to continue (section 5).
- Sections 1 and 3 of the manual, and the README's requirements, now say
  Python is only needed when running from source.
- No changes to the app itself.

## 3.12.3: GitHub build updates

- GitHub's build and test workflows use the Node.js 24 versions of their
  actions (`checkout@v6`, `setup-python@v6`, `upload-artifact@v6`,
  `download-artifact@v7`, `softprops/action-gh-release@v3`). GitHub removed
  Node.js 20 from its runners, and the old versions printed deprecation
  warnings and would eventually stop working. Same for the community
  library's two workflows.
- Tests and the release step run on `ubuntu-24.04` instead of `ubuntu-latest`,
  which moves to Ubuntu 26 on its own. The Linux and Raspberry Pi builds stay
  on Ubuntu 22.04 so they keep running on older systems.
- A new test fails if a workflow goes back to an old action version or to
  `ubuntu-latest`.
- No changes to the app itself.

## 3.12.2: community library setup fix

- **Fix in `tools/community-library/README.md`:** it said to protect the
  library repository's `main` branch. That blocks the **Build index** workflow,
  which saves the updated pattern list to `main` after each merge, so new
  patterns would never appear. The step is removed: on a repository you own,
  others can only propose patterns by pull request and only you can merge.
- No changes to the app itself.

## 3.12.1: code review fixes

- **Security: a shared patterns file could make the app computer request any
  address on the home network.** Importing a file with **Replace mine** took
  the community library's address from the file, and opening Patterns ›
  Community then fetched from wherever it pointed (a router's admin page, for
  example). Now the address is an Administrator-only household setting; imports
  never change it and exports leave it out. It must be `https://` (plain http
  only for this computer itself), with no `?`, `#` or user name, and redirects
  are refused instead of followed.
- **A small PNG could make the app use gigabytes of memory.** Images other
  than JPEG are decoded at full size; one 136 KB PNG took about 860 MB. Images
  over 40 megapixels that aren't JPEGs are now refused before decoding, with a
  message. JPEGs (phone photos) are unaffected.
- **Home Assistant: changing the brightness of an off light did nothing.**
  Home Assistant sends only a brightness change, which the app refused while
  the lights were off. The `levels` webhook takes `"on": true` to turn the
  lights on first (tonight's pattern), and the package sends it.
- **Home Assistant: no more "invalid effect" log entries** every 30 seconds
  while the lights were off or a music show ran; the package now reports a
  pattern only when it's one of yours.
- Viewers can no longer send a 30 MB photo upload (refused by size before it
  is read); this computer's addresses are kept for a minute, so Settings opens
  quickly even with a slow name server; and on Windows, when the app runs from
  Python, **Let phones in** says that it unblocks Python itself.
- A refused redirect's connection is now closed.
- 13 new tests (312 total).

## 3.12.0: Home Assistant, whites, recreate, playlists, community library

Five additions, each answering a common complaint from Trimlight owners.

- **Home Assistant and Apple Home.** A new `status` webhook reports what the
  lights are doing without changing anything (with GET or POST; not written
  to the activity list), and every webhook now replies with the full state:
  on/off, pattern and its internal name, why, brightness, speed, and your
  pattern list. `tools/home-assistant/eaveluxos.yaml` is a ready-made Home
  Assistant package: the house lights as a light with brightness and your
  patterns as effects, a pattern sensor, and flash and Return to schedule
  scripts. Through Home Assistant's HomeKit Bridge the light appears in Apple
  Home.
- **Whites by color temperature.** Create and Paint have six whites,
  Candlelight (2200 K) to Daylight (6500 K), and a Warm–Cool slider, mixed
  from red, green and blue (Trimlight bulbs have no white chip) and adjusted
  by the app's color correction like every color.
- **Recreate with my colors.** Every built-in effect can be opened in Create
  with its colors and the closest animation, to recolor. Built-in effects'
  colors are fixed in the controller, so this makes a new pattern that moves a
  little differently, and says so.
- **Playlists.** A rule can give each pattern its own time ("Its own time for
  each pattern": Christmas 10 minutes, Snowfall 5, Warm white 15, then again).
  In a settings file: `rotate_each`. Weather rules can use it too. Existing
  rules are unchanged.
- **Community library.** Patterns › Community lists patterns shared by other
  owners in the public GitHub repository `ThinkTank4n6/eaveluxos-patterns`:
  search, Try, Add to my patterns. Only that pattern is added. The app
  computer fetches the list only when it's opened, over verified HTTPS, with
  size limits; only known fields are kept and each pattern is checked like one
  saved by hand. `tools/community-library` is the repository's starter kit:
  four sample patterns, a checker that builds the index, and GitHub workflows
  that check pull requests and rebuild the index after a merge.
- Color strips now have a thin outline, so white sections show on white cards.
- 34 new tests (299 total).

## 3.11.5: house photos processed by the app; phone connection help

- **Fix: house photos could still come out garbled (stripes) on some
  computers.** The browser now uploads the original photo untouched, and the
  app computer turns it upright, shrinks it and saves it with Pillow, on its
  processor. The browser's graphics never touch the pixels. The browser
  still does it only for files the app computer can't read (an iPhone HEIC
  photo) or when the app runs from source without Pillow, with the 3.11.2
  checks. Original photos up to 30 MB are accepted from signed-in users.
- **New: Settings › Phones and other computers › "A phone can't open it?"**
  Steps to check, and on the app computer **Check this computer**: on
  Windows it reports a network set to Public, firewall rules blocking the app
  (often from pressing Cancel when Windows first asked) and a missing allow
  rule. **Let phones in** switches off the block rules and allows the app's
  port on Private networks, after one Windows permission prompt. It never
  changes a network from Public to Private; the steps for that are shown. On a
  Mac or Linux it shows where to allow the app.
- The address phones use now comes from the network adapter this computer's
  internet traffic uses, with any others listed below it (VPNs and virtual
  adapters could make the old guess wrong). The card says what a working
  address shows: a sign-in page.
- Pillow is now bundled with the app and installed in Docker.
- 20 new tests (265 total).

## 3.11.4: the lights' pattern is checked too

- **Fix: a pattern changed outside this app was never put back.** Every 5
  minutes the app checks each controller, but it only looked at on, off or
  Timer mode. Someone picking another pattern in the Trimlight app, or a
  power cut dropping a pattern that was only previewed, went unnoticed all
  night. The check now also compares the pattern the controller reports as
  running (`currentEffect` in Trimlight's API) with what this app sent, and
  restores it after two readings in a row disagree, the same as for on and
  off.
- If a controller reports a pattern back differently from how it was sent
  (so it would look "changed" every time), the app restores it once, then
  notes it under Controllers and activity and checks only on and off until
  the next pattern or night. Controllers that don't report the running
  pattern are checked as before.
- `main.py make-cert`: the HTTPS key is always created private. A leftover
  temporary file from an interrupted run could have kept looser permissions.
  The key and certificate are now swapped in together, so a failure can't
  leave a mismatched pair.
- Start automatically on Linux: a folder name containing `%` or `$` no longer
  breaks the login service (systemd treats those as placeholders).
- 6 new tests (245 total).

## 3.11.3: code review fixes

- **Fix: an edited pattern could be silently ignored until the next scheduled
  change.** If you saved settings while the app was in the middle of sending
  a command, the send that was already under way marked itself as done and
  cancelled the resend of your new settings. Now a send only counts as done
  if no new settings arrived while it ran. (Stopping a music show and
  "Back to the schedule" had the same race.)
- **Fix: east of UTC (Australia, New Zealand, Europe in summer), morning and
  after-midnight windows were missing** from the week view, the safety net's
  copy, the rule check and the "next show" lookup. They still ran live.
- **Fix: clearing the security-flash pattern during a flash broke the app**
  (the scheduler and Home screen failed until the flash would have ended).
  The flash now just ends.
- **Fix: a network hiccup while saving a pattern with runs over 60 bulbs could
  save it twice** on the controller (an orphan copy using one of its 60
  spaces), and permanently switched to 60-bulb runs. The smaller retry is now
  sent only when Trimlight actually refused the request.
- **Fix: a controller added to the list (or set up on the Lights tab) wasn't
  switched on** until the regular check repaired it about 10 minutes later.
- **Safety net: the Trimlight app's own timers now hold the copy back.** Its
  daily timers, or its calendar events on the coming nights, would also run
  while the controller rests in Timer mode and turn the lights on when the
  schedule says off. The copy is still written, but shows Not armed (and the
  controller rests in Off) until they're off. Calendar events on other dates
  no longer count.
- On, Off, flash and other buttons no longer wait for a safety-net update or
  controller read-back; the scheduler does those on its next pass.
- Weather set to "either": a weather station that's down no longer throws
  away a good forecast (and the reverse).
- `main.py backup` creates the copy private from the start (it holds your
  credentials); before, it was readable by others for a moment.
- `main.py allow-host` no longer says a restart is needed (the running app
  picks up the list right away).
- The Copy button's keyboard hint no longer uses the deprecated
  `navigator.platform`.
- Manual: the safety net's timer copies have no year, so turn it off before
  you stop using the app for good.
- **Fix: "Back to the schedule" ended tonight's music show night.** A show
  night is part of the schedule, so it now keeps running, and one skipped
  earlier tonight (by choosing a pattern or stopping the show) comes back. A
  show started from the Music button still ends.
- **Fix: in Samoa, Tonga and Kiribati (UTC+13/+14), sunrise and sunset were a
  day off,** so every sun-based rule ran on the wrong date.
- **Fix: a weather rule with `rotate = "nightly"` always showed its first
  pattern** (labeled "every 0 min"). It now takes the next pattern each night.
- Fix: a rare crash when the schedule's window cache was cleared by one
  thread while another read it.
- Fix: a saved pattern referenced only by its controller id could take the
  brightness and speed of an unnamed pattern on the controller for the
  sliders.
- 18 new tests (239 total).

## 3.11.2: Start automatically and house photo fixes

- **Fix: "Start this app when the computer starts" showed "Something went
  wrong"** (since 3.10.0, on every system). An import added for the Quit
  button hid the app's start-at-login code from the rest of the settings
  handler. A new test now fails the build if that kind of import comes back.
- **Fix: an uploaded house photo could show as solid green.** On some
  graphics drivers the browser garbles a photo while shrinking it on the
  graphics card. The app now shrinks photos in regular memory, checks the
  result isn't one flat color, tries the browser's other image decoder if it
  is, and otherwise explains what to do instead of saving a bad photo.
- Replacing a photo keeps the rooflines traced on the old one until the new
  photo has actually been read, so a failed upload no longer removes them.
- Photos are saved all at once (written to a temporary file, then swapped
  in), so one can't be read half-written.
- 6 new tests (221 total).

## 3.11.1: Mac setup fix

- **Fix: on a Mac, setup failed with "Trimlight didn't accept these: …
  CERTIFICATE_VERIFY_FAILED … unable to get local issuer certificate".** The
  keys were fine: the Mac app bundles its own OpenSSL, which looks for the
  list of trusted certificate authorities in a folder that doesn't exist
  inside the app, so every secure connection failed. The app now also trusts
  Mozilla's list (the `certifi` package, bundled with the app) and, on a Mac,
  the list macOS ships. Certificate and name checks stay on. The same problem
  silently broke weather rules and the place search on Macs; both are fixed.
- Setup no longer blames your keys when Trimlight couldn't be reached: it says
  "Couldn't check these with Trimlight", and a failed certificate check says
  it isn't a problem with your keys.
- 7 new tests (215 total).

## 3.11.0: controller cards on the Lights tab

- **Accounts with several controllers** (for example House and Deck) now see a
  card for each one at the top of the Lights tab, like the Devices list in the
  Trimlight Edge app: name, online or offline, what its lights are doing (On,
  Off or On its own timer), bulb count, and "Not run by this app" for one
  that's ticked off. Tap a card to manage that controller; the heading shows
  its name. This replaces the small drop-down list.
- Switching controllers with unsaved changes (ports, name, chip, color order)
  asks first, instead of silently dropping them.
- The status at the top right (and its On/Off buttons) now loads on every
  tab and refreshes every minute. It used to say "Starting…" until Home or
  Music had been opened.
- A user's name with "&" or "<" in it no longer shows garbled in the "Delete
  user?" question.
- 5 new tests (208 total). The test stand-in for Trimlight's cloud can now
  hold several controllers.

## 3.10.0: On, Off and Quit at the top of every screen

- **On** and **Off** buttons next to the status at the top right, on every
  screen. On uses tonight's scheduled pattern (or the next one on the
  schedule, then the last pattern turned on by hand, then Warm white). Both
  last until the next scheduled change, like Home's Turn on and Turn off. The
  button matching what the lights already do is grayed out; Viewers don't see
  them.
- **Quit** button, shown only on the computer the app runs on.
- **Fix: Quit now really quits when the app starts at login on Linux or
  macOS.** The login service restarted the app as soon as it exited; Quit now
  asks the service to stop. It starts again at the next login. In Docker,
  Quit explains how to stop the container instead.
- On phones the three buttons show as icons, and below 400 px wide the header
  shows the logo without the name, so it never scrolls sideways.
- 13 new tests (203 total).

## 3.9.0: music shows

- **New Music tab.** Trimlight's controller makes the lights dance to music
  on its own, but its music mode can only be switched on in the Trimlight
  app over home Wi-Fi; Trimlight's cloud has no music controls. Until now this
  app would notice the change and put the schedule back mid-song. **Start a
  music show** (for a set time or until stopped) and this app sends nothing to
  the controller (no patterns, checks or timer copies) until the show ends,
  then sends the scheduled pattern in full.
- **Show nights:** planned shows with dates, days and sunset or clock times,
  like schedule rules. Stopping one ends it for that night only.
- A security flash still interrupts a show. Choosing a pattern or Return to
  schedule ends it. Brightness and speed are left to the Trimlight app during
  a show.
- Home and the status pill say *Music show* while one runs.
- Webhook and Home Assistant actions `music` and `stop_music`.
- Manual section 16, Music shows: how to start the controller's music mode,
  and wiring a computer to the controller's aux input. Later sections are
  renumbered.
- `tools/music-capture/`: a guide and a report tool for recording how the
  Trimlight app switches music mode on over the home network (research for a
  later version). The tool reads pcap and pcapng captures and needs nothing but
  Python.
- 22 new tests (190 total).

## 3.8.1: security and reliability fixes

- **Security: a request hidden in the body of another request is no longer
  run.** Through a reverse proxy that reuses its connection (Caddy does by
  default), an outside request could carry a second request that the app
  took as coming from this computer, with full Administrator rights. Every
  request body is now read in full, and once a connection has carried a
  proxied request, nothing else on it counts as this computer.
- **Daylight saving: the night clocks fall back no longer turns the lights on
  a second time.** A rule ending between 1:00 and 2:00 that night switched
  off, then on again an hour later. Schedules now compare real moments, not
  clock readings, and a security flash lasts its real length across the change.
- **Weather never holds up the lights.** A slow National Weather Service
  could stall scheduled changes, buttons and the Home screen for up to a minute.
- **Never two schedulers:** a copy started while another was still starting
  no longer moves to the next port and runs alongside it, and moving to a new
  port waits for the old scheduler to stop and stops a new copy that fails.
- **Safety net:** a timer copy changed or cleared in the Trimlight app is
  noticed at the next check (about 5 minutes), and the app drives the lights
  itself until it has copied it again. A copy that fails halfway is taken back
  instead of left half old, half new.
- **Import:** Replace everything keeps your house map and safety-net
  settings (exports don't include them). Add to mine keeps imported rules on
  their own pattern when a pattern with the same name already exists here.
- **Database:** a full disk, a locked file or a folder that can't be written
  no longer gets the database set aside as damaged and settings restored from
  the last good copy; the app reports the problem and changes nothing.
- **Sign-in:** behind a proxy, failed sign-ins are counted per visitor instead
  of for everyone at once (IPv6 per /64). "Require signing in on this
  computer" stays on if the encryption key is lost.
- Status reads no longer change anything; `reset-password` for a new account
  no longer signs everyone else out; a full disk while writing the recovery
  copy no longer stops a save from taking effect; bad numbers in an address
  give a clear error instead of "Something went wrong".
- "Snow Showers" counts as snow only, not rain. The Lights tab reads several
  controllers at once.
- README and manual: what a reverse proxy must send (nginx needs one extra
  line), and when to require signing in on this computer.
- Housekeeping: one version number for the app (`eaveluxos/version.py`), so the
  Trimlight and weather requests stop reporting "3.1"; the deprecated
  `document.execCommand` copy fallback and the `apple-mobile-web-app-capable`-only
  tag are replaced; two messages no longer point to a command and a file that
  don't exist any more.
- 24 new tests (168 total).

## 3.8.0: gamma-corrected colors

- **Color correction (gamma)** on the Lights tab. Colors picked on a screen
  often look pale on LEDs; with correction on, each color channel is sent as
  `255 × (value ÷ 255) ^ gamma` (gamma 1.0–3.5, 2.2 by default), so the house
  looks closer to the screen. A channel that's on never drops to 0. Off by
  default; Administrators only.
- **Converter:** pick a color to see it as picked and as sent (hex and RGB),
  and show either one on the house for 15 minutes.
- Applies to your own patterns everywhere they're used (schedule, Try, safety
  net, saving to the Trimlight app). Built-in effects, saved-pattern
  references and patterns imported from the Trimlight app are sent unchanged.
  Swatches and previews always show the colors as designed.
- **Exact colors** in Create skips correction for one pattern. Patterns
  imported from the Trimlight app get it automatically.
- 10 new tests (144 total), including one that checks the browser converter
  gives the same numbers as the server.

## 3.7.2: editable zones

- **House map zones can be edited:** each zone has an **Edit** button to fix
  its name or first and last bulb (for example after a counting mistake),
  with **Light these bulbs** to check it on the house before saving, and
  **Use the finder's range** to take the bulb finder's selection.
- **Release notes appear once.** The four build machines used to attach their
  files to the release one by one, each adding its own "Full Changelog" line.
  Now one final job attaches everything, and only when all four builds
  succeeded.
- 2 new tests (134 total).

## 3.7.1: controller backups on Windows

- **Fix:** controller backups made in quick succession could overwrite each
  other on Windows, whose clock can report the same microsecond twice. Each
  backup now gets a name of its own (found by GitHub's new Windows test run).
- 1 new test (132 total).

## 3.7.0: one data folder on Windows

- **Windows keeps all data in `%LOCALAPPDATA%\EaveLuxOS`**, for every version
  and every copy of the app (source or `.exe`). Updating is just unzip and
  start; no more copying the `data` folder, and no more starting from scratch
  when you forget.
- **First start brings your settings over** from the earlier version's
  `data` folder: its own, or the most recently used one in a sibling version
  folder (for example `Downloads\eaveluxos-3.6.0\eaveluxos\data`). Only
  folders next to an EaveLuxOS program count. The database is copied with
  SQLite's backup (safe even mid-write), `secret.key`, photos and backups as
  files. The old folder is never changed, and it only happens once.
- **Start automatically follows the copy you run** on Windows, so an update
  doesn't keep starting the old version at login.
- **Portable mode:** an empty `portable.txt` next to the app keeps data in
  `data` next to it (USB sticks).
- Mac, Linux and container installs are unchanged.
- 10 new tests (131 total).

## 3.6.1: Windows fixes

Found by running the tests on Windows.

- **Damaged database recovery works on Windows.** A connection to the damaged
  file stayed open, so Windows refused to move the file aside and the app
  couldn't start. It's now closed first.
- **Text files are always read and written as UTF-8.** Windows otherwise
  uses its own code page, which fails on characters such as "–" or "✓" (for
  example in the hardware test report).
- **The Linux .tar.gz keeps the program executable** even if it's packaged on
  Windows.
- `.gitattributes` keeps the Mac and Linux launchers' line endings correct when
  the project is committed from Windows.
- Tests run on Windows: permission-bit checks only on Mac and Linux, the HTTPS
  test uses the app's own `make-cert` instead of `openssl`, and GitHub now runs
  the tests on Windows as well as Linux.

## 3.6.0: several schedules a day

- **Morning and evening schedules on the same day**, like the Trimlight Edge
  app's timers (for example 6:00 AM → sunrise and sunset → 11:00 PM). The
  scheduler already switched between them, but the app showed only one
  window per day, warned that the morning rule "never runs", and the safety
  net copied only one window per day to the controller. Now Home (This week),
  Schedule (Coming up), the rule check and the safety net all use every
  stretch of the day.
- Where rules overlap, the lower-priority one now also shows (and is copied to
  the controller) for the time the higher one leaves free, e.g. everyday
  lights from sunset until a New Year's Eve rule starts at 8:00 PM.
- **Fix:** a rule whose off time comes before its on time never runs longer
  than 20 hours. Before, "6:00 AM → sunrise" ran from 6:00 AM until the next
  day's sunrise (about 23 hours) on summer days when sunrise is before 6:00.
- **Add a morning schedule** button on the Schedule tab.
- 6 new tests (121 total).

## 3.5.1: getting API credentials

- Manual section 2 now has step-by-step **How to obtain API credentials**,
  using Trimlight's self-service page
  (https://trimlight.ledhue.com/trimlight/v1/api-credentials/apply): sign in
  with your Trimlight account email and password, or an emailed code, then
  **Get API credentials**. Contacting Trimlight support is the fallback.
- The setup assistant, Settings › Trimlight account and the README link to
  that page.

## 3.5.0: bulb painter

- **Paint bulbs** in Create: paint single bulbs (click; Shift-click for
  everything between), ranges, House map zones, or every Nth bulb with a
  chosen width, within one repeat of the sequence or across the whole house.
  Undo, fill, zone off, any color, landmarks marked on the strip, and the
  animated preview follows along.
- The painted pattern is turned back into the controller's color runs (at
  most 30 runs of up to 90 bulbs), with a live slot count; past 30 the app
  explains why and won't apply it.
- Approach adapted from Trimlight Home Studio (MIT License; see LICENSE).
- 2 new tests (114 total).

## 3.4.1: Manual button and license footer

- **Manual** in the ribbon: the full manual inside the app, with clickable
  contents and a "Find in the manual" box. It's readable on every computer and
  phone, and ships inside the installers and the container image.
- **Footer on every screen** (including sign-in): the version, "Copyright (c)
  2026 Christopher A. Tankelewicz (ThinkTank4n6)" and a link to the MIT
  License text.
- A small Markdown renderer (`static/markdown.js`) that escapes all text and
  allows only safe links.
- 5 new tests (112 total).

## 3.4.0: accounts, rooflines, container

- **Fix: changing a password now signs out every other device.** Before, a
  lost phone that was signed in stayed signed in after the owner changed the
  app password.
- **Accounts and roles:** each person signs in with a user name and password
  as an **Administrator**, **Editor** or **Viewer**, enforced by the server on
  every request. At least one active Administrator always remains (the app
  refuses to demote, disable or delete the last one). The old app password
  becomes the password of the Administrator account `admin`, and signed-in
  devices stay signed in as it. New `main.py users`; `reset-password NAME`.
- **Short sign-ins:** 8 hours without use by default (Administrators can pick
  1 hour to 7 days), and never more than 7 days after signing in. Any change
  to an account signs it out everywhere.
- **House map rooflines:** front, right, back, left and shed views; automatic
  roofline detection from each photo (in the browser), point-by-point
  adjustment with mouse, touch or keyboard, ridges, wire-only stretches, and
  a flat diagram of every side with landmarks, downloadable as SVG. Adapted
  from Trimlight Home Studio (MIT License; see LICENSE).
- **Container:** `Dockerfile` and `compose.yaml` that run as an unprivileged
  user (uid 10001) with a read-only file system, no capabilities and
  `no-new-privileges`, listening on 127.0.0.1 unless `BIND_ADDRESS` is set.
  `EAVELUXOS_DATA_DIR` and `EAVELUXOS_ALLOWED_HOSTS` are new settings.
- 16 new tests (107 total).

## 3.3.0: security hardening

- **Reverse proxies and tunnels:** a request that reaches the app through
  Caddy, nginx, Tailscale Serve, cloudflared or another proxy on the app
  computer is no longer treated as "this computer". Before, such requests came
  from 127.0.0.1 and were signed in automatically, without a password.
- **Passwords:** scrypt (memory-hard) replaces PBKDF2. Older hashes still work
  and are upgraded at the next sign-in. Wrong current passwords on the
  password screen now count toward the sign-in limit.
- **Encrypted secrets:** values in the secrets table (Trimlight Client ID and
  Secret, password hash, webhook token) are encrypted with AES-256-GCM, bound
  to their row. Existing values are encrypted at the first start. Key in
  `data/secret.key` or `EAVELUXOS_SECRET_KEY`. Without the `cryptography`
  package the app keeps working unencrypted and shows a warning.
- **Sign-ins** last 30 days after last use (was 180 days, fixed). Existing
  sign-ins are shortened.
- **Password again for security changes from phones:** Trimlight account,
  webhooks, port, start automatically, and the local-password option
  (confirmed for 5 minutes per sign-in).
- **HTTPS made easy:** `main.py make-cert` makes a self-signed certificate.
  The sign-in page warns when the connection isn't encrypted.
- 14 new tests (91 total).

## 3.2.2: Mac .dmg, Linux .deb, Raspberry Pi

- **Mac:** `EaveLuxOS-macOS.dmg` with a real **EaveLuxOS.app** to drag to
  Applications.
  - It runs as a background app with no Dock icon.
  - It's re-signed ad hoc after setting its version (Apple-silicon Macs
    require a valid signature).
  - Settings are kept in `~/Library/Application Support/EaveLuxOS`, never
    inside the app bundle.
- **Linux:** `eaveluxos_<ver>_amd64.deb` installs to `/opt/eaveluxos`, with a
  menu entry, icon and `eaveluxos` command. `EaveLuxOS-Linux-x86_64.tar.gz`
  is the portable version.
- **Raspberry Pi:** `eaveluxos_<ver>_arm64.deb` and a `.tar.gz` for 64-bit
  Raspberry Pi OS, built on GitHub's arm64 runner.
- **Older systems:** Linux builds run on Ubuntu 22.04, so they also work on
  Raspberry Pi OS and other systems with older system libraries.
- The `.deb` was installed, run and removed in testing. 3 new tests
  (77 total).

## 3.2.1: executables and GitHub

- **Standalone executables:** Windows, macOS and Linux builds that need no
  Python, made with PyInstaller (`packaging/build.py`).
  - Double-clicking starts the app and opens the browser.
  - Data is kept next to the executable, with the per-user folder as a
    fallback.
  - Start-at-login and port changes launch the executable itself.
  - Windows gets a no-console `EaveLuxOS.exe` plus `EaveLuxOS-cli.exe` for
    commands.
- **GitHub Actions:**
  - Tests run on every push.
  - Pushing a `v*` tag tests, builds all three executables and publishes a
    release.
- **`.gitignore` keeps the private `data` folder** (credentials, password
  hash, photos, backups) out of the repository. A test confirms it with git.
- 2 new tests (74 total).

## 3.2.0: EaveLuxOS

- **New name: EaveLuxOS, the Intelligent Lighting Control Platform.** LumaOS
  was dropped because "LUMA" and "LUMA-NET" are registered trademarks for
  lighting products and lighting-control software.
- **New logo:** a lavender bulb under a roofline on a navy tile. The app icon
  is the symbol only; the header uses a slightly bolder version so the lines
  stay crisp at small sizes.
- **Renamed:**
  - launchers: `Start EaveLuxOS.bat`, `Start EaveLuxOS.command`,
    `start-eaveluxos.sh`
  - code package: `eaveluxos/`
  - database and log: `eaveluxos.db`, `eaveluxos.log`
  - start-at-login entries
- **LumaOS and Trimlight Scheduler installs carry over by themselves:**
  - The database is renamed (from `lumaos.db` or `trimlight.db`).
  - The per-user data folder is renamed.
  - Start-at-login entries under either earlier name are replaced.
  - Signed-in phones stay signed in.
  - Service files from either earlier name are still recognized.

## 3.1.0: LumaOS

- **New name: LumaOS, the Intelligent Lighting Control Platform** (formerly
  "Trimlight Scheduler"). The product name no longer uses another company's
  trademark; Trimlight is mentioned only to say which hardware LumaOS works
  with.
- **Renamed:**
  - launchers: `Start LumaOS.bat`, `Start LumaOS.command`, `start-lumaos.sh`
  - code package: `lumaos/`
  - database and log: `lumaos.db`, `lumaos.log`
  - start-at-login entries, and the name on phones' home screens
- **Existing installs carry over by themselves:**
  - `trimlight.db` is renamed on first start.
  - The per-user data folder is renamed.
  - An old start-at-login entry is replaced with the LumaOS one.
  - Signed-in phones stay signed in, because the token moves to the new
    storage key.
- **New logo:** a lavender bulb on a navy tile (`icon.svg`, plus PNG
  home-screen icons for iPhone and Android, and `logo-mark.svg` in the
  header). The app icon shows the symbol only, so it stays legible at
  home-screen size.
- 2 new tests (71 total).

## 3.0.0: SQLite storage, version history, hardware test

- **Settings, patterns, schedule, map, credentials and sign-ins now live in
  one SQLite database,** `data/lumaos.db` (standard library; nothing to
  install).
  - Every save is a single transaction, so a crash or power cut can't leave
    half a file.
  - The revision check runs inside the transaction, so the app and
    command-line tools can't overwrite each other's changes.
  - The file is private to your account (chmod 600; ACL on Windows).
  - A plain-text recovery copy is kept. A damaged database is set aside and
    rebuilt from it, with a warning.
- **Automatic import of older installs:** the first start imports 2.x JSON
  files (or 1.x config.toml / .env). The old files are kept, renamed
  `….migrated-….json`.
- **Version history:** every save is kept (last 100). Settings › Version
  history restores the patterns, schedule and house map from any save, and
  the restore is itself saved, so you can switch back.
- **No more hand-editing:** `python3 main.py allow-host NAME` replaces editing
  the settings file for allowed host names.
- **`python3 main.py backup FILE`** copies the whole database safely while the
  app runs.
- **`python3 main.py hwtest`:** a guided test on your real controller.
  - It checks the clock, bulb numbering, 90 vs 60 bulbs per color, saving to
    the Trimlight library, port off, the controller's own timer (the safety
    net) and the command rate.
  - It backs up first, asks before every change, always cleans up (even on
    Ctrl+C), and writes a shareable report.
- Found while testing: the hardware test's cleanup steps shared a variable
  (Python late binding), so one test pattern would have been left on the
  controller. Fixed, with a regression test.
- 69 tests.

## 2.4.0: open-issues sweep

1. **No more lost settings from a typo.** A settings file that can't be read
   (usually from a hand edit) used to start the app on factory defaults, and
   the next save overwrote everything. Now the last good copy is restored,
   the edited file is kept as `settings.damaged-….json`, and the app names the
   line with the error.
2. **Safety net:** normal nights now run from the controller's own timer, so
   the lights go off on time even if the computer dies mid-evening. After a
   manual change, weather or a flash, the app keeps control for the rest of
   that night. It never switches the controller to Timer mode mid-window,
   because that behavior isn't confirmed on hardware.
3. **Startup failures are visible.** Windows shows a message box. A read-only
   app folder now falls back to the per-user data folder instead of failing.
4. **Windows file privacy:** the secrets and sessions files get an access list
   allowing only this user and SYSTEM, since chmod has no effect on Windows.
5. **Webhook tokens are refused in the URL.** Send them in the `X-Token`
   header or a JSON `"token"` field. Webhooks also accept only the six
   documented actions.
6. **Automatic 60-bulb fallback:** if the cloud refuses more than 60 bulbs per
   color slot, long runs are split (same look) and the limit is remembered.
7. **Safety-net syncs wait** if a scheduled change is less than 3 minutes
   away, so they can't delay it.
8. **Optional password on the app computer itself**, plus
   `python3 main.py reset-password` for recovery.
9. **Optional HTTPS:** put your own `cert.pem` and `key.pem` (for example from
   mkcert) in `data/tls`. TLS handshakes run per connection, so a stalled
   client can't block others.
10. **The day bar's cache** is keyed by a settings generation counter instead
    of `id()`, which Python can reuse.

14 new tests (63 total).

## 2.3.2: third code review (browser security and new features)

Security
- **Sign-in no longer uses a cookie.** Browsers send cookies to every port on
  the same host, so a phone's session token was also sent to other web apps
  on the same computer. The token now lives in the browser's per-origin
  storage (scheme, host and port) and travels in an `X-Session` header. The old
  cookie is cleared at sign-in. Phones sign in once after updating.
- **A signed-in phone can no longer change server or network settings**
  (allowed hosts, web host or port) through the settings document. The port
  has its own checked endpoint; allowed hosts are editable only in the file.
- **Stricter browser policy:**
  - CSP now adds `object-src 'none'`, `base-uri 'none'` and
    `form-action 'self'`.
  - New `Cross-Origin-Opener-Policy` and `Cross-Origin-Resource-Policy:
    same-origin` headers stop other sites from opening the app's pages or
    embedding its images and data.
  - New `Permissions-Policy` header.
  - Photos load through the authenticated API.

Bugs
- **Previews expire.** The bulb finder (10 minutes after the last change),
  pattern tries and color tests (15 minutes) return to the schedule by
  themselves. Before, a forgotten highlight replaced the lights until the
  window ended.
- **Nightly rotation counts only the nights a rule runs,** so "Fri and Sat"
  rules keep their order.
- **Safety net records ownership after each write.** A network failure
  part-way through a sync no longer leaves timer entries the app forgets it
  made.
- **The safety net keeps the controller's original state.** The backup from
  before the app ever wrote is now kept permanently. Backup names are
  unique, and failed removals are retried every 30 minutes instead of every
  few seconds, so retries no longer churn through backups.
- **Moving ports works from desktop terminals.** "Restart on new port" no
  longer exits when the app was started from a Linux desktop terminal, where
  `INVOCATION_ID` is set. Only the app's own service entries count as
  supervised.
- **Manual changes right after startup are kept.** A change made in the app's
  first seconds is no longer dropped by the first schedule check.
- The rule check is cached per settings change and day, and the length of
  house-side names is validated.
- 5 new regression tests (49 total).

## 2.3.1: choose the port

- **Settings › App address:** change the web port. The app checks the port
  is free, starts a copy on it, waits until that copy answers, then closes
  the old one. The schedule pauses only for those seconds, and if the new
  copy fails, everything stays as it was.
- **Busy ports are handled at startup:** if another program already uses the
  saved port (for example 8787), the app moves to the next free port,
  remembers it, logs why, and opens the browser there. Before, it failed
  silently when started in the background.
- **Windows:** the port is now claimed exclusively. Windows otherwise lets two
  programs bind the same port, with both receiving garbled traffic.
- `python3 main.py port NUMBER` for computers without a screen.

## 2.3.0: house map, zones, nightly patterns, safety net

- **House map tab:**
  - A bulb finder that lights one bulb or a range, with everything else dark.
    It steps by 1, 5, 10 or 25 and can update the house as you move.
  - Photos of each side of the house, with pins you place on them.
  - Named landmarks and named zones.
  - Photos stay on the app computer and are never exported.
- **Paint by zone** in Create: color whole sections in one step. A counter
  shows how many of the 30 color slots are used.
- **A different pattern each night:** rules can cycle their patterns nightly,
  starting from the first night of the date range.
- **Rule check:** a rule that another rule always beats now shows "Never runs
  in the next year", with the reason and the fix.
- **Safety net (optional):**
  - Copies the next 3 to 14 nights into the controller's own calendar timers,
    so the lights still run if the computer or internet is down.
  - Backs up the controller before every change and only touches its own
    "Auto" timers and patterns.
  - Reads every write back and removes them on any mismatch.
  - Warns about Trimlight app timers that would also run.
  - Between windows, the controller rests in Timer mode only while a verified
    copy covers today.
- 11 new automated tests (44 total), including rollback when the controller
  reads back differently, a full pattern library, and never touching the
  user's own timers.

## 2.2.0: checked against Trimlight's user guide

- **Zone off (✕):** the designer now has the Trimlight app's X. Those bulbs
  stay dark and are skipped by any movement (the API's `disable` flag).
  Patterns imported from the Trimlight app keep their X slots. Before this,
  they became black, which moves with the animation.
- **Up to 90 bulbs per color**, matching the guide (was 60).
- **Designer tips from the guide:** a warning when Comet or Wave has a color of
  5 or fewer bulbs (they won't run), and a tip for slowing a fast chase.
- **Wording matches the Trimlight app:** "Sequencing spacing" and "Reverse
  direction".
- **Lights tab:** warns before changing color order away from RGB or the chip
  away from UCS1903, the guide's standard settings.
- **Manual:**
  - New prerequisites: home Wi-Fi with the green "Network Connected" light;
    blue-light mode isn't reachable.
  - The Manual/Timer/Off modes explained, the Front Peak zoning example, and
    the controller troubleshooting steps.
  - What stays in the Trimlight app (music, groups, voice, firmware) and what
    a factory reset means.

## 2.1.0: code review release

Security
- Blocks DNS-rebinding attacks. Requests must name this computer, an IP
  address or a host the user listed; any other site trying to reach the app
  through the browser is refused.
- The setup code only works while setup is unfinished. Afterward, other
  devices need the app password.
- Signed-out devices no longer see setup details.
- Request bodies with a negative, malformed or oversized length are refused
  and the connection is closed. Before this, one bad request could hang a
  server thread or desynchronize a keep-alive connection.

Reliability
- Every 5 minutes the app reads the controllers back. If one was changed
  outside the app (power blip, Trimlight app), it's restored after two
  matching readings.
- The status page no longer waits on slow cloud calls, because commands and
  status use separate locks.
- Weather is checked on its own thread, so a slow weather service can't delay
  scheduled changes.
- Only one copy can run the scheduler. Launching twice opens the running copy,
  and the scheduler starts only after the app holds its port.

Correctness
- Settings carry a revision number. A save based on stale settings, for
  example from a second phone, is refused instead of silently overwriting
  newer changes.
- Settings are fully validated even before setup is finished.
- A chosen controller time is now kept as an offset. Before, the next status
  refresh replaced it within a minute.
- Forecasts that only say "chance of …" no longer trigger weather rules, and
  weather observations over 2 hours old are ignored.
- Start-automatically entries now handle folders with spaces (Linux) and
  special characters (macOS).
- Upcoming times, log times and clock messages show the house's time zone,
  not the viewing device's.
- Fixed a timer leak on the Date & Time screen.

Project
- MIT License. Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6).
- Added MANUAL.md, a step-by-step user manual.
- Added an automated test suite (31 tests) with a fake Trimlight cloud.

## 2.0.0
- Full point-and-click app with setup assistant, seven tabs, pattern designer,
  ports and bulbs setup, daylight saving modes, phone access and sharing.

## 1.x
- Command-line scheduler with sunrise/sunset, DST handling, weather rules,
  priorities, rotation and security flash.
