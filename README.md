# EaveLuxOS
### The Intelligent Lighting Control Platform

By **Christopher A. Tankelewicz (ThinkTank4n6)** · MIT License · version 4.45.40

EaveLuxOS currently works with **Trimlight Edge** permanent-lighting controllers.
Its scheduling, mapping and design tools are built to grow to other brands.
*(Formerly "LumaOS" and "Trimlight Scheduler". Updating keeps all your settings.)*

**New here? Read [MANUAL.md](MANUAL.md)**, the full step-by-step guide.

> [!IMPORTANT]
> **Tested mostly on one set of controllers.** EaveLuxOS is built and tested
> by one person, mostly on his own Trimlight Edge controllers (firmware
> 1.17.77). Trimlight's controllers run different firmware, and newer
> firmware (for example 1.17.79, late 2026) works differently in places:
> some features have been checked on it only through owners' reports, and
> some not yet. So please try new features with an eye on your lights, and
> say when something doesn't work as [the manual](MANUAL.md) describes. You
> can see your controllers' firmware on **Setup › Lights & controller**. If
> something goes wrong, you may be asked for your log; the start of the
> manual says where to find it.

A free, point-and-click control app for **Trimlight Edge** permanent holiday
lights. It runs on any always-on computer in your home, such as a mini PC, a
spare laptop or a Mac mini. You use it from that computer's browser or from
your phone.

*EaveLuxOS is an independent community project. It is not made, endorsed or
supported by Trimlight. Trimlight and Trimlight Edge are trademarks of their
owner and are used here only to say which hardware EaveLuxOS works with.*

## What it does better than the Trimlight Edge app

- **Uses true sunrise and sunset times.** They are calculated for your exact
  location every day, and you can add offsets like "15 minutes after sunset"
  or use dusk and dawn.
- **Gets daylight saving time right.** By default it follows your time zone's
  official rules. You can also hold daylight time or standard time all year.
- **Sorts out overlapping schedules with clear priorities.** Holidays beat your
  everyday lights, and you decide the rest.
- **Finds holidays by itself.** Thanksgiving, Easter, Mother's Day, Hanukkah,
  Diwali, Lunar New Year and more are worked out every year, each with a
  themed playlist loaded that morning, plus any country's public holidays.
- **Speaks the RGB charts.** Type a color by name (crimson, forest green) or
  by code (FF1493, 255 20 147), paste a list, or browse all 141 named colors,
  each with a note on how it really looks on LED lights.
- **Shares patterns as a code or QR code.** Send a pattern (or a playlist) in a
  message; the other person pastes it and sees it before adding it.
- **Can react to weather.** For example, it can switch to a snowfall pattern
  when it's snowing (US National Weather Service, no account needed).
- **Rotates patterns.** It can switch among any number of patterns every few
  minutes.
- **Has a security flash.** Bright lights on demand, from a button, Home
  Assistant or a webhook, and then the lights go back to normal.
- **Alerts from your other systems.** Home Assistant, Frigate or Blue Iris can
  flash any pattern for a set number of seconds, on just one zone of the house
  (green over the porch for a package, red everywhere for an alarm), with
  ready-made alert patterns.
- **Severe weather alerts.** National Weather Service warnings for your
  location (tornado, winter storm and more) switch the lights to an alert
  pattern until the warning ends.
- **Score celebrations.** When your team scores, the lights flash its colors
  for a few seconds (ESPN's free live scoreboard), then go back to normal.
- **Gamma-corrected colors (optional):** LED colors look like the colors you
  pick instead of pale and washed out, with a side-by-side converter and a
  test on the house.
- **A bulb painter:** paint single bulbs, ranges, zones or every Nth bulb,
  in one repeat of the pattern or across the whole house, with a live count
  of the controller's 30 color slots.
- **Designs patterns with a live animated preview,** from colors you pick,
  141 named colors, or a few words describing it. You can also save designs into the Trimlight app's own library.
- **Lets you share patterns with other owners.** Export and import pattern
  files; your credentials are never included.
- **House map:**
  - A bulb finder that lights any bulb or range.
  - Photos of the front, both sides, the back and a shed (or any side you
    add), with pinned landmarks.
  - **Automatic roofline detection** from each photo, which you then adjust
    point by point, plus hand-traced ridges and "wire only" stretches.
  - A **flat diagram** of every side, with landmarks and bulb numbers, that
    you can download as an SVG.
  - Named zones you can paint in one step, each at its own brightness.
  - **House view:** preview any pattern animating on your house photo, and
    build **architectural scenes** by tapping bulbs (warm white above each
    window and peak, the rest dark).
- **A different pattern on each controller** at the same time, with its own
  motion, speed and brightness (with two or more controllers).
- **Accounts with roles:** Administrators, Editors (patterns, schedules, house
  map, light controls) and Viewers (look only).
- **A different pattern each night,** in any order you choose.
- **Playlists:** rotate patterns with their own time each (Christmas 10
  minutes, Snowfall 5, Warm white 15), or a different one each night.
- **Whites by color temperature,** from 2200 K candlelight to 6500 K daylight,
  for architectural lighting.
- **Recreate any built-in effect with your own colors.**
- **A community library** of patterns shared by other owners.
- **Home Assistant and Apple Home:** a ready-made Home Assistant package, and
  webhooks for motion sensors and automations.
- **Describe a pattern in words** ("cyberpunk rainy night"): built in and
  free, or with Claude using your own Anthropic API key.
- **Night curves:** whites warm up and the lights dim through the night
  (crisp at dusk, warm at 9 PM, a 15% glow after midnight).
- **Music from this computer (experimental):** the lights dance to music the
  app computer hears or plays, beat by beat, with no phone. The app talks to
  the controller directly on your home network, the way the Trimlight app
  does in music mode.
- **Mood follow (beta):** the app computer's microphone switches between
  calm, lively and party patterns as the music changes.
- **Music shows that don't get cut off.** Start a show (or plan show nights)
  and this app leaves the lights to the controller's music mode instead of
  switching them back to the schedule mid-song.
- **Optional backup timer:** copies the next nights into the controller's own
  timers, so the lights still run if the computer is off. It uses the
  patterns already saved on the controller and never saves its own, writes
  only when the controller is settled and no music show is near, backs it up
  first, verifies every write, stops itself if anything looks wrong, and never
  touches your own timers.
- **Local mode:** saves, puts back and deletes the controller's patterns,
  and sets its ports, over the home network, each change read back and
  checked. Nothing about patterns goes through Trimlight's cloud.
  Optionally, on/off and saved patterns go that way too, and a **Resync with
  Trimlight's cloud** button replaces the Trimlight app's sync.
- **Lightning and Snowflake (4.22):** add the Trimlight Pattern Library's
  storm flashes or falling snow to any pattern saved on the controller, set
  over the home network and checked on the controller.
- **Search features** from the top of every page: type "backup" or "eagles"
  and it opens that panel.
- **Stores everything in a local SQLite database,** with version history and
  one-click restore. Nothing has to live on the controller.
- **A guided hardware test** (`python3 main.py hwtest`) checks what only your
  real controller can answer, and writes a report.
- **Keeps your controller's clock correct.** It sends the correct time to the
  controller every day.

## What you need

1. **A Trimlight Edge controller** that is already set up in the Trimlight Edge app.
2. **A Trimlight API Client ID and Client Secret.** Trimlight issues these on
   request: sign in with your Trimlight account at
   https://trimlight.ledhue.com/trimlight/v1/api-credentials/apply
   and choose **Get API credentials** (see the manual, section 2). If that
   doesn't work for you, contact Trimlight support and ask for API access.
3. **A computer that stays on** (Windows, Mac or Linux) with
   **Python 3.11 or newer** (only if you run from source; the ready-made
   downloads under **Install** include Python). You can get Python from https://www.python.org/downloads/.
   On Windows, tick **"Add python.exe to PATH"** during installation.

## Install

### Easiest: download the installer (no Python needed)

Open this project's **Releases** page on GitHub
(https://github.com/ThinkTank4n6/eaveluxos/releases/latest), or
**ThinkTankForensics.com** (https://thinktankforensics.com/home.html, under
**Home projects**), and download the file for your computer.

**Windows:** `EaveLuxOS-Windows.zip`
- Unzip it into a folder you'll keep and double-click `EaveLuxOS.exe`.
- If Windows says "Windows protected your PC", click **More info › Run
  anyway** (the app isn't code-signed).
- Settings are kept in `%LOCALAPPDATA%\EaveLuxOS` (for example
  `C:\Users\you\AppData\Local\EaveLuxOS`), the same folder for every version,
  so updating is just unzipping the new version and starting it.

**Mac:** `EaveLuxOS-macOS.dmg` for Apple silicon (M1 and newer), or
`EaveLuxOS-macOS-Intel.dmg` for an Intel Mac. Apple menu › **About This Mac**
says which: "Chip: Apple M…" or "Processor: … Intel". (4.45.39 and 4.45.40
have no Intel download. It will end for good when GitHub stops offering the
Intel Macs it is built on.)
- Open it and drag **EaveLuxOS** into **Applications**.
- The first time, macOS blocks it because it isn't notarized by Apple. Open
  **System Settings › Privacy & Security**, scroll down, and click **Open
  Anyway** next to EaveLuxOS. On older macOS versions, right-click the app
  and choose **Open**.
- It runs in the background with no Dock icon; your browser opens to it. To
  stop it, use **Quit** (top of the screen).
- Settings are kept in `~/Library/Application Support/EaveLuxOS`.

**Linux PC (Ubuntu, Debian, Mint):** `eaveluxos_<version>_amd64.deb`
- Install with `sudo apt install ./eaveluxos_<version>_amd64.deb`, then start
  **EaveLuxOS** from the app menu, or run `eaveluxos` in a terminal.
- For other distributions, use `EaveLuxOS-Linux-x86_64.tar.gz`: unpack it and
  run `./eaveluxos`.

**Raspberry Pi (64-bit Raspberry Pi OS, Pi 3/4/5):** `eaveluxos_<version>_arm64.deb`
- Install with `sudo apt install ./eaveluxos_<version>_arm64.deb`.
- A Pi usually runs without a screen. Start it with `eaveluxos run`, then open
  `http://<pi-address>:8787` from your phone. Under **Setup › App › Start
  automatically**, make it start with the Pi, then run
  `sudo loginctl enable-linger $USER` once so it starts without anyone
  logging in.
- 32-bit Raspberry Pi OS: run from source instead (below). Python 3.11 is
  already installed on current Pi OS.

On Linux and the Pi, settings are kept in `~/.local/share/eaveluxos`.

**Commands such as the hardware test:**
- Windows: `EaveLuxOS-cli.exe hwtest`
- Mac: `/Applications/EaveLuxOS.app/Contents/MacOS/EaveLuxOS hwtest`
- Linux and Pi: `eaveluxos hwtest`

### From source (Python 3.11 or newer)

1. Download and unzip this folder anywhere, for example in Documents.
2. Double-click the launcher for your system:
   - **Windows:** `Start EaveLuxOS.bat`
   - **Mac:** `Start EaveLuxOS.command` (the first time, right-click
     it and choose Open)
   - **Linux:** `start-eaveluxos.sh`
3. Your browser opens to the setup assistant. Enter your Client ID and Secret,
   choose your controller, set your location, and create your Administrator
   account for signing in from your phone.
4. In the **Trimlight Edge app**, set the controller to **Manual** and turn off
   its timers, so the two schedules don't fight.
5. Under **Setup › App › Start automatically**, turn on starting the app with the
   computer.

### On your phone

Open the address shown under **Setup › Accounts & access › Phones and other computers**, for
example `http://192.168.1.20:8787`, while you're on your home Wi-Fi. Then sign
in with your account. In Safari, choose **Share › Add to Home Screen** to
get an app icon.

## The tabs

| Tab | What it's for |
|---|---|
| **Home** | What's on now and today's sunrise, sunset and lights-on bar. One-tap patterns, brightness and speed, the security flash, and the week ahead. |
| **Patterns** | Your patterns, Community, the patterns saved in the Trimlight app, and all 180 built-in effects; try any of them on your lights. **New pattern** opens the designer: colors (by name or code too), bulbs per color, painting single bulbs, ranges and zones, animation, preview. |
| **Schedule** | **Every night:** rules (sun-based or set times, date ranges, days, rotation, brightness, night curves, priority) and what's coming up. **Special days:** holidays that find their own dates, game-time lights and away mode. |
| **Alerts** | What reacts: weather rules, severe weather alerts, the security flash, webhooks (Home Assistant, cameras, alarms) and phone alerts. |
| **Music** | Music shows (the controller's own music mode, for a set time or on show nights), music from this computer, and mood follow. |
| **House** | Bulb finder, photos of each side, automatic roofline detection, landmarks, zones, bulb numbering and the flat diagram. |
| **Setup** | **Lights & controller** (a card per controller, ports, LED chip and color order, the backup timer, color correction, pattern backups), **Location & time**, **Accounts & access** and **App** (sharing and backup, updates, start automatically, AI pattern ideas, version history). |

The **?** button at the top opens the Manual (this guide) with a search box
and clickable contents. On a phone, the tabs are along the bottom.

The bottom of every screen, including the sign-in page, shows the version,
the copyright notice and a link to the MIT License.

## Several schedules a day

A day can have several rules at different times, like the Trimlight Edge
app's timers: for example **6:00 AM → sunrise** and **sunset → 11:00 PM**.
Each runs in its own time; priorities only decide where rules overlap. A
rule never runs longer than 20 hours, so a 6:00 AM → sunrise rule skips the
days when the sun is already up by then.

## How overlapping rules are decided

The scheduler checks these from highest to lowest:

1. **Security flash.** It runs for a set time and then steps aside.
2. **Something you turned on or off by hand.** It lasts until the next
   scheduled change.
3. **A weather rule.** These apply only while a scheduled rule has the lights
   on, and only if the weather rule's priority is higher than that rule's.
4. **The scheduled rule with the highest priority.** Holiday rules (with
   dates) default to 200 and everyday rules to 100. Weather defaults to 150, so
   snow replaces your everyday lights but not Christmas.

## Privacy and security

- Your Trimlight secret is stored only on the app's computer, in the
  owner-only database `data/eaveluxos.db`, **encrypted with AES-256-GCM**. The
  key is `data/secret.key` (or the `EAVELUXOS_SECRET_KEY` environment variable,
  to keep it off the data disk). It is never shown in the app again and never
  sent to phones. Encryption needs the `cryptography` package; the installers
  include it and the launchers install it.
- Everyone signs in with their own **account**: **Administrator** (everything),
  **Editor** (patterns, schedules, house map and light controls, but not
  accounts, the Trimlight connection, location or other household settings)
  or **Viewer** (look only). The server enforces this on every request, and at
  least one active Administrator always remains.
- Passwords are stored as salted **scrypt** hashes. Passwords saved by older
  versions are upgraded the next time you sign in. The single app password of
  older versions becomes the password of the Administrator account **admin**.
- The computer running the app can always use it. Other devices must sign in.
  Before any account exists, they need the 6-digit setup code shown in the
  app's window or log. A request that came through a reverse proxy or tunnel
  on the app computer (Caddy, Tailscale Serve, cloudflared) is treated as
  another device, never as this computer, because those add an
  `X-Forwarded-For` header. **nginx doesn't add it by default**: add
  `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;` to its
  `location` block. A proxy or port forward that adds no such header (nginx
  without that line, `ssh -L`, `socat`, a TCP-only tunnel) looks exactly like a
  browser on this computer, so turn on **Setup › Accounts & access › Require signing in on this
  computer too** before using one.
- Sign-ins are short: they end after **8 hours without use** (an Administrator
  can choose 1 hour to 7 days) and always **7 days** after signing in.
  Changing your password signs you out on every other device; changing or
  disabling an account signs that account out everywhere.
- Changing accounts, the Trimlight account, webhooks, the port,
  start-automatically or the "require signing in on this computer" option
  from a phone asks for your password again.
- For encryption on your Wi-Fi, run `python3 main.py make-cert` once and
  restart the app (or use your own certificate; see the manual).
- Keep the app on your home network. **Don't port-forward it.** For access away
  from home, use a VPN into your network.
- Webhooks are off until you turn them on, and they need their own token.

## Run it in a container (Docker)

For a home server or NAS that already runs Docker. Each release is published
as an image for regular PCs (amd64) and Raspberry Pi and ARM NAS boxes (arm64)
at `ghcr.io/thinktank4n6/eaveluxos`. Download `compose.yaml` and
`env.example` from this repository, then:

```sh
cp env.example .env        # optional: BIND_ADDRESS, HOST_PORT, EAVELUXOS_ALLOWED_HOSTS
docker compose up -d
docker compose logs eaveluxos   # the 6-digit setup code for the first sign-in
```

To update: `docker compose pull && docker compose up -d`. To build from this
source folder instead: `docker compose up -d --build`.

**Find controllers** searches the home network, which Docker's network hides:
type the controller's address on **Setup › Lights & controller**, or on Linux
uncomment `network_mode: host` in `compose.yaml`.

The container runs as an unprivileged user (uid 10001), never as root, with
a read-only file system except its data volume, all Linux capabilities
dropped and `no-new-privileges`. By default it only listens on the server
itself (`127.0.0.1:8787`); set `BIND_ADDRESS` in `.env` to the server's LAN
address to use it from phones. Nobody counts as "this computer" in a
container, so everyone signs in, starting with the setup code from the log.

## Where your data is kept

- **Windows:** always `%LOCALAPPDATA%\EaveLuxOS`, whichever version or copy
  of the app you run (from source or the `.exe`). The first time 3.7 or newer
  starts, it copies your settings there from the earlier version's `data`
  folder (the newest one it finds next to it or in a sibling version folder,
  such as `Downloads\eaveluxos-3.6.0\eaveluxos\data`); the old folder is left
  as it was. "Start automatically" is also switched to the copy you run.
  For a USB stick, put an empty `portable.txt` next to `main.py` or
  `EaveLuxOS.exe` to keep data in `data` next to the app instead.
- **Mac app:** `~/Library/Application Support/EaveLuxOS`.
- **Linux and Raspberry Pi packages:** `~/.local/share/eaveluxos`; from source,
  `data` next to `main.py`.
- **Container:** the `eaveluxos-data` volume.

**Setup › App › Setup and about** shows the folder in use.

## Home Assistant example

Turn on webhooks in Settings and copy the token. Then add this to your
configuration:

```yaml
rest_command:
  lights_security_flash:
    url: "http://APP-COMPUTER-IP:8787/api/hook/flash"
    method: POST
    headers:
      X-Token: !secret trimlight_webhook_token
```

Available actions:
- `flash` (optional `{"minutes": 10}`)
- `stop_flash`
- `on` (`{"effect": "pattern_name"}`)
- `off`
- `resume`
- `levels` (`{"brightness": 0-255}`)

## Troubleshooting

- **"Trimlight didn't accept these":** check the Client ID and Secret. They are
  case-sensitive.
- **The lights didn't change:** look at the Home tab under Controllers and
  activity. Make sure the controller shows as online in the Trimlight app.
- **Times are off by an hour:** on the Date & Time tab, check the time zone and
  make sure daylight saving is set to Automatic. Also check that the computer's
  own clock is correct.
- **On Linux, it doesn't start until someone logs in:** run
  `loginctl enable-linger $USER` once.
- **The log** is in `data/eaveluxos.log`.

## Building executables and releases

Executables are built by GitHub Actions. Push a version tag and the workflow
in `.github/workflows/release.yml` runs the tests, builds Windows, macOS and
Linux executables with PyInstaller, and attaches them to a new release:

```
git tag v3.2.1
git push origin v3.2.1
```

To build one yourself for the computer you're on:

```
python -m pip install pyinstaller pillow tzdata
python packaging/build.py
```

The result is in `dist/`. `.gitignore` keeps the private `data` folder (your
credentials, password hash, photos and backups) out of the repository; never
remove that rule.

## Notes for developers

Want to report a problem or change something? See
[CONTRIBUTING.md](CONTRIBUTING.md).

Run the tests from the app folder with `python3 -m unittest discover -s tests -t .`
(no network: a fake Trimlight cloud in `tests/` checks request signatures).
They run on the standard library alone; a test that needs something more is
skipped when that isn't installed. To run every one of them:

```
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m playwright install chromium
```

and have [Node.js](https://nodejs.org) on the PATH, for the checks of the
page's own scripts. `requirements-dev.txt` says what each package is for.
Expected skips on Windows: one POSIX file-permission test and one that only
runs on a Mac.


This app uses only the Python standard library, with no installs except
`tzdata` on Windows, and it has no build step. Run `python3 main.py run --open`.
Settings live in `data/settings.json`; `python3 main.py check` validates them.

It's built on Trimlight's published V2 API documentation, which is dated 2022.
Two behaviors are based on reasonable readings of that documentation and are
worth confirming on your firmware:
- A port set to Off is sent as start 0 / end 0.
- Designer patterns saved to the Trimlight library are sent with category 1
  (custom).

Older installs that used `config.toml` and `.env` are imported automatically on
first start.

## Thanks

- **John Elsbree** (johnelsbree on GitHub) wrote the Advent, Election Day,
  Epiphany, Lent and Pentecost holidays and their date math (4.45.11). His
  Windows test reports led to the fixes in 4.45.7, and his list of packages
  became `requirements-dev.txt`.
- **Thomas Kay**'s Trimlight Home Studio (MIT) is where the roofline finder
  and the bulb painter started; see `CONTRIBUTING.md`.

## License

MIT License. Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6).
See [LICENSE](LICENSE). Trimlight and Trimlight Edge are trademarks of their
owner; this project is independent and not endorsed by Trimlight.

The MIT License covers the code, not the name: EaveLuxOS™ and its logo are
trademarks of Christopher A. Tankelewicz. See [TRADEMARKS.md](TRADEMARKS.md)
before naming an app, product or store listing after it.
