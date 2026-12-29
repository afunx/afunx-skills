"""Install Codex rules and authenticate the owner of afunx/afunx-skills."""
import argparse
import base64
import hashlib
import http.client
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
NAME = "afunx-codereview"
REPO = "afunx/afunx-skills"
URL = f"https://github.com/{REPO}.git"
CLEAN = "afunx-codex-clean"
SKILLS = {
    NAME: {"SKILL.md", "agents/openai.yaml"},
    CLEAN: {"SKILL.md", "agents/openai.yaml", "scripts/clean.py", "scripts/threads.js"},
}
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_TRACE")}
ENV.update(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
for key in ("GIT_ASKPASS", "SSH_ASKPASS", "GIT_CURL_VERBOSE"):
    ENV.pop(key, None)


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def git(*args, data=b"", env=ENV):
    result = subprocess.run(["git", *args], cwd=ROOT, env=env, input=data,
                            capture_output=True, timeout=90)
    require(result.returncode == 0, f"Git {args[-1]} failed. Check login, network and repository.")
    return result.stdout.rstrip(b"\r\n")


def api(path, token):
    conn = http.client.HTTPSConnection("api.github.com", timeout=20)
    try:
        conn.request("GET", "/" + path, headers={
            "User-Agent": "afunx-skills", "Authorization": "Bearer " + token})
        response = conn.getresponse()
        require(response.status == 200, f"GitHub verification failed (HTTP {response.status}).")
        return json.load(response)
    finally:
        conn.close()


def verify():
    require(Path(git("rev-parse", "--show-toplevel").decode()).resolve() == ROOT,
            "Run from the original checkout.")
    for flags in ((), ("--push",)):
        require(git("remote", "get-url", *flags, "--all", "origin") == URL.encode(),
                "Unexpected origin URL.")
    require(git("branch", "--show-current") == b"main", "Expected main.")
    auth = git("credential", "fill", data=f"url={URL}\n\n".encode())
    token = dict(line.split(b"=", 1) for line in auth.splitlines()
                 if b"=" in line).get(b"password", b"").decode()
    require(token, "Sign into GitHub with Git Credential Manager.")
    user = api("user", token)
    require(user["login"] == "afunx" and user["id"] == 3919920, "Wrong GitHub account.")
    repo = api("repos/" + REPO, token)
    require(repo["owner"]["id"] == user["id"] and repo["full_name"] == REPO
            and repo["permissions"]["push"], "Owner push permission required.")
    return token


def send(token, dry_run, *, refs=("main",)):
    # Keep the verified credential out of argv, files and diagnostic output.
    header = "Authorization: Basic " + base64.b64encode(("afunx:" + token).encode()).decode()
    git("-c", "credential.helper=", "-c", "http.extraHeader=",
        "-c", "http.followRedirects=false", "-c", "push.followTags=false",
        "--config-env=http.https://github.com/.extraHeader=AFUNX_AUTH",
        "push", "--atomic", *(["--dry-run"] if dry_run else []), "origin", *refs,
        env=dict(ENV, AFUNX_AUTH=header))


def version(ref, skill):
    content = git("show", f"{ref}:{skill}/SKILL.md")
    matches = re.findall(rb"^Version: v(\d+)\.(\d+)\.(\d+)\r?$", content, re.M)
    require(len(matches) == 1, "Missing or ambiguous skill version.")
    return tuple(map(int, matches[0]))


def release_tag(skill, previous, current):
    require(current > previous, "Confirm a higher skill version first.")
    if current[:2] == previous[:2]:
        return None
    return skill + "-v" + ".".join(map(str, current))


def publish(token, head, tag):
    # Pin both refs to the reviewed SHA. No local tag if the push fails.
    sha = head.decode()
    refs = [sha + ":refs/heads/main"]
    if tag:
        ref = "refs/tags/" + tag
        require(not git("ls-remote", "origin", ref) and not git("tag", "--list", tag),
                "Tag already exists. Inspect it before publishing.")
        refs.append(sha + ":" + ref)
    send(token, False, refs=refs)
    require(git("ls-remote", "origin", "refs/heads/main").split()[0] == head,
            "Remote HEAD differs. Inspect before retrying.")
    if tag:
        require(git("ls-remote", "origin", ref).split()[0] == head,
                "Remote tag differs. Inspect before retrying.")
        git("tag", "--no-sign", tag, sha)
        print("Published tag " + tag)
    print("https://github.com/" + REPO + "/commit/" + sha)


def check_notes(skill, current):
    title = "## " + skill + " v" + ".".join(map(str, current))
    notes = git("show", "HEAD:version.md").decode().splitlines()
    old = git("show", "origin/main:version.md").decode().splitlines()
    require(notes.count(title) == 1 and title not in old, "Add a unique version.md entry.")
    start = notes.index(title)
    require(not any(line.startswith("## ") for line in notes[:start]), "Put the latest version first.")
    end = next((i for i in range(start + 1, len(notes)) if notes[i].startswith("## ")), len(notes))
    require(any(line.startswith("- ") and line[2:].strip() for line in notes[start + 1:end]),
            "Describe the changes since the previous version.")
    require(notes[:start] + notes[end:] == old, "Preserve previous version.md entries.")


def push():
    token = verify()
    require(not git("status", "--porcelain"), "Working tree must be clean.")
    head = git("rev-parse", "HEAD")
    require(git("rev-list", "--parents", "-1", "HEAD").split() ==
            [head, git("rev-parse", "origin/main")], "Expected one rebased commit.")
    paths = git("diff", "--name-only", "--no-renames", "origin/main", "HEAD").decode().splitlines()
    changed = [skill for skill in SKILLS if skill + "/SKILL.md" in paths]
    require(len(changed) == 1, "Update exactly one skill per commit.")
    skill = changed[0]
    allowed = {skill + "/" + path for path in SKILLS[skill]} | {"version.md"}
    require("version.md" in paths and set(paths) <= allowed, "Unexpected files or missing notes.")
    git("diff", "--check", "origin/main", "HEAD")
    current = version("HEAD", skill)
    tag = release_tag(skill, version("origin/main", skill), current)
    check_notes(skill, current)
    publish(token, head, tag)


def updated_rules(original, block):
    text = original.decode("utf-8-sig").replace("\r\n", "\n")
    if block in text:
        return original
    start = b"<!-- afunx-owner-sync begin -->"
    end = b"<!-- afunx-owner-sync end -->"
    if original.count(start) == original.count(end) == 1:
        before, _, rest = original.partition(start)
        body, _, after = rest.partition(end)
        old = (start + body + end).replace(b"\r\n", b"\n")
        # Upgrade only the exact block from the original installer.
        if hashlib.sha256(old).hexdigest() in {
            "7bb5fd1eec83c5d4698016e494ac04b20ad4c3caacfe0dda05e8eac871b0ed84",
            "0f89d3289245a67f7515fe1b1b11cabeca0c33069c63b5c1e7e45705c881d26a",
        }:
            return before + block.encode() + after
    require("<!-- afunx-owner-sync" not in text and
            "本机 Codex 更新 afunx-codereview 后自动同步" not in text,
            "Existing sync rules differ. Review and merge manually.")
    return original + (b"\n\n" if original else b"") + block.encode() + b"\n"


def create_link(link, target):
    link.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                        "$ErrorActionPreference='Stop'; New-Item -ItemType Junction "
                        "-Path $env:AFUNX_LINK -Target $env:AFUNX_TARGET | Out-Null"],
                       env=dict(ENV, AFUNX_LINK=str(link), AFUNX_TARGET=str(target)), check=True)
    else:
        link.symlink_to(target, target_is_directory=True)


def install(home):
    links = [(home / "skills" / name, ROOT / name) for name in SKILLS]
    rules = home / "AGENTS.md"
    require(not (home / "AGENTS.override.md").exists(), "Review AGENTS.override.md first.")
    require(not rules.is_symlink(), "Review AGENTS.md symlink first.")
    for link, target in links:
        require(target.resolve() == target and all((target / p).is_file() for p in SKILLS[target.name]),
                "Unexpected skill layout.")
        if os.path.lexists(link):
            require(link.resolve(strict=True) == target, "Existing skill differs. Back it up first.")
    original = rules.read_bytes() if rules.exists() else b""
    require((ROOT / "review_check.py").is_file(), "Missing review_check.py.")
    block = (ROOT / "owner-sync.md").read_text(encoding="utf-8").strip()
    updated = updated_rules(original, block)
    for link, target in links:
        if not os.path.lexists(link):
            create_link(link, target)
        require(link.resolve(strict=True) == target, "Skill link verification failed.")
    if updated != original:
        with tempfile.NamedTemporaryFile(dir=home, delete=False) as tmp:
            tmp.write(updated)
        path = Path(tmp.name)
        try:
            require((rules.read_bytes() if rules.exists() else b"") == original,
                    "AGENTS.md changed during installation.")
            os.replace(path, rules)
        finally:
            path.unlink(missing_ok=True)
    print("Installed. Start a new Codex session.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["install", "check", "push"])
    action = parser.parse_args().action
    if action == "push":
        push()
    else:
        send(verify(), True)
        print("Owner verified. Push dry run passed.")
        if action == "install":
            home = os.getenv("CODEX_HOME") or Path.home() / ".codex"
            install(Path(home).expanduser().resolve())


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError,
            http.client.HTTPException) as exc:
        sys.exit(f"Operation stopped ({type(exc).__name__}). Check setup and connectivity.")
