# Changelog

All notable changes to FlipperKit are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
While the version stays below `1.0.0`, a minor bump may change the CLI surface;
patch releases will not.

## [Unreleased]

### Fixed

- **The compatibility page asked firmware reporters for a command that does
  not exist.** `docs/compatibility.md` listed `flipperkit ls` as a caller of
  `storage list` and asked for the first lines of `flipperkit ls /ext`, but
  the CLI has no `ls` command and `backup` is `storage list`'s only caller.
  The table now says so, and the report request asks for `storage list /ext`
  typed at the Flipper's own CLI, which is the raw transcript that can become
  a regression test. A new test extracts every `flipperkit ...` invocation
  from the README and `docs/` and checks the command and its flags against
  the Typer app, so an invented command fails CI instead of reaching a
  reporter
  ([#20](https://github.com/juandresrodca/FlipperKit/issues/20)).

- **The parser-gap recipe explained `.u2f` rows with a reason that no longer
  exists.** `docs/recipes.md` said `.u2f` files appear in the "What did the
  parser fail to label?" query because `_extract()` had no branch for them yet.
  Since the `u2f` branch landed, they appear because they carry a subtype and
  deliberately no identifier: the encrypted `Data` is never promoted to an
  identifier. The note now says so, drops the stale issue reference, and shows
  how to exclude the by-design categories when hunting real parser gaps
  ([#40](https://github.com/juandresrodca/FlipperKit/issues/40)).

- **The `.gitignore` missed the report names the docs tell you to write.**
  It covered `report.html` and `report.md`, but not `demo.html` from the
  quick start or `report.json` from the JSON renderer. It now covers those
  names and `*-report.html`, `*-report.md` and `*-report.json`, and
  `SECURITY.md` lists what is covered
  ([#24](https://github.com/juandresrodca/FlipperKit/issues/24)).

- **`backup` re-downloaded every file ending in a newline, on every run.**
  The skip-unchanged test compared the local file size against the size
  the device reported, but `read_file()` strips trailing newlines, so a
  12 byte artifact was written as 11 bytes and the two numbers could
  never be equal. The manifest now records, per file, the size the
  device reported and the size written locally, and the skip test
  compares against those recorded figures; a local copy that changed
  size since the backup is still downloaded again, and a backup folder
  from before per-file sizes were recorded falls back to matching sizes
  directly and upgrades its manifest
  ([#35](https://github.com/juandresrodca/FlipperKit/issues/35)).

- **`flipperkit update` reported "Already up to date" on a detached HEAD.**
  With no current branch, the comparison fell back to a hard-coded `main`,
  which does not exist in this repository, so the behind count silently
  came out as 0. A detached HEAD is now compared against the remote
  default branch from `origin/HEAD`, and `SECURITY.md` names `master` as
  the supported branch instead of `main`
  ([#21](https://github.com/juandresrodca/FlipperKit/issues/21)).

- **Re-indexing never refreshed a row's parsed fields.** `db.upsert()` rewrote
  only `path`, `filename` and `last_seen` for a SHA-256 already in the index,
  so `category`, `filetype`, `subtype`, `frequency`, `identifier` and
  `metadata` stayed at whatever the parser said when the file was first
  indexed, and a parser fix could not reach existing rows short of deleting
  the database. The update now rewrites every column except `first_seen`, so
  the next `index` run repairs old rows by itself. The same change stamps one
  `last_seen` per `index_records()` run instead of one per row, so the
  `docs/recipes.md` query for captures no longer on the card is exact rather
  than correct only when a run lands inside a single second
  ([#25](https://github.com/juandresrodca/FlipperKit/issues/25)).

- **A pipe in a parsed field added a column to the Markdown report.**
  `render_html` escaped every field, but `render_markdown` interpolated
  them straight into a pipe table, so a `|` in a UID, subtype or filename
  shifted that row's cells and a backtick in the identifier closed its
  code span mid-value. All five fields now go through one escaping
  helper, the identifier drops its code span, and the renderers gain
  their first tests
  ([#28](https://github.com/juandresrodca/FlipperKit/issues/28)).

- **`backup` exited 0 when every device path was refused.** The refusals were
  printed in the summary, but the command never raised, so a scheduled backup
  judging the run by exit status stayed green for exactly the hostile listing
  the refusal exists to catch, with the evidence buried in its log. Error
  entries now carry a kind (`"refused"` or `"failed"`), refusals are streamed
  as they happen, and `flipperkit backup` exits non-zero when any path was
  refused; an ordinary per-file read failure still exits 0
  ([#33](https://github.com/juandresrodca/FlipperKit/issues/33)).

- **`.u2f` files were indexed with blank protocol and ID columns.**
  `.u2f` was recognised as a category but `_extract()` had no branch
  for it, so the subtype and identifier were always null. The firmware
  writes three `.u2f` files (counter, device key, certificate key)
  whose only plaintext keys are `Filetype`, `Version`, `IV` and the
  encrypted `Data`, so the subtype now comes from `Filetype` and the
  encrypted data is deliberately never used as an identifier. The
  iButton branch also reads `Rom Data`, where format version 2 Dallas
  keys store the id, instead of only the Cyfral/Metakom `Data` field.
  Synthetic `sample.u2f` and `sample.ibtn` fixtures cover both
  ([#6](https://github.com/juandresrodca/FlipperKit/issues/6)).

- **`storage list` file sizes were read as part of the filename.** The
  firmware prints each size with a `b` suffix (`[F] demo.nfc 1024b`), but
  `list_dir()` only accepted a bare integer, so every name came back with
  the size glued on and every size came back as `0`, which also defeated
  the backup skip-unchanged comparison. The suffix is now stripped before
  parsing, a bare integer still parses, and a test feeds raw
  `storage list` text through the parser
  ([#11](https://github.com/juandresrodca/FlipperKit/issues/11)).

- **`backup` would write outside the destination folder on a hostile device
  listing.** `sync()` joined device-supplied names onto the destination without
  checking where the result landed, so a name containing `..` escaped the folder
  the user named. Each candidate path is now resolved against the resolved
  destination and refused, with the refusal recorded in `BackupResult.errors`,
  if it would land outside it; absolute names are refused the same way instead
  of being silently rewritten
  ([#7](https://github.com/juandresrodca/FlipperKit/issues/7)).

- **The `backup` examples in `docs/compatibility.md` could not run.** All three
  passed the destination as `--dest`, but `backup` takes it as a required
  positional argument and has no such option, so each line failed with an
  unknown-option error before opening the serial port. They now use the
  positional-first form the README, `docs/recipes.md` and the CLI's own example
  already used
  ([#23](https://github.com/juandresrodca/FlipperKit/issues/23)).

- **A fresh install could not run any command.** `cli.py` imports `click` directly
  but `pyproject.toml` never declared it; Typer supplied it transitively until
  `0.26.0` dropped the dependency and vendored click privately, so every command
  raised `ModuleNotFoundError: No module named 'click'` on a clean environment.
  `click>=8.0` is now a declared dependency, and a subprocess test exercises the
  entry point so it cannot regress unseen
  ([#8](https://github.com/juandresrodca/FlipperKit/issues/8)).

- **`CONTRIBUTING.md` told contributors no CI would run their changes.** It had said
  so since before `ci.yml` landed on 29 September and was never updated, so a
  first-time contributor had no reason to expect the suite to run at all. It now
  describes the matrix that does run, and names the two caveats nothing else stated:
  3.10 and 3.12 go untested, and no linter runs — the half of
  [#5](https://github.com/juandresrodca/FlipperKit/issues/5) still open.

- **The pull request template still said there was no CI.** Its *What you ran* prompt
  told contributors that local `pytest` output was the only signal a reviewer would
  get, which stopped being true on 29 September and contradicted `CONTRIBUTING.md`.
  It now says CI runs the suite on every pull request, and that it never touches a
  Flipper and does not lint, so contributors should still say what they checked
  themselves.

- **`CODE_OF_CONDUCT.md` named four escalation tiers with nobody to report to.**
  Both *Enforcement Responsibilities* and *Enforcement* were missing from the
  shipped Contributor Covenant 2.1 text, leaving consequences stated and no address
  to invoke them at, while the README and `CONTRIBUTING.md` both route participants
  there. Both sections are restored, using the address `SECURITY.md` already
  publishes and stating the conduct route as distinct from the security one.

- **CI's Python 3.9 job on Linux has failed since late October.** `ubuntu-latest`
  moved to Ubuntu 26.04, and `setup-python` has no 3.9 build for it: 3.9 is end of
  life, and its last build (3.9.25) ships for Ubuntu 22.04 and 24.04 only, so the
  job stopped before installing anything. It now runs on `ubuntu-24.04`, while 3.11
  and 3.13 stay on `ubuntu-latest`. The same change moves `actions/checkout` and
  `actions/setup-python` to v7.

### Added

- Continuous integration: the test suite runs on every push and pull request across
  nine jobs — Python 3.9, 3.11 and 3.13 on each of Linux, macOS and Windows —
  installing the package the way a user would, so a missing dependency fails in CI
  rather than on someone's machine. 3.10 and 3.12 are not in the matrix, although
  `requires-python` admits them.
- A subprocess test that runs `python -m flipperkit version` and `--help`, turning a
  broken entry point into a failing test instead of a broken install.
- Dependabot watches the manifest itself: `pip` weekly for the dependencies
  `pyproject.toml` declares, with minor and patch bumps grouped into one pull
  request, and `github-actions` monthly for the versions `ci.yml` pins. Until now
  nothing in the repository read the manifest between pushes — CI resolves it fresh
  on every run, so an advisory against a declared dependency stayed invisible
  unless a job happened to fail.

- `CONTRIBUTING.md`: repository layout, the hardware boundary, a worked example
  of adding a parser end to end, and the rule that every fixture must be
  synthetic.
- `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1).
- `SECURITY.md`: how to report privately, what is supported, and the six places
  the tool's surface actually is — the unchecked backup destination path (#7),
  the parsers, the unescaped Markdown renderer, `flipperkit update`, the key
  material sitting in the index and the reports, and the serial port itself.
- `docs/serial-ports.md`: what the Flipper enumerates as on USB, the port naming
  and permission model on Windows, macOS and Linux (including the udev rule that
  stops ModemManager probing the port), and the three gaps in `is_flipper_port()`
  that auto-detection has to close first (#1). Linked from the README usage
  section.
- `docs/recipes.md`: the commands assembled into workflows — a dated weekly backup
  that relies on size-skip and SHA-256 deduplication being idempotent, the SQL for
  *what is new since last time* and *what did the parser fail to label*, filtered
  reports, the two different JSON shapes `parse` and `report` emit, and scheduling
  on Task Scheduler and cron. Every recipe was run against `tests/fixtures/` before
  being written. Linked from the README usage section.
- `docs/compatibility.md`: what FlipperKit actually asks of the firmware — three CLI
  commands, five file extensions, and nothing that writes to the device — checked
  against the official, Unleashed, Momentum and Xtreme sources, so a *which firmware
  are you on* question can be answered before it is asked. Its tested-status table
  states plainly that none of the four has a recorded end-to-end run against
  hardware. Linked from the README usage section.
- Terminal screenshots in the README, rendered as SVG under `docs/screenshots/`
  so they stay legible on both GitHub themes and cost no raster bytes.
- `.gitattributes` declares the raster and video types binary. The file
  normalized everything to LF and named the four Flipper artifact extensions as
  text, but carried no binary block at all, so the first PNG or MP4 added beside
  the SVGs in `docs/screenshots/` would have relied on git sniffing a NUL byte in
  its first 8,000 bytes to escape end-of-line normalization. Nothing is corrupt
  today — the repository tracks no binary — which is why the declaration costs
  nothing to add now and is expensive to add after the fact.
- This changelog.

## [0.1.0] - 2026-07-17

First tagged release. The four commands the README describes all work against a
Flipper Zero over USB, and everything except `client.py` is exercised by
`pytest` with no device attached.

### Added

- `flipperkit backup` — mirror the SD card into a local directory, skipping
  files whose contents have not changed.
- `flipperkit parse` — read Flipper's key/value text format and print a table.
  `.nfc`, `.sub`, `.rfid`, `.ir` and `.ibtn` get category-specific fields
  extracted; `.u2f` is recognised as a category but not yet field-extracted
  (tracked in [#2](https://github.com/juandresrodca/FlipperKit/issues/2)).
- `flipperkit index` — index parsed artifacts into SQLite, deduplicating by
  SHA-256 so re-running a backup does not duplicate rows.
- `flipperkit report` — render the index as JSON, Markdown or a self-contained
  HTML report.
- `flipperkit devices` and `flipperkit info` — list candidate serial ports and
  query the attached device. Port detection matches the STM32 VID/PID
  `0483:5740` first and falls back to the port description, so `--port` is
  usually unnecessary.
- `flipperkit update` — check GitHub for newer commits and fast-forward a git
  clone, surfacing fetch failures rather than reporting a false "up to date".
- `flipperkit version` and an ASCII banner on `--help`.

[Unreleased]: https://github.com/juandresrodca/FlipperKit/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/juandresrodca/FlipperKit/releases/tag/v0.1.0
