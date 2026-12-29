"""Bounded local operations for the Codex skill. Never edit chat databases."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import time
import uuid


def regular(info, kind):
    return kind(info.st_mode) and not (getattr(info, "st_file_attributes", 0) & 0x400)


def inventory(home, cutoff):
    root = home / "cache"
    files = {}
    if not os.path.lexists(root):
        return files
    stack = [root]
    while stack:
        folder = stack.pop()
        if not regular(folder.lstat(), stat.S_ISDIR) or folder.resolve() != folder:
            continue
        for path in folder.iterdir():
            info = path.lstat()
            if regular(info, stat.S_ISDIR):
                stack.append(path)
            elif (regular(info, stat.S_ISREG) and info.st_nlink == 1
                  and 0 < info.st_mtime_ns < cutoff * 10**9):
                files[path] = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
    return files


def cache(home, cutoff, expected=None):
    files = inventory(home, cutoff)
    signature = hashlib.sha256(json.dumps(
        [cutoff, sorted((str(p), *meta) for p, meta in files.items())]).encode()).hexdigest()
    if expected is None:
        return dict(files=len(files), bytes=sum(v[2] for v in files.values()), digest=signature)
    if expected != signature:
        raise SystemExit("Cache changed. Preview and confirm again.")
    removed = size = skipped = 0
    for path, before in files.items():
        try:
            info = path.lstat()
            if (path.resolve(strict=True) != path or not regular(info, stat.S_ISREG)
                    or info.st_nlink != 1 or
                    (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns) != before):
                skipped += 1
                continue
            path.unlink()
            removed += 1
            size += info.st_size
        except OSError:
            skipped += 1
    return dict(removed=removed, bytes=size, skipped=skipped)


def current():
    return str(uuid.UUID(os.environ["CODEX_THREAD_ID"]))


def delete_session(session):
    if str(uuid.UUID(session)) != session or current() == session:
        raise SystemExit("Invalid or current session.")
    result = subprocess.run(["codex", "delete", "--force", session],
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    if result.returncode:
        raise SystemExit("Deletion not verified. Stop and refresh the list.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("days", type=int)
    parser.add_argument("--at", type=int)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--confirmed-cache")
    group.add_argument("--confirmed-session")
    args = parser.parse_args()
    now = int(time.time())
    applying = args.confirmed_cache is not None or args.confirmed_session is not None
    if args.days < 1 or (applying and args.at is None):
        parser.error("Positive days and a preview before cleanup are required.")
    at = now if args.at is None else args.at
    if not 0 <= now - at <= 900:
        parser.error("Preview expired. Preview and confirm again.")
    cutoff = at - args.days * 86400
    if args.confirmed_session is not None:
        delete_session(args.confirmed_session)
        return
    home = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex").expanduser().resolve(strict=True)
    result = cache(home, cutoff, args.confirmed_cache)
    if not applying:
        try:
            result["current"] = current()
            help_text = subprocess.run(["codex", "delete", "--help"], capture_output=True,
                                       timeout=15, stdin=subprocess.DEVNULL).stdout
            result["supported"] = b"--force" in help_text and b"UUID" in help_text
        except (KeyError, ValueError, OSError, subprocess.TimeoutExpired):
            result["supported"] = False
    print(json.dumps(dict(at=at, cutoff=cutoff, **result)))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit("Stop and recheck: " + type(exc).__name__) from None
