# Tests and privacy

[Back to Omarchy Blood](../README.md) · [User guide](USAGE.md)

## Local checks

Use a regular user account. Run from a checkout with the pinned Blood toolchain, Clang and GNU Make. The test suite also needs Python 3, Node.js, Bash and Git. For Studio, install Qt 6 Quick, Quick Controls, Layouts, SVG, Test, qmake6, a C++17 compiler and desktop-file-utils.

| Command | Coverage |
| --- | --- |
| `make test` | Native Blood tests, CLI data, translations, widgets, installation, rollback and privacy fixtures |
| `STUDIO_FIXTURES=1 make release-test` | Both portable archives, the Qt UI in English and Swedish, CLI installation, Studio upgrade and removal |
| `make desktop-test` | Installed Omarchy tools, stock palettes, templates, languages, command catalogs and real Quickshell components |
| `make privacy` | Tracked files, history, no-reply addresses, clean checkout and Gitleaks |
| `python3 tests/release.py` | Offline rehearsals with disposable Git histories, stale versions and corrupted downloads |
| `make prepare-release` | Local review copy, tested archives and website handoff based on current public main |
| `make bench-commands` and `make bench-system` | Local comparisons with the installed scripts after checking matching outputs |

The release test needs Python 3.12 or later for filtered archive extraction. The end-user installer only needs Python 3.9 or later.

## How the tests work

- `make test` exercises the compiled CLI with synthetic system counters, sensors, batteries, palettes, templates and display layouts. The system tests set `OMARCHY_BLOOD_SYSTEM_ROOT` to an absolute temporary directory containing artificial `proc` and `sys/class` trees. The monitor test double accepts only the monitor query. Both widget installations use a temporary home and stub desktop commands. The installer tests use a recording package manager and never install system packages.
- `make desktop-test` compares the installed Omarchy scripts against generated inputs. All writes go to temporary directories. The battery comparisons use a simulated UPower provider. Theme tests copy only stock palettes and compare every generated stock template. The widget test launches a separate, offscreen Quickshell instance.
- `make bench` measures live battery commands. Keep measurements local. It does not isolate language performance because the two implementations query different services.
- `make bench-system` compares fresh bar queries against a temporary copy of the Omarchy script with only the proc paths redirected. It checks matching output before timing 100 alternating pairs on the same fixtures. This tests the raw bar query, not dashboard latency, total power use or language speed in isolation.
- `make bench-commands` checks the visible and full JSON catalogs against the installed Omarchy CLI on the same set of command headers. After a warmup it alternates the order for 15 pairs. It also checks 200 searches in one Blood process against individual queries. Timings include process startup for catalog builds and pipe communication for searches. They exclude window rendering. The comparator runs only the stock catalog listing with a temporary home. It prints counts and timings without storing command details.
- `python3 tests/commands.py` creates synthetic headers, a marker for accidental execution, a FIFO and unrelated symlinks. The stream tests remove the input directory after startup, check UTF-8 boundaries and compare query results against the ordinary CLI.
- `python3 tests/doctor.py` creates a private search path with five stand-in programs. The tests cover missing and unusable tools, package checks, malformed replies, a stalled process, the 10 GiB boundary, service counts and strict exit codes. The fixtures include markers that must never appear in the report.
- `python3 tests/shortcuts.py` uses invented binding records and a stub accepting only `hyprctl binds`. It covers legacy and named flags, submaps, duplicate groups, exact and partial queries, streaming, excluded fields and generic errors. Never paste the output from a real compositor into a fixture.
- Command view tests in `make studio-test` use a separate fixture directory, an offscreen clipboard, two window sizes and both interface languages. They exercise keyboard input, scrolling, copying a name, a missing catalog, recovery and reader shutdown.
- `make studio-test` exercises all seven views in Qt. The Doctor and Shortcut Inspector tests cover direct launch, tab widths, keyboard and mouse controls, resizing during refresh, clipboard contents, conflicting and skipped bindings, missing sessions and recovery. Closing a search view must stop its reader. Neither feature has access to a live desktop during these tests.

## README images

Run `STUDIO_PREVIEWS="$PWD/build/previews" make studio-test` to capture the test windows. Saving previews selects an isolated catalog, simulated readings, invented display layouts and the [Blood Moon palette](blood-moon/colors.toml). The palette lives in the temporary test home and never changes the active desktop.

Use the following English captures. Never substitute a capture from a personal session.

| From `build/previews/en/` | To `docs/` |
| --- | --- |
| `system.png` | `studio.png` |
| `doctor.png` | `doctor.png` |
| `shortcuts-exact.png` | `shortcuts.png` |
| `commands-search.png` | `commands.png` |
| `themes.png` | `themes.png` |
| `battery.png` | `battery.png` |
| `monitors.png` | `displays.png` |

On Omarchy, run `STUDIO_PREVIEWS="$PWD/build/previews" bash tests/shell.sh` after building the CLI to capture `en/widgets.png`. The two widgets run in a separate offscreen window with fixed example readings.

The banner is original AI-generated artwork. The pulse divider is a static SVG. Review each image visually, run `python3 tests/docs.py` to check links, descriptions and metadata, then pin the reviewed binary digests in `tools/privacy.py`. Font and Qt differences can change the bytes of a fresh capture.

## Fresh desktop check

Use an isolated installation with a new user and stock settings. The following steps exercise changes to that user's application files and bar. Run them only in a disposable session.

1. Extract the verified Studio archive, inspect `./install --dry-run` and run `./install --deps` on Omarchy.
2. Run `omarchy-blood commands --json`, `omarchy-blood shortcuts` and `omarchy-blood monitor list`. Check the results locally.
3. Launch `omarchy-blood-studio --commands`. Confirm that a real window opens, the guide returns results and the window closes cleanly.
4. Compare `omarchy-blood doctor --json` with the six results in `omarchy-blood-studio --doctor`. Refresh after resizing the window. Verify that copying a suggested command leaves the desktop unchanged.
5. Launch `omarchy-blood-studio --shortcuts`. Search for a known combination, toggle exact keys and filter possible conflicts. Compare with `omarchy-blood shortcuts --overlaps` on the same session.
6. With Omarchy Shell running, run `./install-widget system` and `./install-widget watts`. Check both plugins in the shell. Watts stays hidden when no battery reading is available.
7. Run `omarchy-blood-uninstall --widgets --dry-run`, then `omarchy-blood-uninstall --widgets`. Check that the CLI, launcher, Studio and active plugins are gone and that Omarchy Shell still responds.

A virtual display and synthetic power supply exercise the desktop integration. Physical charging, hot-plug events and sleep behavior still need hardware testing. Record only aggregate results.

## Packaging

- `make portable` builds the CLI archive. `make studio-portable` also builds Studio. The CLI and Studio share the same top-level archive directory. Always extract them into separate empty directories.
- `make release-test` verifies the explicit file lists, modes, checksums, normalized ownership and times, binary paths and Qt version. It installs the CLI and upgrades to Studio under a temporary home. It discards the extracted directories before testing the installed commands.
- On Arch x86-64, use `make package` for the CLI or `make studio-package` for the matched pair. Install base-devel first. Inspect each package with `pacman -Qip`. Use `sudo pacman -U` with the exact selected package paths in one transaction. Pacman owns these files. Remove any widgets through Omarchy first, then use `sudo pacman -R omarchy-blood-studio omarchy-blood` for the pair or `sudo pacman -R omarchy-blood` for the CLI alone.
- Both Arch packages keep workstation build information under `build/local-packages/`. Only distribute archives from a reviewed, isolated build. Never share a local package, build directory, working copy or raw diagnostic log.

## Keep the repository portable

Use synthetic examples. Never commit live profiles, machine inventories, personal settings, desktop captures, environment dumps, shell history, credentials or benchmark results. Write new fixtures by hand. Avoid copying personal data and then trying to redact individual fields.

Run `make privacy` in a Git checkout. Check the index, release manifest and complete history. Automated scanning is a backstop. Review every change manually. Use a no-reply address for both author and committer. Never print credentials to debug a build.

GitHub checks pushes to main, pull requests and manual runs in the public project and the owner's private development repository. The workflow has read-only repository permission. A separate job scans full history before the build. The next job runs the release test with synthetic fixtures. A manual run on main keeps only the two tested archives and their SHA-256 files for seven days. No job publishes releases or changes visibility.

## Prepare a release

Start each development cycle from the latest public main. Work in a separate private repository with a single private push destination. Keep the website and its deployment settings separate. Even private commits must pass the same privacy review as public source.

1. Integrate any new commits from [public main](https://github.com/klownDEV/omarchy-blood/tree/main), including contributions and the previous release. Keep their original commit IDs. Check that the CLI, package, both widget manifests and installation examples agree on the new version.
2. Review staged changes with `git diff --cached` and `python3 tools/privacy.py --staged`. Commit with the project no-reply identity. Review the full difference against public main, including documentation, images and workflow files. A clean history still publishes the final file contents.
3. Run `make prepare-release` from the clean development checkout on Linux x86-64. Use the build dependencies above, Gitleaks and a repository-local GitHub no-reply address for the maintainer. Preparation reads the public GitHub repository over HTTPS without account credentials. It never pushes, creates a tag, deploys or changes visibility.

Each successful run prints a new directory under `build/releases/`.

| Output | Review |
| --- | --- |
| `source/` | The public history plus one local release commit, with no configured remotes. Inspect `git show --stat HEAD` and `git diff HEAD^ HEAD` from this folder. |
| `dist/` | The CLI and Studio archives built in isolation, each with a matching SHA-256 file. Treat these as local candidates. |
| `website-update.md` | Draft links for the website maintainer. Use them only after the release and its downloads are public. |

The tool checks the exact file tree and modes and runs the full portable test suite. It stops if public main moves during the build, the version tag exists, or development changes. If a check fails, address it in development and prepare a fresh candidate.

Publication requires a separate maintainer decision. Recheck public main and tag availability immediately before publishing. Only the reviewed release commit may advance `klownDEV/omarchy-blood` by fast-forward. Keep development branches, local build directories and raw logs private. Use the verified artifacts from the approved release build. Update the website on its own client after checking all public URLs.

## Independent source snapshot

From a clean checkout, run `python3 tools/clean_source.py ../omarchy-blood-clean` with a **new destination**. It checks the source, exports the current tree, creates a new local repository, verifies identical contents and modes, scans the new commit and checks for unused objects. It refuses to overwrite an existing destination. The result has one commit and no remotes. The original checkout stays in place. No network operation is involved.
