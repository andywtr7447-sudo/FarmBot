"""GitHub auto-updater for the farm bot (standard library only).

Reads update.json next to this file:
    {"repo": "owner/name", "branch": "main", "token": ""}
"token" is only needed for a private repo (a GitHub read-only fine-grained token).
If update.json is missing or "repo" is empty, nothing happens.

Never touches the user's own files (config.json, farm.log, ...).
"""
from __future__ import annotations

import io
import json
import os
import shutil
import urllib.request
import zipfile

APP_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(APP_DIR, "update.json")
VERSION_FILE = os.path.join(APP_DIR, ".version")
BACKUP_DIR = os.path.join(APP_DIR, "_backup")

# Paths (relative to the bot folder, lowercase, forward slashes) that an update must never overwrite.
PROTECTED = {
    "config.json", "update.json", ".version", "farm.log", "ore_count.json",
    "remote/cloud.json",
}
PROTECTED_DIRS = ("_backup/", "__pycache__/", ".git/")


def _request(url: str, token: str, accept: str) -> urllib.request.Request:
    headers = {"Accept": accept, "User-Agent": "farmbot-updater"}
    if token:
        headers["Authorization"] = "Bearer " + token
    return urllib.request.Request(url, headers=headers)


def _fetch(url: str, token: str, accept: str, timeout: int) -> bytes:
    """Download url. If Python can't verify the certificate (common on PCs with a stale
    certificate store or antivirus HTTPS scanning), retry through Windows PowerShell,
    which uses the Windows certificate store. Verification is never turned off."""
    try:
        with urllib.request.urlopen(_request(url, token, accept), timeout=timeout) as r:
            return r.read()
    except Exception as e:
        if "CERTIFICATE_VERIFY_FAILED" not in str(e) and "SSL" not in str(e):
            raise
    import subprocess
    import tempfile
    fd, tmp = tempfile.mkstemp(suffix=".dl")
    os.close(fd)
    try:
        env = dict(os.environ, FB_URL=url, FB_TOKEN=token, FB_ACCEPT=accept, FB_OUT=tmp)
        script = (
            "$ProgressPreference='SilentlyContinue';"
            "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12;"
            "$h=@{'Accept'=$env:FB_ACCEPT;'User-Agent'='farmbot-updater'};"
            "if($env:FB_TOKEN){$h['Authorization']='Bearer '+$env:FB_TOKEN};"
            "Invoke-WebRequest -UseBasicParsing -Uri $env:FB_URL -Headers $h -OutFile $env:FB_OUT"
        )
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            env=env, check=True, timeout=timeout + 30, creationflags=0x08000000,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        with open(tmp, "rb") as f:
            return f.read()
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def _is_protected(rel: str) -> bool:
    rel = rel.lower()
    return rel in PROTECTED or rel.startswith(PROTECTED_DIRS) or rel.endswith(".pyc")


def check_and_update(log=print) -> bool:
    """Return True if files were updated (caller should restart)."""
    try:
        with open(SETTINGS, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        return False
    repo = str(cfg.get("repo", "")).strip().strip("/")
    branch = str(cfg.get("branch", "main")).strip() or "main"
    token = str(cfg.get("token", "")).strip()
    if not repo:
        return False

    try:
        api = f"https://api.github.com/repos/{repo}"
        latest = _fetch(f"{api}/commits/{branch}", token, "application/vnd.github.sha", 15).decode().strip()
        try:
            with open(VERSION_FILE, "r", encoding="utf-8") as f:
                current = f.read().strip()
        except OSError:
            current = ""
        if not latest or latest == current:
            return False

        data = _fetch(f"{api}/zipball/{branch}", token, "application/vnd.github+json", 60)
        zf = zipfile.ZipFile(io.BytesIO(data))
        names = [n for n in zf.namelist() if not n.endswith("/")]
        if not names:
            return False
        root = names[0].split("/", 1)[0] + "/"  # GitHub wraps everything in one top folder

        # Stage everything first so a failed download never leaves a half-updated bot.
        staged = []
        for name in names:
            rel = name[len(root):] if name.startswith(root) else name
            if not rel or _is_protected(rel):
                continue
            dest = os.path.normpath(os.path.join(APP_DIR, rel))
            if os.path.commonpath([APP_DIR, dest]) != APP_DIR:  # zip-slip guard
                continue
            staged.append((rel, dest, zf.read(name)))

        shutil.rmtree(BACKUP_DIR, ignore_errors=True)
        for rel, dest, content in staged:
            if os.path.exists(dest):
                b = os.path.join(BACKUP_DIR, rel)
                os.makedirs(os.path.dirname(b), exist_ok=True)
                shutil.copy2(dest, b)
        for rel, dest, content in staged:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(content)

        with open(VERSION_FILE, "w", encoding="utf-8") as f:
            f.write(latest)
        log(f"[UPDATE] Updated to {latest[:7]} ({len(staged)} files)")
        return True
    except Exception as e:  # offline, rate limited, bad repo... never block the bot from starting
        log(f"[UPDATE] Skipped: {e}")
        return False


if __name__ == "__main__":
    print("Updated." if check_and_update() else "No update.")
