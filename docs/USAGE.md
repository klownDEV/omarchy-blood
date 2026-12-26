# User guide

[Back to Omarchy Blood](../README.md) · [Testing](TESTING.md)

## Blood Studio

Launch `omarchy-blood-studio`. From source, run `make studio` and use the binaries under `build/`. The optional Qt Quick window calls the Blood executable next to it. Click a swatch to copy its hex value, inspect live battery readings or see the physical arrangement of active outputs. The window follows the desktop accent and supports English and Swedish.

Open the system view directly with `omarchy-blood-studio --system`. One Blood process supplies the last minute of CPU and memory history. Hover over the chart to inspect a sample. Pausing, hiding the window or switching views stops the reader. Resuming starts a new graph. Samples stay in memory and disappear when you leave the view.

Open the command guide with `omarchy-blood-studio --commands`. Search results update as you type. Copy name puts only the selected command name on the clipboard, without arguments or a newline. Review the command before using it. The guide never executes a result.

Open [Shortcut Inspector](#shortcut-review) with `omarchy-blood-studio --shortcuts` or [Blood Doctor](#blood-doctor) with `omarchy-blood-studio --doctor`. The app launcher also offers these actions on desktops that support them.

| Key | Action |
| --- | --- |
| 1, 2, 3, 4, 5, 6, 7 | Themes, battery, displays, system, commands, shortcuts, Doctor |
| ↑ / ↓ or K / J | Browse palettes, commands, shortcuts or checks |
| Ctrl+F | Focus shortcut search in Shortcut Inspector or open command search elsewhere |
| Ctrl+E | Toggle exact key combinations in Shortcut Inspector |
| Ctrl+O | Toggle possible conflicts in Shortcut Inspector |
| Esc or Enter | Leave the search field and restore single-key shortcuts |
| Page Up / Page Down | Scroll through command details |
| Ctrl+Shift+C | Copy the command name in Commands or the suggested diagnostic command in Doctor |
| Space | Pause or resume system monitoring, retry a failed reader or refresh another view |
| ← / → | Inspect older or newer samples while paused |
| R or Ctrl+R | Refresh the current view or restart system history |
| ? or F1 / Esc | Show or hide shortcuts |
| Q | Quit |

Each Studio archive includes the matching CLI and a `studio-qt.txt` file with the Qt series used to compile it. Keep the two executables together. Run `./omarchy-blood-studio --check-runtime` to check the Qt loader, Quick imports and SVG plugin without opening a window. See the [installation guide](../README.md#install) for the launcher and uninstall command.

## Blood Doctor

```sh
omarchy-blood doctor
omarchy-blood doctor --strict --json
omarchy-blood-studio --doctor
```

Run Doctor before an update or when the desktop behaves unexpectedly. Studio selects the first check that needs review. Select another row to see the result and a command for investigating it locally. **Copy command** puts that fixed command on the clipboard. You decide whether to run it. Doctor never installs packages, edits files, restarts services or applies repairs.

| Check | What triggers a review |
| --- | --- |
| Desktop tools | A missing executable among `omarchy`, `hyprctl`, `pacman`, `df` and `systemctl` in absolute PATH directories |
| Package consistency | The local [pacman database check](https://man.archlinux.org/man/core/pacman/pacman.8.en) reports a problem such as a missing dependency or a conflict |
| Hyprland configuration | `hyprctl -j configerrors` returns one or more nonblank error lines |
| Root disk space | Less than 10 GiB available on `/`, the target for an Omarchy update |
| System services | One or more failed services in the system manager |
| User services | One or more failed services in the current user's manager |

**Unavailable** means a check could not run or returned an unreadable result. For example, a terminal outside a Hyprland session may have no connection to the compositor. Retry from the desktop after resolving the missing prerequisite. The package check has a five-second timeout. Each other command has 1.5 seconds.

The report normally exits with status 0. With `--strict`, either a review or an unavailable check returns 1. Invalid arguments return 2. JSON includes `passed`, `review`, `unavailable`, `minimum_free_mib`, `missing_tools` and six `checks`. Each check has an `id`, a `status` of `ok`, `review` or `unavailable`, and a `value`. Values are counts, free space in whole MiB for `root_free_mib`, or `null` for the package check and unavailable results.

The report excludes package names, raw error text, service names and paths from diagnostic output. Running a suggested command in your terminal may reveal those details. Keep its output private.

## Command guide

```sh
omarchy-blood commands
omarchy-blood commands theme background
omarchy-blood commands brightness
omarchy-blood commands --json "restart wifi"
omarchy-blood commands --all --json
omarchy-blood commands -- --fullscreen
```

The guide reads the leading comment headers of installed `omarchy-*` scripts under `$OMARCHY_PATH/bin` (default `/usr/share/omarchy/bin`). It recognizes packaged links to matching names in `/usr/bin`. It skips unrelated links, non-executable files and malformed or oversized headers. It does not search the rest of PATH, source scripts or write a cache.

Each word must match a name, alias, summary, argument or example. Exact names come first. Common Swedish search terms also work. Descriptions stay in the language supplied by Omarchy. The sudo label reflects the script's metadata. A missing label does not guarantee that an operation is unprivileged.

Use `--all` to include internal commands in the CLI and `--json` for Omarchy's catalog format. Use `--` before a search term starting with a dash. An empty result is a successful search. A missing command directory returns status 1 and bad options return 2.

Studio uses `commands --stream` to read the visible catalog once per session. The first output line is a compact JSON catalog. Each input line (up to 1024 UTF-8 bytes) returns a JSON array of zero-based indexes into that catalog. A blank line lists every entry. EOF ends the process. Refresh to see newly installed commands. Closing the view discards the query and stops the reader.

## Shortcut review

```sh
omarchy-blood shortcuts
omarchy-blood shortcuts --overlaps
omarchy-blood shortcuts --search 'super s'
omarchy-blood shortcuts --search '=super+shift+s'
omarchy-blood shortcuts --overlaps --search 'ctrl alt t' --json
omarchy-blood shortcuts --all --json
hyprctl binds | omarchy-blood shortcuts --stdin
```

In **Shortcut Inspector**, type `super s` to see Super + S and combinations with extra modifiers. Select **Exact keys** to exclude Super + Shift + S. Select **Possible conflicts** to show only groups with multiple records. A press and a release appear separately. The skipped count matters. A search with no results cannot rule out a binding that the parser skipped.

The CLI prints only counts by default. The live reader asks Hyprland for its plain `hyprctl binds` output. With `--stdin` it reads that format from a pipe instead. It never evaluates Lua, dispatches an action or changes a binding.

`--search` shows matching groups, with exact combinations first. Separate words with spaces or plus signs in any order. Matching ignores case. `win` and `meta` mean Super, and `control` means Ctrl. Try `mute` for keys such as `XF86AudioMute`. Prefix the query with `=` to require the full key name and all modifiers. The counts at the top and in JSON describe the whole input, even when the displayed groups are filtered.

`--overlaps` shows key combinations that share a trigger and submap. `--all` includes single bindings too. The guide formats modifiers with a plus between each part, as in `SUPER + SHIFT + S`. Positions are one-based records in the input. Map 0 denotes the default submap. Other maps get temporary numbers in encounter order. The report omits submap names, descriptions, dispatchers and arguments. Keep detailed results and raw Hyprland output private.

An overlap can be an intentional sequence of actions. Review it before changing your configuration. The parser recognizes common Super, Ctrl, Alt and Shift combinations, named keys, explicit keycodes and mouse buttons. It distinguishes press and release, and long press, click and drag where the input reports them. It keeps numeric codes separate from symbols, without guessing the active layout. Catch-all bindings, unsupported modifiers or flags and ambiguous records count as skipped. The check covers exact overlaps. Actual behavior also depends on the compositor and keyboard layout. The reader accepts up to 4 MiB and 8192 records.

Studio uses `shortcuts --stream` to read one snapshot. The first line is the same JSON report as `shortcuts --all --json`. Each subsequent input line of up to 1024 UTF-8 bytes returns an array of zero-based indexes into `groups`. A blank query returns all groups. EOF ends the reader. Use Ctrl+R to get fresh bindings after editing your configuration. Hiding Studio or leaving the view stops the reader and clears the query.

## System activity

~~~sh
omarchy-blood system
omarchy-blood system --json
omarchy-blood system --watch
omarchy-blood system --shell
omarchy-blood system --bar-widget
~~~

The summary and JSON modes sample the aggregate Linux CPU counters twice, about 200 ms apart. They exclude idle and I/O wait from busy time and avoid counting guest time twice. An interval with no measurable change or a counter reset yields an unknown percentage. Used RAM is total minus available RAM. Load averages cover 1, 5 and 15 minutes.

* **JSON** includes aggregate numbers, a flag identifying a fan-control temperature and nulls for unavailable readings. Memory and swap sizes use KiB. No hostnames, model names, sensor paths or process lists appear in the output.
* **Watch** streams one JSON line per second after the first short sample. Use Ctrl+C to stop. There is no background service or history file.
* **Shell** prints the two tab-separated CPU and memory rows expected by the power panel. The interval can differ from a single invocation of top. This format keeps Omarchy's GB labels for binary units.
* **Bar widget** prints Omarchy's raw idle and total CPU counters, memory percentage and one-minute load immediately. The raw total includes every field to match the bar protocol. Compare successive readings to measure activity.

Temperature detection prefers package or die readings from the coretemp, k10temp and zenpower drivers. Recognized CPU thermal zones and core readings are fallbacks. Tctl can include an offset and is labeled separately. Unrecognized or missing sensors do not prevent monitoring. Missing or invalid required CPU or RAM counters return status 1. Bad options return 2.

## Theme preview and rendering

```sh
omarchy-blood theme list --json
omarchy-blood theme catalog
omarchy-blood theme preview catppuccin --json
omarchy-blood theme colors catppuccin
omarchy-blood theme render catppuccin hyprland.lua
omarchy-blood theme bundle catppuccin
```

- Use a stock theme name or a path ending in `colors.toml`. The list includes stock directories with a palette. Custom themes can be inspected by explicit path.
- Preview shows the 16 ANSI colors and the [WCAG relative luminance contrast ratio](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) of foreground and accent against the background. The 4.5:1 reference is for normal text on an opaque background. It does not evaluate app styles, transparency or an entire theme's accessibility.
- Render writes one template to stdout. Supply a stock output name or an explicit path such as `./demo.tpl`. Bundle writes a JSON object mapping all stock output names to rendered text.
- The parser accepts flat color assignments, semantic and legacy ANSI aliases, derived shades, RGB and stripped hex tokens, color mixes and common Omarchy border gradients. It rejects malformed colors and unresolved placeholders. It is not a full TOML parser.
- Rendering does not run code, apply themes, merge user overrides, add glass effects or restart apps. A template can contain executable configuration. Review output before using it.

## Monitor profiles

```sh
omarchy-blood monitor list --json
omarchy-blood monitor save desk
omarchy-blood monitor profiles
omarchy-blood monitor match
omarchy-blood monitor plan desk
omarchy-blood monitor show desk --lua
omarchy-blood monitor scale DP-3 1.25
```

`desk` and `DP-3` are examples. Use the connector from your own list. Live commands require Hyprland and `hyprctl`. Only `save` creates a profile. It uses a new owner-only file in `$XDG_STATE_HOME/omarchy-blood/monitors/` or `~/.local/state/omarchy-blood/monitors/`. Existing files are never replaced. To forget a profile, remove its named JSON file from this directory.

Profiles retain connector, resolution, refresh rate, position, transform and scale. The raw Hyprland response, serial numbers, display descriptions and workspaces are discarded. Keep profiles and diagnostic output private.

`match` lists profiles with the same set of active connectors. `plan` additionally checks that set before printing the saved Lua. `show` works offline. `scale` suggests a scale with whole logical pixels. No command evaluates Lua, rewrites Hyprland settings or changes your screens. Mirroring is unsupported. Connector names alone cannot prove that the same displays are connected or that a mode is supported.

## Battery

```sh
omarchy-blood battery
omarchy-blood battery --shell
omarchy-blood battery --json
```

Plain text follows the installed Omarchy language, with English fallback. The arrows use Nerd Font glyphs. The panel format is tab-separated with ASCII numeric fields and a translated duration. On panels with charge controls, the CLI includes battery health when a design capacity is known and reports readable sysfs charge thresholds. A threshold of 0 or 100 means the limit is off. The check never writes to the battery. Firmware-only controls, saved one-time overrides and sleep history are outside its scope. JSON reports percentages, watts, watt-hours, minutes, cycles, battery health and support for a sysfs charge limit. Missing readings are null. No system battery yields JSON null or empty text and exit status 0. Read errors return 1 and invalid arguments return 2.

The CLI chooses the first present system battery in lexical order and excludes peripheral batteries. There is no aggregation. It reads Linux sysfs directly. Power comes from instantaneous power or current times live voltage. Charge-based devices use design voltage for stored energy when available. Time follows the current load and the selected battery's charge limit. UPower selection, smoothing and fallback estimates can differ. The widget shows battery power, not total wall power.

## Optional bar widgets

Both widgets require Omarchy Shell with plugin support and `omarchy-blood` on its PATH. Review the installer, QML and JavaScript first. Plugins run with desktop user permissions. From the extracted archive run the desired command as your desktop user. The Arch package installs the same helper at `/usr/share/omarchy-blood/install-widget`.

~~~sh
./install-widget system
./install-widget watts
~~~

Each command installs only the selected widget under `~/.config/omarchy/plugins/` and enables it on the right. Existing files are never replaced. Running the installer without arguments selects watts.

**System activity** shows CPU and RAM percentages. Click to switch to a compact CPU view. Hover for temperature and RAM details. Each instance keeps one local reader open, updates about once a second and hides stale readings. Remove it with `omarchy plugin remove klowndev.system`.

**Battery watts**

The bar displays a reading such as **↓13.7 W** while discharging or **↑24.2 W** while charging. Click to toggle the stock power panel.

Every instance queries the CLI every ten seconds and hides when power is unavailable. Remove it with `omarchy plugin remove klowndev.watts`. To upgrade a widget, remove and reinstall it. The portable uninstaller can ask Omarchy to remove both unchanged widgets with `omarchy-blood-uninstall --widgets`. Review custom widgets manually. Omarchy may keep its own plugin backup.
