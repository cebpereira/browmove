"""Descobre navegadores e perfis instalados."""
import json
import os
import socket
from pathlib import Path

from .i18n import tr

CHROMIUM = {
    "vivaldi": ("Vivaldi", "vivaldi"),
    "brave": ("Brave", "BraveSoftware/Brave-Browser"),
    "chrome": ("Chrome", "google-chrome"),
    "chromium": ("Chromium", "chromium"),
}


def config_home():
    return Path(os.environ.get("BROWMOVE_CONFIG_HOME") or Path.home() / ".config")


def running(root):
    """O Chromium mantém SingletonLock -> host-pid enquanto está aberto."""
    try:
        host, _, pid = os.readlink(root / "SingletonLock").rpartition("-")
    except OSError:
        return False
    if host != socket.gethostname():
        return True  # não dá para conferir: assume aberto
    return Path(f"/proc/{pid}").exists()


def list_browsers():
    found = []
    for key, (label, sub) in CHROMIUM.items():
        root = config_home() / sub
        try:
            cache = json.loads((root / "Local State").read_text())["profile"]["info_cache"]
        except (OSError, ValueError, KeyError):
            cache = {}
        dirs = {d for d in cache if (root / d).is_dir()}
        if (root / "Default" / "Preferences").exists():
            dirs.add("Default")
        if not dirs:
            continue
        profiles = [
            {"id": f"{key}:{d}", "dir": d, "name": cache.get(d, {}).get("name") or d}
            for d in sorted(dirs, key=lambda d: (d != "Default", len(d), d))
        ]
        found.append({"key": key, "label": label, "running": running(root), "profiles": profiles})
    return found


def resolve(profile_id):
    """Só aceita perfis que a descoberta listou, nunca um caminho qualquer."""
    for browser in list_browsers():
        for profile in browser["profiles"]:
            if profile["id"] == profile_id:
                root = config_home() / CHROMIUM[browser["key"]][1]
                return browser, root, root / profile["dir"]
    raise ValueError(tr("Profile not found: {profile}").format(profile=profile_id))
