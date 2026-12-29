"""Bounded local operations for the Codex skill. Never edit chat databases."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
import re
from pathlib import Path
import stat
import subprocess
import time
import uuid


def regular(info, kind):
    return kind(info.st_mode) and not (getattr(info, "st_file_attributes", 0) & 0x400)


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)


def plain(path):
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError("Unexpected path")
    for parent in path.parents:
        if not regular(parent.lstat(), stat.S_ISDIR):
            raise ValueError("Unsafe parent")
    info = path.lstat()
    if not regular(info, stat.S_ISREG) or info.st_nlink != 1 or not info.st_ino:
        raise ValueError("Not a single regular file")
    return identity(info)


@contextmanager
def exclusive(path, expected, delete=False):
    """Windows denies competing opens until this handle is closed."""
    if os.name != "nt" or plain(path) != expected:
        raise ValueError("Cannot verify file")
    import ctypes as ct
    import msvcrt
    from ctypes import wintypes as w
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = (w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE)
    create.restype = w.HANDLE
    # GENERIC_READ, optional DELETE, zero sharing, OPEN_EXISTING, OPEN_REPARSE_POINT
    handle = create(str(path), 0x80000000 | (0x10000 if delete else 0), 0,
                    None, 3, 0x00200000, None)
    if handle == w.HANDLE(-1).value:
        raise ct.WinError(ct.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except Exception:
        kernel.CloseHandle(w.HANDLE(handle))
        raise
    with os.fdopen(fd, "rb") as stream:
        final = ct.create_unicode_buffer(32768)
        length = kernel.GetFinalPathNameByHandleW(w.HANDLE(handle), final, len(final), 0)
        info = os.fstat(fd)
        if (not 0 < length < len(final) or Path(final.value.removeprefix("\\\\?\\")) != path
                or not regular(info, stat.S_ISREG) or info.st_nlink != 1
                or identity(info) != expected):
            raise ValueError("File changed")
        yield stream
        if delete:
            # FileDispositionInfo applies to this exact object, never a reopened pathname.
            flag = ct.c_ubyte(1)
            if not kernel.SetFileInformationByHandle(w.HANDLE(handle), 4, ct.byref(flag), 1):
                raise ct.WinError(ct.get_last_error())


AREAS = ("cache", "tmp", ".tmp")
# Exclude installed tools, cloned plugins and runtime locks, even when stale.
PROTECTED = {"marketplaces", "bundled-marketplaces", "plugins", "node_modules",
             "site-packages", ".git", ".venv", "venv", "skills", "sessions", "attachments"}
TEMP_TYPES = {".tmp", ".temp", ".part", ".log", ".trace", ".png", ".jpg",
              ".jpeg", ".webp", ".gif", ".mp4", ".mov", ".webm", ".txt", ".csv",
              ".json", ".jsonl", ".html", ".xml", ".zip", ".wav", ".bin",
              ".apk", ".so", ".rgba", ".pftrace", ".dex", ".aab", ".apks", ".aar"}
RESERVED = {"auth.json", "config.toml", "session_index.jsonl", "credentials.json"}


def local_drives():
    if os.name == "nt":
        import ctypes
        kernel = ctypes.WinDLL("kernel32")
        for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            root = letter + ":\\"
            if kernel.GetDriveTypeW(ctypes.c_wchar_p(root)) == 3:  # DRIVE_FIXED
                yield Path(root)


def locations():
    profile = Path.home()
    fixed = list(local_drives())
    parents = {profile}
    for drive in fixed:
        parents.update((drive, drive / profile.relative_to(profile.anchor),
                        drive / "Users" / profile.name))
    return fixed, parents


def homes(fixed, parents):
    profile = Path.home()
    primary = profile / ".codex"
    candidates = {primary}
    if os.getenv("CODEX_HOME"):
        candidates.add(Path(os.environ["CODEX_HOME"]).expanduser())
    candidates.update(Path(item).expanduser() for item in
                      os.getenv("AFUNX_CODEX_HOMES", "").split(os.pathsep) if item)
    candidates.update(parent / ".codex" for parent in parents)
    for path in sorted(candidates):
        try:
            if (not path.is_absolute() or path.name.lower() != ".codex"
                    or (os.name == "nt" and Path(path.anchor) not in fixed)
                    or path.resolve(strict=True) != path
                    or not regular(path.lstat(), stat.S_ISDIR)):
                continue
            # A project's .codex config alone does not identify a personal Codex home.
            if not ((path / "config.toml").is_file() or (path / "installation_id").is_file()):
                continue
            if not ((path / "sessions").is_dir() or (path / "session_index.jsonl").is_file()
                    or (path / "skills").is_dir()):
                continue
            yield path
        except (OSError, RuntimeError):
            continue


def user_temp():
    # Never follow TEMP/TMP overrides into another user's or a system directory.
    return Path.home() / "AppData" / "Local" / "Temp"


def roots():
    fixed, parents = locations()
    temp = user_temp()
    if os.name == "nt" and Path(temp.anchor) in fixed:
        try:
            if (temp.resolve(strict=True) == temp
                    and all(regular(p.lstat(), stat.S_ISDIR) for p in (temp, *temp.parents))):
                yield temp
        except (OSError, RuntimeError):
            pass
    for home in homes(fixed, parents):
        for area in AREAS:
            yield home / area
    for parent in sorted(parents):
        if Path(parent.anchor) in fixed:
            yield parent / ".codextemp"


def blocked(name):
    name = name.lower()
    return (name in PROTECTED or name in RESERVED or name.startswith(("plugins-clone-", "codex-arg0"))
            or name.endswith((".lock", ".lck", ".pid", ".sock", ".sqlite", ".db", "-wal", "-shm")))


def inventory(root, cutoff):
    stack = [root]
    while stack:
        folder = stack.pop()
        try:
            if not regular(folder.lstat(), stat.S_ISDIR) or folder.resolve() != folder:
                continue
            children = list(folder.iterdir())
            if any(p.name.lower() == ".git" for p in children):
                continue
            if folder != root and any(blocked(p.name) for p in children):
                continue
        except (OSError, RuntimeError):
            continue
        for path in children:
            if blocked(path.name):
                continue
            try:
                info = path.lstat()
                if regular(info, stat.S_ISDIR):
                    stack.append(path)
                elif (regular(info, stat.S_ISREG) and info.st_nlink == 1
                      and 0 < info.st_mtime_ns < cutoff * 10**9
                      and (root.name == "cache" or path.suffix.lower() in TEMP_TYPES)):
                    yield path, identity(info)
            except OSError:
                continue


def files_plan(roots, cutoff, expected=None):
    files, groups = {}, {}
    skipped = 0
    for root in sorted(set(roots)):
        if os.name == "nt" and root == user_temp():
            label = "AppData/Local/Temp"
        elif root.name == ".codextemp":
            label = ".codextemp"
        elif root.name in AREAS and root.parent.name.lower() == ".codex":
            label = ".codex/" + root.name
        else:
            continue
        group = (root.drive or "/") + " " + label
        for path, meta in inventory(root, cutoff):
            try:
                with exclusive(path, meta):
                    pass
            except (OSError, ValueError, RuntimeError):
                skipped += 1
                continue
            files[path] = (group, meta)
            counts = groups.setdefault(group, dict(files=0, bytes=0))
            counts["files"] += 1
            counts["bytes"] += meta[2]
    signature = hashlib.sha256(json.dumps(
        [cutoff, sorted((str(p), *v) for p, v in files.items())]).encode()).hexdigest()
    if expected is None:
        return dict(files=len(files), bytes=sum(v[1][2] for v in files.values()),
                    groups=groups, protected=skipped, digest=signature,
                    fileCleanup=os.name == "nt")
    if expected != signature:
        raise CleanupError("changed", "File selection changed. Preview and confirm again.")
    removed = size = failed = 0
    for path, (group, before) in files.items():
        try:
            with exclusive(path, before, delete=True):
                pass
            removed += 1
            size += before[2]
        except (OSError, ValueError, RuntimeError):
            failed += 1
            groups[group]["files"] -= 1
            groups[group]["bytes"] -= before[2]
    return dict(removed=removed, bytes=size, skipped=failed, protected=skipped, groups=groups)


def current():
    return str(uuid.UUID(os.environ["CODEX_THREAD_ID"]))


class CleanupError(Exception):
    def __init__(self, code, reason, **details):
        super().__init__(reason)
        self.detail = dict(code=code, reason=reason, **details)


def check_state():
    """Probe sharing only; never open a SQLite connection or touch lock contents."""
    if os.name != "nt":
        return
    import ctypes as ct
    from ctypes import wintypes as w
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
    candidates = [p for p in home.glob("state_*.sqlite") if p.stem[6:].isdigit()]
    if not candidates:
        return
    state = max(candidates, key=lambda p: int(p.stem[6:]))
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = (w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE)
    create.restype = w.HANDLE
    for suffix in ("", "-shm", "-wal"):
        # GENERIC_READ with all sharing modes; never create or change the file.
        handle = create(str(state) + suffix, 0x80000000, 7, None, 3, 0, None)
        if handle != w.HANDLE(-1).value:
            kernel.CloseHandle(w.HANDLE(handle))
            continue
        number = ct.get_last_error()
        if suffix and number == 2:
            continue
        reason = {32: "sharing violation", 33: "lock violation", 5: "access denied",
                  2: "file disappeared"}.get(number, "open failed")
        raise CleanupError("state_access", reason, component=state.name + suffix, winerror=number)


def cli_error(result):
    # Never forward raw output. Even the CLI's warnings may contain private paths.
    text = (result.stderr + b"\n" + result.stdout).decode(errors="replace").lower()
    reasons = (
        ("unable to open database file", "SQLite database cannot be opened"),
        ("database is locked", "SQLite database is locked"),
        ("database is busy", "SQLite database is busy"),
        ("permission denied", "permission denied"),
        ("access is denied", "access denied"),
        ("failed to start embedded app server", "embedded app server failed to start"),
        ("not found", "session or required resource not found"),
        ("no session", "no matching session"),
        ("not archived", "session is not archived"),
        ("active turn", "session has an active turn"),
        ("unexpected argument", "unsupported CLI argument"),
        ("unrecognized subcommand", "unsupported CLI command"),
        ("failed to delete session", "CLI could not delete session; no specific cause reported"),
    )
    reason = next((msg for pattern, msg in reasons if pattern in text),
                  "unclassified CLI failure; no safe diagnostic available")
    try:
        check_state()
    except CleanupError as exc:
        exc.detail["cliExit"] = result.returncode
        exc.detail["cliReason"] = reason
        return exc
    codes = {}
    for field, pattern in (("osError", r"os error (\d{1,6})\b"),
                           ("dbCode", r"\(code: (\d{1,6})\)")):
        match = re.search(pattern, text)
        if match:
            codes[field] = int(match.group(1))
    return CleanupError("cli_failed", reason, cliExit=result.returncode, **codes)


def diagnostic(exc):
    if isinstance(exc, CleanupError):
        return exc.detail
    if isinstance(exc, subprocess.TimeoutExpired):
        return dict(code="timeout", reason="Codex CLI timed out", seconds=exc.timeout)
    if isinstance(exc, FileNotFoundError):
        return dict(code="not_found", reason="CLI executable or required file not found", errno=exc.errno)
    if isinstance(exc, OSError):
        return dict(code="os_error", reason=type(exc).__name__, errno=exc.errno,
                    winerror=getattr(exc, "winerror", None))
    return dict(code="invalid_context", reason="Missing or invalid thread identifier or environment")


def delete_session(session):
    if str(uuid.UUID(session)) != session or current() == session:
        raise CleanupError("protected", "Invalid or current session")
    check_state()
    result = subprocess.run(["codex", "delete", "--force", session],
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    if result.returncode:
        raise cli_error(result)
    return {"cliExit": 0}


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
        raise CleanupError("expired", "Preview expired. Preview and confirm again.")
    cutoff = at - args.days * 86400
    if args.confirmed_session is not None:
        print(json.dumps(delete_session(args.confirmed_session)))
        return
    result = files_plan(roots(), cutoff, args.confirmed_cache)
    if not applying:
        try:
            result["current"] = current()
            check_state()
            probe = subprocess.run(["codex", "delete", "--help"], capture_output=True,
                                   timeout=15, stdin=subprocess.DEVNULL)
            if probe.returncode:
                raise cli_error(probe)
            help_text = probe.stdout
            result["supported"] = b"--force" in help_text and b"UUID" in help_text
            if not result["supported"]:
                raise CleanupError("unsupported", "Codex CLI lacks delete --force UUID support")
        except (CleanupError, KeyError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
            result["supported"] = False
            result["sessionIssue"] = diagnostic(exc)
    print(json.dumps(dict(at=at, cutoff=cutoff, **result)))


if __name__ == "__main__":
    try:
        main()
    except (CleanupError, KeyError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"error": diagnostic(exc)}))
        raise SystemExit(1) from None
