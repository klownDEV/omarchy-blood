<h1 align="center">
  <img src="docs/blood.webp" width="100%" alt="Omarchy Blood">
</h1>

<p align="center">
  <strong>Check your desktop. Find a shortcut conflict. Trace a CPU spike.</strong><br>
  A native <a href="https://github.com/anomalyco/blood">Blood</a> CLI, a Qt Quick desktop app and two optional bar widgets for <a href="https://github.com/omacom/omarchy">Omarchy</a>.
</p>

<p align="center">
  <a href="#install"><strong>Install</strong></a> ·
  <a href="#blood-studio">Gallery</a> ·
  <a href="#try-it">CLI</a> ·
  <a href="#bar-widgets">Widgets</a> ·
  <a href="docs/USAGE.md">Guide</a>
</p>

<p align="center">
  <a href="docs/studio.png"><img src="docs/studio.png" width="850" alt="Blood Studio tracing one minute of CPU activity in red and memory use in turquoise"></a><br>
  <sub>Press <kbd>Space</kbd> to pause, then <kbd>←</kbd> or <kbd>→</kbd> to inspect a spike.</sub>
</p>

## Blood Studio

Before an update, press <kbd>7</kbd> for **Blood Doctor**. It checks six parts of your setup and opens the first item that needs attention. You can copy a command to investigate it yourself.

Planning a new keybinding? Press <kbd>6</kbd>, type `super shift s` and turn on **Exact keys**. **Shortcut Inspector** separates a key press from a release and flags combinations that can trigger multiple actions.

<table>
  <tr>
    <td width="50%" valign="top">
      <a href="docs/doctor.png"><img src="docs/doctor.png" width="100%" alt="Blood Doctor highlights 6.5 GiB free against a 10 GiB update target and offers a disk space command"></a><br>
      <strong><a href="docs/USAGE.md#blood-doctor">Blood Doctor</a></strong> · Check packages, services, disk space and Hyprland.
    </td>
    <td width="50%" valign="top">
      <a href="docs/shortcuts.png"><img src="docs/shortcuts.png" width="100%" alt="Shortcut Inspector shows two bindings on Super Shift S press and a separate binding on release"></a><br>
      <strong><a href="docs/USAGE.md#shortcut-review">Shortcut Inspector</a></strong> · Search keys and review possible conflicts.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <a href="docs/commands.png"><img src="docs/commands.png" width="100%" alt="Three commands match screenshot, with arguments and examples for capture screenshot"></a><br>
      <strong><a href="docs/USAGE.md#command-guide">Commands</a></strong> · Search by task or alias.
    </td>
    <td width="50%" valign="top">
      <a href="docs/themes.png"><img src="docs/themes.png" width="100%" alt="Blood Moon with 16 ANSI swatches and a text contrast ratio of 15.67 to 1"></a><br>
      <strong><a href="docs/USAGE.md#theme-preview-and-rendering">Themes</a></strong> · Check contrast and copy hex colors.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <a href="docs/battery.png"><img src="docs/battery.png" width="100%" alt="Simulated battery at 64 percent drawing 16 watts with two hours remaining"></a><br>
      <strong><a href="docs/USAGE.md#battery">Battery</a></strong> · Track power draw and time left.
    </td>
    <td width="50%" valign="top">
      <a href="docs/displays.png"><img src="docs/displays.png" width="100%" alt="A landscape display with a second display rotated into portrait orientation on the right"></a><br>
      <strong><a href="docs/USAGE.md#monitor-profiles">Displays</a></strong> · Check layout, refresh rate and scale.
    </td>
  </tr>
</table>

<p align="center">
  <sub>Click a screenshot to enlarge it. Studio is shown with simulated data and the <a href="docs/blood-moon/colors.toml">Blood Moon</a> example palette.</sub>
</p>

Studio follows your desktop accent and supports English and Swedish. Use <kbd>1</kbd> through <kbd>7</kbd> to switch views and <kbd>?</kbd> to see the [keyboard shortcuts](docs/USAGE.md#blood-studio). Press <kbd>Esc</kbd> to leave a search field first.

<img src="docs/pulse.svg" width="100%" alt="">

## Install

**Source version 0.7.0 · Linux x86-64 · Python 3.9+**

Development builds may be ahead of the published preview. For a ready-to-use download, choose a [published release](https://github.com/klownDEV/omarchy-blood/releases) and follow the instructions for that version.

Run the installer as your regular user on Omarchy. It installs under `~/.local`.

**From a source checkout**, build and install Studio and the CLI together.

```sh
./install --studio --deps
```

For just the CLI, use `./install --cli --deps`. The `--deps` option asks `omarchy pkg add` for missing Arch packages, which may require administrator access. If Blood is missing, the installer also downloads the [Blood 0.0.30 compiler](https://github.com/anomalyco/blood/releases/tag/v0.0.30), verifies its pinned SHA-256 digest and removes it after the build.

**From a portable archive**, choose the CLI edition for terminal use or the Studio edition for both programs and a launcher entry. Both editions come prebuilt.

<details>
<summary><strong>Verify and extract a portable archive</strong></summary>

Place the archive and its trusted SHA-256 file in an empty directory. For Studio, run the following in that directory.

```sh
file=omarchy-blood-0.7.0-studio-linux-x86_64.tar.gz
sha256sum -c "$file.sha256" &&
  tar -xzf "$file" &&
  cd omarchy-blood-0.7.0
```

For the CLI edition, set `file=omarchy-blood-0.7.0-linux-x86_64.tar.gz` instead. Extract each edition separately. Run `./omarchy-blood --help` to try the CLI before installing.

Studio needs the Qt 6 series in `studio-qt.txt` or a compatible newer one, including Quick, Controls, Layouts and SVG. Use `./install --cli` to skip Studio.

</details>

Run `./install --deps` in the extracted folder. For offline setup with existing dependencies, use `./install`.

- **Preview changes** with `./install --dry-run`. To upgrade, run the installer from a newer copy of the same edition. A local receipt protects edited files.
- **Command missing?** Add `~/.local/bin` to your session PATH or run `~/.local/bin/omarchy-blood --help` directly.

## Try it

After installation, preview Blood Moon from the project root or an extracted archive.

```sh
omarchy-blood theme preview ./docs/blood-moon/colors.toml
```

Blood Moon has a text contrast of **15.67∶1** and an accent contrast of **6.04∶1**. The command prints both ratios and all 16 ANSI colors. Your active theme stays in place.

| What you want to do | Command |
| --- | --- |
| [Check your desktop](docs/USAGE.md#blood-doctor) | `omarchy-blood doctor` |
| [Look up an exact shortcut](docs/USAGE.md#shortcut-review) | `omarchy-blood shortcuts --search '=super+shift+s'` |
| [Find screenshot tools](docs/USAGE.md#command-guide) | `omarchy-blood commands screenshot` |
| [Count possible shortcut conflicts](docs/USAGE.md#shortcut-review) | `omarchy-blood shortcuts` |
| [Stream CPU and memory readings](docs/USAGE.md#system-activity) | `omarchy-blood system --watch` |
| [Read battery data as JSON](docs/USAGE.md#battery) | `omarchy-blood battery --json` |
| [Preview a stock theme](docs/USAGE.md#theme-preview-and-rendering) | `omarchy-blood theme preview tokyo-night` |
| [List active displays](docs/USAGE.md#monitor-profiles) | `omarchy-blood monitor list` |

Stop a stream with <kbd>Ctrl</kbd> + <kbd>C</kbd>. Open **Omarchy Blood Studio** from the launcher or jump straight to a view.

```sh
omarchy-blood-studio --doctor
omarchy-blood-studio --shortcuts
omarchy-blood-studio --system
omarchy-blood-studio --commands
```

## Bar widgets

<p align="center">
  <a href="docs/widgets.png"><img src="docs/widgets.png" width="498" alt="System and Watts widgets with sample readings of 28 percent CPU, 47 percent RAM and 16 watts of battery draw"></a>
</p>

**System** shows CPU and RAM. Click to switch to CPU only. **Watts** shows battery power while charging or discharging. Click to open the power panel.

With Omarchy Shell running, choose either command from the project root or extracted archive. Each adds one widget to the right of the bar.

```sh
./install-widget system
./install-widget watts
```

See [widget behavior and removal](docs/USAGE.md#optional-bar-widgets) for individual controls.

## Uninstall

```sh
omarchy-blood-uninstall
```

Add `--widgets` to remove matching widgets through Omarchy and `--dry-run` to preview changes. The uninstaller stops if it finds edited files. It keeps saved monitor profiles, Omarchy backups and system dependencies.

## Build from source

Working in a Git checkout? Start with `CONTRIBUTING.md` for setup on another computer, `ARCHITECTURE.md` for the code map and `PROJECT_STATUS.md` for the current handoff. Assistants should read `AGENTS.md` first.

For a manual build, use Blood 0.0.30, Clang 16+ and GNU Make. Studio adds a C++17 compiler, qmake6 and the Qt modules listed under [Install](#install). Blood is pre-alpha, so builds pin the compiler version.

```sh
make build
./build/omarchy-blood commands theme
make studio
./build/omarchy-blood-studio --commands
```

Run `make test` for the core suite or `STUDIO_FIXTURES=1 make release-test` to exercise both portable editions. Arch users can build local packages with `make package` or `make studio-package`. [Packaging and verification](docs/TESTING.md#packaging)

## Compatibility and privacy

The [Studio tests](docs/TESTING.md#local-checks) exercise all seven views in English and Swedish with simulated readings. The [fresh desktop check](docs/TESTING.md#fresh-desktop-check) covers installation, Hyprland, bar widgets and removal.

The tools work offline with no telemetry. Doctor reports counts and status without raw errors or service names. Shortcut Inspector omits actions, arguments and descriptions. Both views are read-only. Studio keeps graph samples in memory. Only `monitor save` creates a display profile. Display commands never apply settings. Keep diagnostic output, personal key combinations and profiles private.

<img src="docs/pulse.svg" width="100%" alt="">

<p align="center">
  <strong>Omarchy Blood</strong> · An independent project that leaves existing Omarchy commands in place.<br>
  <sub><a href="LICENSE">MIT license</a> · <a href="licenses/THIRD-PARTY-NOTICES.md">Third-party notices</a> · <a href="docs/TESTING.md">Testing</a> · <a href="#uninstall">Uninstall</a></sub>
</p>
