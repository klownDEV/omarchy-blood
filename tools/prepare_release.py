"""Build a local release candidate on public main without publishing anything."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "https://github.com/klownDEV/omarchy-blood"
PUBLIC = PROJECT + ".git"


class ReleaseError(Exception):
    pass


def require(ok, message):
    if not ok:
        raise ReleaseError(message)


def environment(home):
    # No account credentials, global Git settings, desktop state or live data.
    env = dict(PATH=os.environ["PATH"], HOME=str(home), LC_ALL="C.UTF-8", TZ="UTC",
               XDG_CACHE_HOME=str(home / "cache"), GIT_CONFIG_NOSYSTEM="1",
               GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_ALLOW_PROTOCOL="https", STUDIO_FIXTURES="1")
    if os.environ.get("LD_LIBRARY_PATH"):
        env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
    return env


def run(directory, env, *args, data=b"", reason=None):
    process = subprocess.run(args, cwd=directory, env=env, input=data, capture_output=True)
    require(process.returncode == 0, reason or f"{Path(args[0]).name} {args[1]} failed")
    return process.stdout


def version(repo, env, revision):
    content = run(repo, env, "git", "show", f"{revision}:package.blood")
    matches = re.findall(rb'^ *version: "([0-9]+\.[0-9]+\.[0-9]+)" *$', content, re.M)
    require(len(matches) == 1, "invalid version in package.blood")
    return tuple(map(int, matches[0].split(b".")))


def stage(root, candidate, env):
    run(root, env, sys.executable, "tools/privacy.py",
        reason="check the working tree and run make privacy")
    private = run(root, env, "git", "rev-parse", "HEAD").strip().decode()
    address = run(root, env, "git", "config", "--local", "user.email",
                  reason="set a repository-local GitHub no-reply address").strip().decode()
    require(re.fullmatch(r"(?:[0-9]+\+)?klowndev@users\.noreply\.github\.com", address, re.I),
            "use the project no-reply identity")
    env = dict(env, GIT_COMMITTER_NAME="klownDEV", GIT_COMMITTER_EMAIL=address)

    # Only public objects enter the destination. Never add a development remote.
    run(env["HOME"], env, "git", "clone", "--no-local", "--single-branch", "--no-tags",
        "--template=", "--branch", "main", PUBLIC, str(candidate),
        reason="could not read public main")

    def git(*args, **kwargs):
        return run(candidate, env, "git", *args, **kwargs).strip()

    git("remote", "remove", "origin")
    base = git("rev-parse", "HEAD").decode()
    run(root, env, "git", "merge-base", "--is-ancestor", base, private,
        reason="integrate the current public main into development first")
    current = version(root, env, private)
    require(current > version(candidate, env, base), "increase the version above public main")
    tag = "v" + ".".join(map(str, current))

    patch = run(root, env, "git", "diff", "--binary", "--full-index", "--no-ext-diff",
                "--no-textconv", "--no-renames", base, private, "--")
    git("apply", "--index", "-", data=patch)
    git("diff", "--cached", "--check")
    tree = run(root, env, "git", "rev-parse", f"{private}^{{tree}}").strip()
    require(git("write-tree") == tree, "release files or modes differ")
    git("config", "user.name", "klownDEV")
    git("config", "user.email", address)
    run(candidate, env, sys.executable, "tools/privacy.py", "--staged",
        reason="release index failed the privacy check")
    git("commit", "-m", f"Release {tag}")
    require(git("rev-parse", "HEAD^{tree}") == tree, "release tree changed")
    require(git("show", "-s", "--format=%P", "HEAD") == base.encode(), "unexpected commit history")
    require(not git("remote") and git("for-each-ref", "--format=%(refname)") == b"refs/heads/main",
            "unexpected release refs or remotes")
    require(not git("fsck", "--full", "--no-reflogs", "--unreachable"), "unused Git objects")
    run(candidate, env, sys.executable, "tools/privacy.py",
        reason="release history failed the privacy check")
    return base, tag, private


def build(candidate, scratch, env, tag):
    # Keep ignored compiler output and temporary paths out of the review checkout.
    shutil.copytree(candidate, scratch, ignore=shutil.ignore_patterns(".git"))
    run(scratch, env, "make", "release-test",
        reason="build or tests failed. Run STUDIO_FIXTURES=1 make release-test for details")
    dist = scratch / "dist"
    archives = [f"omarchy-blood-{tag[1:]}{edition}-linux-x86_64.tar.gz" for edition in ("", "-studio")]
    names = {name + suffix for name in archives for suffix in ("", ".sha256")}
    require({item.name for item in dist.iterdir()} == names and
            all(item.is_file() and not item.is_symlink() for item in dist.iterdir()),
            "unexpected download files")
    run(dist, env, "sha256sum", "--check", *(name + ".sha256" for name in archives),
        reason="archive checksum verification failed")
    return archives


def website_note(tag, archives):
    lines = [f"# Website update for {tag}", "",
             "Draft only. Wait for the owner to publish the release.",
             "Verify all four public downloads and their checksums before changing the website.",
             "Use the published files. Local builds can use a different Qt version.", "",
             f"- [Release]({PROJECT}/releases/tag/{tag})",
             f"- [Installation]({PROJECT}/blob/{tag}/README.md#install)",
             f"- [User guide]({PROJECT}/blob/{tag}/docs/USAGE.md)",
             f"- [Screenshots and artwork]({PROJECT}/tree/{tag}/docs)"]
    for archive in archives:
        label = "Studio" if "-studio-" in archive else "CLI"
        url = f"{PROJECT}/releases/download/{tag}/{archive}"
        lines.append(f"- [{label}]({url}) · [SHA-256]({url}.sha256)")
    return "\n".join(lines) + "\n"


def prepare(root):
    output = root / "build/releases"
    require(not output.parent.is_symlink() and not output.is_symlink(), "invalid output directory")
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory(dir=output, prefix="") as temp:
        env = environment(Path(home))
        work = Path(temp)
        review = work / "review"
        review.mkdir(mode=0o700)
        candidate = review / "source"
        print("Checking privacy and preparing one commit on public main...", flush=True)
        base, tag, private = stage(root, candidate, env)
        print(f"Testing both {tag} archives in a temporary build...", flush=True)
        scratch = work / "test"
        archives = build(candidate, scratch, env, tag)
        refs = run(env["HOME"], env, "git", "ls-remote", "--refs", PUBLIC, "refs/heads/main",
                   f"refs/tags/{tag}", reason="could not recheck the public version")
        require(refs.strip() == f"{base}\trefs/heads/main".encode(),
                "public main changed or this tag already exists")
        require(run(root, env, "git", "rev-parse", "HEAD").strip().decode() == private
                and not run(root, env, "git", "status", "--porcelain"),
                "development changed during preparation")
        (review / "website-update.md").write_text(website_note(tag, archives))
        (scratch / "dist").rename(review / "dist")
        # Never overwrite a previous review or leave a partial one on test failure.
        result = output / f"{tag}-{work.name}"
        require(not os.path.lexists(result), "review already exists")
        review.rename(result)
    return result


if __name__ == "__main__":
    try:
        path = prepare(ROOT)
    except ReleaseError as error:
        sys.exit(f"Release preparation stopped. {error}.")
    except (OSError, UnicodeError):
        sys.exit("Release preparation stopped. Check local tools, storage and permissions.")
    print(f"Ready for local review in {path.relative_to(ROOT)}")
    print("Inspect the source diff and archives. Nothing was pushed, tagged or deployed.")
