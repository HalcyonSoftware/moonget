#!/usr/bin/env python3
"""moonget 1.0 Beta backend. Standard-library only; Linux."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

VERSION = "1.0 Beta"
APP = "moonget"
HOME = Path.home()
DATA = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share")) / APP
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / APP
PACKAGES = DATA / "packages"
CACHE = DATA / "cache"
REPOS = CONFIG / "repos.json"
INSTALLED = DATA / "installed.json"
OFFICIAL_REPO = os.environ.get(
    "MOONGET_OFFICIAL_REPO",
    "https://raw.githubusercontent.com/rlFedotovDev/moonget-repo/main/repo.json",
)

BANNER = """moonget 1.0 Beta - GitHub Release

Made by FedotovDev and nightOS contributors.

Licensed with Mozilla Public License 2.0

thanks for using moonget ^w^
"""
THIRD_PARTY_WARNING = (
    "WARNING!! Third-party moonget repositories are NOT official and they can "
    "contain viruses and malware. It is YOUR responsibility if you get any "
    "viruses on your PC. All the programs in the official moonget repository "
    "are checked by our moderator team."
)

class MoongetError(Exception):
    pass

def ensure_dirs():
    for p in (PACKAGES, CACHE, CONFIG):
        p.mkdir(parents=True, exist_ok=True)
    if not REPOS.exists():
        save_json(REPOS, {"repositories": [{"url": OFFICIAL_REPO, "official": True}]})
    if not INSTALLED.exists():
        save_json(INSTALLED, {"packages": {}})

def load_json(path, default):
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except (json.JSONDecodeError, OSError) as e:
        raise MoongetError(f"Cannot read {path}: {e}")

def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".moonget-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, indent=2, ensure_ascii=False)
            f.write("\n")
        os.replace(temp_name, path)
    finally:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass

def read_repos():
    ensure_dirs()
    data = load_json(REPOS, {"repositories": []})
    repos = data.get("repositories")
    if not isinstance(repos, list):
        raise MoongetError("Invalid repos.json: 'repositories' must be an array.")
    return repos

def read_installed():
    ensure_dirs()
    return load_json(INSTALLED, {"packages": {}})

def is_official(url):
    return url.rstrip("/") == OFFICIAL_REPO.rstrip("/")

def fetch_bytes(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "moonget/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.read()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise MoongetError(f"Network error while contacting {url}: {e}")

def repo_cache_path(url):
    name = hashlib.sha256(url.encode("utf-8")).hexdigest() + ".json"
    return CACHE / name

def load_repo(url):
    path = repo_cache_path(url)
    if not path.exists():
        raise MoongetError(f"Repository has no local cache. Run 'moonget repo update' first: {url}")
    data = load_json(path, {})
    if not isinstance(data.get("packages"), dict):
        raise MoongetError(f"Invalid repository JSON: {url}")
    return data

def update_repos():
    repos = read_repos()
    if not repos:
        print("No repositories configured.")
        return
    for repo in repos:
        url = repo.get("url", "")
        if not url:
            continue
        print(f"Updating repository: {url}")
        try:
            raw = fetch_bytes(url)
            parsed = json.loads(raw.decode("utf-8"))
            if not isinstance(parsed.get("packages"), dict):
                raise MoongetError("Repository JSON must contain a 'packages' object.")
            save_json(repo_cache_path(url), parsed)
            print("  Updated successfully.")
        except (MoongetError, UnicodeDecodeError, json.JSONDecodeError) as e:
            print(f"  Failed: {e}")
    print("Repository update finished.")

def add_repo(url):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise MoongetError("Repository URL must be a valid HTTP or HTTPS URL.")
    repos = read_repos()
    if any(r.get("url") == url for r in repos):
        print("This repository is already added.")
        return
    official = is_official(url)
    if not official:
        print(THIRD_PARTY_WARNING)
        answer = input("\nDo you want to add this repository?\n\n[Y]es or [N]o: ").strip().lower()
        if answer not in ("y", "yes"):
            print("Repository addition cancelled.")
            return
    repos.append({"url": url, "official": official})
    save_json(REPOS, {"repositories": repos})
    print(f'The repository "{url}" has been successfully added! ^w^')

def find_package(name):
    for repo in read_repos():
        url = repo.get("url", "")
        if not url:
            continue
        try:
            data = load_repo(url)
        except MoongetError:
            continue
        item = data["packages"].get(name)
        if item:
            return item, url
    raise MoongetError(f"Package '{name}' was not found. Run 'moonget repo update'.")

def check_network(package):
    # A lightweight connectivity check; do not depend on a specific public host.
    try:
        urllib.request.urlopen("https://1.1.1.1/", timeout=4).close()
        return True
    except Exception:
        print(f"moonget can't install {package} because there is no internet on your computer.")
        return False

def safe_name(value):
    if not value or value in (".", "..") or "/" in value or "\\" in value or "\x00" in value:
        raise MoongetError("Invalid package name.")
    return value

def progress_download(url, destination, package, version, expected_sha):
    req = urllib.request.Request(url, headers={"User-Agent": "moonget/1.0"})
    try:
        response = urllib.request.urlopen(req, timeout=30)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise MoongetError(f"Download failed: {e}")
    total_header = response.headers.get("Content-Length")
    total = int(total_header) if total_header and total_header.isdigit() else 0
    digest = hashlib.sha256()
    downloaded = 0
    start = time.monotonic()
    last_draw = 0.0
    print(f"Installing {package} {version}...\n")
    with response, destination.open("wb") as out:
        while True:
            chunk = response.read(128 * 1024)
            if not chunk:
                break
            out.write(chunk)
            digest.update(chunk)
            downloaded += len(chunk)
            now = time.monotonic()
            if now - last_draw >= 0.12:
                elapsed = max(now - start, 0.001)
                speed = downloaded / elapsed / 1_000_000
                pct = min(100, int(downloaded * 100 / total)) if total else 0
                filled = int(pct / 100 * 60)
                bar = "#" * filled + "-" * (60 - filled)
                remaining = max(total - downloaded, 0) / max(downloaded / elapsed, 1) if total else 0
                eta = f"{remaining:.1f}s" if total else "unknown"
                print(f"\rProgress: [{bar}] ({pct}%/100%)", end="", flush=True)
                print(f"\nDownload speed: {speed:.2f} megabytes per second", end="")
                print(f"\nEstimated time: {eta}\033[2A", end="", flush=True)
                last_draw = now
    print("\rProgress: [" + "#" * 60 + "] (100%/100%)")
    actual = digest.hexdigest()
    if not expected_sha:
        destination.unlink(missing_ok=True)
        raise MoongetError("Package metadata has no SHA-256 checksum; refusing an unverifiable download.")
    if actual.lower() != expected_sha.lower():
        destination.unlink(missing_ok=True)
        raise MoongetError("SHA-256 verification failed; downloaded file was deleted.")
    return downloaded

def safe_extract(archive, destination, kind):
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    if kind == "zip":
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                name = info.filename.replace("\\", "/")
                target = (destination / name).resolve()
                if not target.is_relative_to(root):
                    raise MoongetError("Archive contains an unsafe path; extraction stopped.")
                # Reject Unix symlinks in ZIP archives.
                mode = (info.external_attr >> 16) & 0o170000
                if mode == 0o120000:
                    raise MoongetError("Archive contains a symbolic link; extraction stopped.")
            zf.extractall(destination)
    else:
        with tarfile.open(archive, "r:*") as tf:
            members = tf.getmembers()
            for member in members:
                target = (destination / member.name).resolve()
                if not target.is_relative_to(root) or member.issym() or member.islnk() or member.isdev():
                    raise MoongetError("Archive contains an unsafe entry; extraction stopped.")
            for member in members:
                if member.isdir():
                    (destination / member.name).mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    target = destination / member.name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    source = tf.extractfile(member)
                    if source:
                        with source, target.open("wb") as out:
                            shutil.copyfileobj(source, out)
                    target.chmod(member.mode & 0o755)

def install(name, update=False):
    name = safe_name(name)
    meta, repo_url = find_package(name)
    version = str(meta.get("version", "unknown"))
    kind = meta.get("type", "file")
    url = meta.get("url")
    checksum = meta.get("sha256", "")
    if kind not in ("file", "zip", "tar"):
        raise MoongetError(f"Unsupported package type '{kind}'.")
    if not isinstance(url, str) or urllib.parse.urlparse(url).scheme not in ("http", "https"):
        raise MoongetError("Package URL must use HTTP or HTTPS.")
    required = int(meta.get("size", 0) or 0)
    PACKAGES.mkdir(parents=True, exist_ok=True)
    available = shutil.disk_usage(PACKAGES).free
    if required and available < required:
        print(
            f"moonget can't install {name} because you don't have enough space on your disk. "
            f"(Available space: {available}; Required space: {required})"
        )
        return
    temp_dir = Path(tempfile.mkdtemp(prefix=".moonget-download-", dir=DATA))
    staging = temp_dir / "download"
    target = PACKAGES / name
    backup = PACKAGES / (name + ".old")
    try:
        try:
            progress_download(url, staging, name, version, checksum)
        except MoongetError as e:
            message = str(e)
            if "Download failed" in message or "urlopen" in message or "timed out" in message.lower():
                print(f"moonget can't install {name} because there is no internet on your computer.")
                return
            raise
        if kind == "file":
            filename = safe_name(meta.get("filename") or Path(urllib.parse.urlparse(url).path).name or name)
            new_dir = temp_dir / "package"
            new_dir.mkdir()
            shutil.move(str(staging), str(new_dir / filename))
        else:
            new_dir = temp_dir / "package"
            safe_extract(staging, new_dir, kind)
        if backup.exists():
            shutil.rmtree(backup)
        if target.exists():
            target.rename(backup)
        try:
            new_dir.rename(target)
        except Exception:
            if backup.exists() and not target.exists():
                backup.rename(target)
            raise
        if backup.exists():
            shutil.rmtree(backup)
        installed = read_installed()
        installed["packages"][name] = {
            "version": version, "repo": repo_url, "type": kind,
            "location": str(target), "installed_at": int(time.time())
        }
        save_json(INSTALLED, installed)
        print(f"\nSuccessfully installed {name}!")
        print(f"\nInstalled package location: {target}")
        print(f"\nTo delete the package: moonget remove {name}")
        print("\n(^\\_^)")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

def remove(name):
    name = safe_name(name)
    installed = read_installed()
    record = installed["packages"].get(name)
    if not record:
        raise MoongetError(f"Package '{name}' is not installed.")
    target = PACKAGES / name
    # Only remove the package's own managed directory, never a metadata-provided path.
    if target.exists():
        shutil.rmtree(target)
    del installed["packages"][name]
    save_json(INSTALLED, installed)
    print(f"Successfully removed {name}.")

def update_package(name):
    installed = read_installed()
    if name not in installed["packages"]:
        raise MoongetError(f"Package '{name}' is not installed.")
    install(name, update=True)

def update_all():
    installed = read_installed()
    names = list(installed["packages"].keys())
    if not names:
        print("No installed packages to update.")
        return
    for name in names:
        try:
            update_package(name)
        except MoongetError as e:
            print(f"Could not update {name}: {e}")

def help_text():
    print("""moonget commands:
  moonget                         Show information
  moonget install PACKAGE         Install a package
  moonget repo update             Update repository indexes
  moonget repo add SERVER_URL     Add a repository
  moonget remove PACKAGE          Remove a package
  moonget update PACKAGE          Update one package
  moonget update                  Update all installed packages
  moonget ver                     Show moonget version
  moonget ver update              Update moonget (requires configured updater)
  moonget dev                     Show developer information
  moonget help                    Show this help""")

def main(argv):
    ensure_dirs()
    if not argv:
        print(BANNER)
        return 0
    try:
        cmd = argv[0]
        if cmd == "help":
            help_text()
        elif cmd == "dev":
            print("If you want to publish your app to moonget, follow these instructions: ")
        elif cmd == "ver":
            if len(argv) > 1 and argv[1] == "update":
                print("moonget self-update is not configured yet. Install a newer release manually.")
            else:
                print(f"moonget {VERSION}")
        elif cmd == "repo":
            if len(argv) >= 2 and argv[1] == "update":
                update_repos()
            elif len(argv) >= 3 and argv[1] == "add":
                add_repo(argv[2])
            else:
                raise MoongetError("Usage: moonget repo update | moonget repo add SERVER_URL")
        elif cmd == "install" and len(argv) == 2:
            install(argv[1])
        elif cmd == "remove" and len(argv) == 2:
            remove(argv[1])
        elif cmd == "update":
            if len(argv) == 1:
                update_all()
            elif len(argv) == 2:
                update_package(argv[1])
            else:
                raise MoongetError("Usage: moonget update [PACKAGE]")
        else:
            help_text()
            return 2
    except (MoongetError, ValueError, OSError) as e:
        print(f"moonget: {e}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
