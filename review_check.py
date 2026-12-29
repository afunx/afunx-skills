"""Local pre-review fast-forward check. Run before starting the read-only review."""
import os
import re
import subprocess
import sys
from pathlib import Path

HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
NAME = "afunx-codereview"
ROOT = Path(__file__).resolve().parent
URL = "https://github.com/afunx/afunx-skills.git"
FILE = NAME + "/SKILL.md"


class Skip(Exception):
    pass


def git(*args):
    result = subprocess.run(
        ["git", "-c", "http.followRedirects=false", "-c", "credential.helper=",
         "-c", "http.extraHeader=", "-c", "core.fsmonitor=false", *args],
        cwd=ROOT, env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never",
                           GIT_OPTIONAL_LOCKS="0"), capture_output=True, timeout=15)
    if result.returncode:
        raise Skip("Git failed at " + args[0])
    return result.stdout.decode("utf-8").rstrip()


def version(ref):
    text = git("show", ref + ":" + FILE)
    matches = re.findall(r"^Version: v([0-9]+[.][0-9]+[.][0-9]+)\r?$", text, re.M)
    meta = text.split("---", 2)
    if len(matches) != 1 or len(meta) != 3 or meta[0] or "name: afunx-codereview" not in meta[1].splitlines():
        raise Skip("invalid skill metadata")
    return tuple(map(int, matches[0].split(".")))


def clean():
    if git("branch", "--show-current") != "main" or git("status", "--porcelain"):
        raise Skip("local changes or wrong branch")
    meta = Path(git("rev-parse", "--absolute-git-dir"))
    if any((meta / p).exists() for p in ("rebase-apply", "rebase-merge", "MERGE_HEAD",
                                        "CHERRY_PICK_HEAD", "REVERT_HEAD", "sequencer", "index.lock")):
        raise Skip("Git operation in progress")


def update():
    if (HOME / "skills" / NAME).resolve() != ROOT / NAME or Path(git("rev-parse", "--show-toplevel")).resolve() != ROOT:
        raise Skip("unexpected checkout")
    for flags in ((), ("--push",)):
        if git("remote", "get-url", *flags, "--all", "origin") != URL:
            raise Skip("unexpected remote")
    clean()
    old = git("rev-parse", "HEAD")
    local = version(old)
    tip = git("ls-remote", "--exit-code", "origin", "refs/heads/main").split()[0]
    if tip == old:
        return "Current v" + ".".join(map(str, local))
    if not re.fullmatch("[0-9a-f]{40}", tip):
        raise Skip("invalid remote response")
    git("fetch", "--no-tags", "--no-recurse-submodules", "origin", "refs/heads/main")
    if git("rev-parse", "FETCH_HEAD") != tip or git("merge-base", old, tip) != old:
        raise Skip("branch moved or diverged")
    remote = version(tip)
    if remote <= local:
        raise Skip("no higher skill version")
    changes = git("diff", "--no-renames", "--name-status", old, tip).splitlines()
    allowed = {"M\t" + FILE, "M\t" + NAME + "/agents/openai.yaml", "M\tversion.md"}
    if not set(changes) <= allowed or git("diff", "--summary", old, tip):
        raise Skip("other files or mode changes require review")
    clean()
    if git("rev-parse", "HEAD") != old:
        raise Skip("local branch moved")
    git("merge", "--ff-only", "--no-edit", tip)
    if git("rev-parse", "HEAD") != tip:
        raise Skip("check checkout after fast-forward")
    return "Updated v" + ".".join(map(str, local)) + " -> v" + ".".join(map(str, remote))


if __name__ == "__main__":
    try:
        print(update())
    except (Skip, OSError, subprocess.TimeoutExpired, ValueError, IndexError) as error:
        sys.exit("Check skipped: " + (str(error) if isinstance(error, Skip) else type(error).__name__))
