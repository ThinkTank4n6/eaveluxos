# EaveLuxOS for iPhone and Android (first test version)

The whole of EaveLuxOS runs inside the app, with no other computer. It is the
same code as the desktop version (`../eaveluxos`), shown in the app's window.

**What to test:** setup with your Trimlight Client ID and Secret, On and Off,
brightness, and showing patterns.

**What it doesn't do yet**
- No schedule. It starts paused, so it never changes the lights by itself and
  doesn't fight the EaveLuxOS on a home computer. If you tap **Resume the
  schedule** or **Run the schedule**, it follows the schedule only while the
  app is open.
- Nothing runs while the app is closed.
- The other tabs are there but haven't been checked in the app.

**Before it goes to customers**
- The Trimlight Client Secret is kept in the app's private folder but not
  encrypted: the encryption package has no iPhone or Android version. It
  belongs in the phone's own key store. An iPhone backup can include it.
- Targeting Android 17 needs a permission question for the home network.

## Build it

GitHub builds both on every pull request that touches them (Actions, Phone
apps). By hand, with Python 3.13, from this folder:

```
python -m pip install briefcase==0.4.8 pillow
python icons.py
briefcase run android     # or, on a Mac with Xcode: briefcase run iOS
```

Android: download **EaveLuxOS-Android-test** from the run's page, unzip it,
open the `.apk` on the phone and allow the install.

iPhone: add the **testflight** label to a pull request (take it off and add it
again for another build). GitHub builds the app, signs it and sends it to
TestFlight. It needs four repository secrets:

| Secret | What it is |
|---|---|
| `APPLE_TEAM_ID` | Team ID, from the Apple Developer account page |
| `APPLE_API_ISSUER_ID` | Issuer ID, from App Store Connect, Users and Access, Integrations |
| `APPLE_API_KEY_ID` | Key ID of a team key with Admin access, same page |
| `APPLE_API_KEY` | the text of that key's `.p8` file |

The app's Bundle ID is `com.thinktankforensics.eaveluxos-mobile`.
