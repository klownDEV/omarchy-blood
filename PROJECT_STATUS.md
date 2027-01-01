# Project status

[Agent guide](AGENTS.md) · [Roadmap](ROADMAP.md) · [Code map](ARCHITECTURE.md) · [Setup](CONTRIBUTING.md)

## Handoff for 0.7.0

| Area | State at this handoff |
| --- | --- |
| Public baseline | [v0.6.0 Public Preview](https://github.com/klownDEV/omarchy-blood/releases/tag/v0.6.0) is the published reference for this development cycle. |
| Working version | 0.7.0 in [package.blood](package.blood). The version in source alone does not establish a release. Confirm publication on [GitHub Releases](https://github.com/klownDEV/omarchy-blood/releases). |
| User features | A Blood CLI, seven Studio views in English and Swedish, and optional Watts and System widgets. Doctor and Shortcut Inspector already shipped in 0.6.0. |
| Current work | Release preparation, private CI, portable tests and handoff documentation. No additional end-user feature has been selected for 0.7.0. |
| Website | Maintained in a separate private repository. Coordinate links after a public release. The application build never deploys the site. |

## Verified baseline

The 0.7.0 tooling baseline passed 33 native Blood tests and 89 Python tests, including 13 release preparation cases. These counts exclude the separate Qt, widget, installer and archive checks. Treat them as a recorded baseline. Read the latest run for changes.

- The [GitHub workflow](.github/workflows/build.yml) ran both privacy and portable jobs on Ubuntu 24.04 x86-64. The Studio suite exercised both languages offscreen.
- Local release preparation built and checked both portable archives, installed the CLI, upgraded to Studio and removed the installation in isolation.
- The prepared source matched the development tree and contained one extra commit on public main. No private working commits, remotes or tags appeared in the candidate.
- Physical battery behavior, hot-plugging and suspend or resume remain hardware checks. See [fresh desktop checks](docs/TESTING.md#fresh-desktop-check).

## Blood 0.0.30 compatibility candidate (unpublished)

The development CLI is now pinned to Blood 0.0.30. The verified official Linux x86-64 compiler archive is 136,224,757 bytes, SHA-256 `634709a5df3dcea0b6922ad6d48c426cfe92987f1457c4a13e678ab4915cf1ab`. The installer, CI and documentation use the same release; the installer download limit reflects the actual archive size. The monitor scale command explicitly owns a copy of the selected display before changing its scale to comply with the newer borrow checker; it still only prints a suggestion.

On an isolated Linux x86-64 workspace with Clang 19, the compiler check, lint (zero findings), 33 native Blood tests, CLI build and startup, and all 90 Python unit tests passed (including the scale-preservation regression). Translation, documentation, privacy fixture, widget parser and temporary-home widget installer checks also passed. No real desktop settings or hardware were exercised. Studio's native Qt build, offscreen runtime, Arch packaging and physical desktop/hardware checks remain to be verified before any release. The product version remains 0.7.0 development, not a public release.

## Where to resume

1. Check the current working tree, branch and latest tests before relying on this snapshot. A fresh clone has its own tools, local Git configuration and hooks.
2. On a new machine, follow the [setup guide](CONTRIBUTING.md#choose-an-environment) and run the [quick checks](CONTRIBUTING.md#verify-the-checkout).
3. Review the [next decisions](ROADMAP.md#next-product-decision) with the owner. Prepare a new candidate after any further changes. Earlier candidates describe older source trees.

Update this page when a milestone changes. Record the version, observed results, outstanding decisions and the next concrete action. Keep private repository addresses, local paths and raw logs out of the handoff.
