# Roadmap

[Project status](PROJECT_STATUS.md) · [Architecture](ARCHITECTURE.md) · [Contributing](CONTRIBUTING.md)

## Published baseline

[0.6.0](https://github.com/klownDEV/omarchy-blood/releases/tag/v0.6.0) introduced the public preview with the CLI, all seven Studio views and two optional widgets. Keep those commands, stream formats and installation paths compatible unless a change is explicitly planned.

## 0.7.0 development

- [x] Run privacy checks and portable tests in private development.
- [x] Prepare an isolated, single-commit release candidate on public main.
- [x] Exercise failed builds, changed public history, private intermediate commits and archive checksums with disposable repositories.
- [x] Document the code map, setup on another computer and the separate website handoff.
- [ ] Select the user-facing scope with the owner, or explicitly choose a maintenance release.
- [ ] Run the appropriate desktop and hardware checks for the selected changes. Record the tested environment type and remaining gaps.
- [ ] Review the final candidate and obtain a publication decision. Coordinate website links only after publication.

## Next product decision

The following ideas are candidates for discussion. Neither is scheduled or implemented as part of this handoff.

| Idea | Why it might help | First proof before committing to a UI |
| --- | --- | --- |
| Compare two theme palettes | A user could see which choices improve text contrast before changing themes. | Reuse [palette.blood](palette.blood) to compare two synthetic palettes offline. Check equal palettes, missing colors and a contrast regression. |
| Explain battery estimates | A user could see why an estimate is unavailable or changes with a charge cap. | Extend the [battery fixtures](tests/cli.py) for missing power readings and charge limits. Verify existing JSON consumers still work. |

Prefer work with a concrete user problem, a measurable benefit from Blood or a shared implementation, and tests that run without private machine data. Keep desktop changes opt-in.

When an idea is accepted, move it into the active checklist with a small testable outcome. After a public release, update [status](PROJECT_STATUS.md), this plan and the website handoff together.
