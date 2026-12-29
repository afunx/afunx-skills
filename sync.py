"""Install Codex rules and authenticate the owner of afunx/afunx-skills."""
import argparse
import base64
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
ALLOWED = {f"{NAME}/SKILL.md", f"{NAME}/agents/openai.yaml"}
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


def send(token, dry_run):
    # Keep the verified credential out of argv, files and diagnostic output.
    header = "Authorization: Basic " + base64.b64encode(("afunx:" + token).encode()).decode()
    git("-c", "credential.helper=", "-c", "http.extraHeader=",
        "-c", "http.followRedirects=false", "-c", "push.followTags=false",
        "--config-env=http.https://github.com/.extraHeader=AFUNX_AUTH",
        "push", *(["--dry-run"] if dry_run else []), "origin", "main",
        env=dict(ENV, AFUNX_AUTH=header))


def version(ref):
    content = git("show", f"{ref}:{NAME}/SKILL.md")
    matches = re.findall(rb"^Version: v(\d+)\.(\d+)\.(\d+)\r?$", content, re.M)
    require(len(matches) == 1, "Missing or ambiguous skill version.")
    return tuple(map(int, matches[0]))


def push():
    token = verify()
    require(not git("status", "--porcelain"), "Working tree must be clean.")
    head = git("rev-parse", "HEAD")
    require(git("rev-list", "--parents", "-1", "HEAD").split() ==
            [head, git("rev-parse", "origin/main")], "Expected one rebased commit.")
    paths = git("diff", "--name-only", "--no-renames", "origin/main", "HEAD").decode().splitlines()
    require(paths and set(paths) <= ALLOWED, "Only skill files can be synced.")
    git("diff", "--check", "origin/main", "HEAD")
    require(version("HEAD") > version("origin/main"), "Confirm a higher skill version first.")
    send(token, False)
    require(git("ls-remote", "origin", "refs/heads/main").split()[0] == head,
            "Remote HEAD differs. Inspect before retrying.")
    print("https://github.com/" + REPO + "/commit/" + head.decode())


def install(home):
    target = ROOT / NAME
    link = home / "skills" / NAME
    rules = home / "AGENTS.md"
    require(not (home / "AGENTS.override.md").exists(), "Review AGENTS.override.md first.")
    require(not rules.is_symlink(), "Review AGENTS.md symlink first.")
    require(target.resolve() == target and all((ROOT / p).is_file() for p in ALLOWED),
            "Unexpected skill layout.")
    original = rules.read_bytes() if rules.exists() else b""
    text = original.decode("utf-8-sig").replace("\r\n", "\n")
    block = (ROOT / "owner-sync.md").read_text(encoding="utf-8").strip()
    if block not in text:
        require("<!-- afunx-owner-sync" not in text and
                "本机 Codex 更新 afunx-codereview 后自动同步" not in text,
                "Existing sync rules differ. Review and merge manually.")
    if os.path.lexists(link):
        require(link.resolve(strict=True) == target, "Existing skill differs. Back it up first.")
    else:
        link.parent.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                            "$ErrorActionPreference='Stop'; New-Item -ItemType Junction "
                            "-Path $env:AFUNX_LINK -Target $env:AFUNX_TARGET | Out-Null"],
                           env=dict(ENV, AFUNX_LINK=str(link), AFUNX_TARGET=str(target)), check=True)
        else:
            link.symlink_to(target, target_is_directory=True)
    require(link.resolve(strict=True) == target, "Skill link verification failed.")
    if block not in text:
        with tempfile.NamedTemporaryFile(dir=home, delete=False) as tmp:
            tmp.write(original + (b"\n\n" if original else b"") + block.encode() + b"\n")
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
