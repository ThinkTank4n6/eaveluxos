# Contributing to EaveLuxOS

Thanks for helping. EaveLuxOS is built and tested by one person, mostly on
his own Trimlight Edge controllers (firmware 1.17.77), so reports and fixes
from other controllers, firmware and computers are what make it work for
everyone.

## Reporting a problem

Open an [issue](https://github.com/ThinkTank4n6/eaveluxos/issues) and include:

- The EaveLuxOS version (bottom of every screen) and your computer (Windows,
  Mac, Linux, Raspberry Pi, Docker).
- Your controller's firmware (**Setup › Lights & controller**).
- The exact message, or a screenshot.
- What you did, what you expected, and what happened.

You may be asked for your log (`eaveluxos.log`) or a `lan-unread-….bin` file
from your data folder; the start of [MANUAL.md](MANUAL.md) says where that
folder is. A `lan-unread` file holds only what the controller sent: your
pattern names and colors, no passwords. Attach it to the issue or send it
privately, as you prefer. It is used to find the problem and is never added
to this repository.

Security problems: please don't open a public issue. Use **Security › Report
a vulnerability** on the repository's GitHub page, which reaches only the
maintainer.

## Suggesting a feature

Open an issue first and describe what you want the lights to do. A short
"here's my house, here's what I wish it did" is more useful than a design.

## Changing the code

Small, focused pull requests are welcome. For anything larger than a fix,
open an issue first so the approach can be agreed before you spend time on it.

### Setting up

The app runs on the Python standard library alone (plus `tzdata` on Windows)
and has no build step:

```
python3 main.py run --open
```

To run every test:

```
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m playwright install chromium
python -m unittest discover -s tests -t .
```

Also have [Node.js](https://nodejs.org) on the PATH, for the checks of the
page's own scripts. A test that needs a package you don't have is skipped,
not failed. On Windows, two skips are expected (a POSIX file-permission test
and a Mac-only one). The tests contact nothing outside your computer: a fake
Trimlight cloud and a fake controller in `tests/` stand in for the real ones.

### What a change needs

1. **A test that fails before the change and passes after.** For a bug, also
   add a short standalone script, `tests/repro_min_<what>.py`, that prints
   `BUG: …` on the old behavior and `OK: …` when run with `--fixed`. It must
   print plain ASCII and contact nothing outside the computer.
2. **The full suite passing** on your machine. GitHub runs it on Linux,
   Windows and macOS when you open the pull request.
3. **An entry in [CHANGELOG.md](CHANGELOG.md)** saying what was wrong, how it
   was found, and what changed, in plain words an owner could follow.
4. **[MANUAL.md](MANUAL.md) updated** if anything an owner sees or does has
   changed.

Leave the version number alone (`eaveluxos/version.py`, the README and the
manual's title line); it is set when a release is made.

### Rules that protect people's controllers

These are not negotiable, because a mistake here breaks someone's lights:

- **Never send a controller a message whose layout is guessed.** Anything
  written over the home network must match a capture of the Trimlight app
  doing the same thing (`tools/music-capture/` has the capture tools and
  steps). Reading is forgiving; writing is not.
- **No factory resets, no re-pairing, no mode numbers that haven't been
  seen** in a capture or in Trimlight's published documentation.
- **When an answer from a controller doesn't fit, refuse it** and change
  nothing. Don't make a reader more lenient to get past one controller
  without a `lan-unread` file showing what that controller really sends, and
  keep every other layout rejected.
- **Say what is known and what is a guess** in comments and the changelog.
  "Its meaning isn't known; it's only read, never written" is a fine comment.

### Rules that protect people's data

- **No credentials in code or tests:** no Trimlight account details, API
  keys, tokens or passwords, real or expired.
- **No owners' data in the repository:** no `lan-unread` files, logs,
  settings, house photos or addresses. Tests use made-up patterns laid out
  the same way.
- **Nothing under a non-disclosure agreement,** and nothing copied from
  Trimlight's apps or firmware. This project is MIT licensed and built from
  Trimlight's published API documentation and from watching what the app
  sends on the owner's own network.
- **No copyrighted music or artwork.**

### Style

- Python: standard library only in the app (optional extras are imported
  inside a `try`, and the app works without them). No new dependency without
  an issue first.
- The page is plain JavaScript in `eaveluxos/static/`, with no framework and
  no build step. The page's content security policy forbids inline scripts
  and `eval`.
- Comments say why, and name the version and the report that led to the
  change (`# 4.45.1: …`).
- Words an owner reads (the page, messages, the manual) are plain American
  English, written for someone who isn't a programmer: "over the home
  network", not "via LAN".

### Security checks on GitHub

Since 4.45.35 the **Security scans** workflow runs three checks. None of
them publishes anything or changes the repository, and a failure there
doesn't stop a release; it shows on the Actions page.

- **packages**: `pip-audit` on `packaging/requirements-release.txt`.
- **codeql**: GitHub's CodeQL on the Python and the JavaScript. Findings are
  under the repository's **Security** tab.
- **zap**: OWASP ZAP's full scan against a copy of the app started on the
  runner with an empty data folder (no Trimlight sign-in, no controller).
  It runs on Mondays and from **Run workflow**, not on a push; the report is
  a file on the run, under **Artifacts**. Alerts that were looked at and set
  aside are listed, each with its reason, in `.github/zap-rules.tsv`.

Never point a scanner at a copy of the app that runs someone's lights: on
the computer the app runs on, a request is trusted as the owner's.

## Signing a release (the project's owner)

Since 4.45.23 the app can check an update against a signature made with a
key that is kept off GitHub (`eaveluxos/releasesig.py` has the why). It
does so once a public key is listed in `KEYS` there. Since 4.45.31 one is:
every release from then on has to be signed, or no installed copy will
take it.

Once, on the owner's own computer (it asks for a passphrase, twice):

```
EaveLuxOS-cli.exe release-key new
```

That writes `eaveluxos-release-key.pem` to the home folder and prints the
public key, which goes into `KEYS`. Keep a copy of the file somewhere that
isn't GitHub. A lost key can't be replaced by an update.

For each release, after **Build executables** has made it and
`SHA256SUMS.txt` is downloaded:

```
EaveLuxOS-cli.exe release-sign 4.45.23 %USERPROFILE%\Downloads\SHA256SUMS.txt
```

It writes `SHA256SUMS.txt.sig` beside the list. Add that file to the
release on GitHub (Edit the release, drop the file in, Update release).
Copies of the app that carry the key install the update only once that
file is there and checks out, for that version.

## Code adapted from others

`eaveluxos/static/roofline.js` and the bulb-painting approach in
`eaveluxos/static/painter.js` are adapted from Trimlight Home Studio (MIT,
Copyright (c) 2026 Thomas Kay and contributors). If you bring in code from
another project, it must be under a license compatible with MIT, and its
notice goes in [LICENSE](LICENSE) beside that one.

## License

By contributing you agree that your contribution is released under the
project's [MIT License](LICENSE).
