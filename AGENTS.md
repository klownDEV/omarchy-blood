# Omarchy Blood agent guide

Start with [project status](PROJECT_STATUS.md). Use [architecture](ARCHITECTURE.md) to find the code and [contributing](CONTRIBUTING.md) to set up a new machine. The [roadmap](ROADMAP.md) separates agreed work from proposals. No earlier chat is required.

## Start a session

1. Check `git status --short --branch` and inspect the relevant tracked files. Preserve unfinished edits. Confirm that the checkout belongs to the intended project before writing.
2. Read the current request alongside the status. For a general request to continue, resume the first unfinished agreed task. When the remaining items are proposals, summarize the choices before implementing a new feature.
3. Use the owner's language in conversation. Write source comments, commit messages, documentation and default UI copy in English. Maintain the Swedish translations for Studio.
4. Choose tests for this machine. A Linux x86-64 system can run the simulated suite without Omarchy. See [development environments](CONTRIBUTING.md#choose-an-environment) for desktop and hardware checks.

## Make and verify a change

- This is a Blood package. Start with `package.blood` and `main.blood`. Run `blood guide` for language rules, `blood guide std` for typed library signatures and `blood guide list` for the topic index.
- Run `blood check` and `blood test` after edits. Both sync files from disk. Then run the focused tests in the [component map](ARCHITECTURE.md#component-map) and the [test guide](docs/TESTING.md#local-checks).
- Keep JSON and stream changes consistent across the CLI, Qt bridge, widgets and tests. Preserve the read-only behavior of Doctor and Shortcut Inspector. Use synthetic fixtures for tests and images.
- Update status, roadmap and relevant usage examples when behavior or priorities change. Record what you verified and any remaining gaps. Never claim hardware coverage from fixtures.

## Keep development private

- Use the owner's private development repository under `klownDEV`. Distribute application releases only from `klownDEV/omarchy-blood`. The website has a separate private checkout and deployment decision.
- A new clone lacks the previous machine's Git hooks. Follow the [privacy checklist](CONTRIBUTING.md#before-a-commit-or-push). Use a GitHub no-reply identity. Review the staged diff and scan for secrets before sharing.
- Keep keys, tokens, private URLs, host and hardware identifiers, personal settings, real bindings, logs, local build outputs and machine paths out of commits, screenshots and responses.
- Use `make prepare-release` only for local review. It reads public main and prepares one commit without uploading anything. Keep the public history intact. Publication, website deployment and announcements require separate owner approval.
