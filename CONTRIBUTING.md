# Contributing to Omarchy Blood

[Agent guide](AGENTS.md) · [Current work](PROJECT_STATUS.md) · [Architecture](ARCHITECTURE.md) · [Test reference](docs/TESTING.md)

## Choose an environment

You can develop away from the Omarchy desktop. An x86-64 Ubuntu 24.04 runner builds and tests both editions in [CI](.github/workflows/build.yml).

| Work | Where to run it | What remains to verify |
| --- | --- | --- |
| Read code, plan changes and edit documentation | Any computer with access to the private repository | A Linux build for runtime changes |
| CLI, Qt Quick, translations, widget parsers and installer tests | Linux x86-64 with the dependencies below | Desktop behavior |
| Windows development | An x86-64 Ubuntu environment in [WSL 2](https://learn.microsoft.com/en-us/windows/wsl/about), a Linux VM or a remote Linux checkout | WSL is an option to try. The reference build runs on Ubuntu in CI. |
| macOS or ARM development | Edit locally and build on an x86-64 Linux host or runner. An ARM Linux VM alone does not match the pinned toolchain. | Native macOS, Windows and ARM packages are outside the current release matrix. |
| Installed scripts, live shortcuts, Hyprland and bar integration | A disposable Omarchy installation or suitable Omarchy VM | A VM can miss hardware behavior |
| Charging, real displays, suspend and resume | A suitable physical machine | Report aggregate results only |

The website uses its own private checkout. Application development does not require the website, VPS access or a deployment key.

## Start a fresh checkout

Sign in with the GitHub client on the new machine and clone the owner's **private development repository**. Use its main branch as your starting point. Keep the public distribution repository separate. New clones contain tracked files and commits. Local toolchains, Git hooks, current chat context and uncommitted changes stay on the original machine.

Read [project status](PROJECT_STATUS.md), then run `git status --short --branch`. Confirm the working tree before creating a short-lived feature branch. If you already have work in progress, preserve it.

### Switch computers

1. On the first machine, review and commit your work. Follow the [privacy checklist](#before-a-commit-or-push) before pushing the current branch to the private origin. GitHub only receives commits you push.
2. On the next machine, open the repository root. Start a new assistant session with [AGENTS.md](AGENTS.md). On a clean checkout, fetch the private origin, switch to the same branch and fast-forward from its upstream.

```bash
git status --short --branch
git fetch origin
git switch main
git pull --ff-only
```

The example follows main. Substitute your actual branch when work is on a feature branch. If the checkout has local edits or the branches have diverged, review the differences before proceeding. Never force a push to synchronize machines.

Use the local toolchain on each computer. Rebuild ignored files and keep credentials and caches on their original machine. Verify the checkout below.

## Ubuntu 24.04 setup

The full release suite uses Python 3.12+, GNU Make, Bash, Node.js, Git, Clang 16+, a C++17 compiler and Qt 6.4+ within the Qt 6 series. From the repository root, install the following packages on an Ubuntu development system if needed.

```bash
sudo apt-get update
sudo apt-get install build-essential clang git curl ca-certificates python3 nodejs \
  tar gzip desktop-file-utils fonts-dejavu-core qmake6 qt6-base-dev qt6-declarative-dev \
  qt6-svg-dev qt6-qpa-plugins qml6-module-qtquick qml6-module-qtquick-controls \
  qml6-module-qtquick-layouts qml6-module-qtquick-templates qml6-module-qtquick-window \
  qml6-module-qtqml-workerscript
```

The installer option `--deps` is for Omarchy with pacman. Run the tests as an ordinary user. No application installation is required.

### Pinned tools

Skip this download if you already have the pinned tools. On a fresh Linux x86-64 checkout the following Bash block verifies both archives before extraction. It writes only under the ignored `build/tools/` directory. The [workflow](.github/workflows/build.yml) carries the same versions and digests.

```bash
(
  set -euo pipefail
  test "$(uname -s)-$(uname -m)" = Linux-x86_64
  test ! -e build/tools/blood
  test ! -e build/tools/bin/gitleaks
  mkdir -p build/tools/downloads build/tools/bin
  cd build/tools/downloads
  curl -q --proto '=https' -fsSL --retry 3 https://github.com/anomalyco/blood/releases/download/v0.0.30/blood-0.0.30-linux-x86_64.tar.gz -o blood.tar.gz
  echo '634709a5df3dcea0b6922ad6d48c426cfe92987f1457c4a13e678ab4915cf1ab  blood.tar.gz' | sha256sum -c -
  curl -q --proto '=https' -fsSL --retry 3 https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz -o scanner.tar.gz
  echo '551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb  scanner.tar.gz' | sha256sum -c -
  mkdir ../blood
  # Blood discovers source recursively, including files ignored by Git.
  tar --exclude='*.blood' -xzf blood.tar.gz -C ../blood
  tar -xzf scanner.tar.gz -C ../bin gitleaks
)
```

The [Makefile](Makefile) detects these tools. If Blood reports errors in `share/skill/examples`, move the toolchain containing those examples outside the checkout and repeat the filtered extraction. Keep the Blood cache outside the checkout too.

For direct commands, run this in the current shell at the repository root.

```bash
export PATH="$PWD/build/tools/blood:$PWD/build/tools/bin:$PATH"
blood --version
clang --version
qmake6 -query QT_VERSION
```

## Verify the checkout

Start with the fastest checks that exercise the change.

```bash
python3 tests/docs.py
python3 tests/release.py
blood check
blood test
make test
```

For both archives, the Qt interface in English and Swedish, installation, upgrade and removal, use the same headless path as CI.

```bash
STUDIO_FIXTURES=1 make release-test
(cd dist && sha256sum -c *.sha256)
```

The UI runs offscreen. For the actual desktop, use `make desktop-test` in a suitable Omarchy session and the [fresh desktop checklist](docs/TESTING.md#fresh-desktop-check). Keep live comparisons and benchmarks local.

## Before a commit or push

1. Set a repository-local Git identity with a public project name and your own GitHub no-reply address. Never copy credentials or Git configuration from another machine.
2. Stage the intended paths individually. Review `git diff --cached --stat`, the full `git diff --cached` locally and any binary changes. Run `git diff --cached --check` and `python3 tools/privacy.py --staged`. Add new reviewed paths explicitly to [the allowlist](tools/privacy.py) when required. Never disable a check to make a push pass.
3. Commit after review. Run `make privacy` with a clean working tree. This scans tracked files, Git history, commit messages and identities. Keep Gitleaks available.
4. Before an authorized push, verify the actual push destination against the intended private repository under `klownDEV`. Confirm private visibility in GitHub and push only your reviewed branch. Keep raw remote URLs and any embedded credentials out of logs. Inspect the results of both CI jobs.

[Local Git hooks](https://git-scm.com/book/en/v2/Customizing-Git-Git-Hooks) do not travel with a clone. The original workspace checks identity and the index before commits, then checks the remote, branch, full history and live private visibility before pushes. Perform the equivalent checks above on every new client. A successful CI run happens after upload.

## Maintain the handoff

Write repository prose and commit messages in English. Keep Studio translations synchronized. Update the [component map](ARCHITECTURE.md) when a boundary changes, [status](PROJECT_STATUS.md) when a milestone changes, and the [roadmap](ROADMAP.md) when the owner selects or defers work.

Use [release preparation](docs/TESTING.md#prepare-a-release) for a local review candidate. Publication requires an owner decision. The website maintainer can use the generated `website-update.md` after the actual downloads are public. Keep personal notes, private machine data, unfinished disclosures and operational secrets out of all tracked files. The reviewed final tree can become public.
