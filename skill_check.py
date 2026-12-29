"""Check installed AFunx skills before use. Only fast-forward a validated checkout."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
URL = "https://github.com/afunx/afunx-skills.git"
NAME = re.compile(r"afunx-[a-z0-9]+(?:-[a-z0-9]+)*")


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
    return result.stdout.decode("utf-8").rstrip("\r\n")


def version(ref, name):
    text = git("show", f"{ref}:{name}/SKILL.md")
    matches = re.findall(r"^Version: v([0-9]+\.[0-9]+\.[0-9]+)\r?$", text, re.M)
    meta = text.split("---", 2)
    if len(matches) != 1 or len(meta) != 3 or meta[0] or f"name: {name}" not in meta[1].splitlines():
        raise Skip("invalid skill metadata: " + name)
    return tuple(map(int, matches[0].split(".")))


def catalog(ref):
    """Discover tracked top-level skills without importing their code."""
    result = {}
    for entry in git("ls-tree", "-r", "-z", ref).split("\0"):
        if not entry:
            continue
        attrs, path = entry.split("\t", 1)
        name, sep, relative = path.partition("/")
        if not sep or not NAME.fullmatch(name):
            continue
        if attrs.split()[0] not in ("100644", "100755"):
            raise Skip("unexpected link or submodule in " + name)
        result.setdefault(name, set()).add(relative)
    skills = {name: files for name, files in result.items() if "SKILL.md" in files}
    if not skills:
        raise Skip("no tracked skills")
    return skills


def clean():
    if git("branch", "--show-current") != "main" or git("status", "--porcelain"):
        raise Skip("local changes or wrong branch")
    meta = Path(git("rev-parse", "--absolute-git-dir"))
    if any((meta / p).exists() for p in ("rebase-apply", "rebase-merge", "MERGE_HEAD",
                                        "CHERRY_PICK_HEAD", "REVERT_HEAD", "sequencer", "index.lock")):
        raise Skip("Git operation in progress")


def label(number):
    return "v" + ".".join(map(str, number))


def changes(old, tip, local):
    remote = catalog(tip)
    changed = set()
    paths = git("diff", "--name-only", "--no-renames", "-z", old, tip)
    for path in paths.split("\0"):
        if path in ("", "README.md", "version.md"):
            continue
        name, _, relative = path.partition("/")
        if name not in remote or relative not in remote[name]:
            raise Skip("installation changes or deletions require manual review")
        changed.add(name)
    updates = []
    for name in sorted(changed):
        current = version(tip, name)
        if name not in local:
            updates.append(f"{name} {label(current)} (new; run sync.py install to link)")
            continue
        previous = version(old, name)
        if current <= previous:
            raise Skip("version did not increase: " + name)
        updates.append(f"{name} {label(previous)} -> {label(current)}")
    return updates


def update(name):
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
    if (not NAME.fullmatch(name) or (home / "skills" / name).resolve() != ROOT / name
            or Path(git("rev-parse", "--show-toplevel")).resolve() != ROOT):
        raise Skip("unexpected checkout or skill link")
    for flags in ((), ("--push",)):
        if git("remote", "get-url", *flags, "--all", "origin") != URL:
            raise Skip("unexpected remote")
    clean()
    old = git("rev-parse", "HEAD")
    local = catalog(old)
    if name not in local:
        raise Skip("unknown skill")
    current = name + " " + label(version(old, name))
    tip = git("ls-remote", "--exit-code", "origin", "refs/heads/main").split()[0]
    if tip == old:
        return "Current " + current
    if not re.fullmatch("[0-9a-f]{40}", tip):
        raise Skip("invalid remote response")
    git("fetch", "--no-tags", "--no-recurse-submodules", "origin", "refs/heads/main")
    if git("rev-parse", "FETCH_HEAD") != tip or git("merge-base", old, tip) != old:
        raise Skip("branch moved or diverged")
    updates = changes(old, tip, local)
    if not updates:
        return "Current " + current
    clean()
    if git("rev-parse", "HEAD") != old:
        raise Skip("local branch moved")
    git("merge", "--ff-only", "--no-edit", tip)
    if git("rev-parse", "HEAD") != tip:
        raise Skip("check checkout after fast-forward")
    return "Updated " + ", ".join(updates)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill")
    args = parser.parse_args()
    try:
        print(update(args.skill))
    except (Skip, OSError, subprocess.TimeoutExpired, ValueError, IndexError) as error:
        sys.exit("Check skipped: " + (str(error) if isinstance(error, Skip) else type(error).__name__))
