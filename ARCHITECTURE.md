# How Omarchy Blood fits together

[Project status](PROJECT_STATUS.md) · [Contributor guide](CONTRIBUTING.md) · [User guide](docs/USAGE.md)

Omarchy Blood adds an independent CLI, a Qt Quick application and two optional Omarchy Shell widgets. The CLI owns the data collection, calculations and search logic. The desktop and widgets consume its output. The tools work locally and leave existing Omarchy commands in place.

## Follow one reading

1. A user opens System in [Studio](studio/Main.qml). The [C++ bridge](studio/main.cpp) starts the adjacent `omarchy-blood` executable with `system --watch`.
2. [main.blood](main.blood) dispatches to [system.blood](system.blood). Linux counters supply CPU, memory, swap and load readings. [temperature.blood](temperature.blood) selects a temperature reading when available.
3. The CLI emits one JSON object per line. [SystemView.qml](studio/SystemView.qml) displays a minute of in-memory history. Pausing, hiding the window or leaving the view stops the reader. A new stream starts with fresh samples.
4. The independent [System widget](widgets/system/Activity.qml) runs the same command through PATH. Its [JavaScript parser](widgets/system/Activity.js) handles the subset it needs. A change to this format can affect both consumers.

## Component map

[package.blood](package.blood) pins the toolchain and selects the entry point. The table follows the Studio number keys. Run the Python CLI checks after `make build`.

| View and CLI request | Implementation | Focused checks |
| --- | --- | --- |
| 1 · Themes · `theme catalog` | [theme.blood](theme.blood), [palette.blood](palette.blood), [templates.blood](templates.blood) | [Theme tests](tests/themes.py), [palette tests](palette_tests.blood) |
| 2 · Battery · `battery --json` | [battery.blood](battery.blood) reads sysfs. [display.blood](display.blood) formats text and panel output. | [Battery fixtures](tests/cli.py), [native tests](battery_tests.blood) |
| 3 · Displays · `monitor list --json` | [monitors.blood](monitors.blood) handles Hyprland queries, profiles, scaling and plans. | [Monitor fixtures](tests/monitors.py) |
| 4 · System · `system --watch` | [system.blood](system.blood), [temperature.blood](temperature.blood), [SystemView.qml](studio/SystemView.qml) | [Counter tests](tests/system.py), [widget parsers](tests/widget.cjs) |
| 5 · Commands · `commands --stream` | [commands.blood](commands.blood), [command_search.blood](command_search.blood), [CommandView.qml](studio/CommandView.qml) | [Catalog tests](tests/commands.py), [Studio tests](tests/studio_commands.cpp) |
| 6 · Shortcut Inspector · `shortcuts --stream` | [shortcuts.blood](shortcuts.blood), [ShortcutView.qml](studio/ShortcutView.qml) | [Binding fixtures](tests/shortcuts.py), [Studio tests](tests/studio_inspector.cpp) |
| 7 · Blood Doctor · `doctor --json` | [doctor.blood](doctor.blood), [DoctorView.qml](studio/DoctorView.qml) | [Doctor fixtures](tests/doctor.py), [Studio tests](tests/studio_inspector.cpp) |

## Interface contracts

- **One-shot queries.** Themes, Battery, Displays and Doctor make bounded requests. Missing battery data can be JSON `null`. Treat an unreadable diagnostic result as unavailable. Never turn a failed or incomplete check into a healthy result.
- **Streaming.** Commands and Shortcuts emit a snapshot followed by zero-based result indexes for each input line. The first snapshot has a different schema for each command. Keep parsing, bounds checks, reader shutdown and stale response handling in sync with [the bridge](studio/main.cpp). See [command search](docs/USAGE.md#command-guide) and [shortcut search](docs/USAGE.md#shortcut-review).
- **Studio.** [Main.qml](studio/Main.qml) coordinates views and keyboard navigation. [SearchBar.qml](studio/SearchBar.qml) is shared. Register new assets in [resources.qrc](studio/resources.qrc). Keep English `qsTr` strings and placeholders consistent with [Swedish translations](studio/i18n/sv.json). Run [the translation check](tests/studio_i18n.py).
- **Widgets.** [Watts](Watts.qml) polls `battery --json` and uses [Watts.js](Watts.js). System reads a stream. The [root manifest](manifest.json) belongs to Watts and [the second manifest](widgets/system/manifest.json) belongs to System. [install-widget](install-widget) handles optional bar integration.

## Data and side effects

| Operation | Boundary |
| --- | --- |
| Doctor and shortcuts | Read-only. Keep raw errors, service names, binding actions and arguments out of reports. An overlap may be intentional. |
| Commands and themes | Read command headers and palette inputs. Search results and rendered templates never execute automatically. |
| Displays | Only `monitor save` creates a profile. No display command applies a layout. Keep profiles private. |
| Installation | [install](install) checks files and versions, tracks changes in a local receipt and supports rollback. [Installer tests](tests/setup.py) exercise failure and edited-file cases. |
| Verification | Tests use invented readings and temporary homes. Real desktop comparisons and benchmarks are separate. Never turn a personal capture into a test fixture. |

## From code to a release

The [Makefile](Makefile) builds the CLI and Studio, runs tests and packages two editions. [Archive verification](tools/check_archive.py) independently checks the file lists, modes, checksums and metadata. Update both lists together when changing a shipped asset. Source-only maintainer documents stay outside the portable packages.

[Privacy checks](tools/privacy.py) review the index, history and approved artwork. [Release preparation](tools/prepare_release.py) reads public main, applies only the final file changes and verifies that the new tree matches development. It builds both archives separately from the review checkout. [Release tests](tests/release.py) use disposable Git repositories.

The website consumes published assets from GitHub. Its source, hosting and deployment decisions are separate. For the release checklist, see [Testing](docs/TESTING.md#prepare-a-release).
