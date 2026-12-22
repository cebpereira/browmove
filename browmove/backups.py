"""Cópias do destino, feitas antes de cada alteração, e a lista delas."""
import json
import os
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

MANIFEST = "backup.json"
DATA_FILES = ("Bookmarks", "Bookmarks.bak", "History", "History-journal", "History-wal")


@dataclass
class Backup:
    folder: Path
    reason: str    # migration, picture ou restore: o que ia acontecer
    content: str   # data (favoritos e histórico) ou picture
    profile: str   # como "brave:Profile 1"
    browser: str
    name: str
    created: datetime
    files: list
    picture: object = None  # ajustes da foto no navegador


def home():
    return Path(os.environ.get("BROWMOVE_BACKUP_HOME") or Path.home() / ".local/share/browmove/backups")


def create(browser, profile_id, reason, content, paths, picture=None):
    """Copia os arquivos que existem. O manifesto vem por último: sem ele, a cópia não terminou."""
    now = datetime.now()
    folder = home() / f"{now:%Y-%m-%d_%H-%M-%S-%f}_{profile_id.replace(':', '_').replace(' ', '-')}"
    folder.mkdir(parents=True, mode=0o700)
    files = []
    for path in paths:
        if path.exists():
            shutil.copy2(path, folder / path.name)
            files.append(path.name)
    name = next(p["name"] for p in browser["profiles"] if p["id"] == profile_id)
    (folder / MANIFEST).write_text(json.dumps({
        "version": 1, "reason": reason, "content": content, "profile": profile_id, "browser": browser["label"],
        "name": name, "created": now.isoformat(), "files": files, "picture": picture,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return folder


def load(folder):
    """Lê um backup, ou None se a pasta não é um backup completo que esta versão entende."""
    try:
        data = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
        if data.pop("version") != 1 or data["content"] not in ("data", "picture"):
            return None
        data["created"] = datetime.fromisoformat(data["created"])
        return Backup(folder=folder, **data)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def list_backups():
    """Do mais novo ao mais antigo."""
    folders = home().iterdir() if home().is_dir() else []
    return sorted(filter(None, map(load, folders)), key=lambda b: b.created, reverse=True)
