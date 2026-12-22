"""Lê e grava favoritos e histórico de navegadores baseados no Chromium.

Formato intermediário (o mesmo que um adaptador do Firefox usaria):
  favorito  {key, type, name, url, added, children}
  página    {url, title, typed, hidden, visits: [{id, time, from, transition, duration, ntp}]}
Datas em microssegundos Unix.
"""
import json
import os
import shutil
import sqlite3
import tempfile
import time
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

EPOCH = 11_644_473_600_000_000  # 1601 -> 1970, em microssegundos
ROOTS = {"bar": "bookmark_bar", "other": "other", "mobile": "synced"}
SCHEMES = ("http", "https", "file", "ftp")
SKELETON = {
    "bookmark_bar": ("1", "0bc5d13f-2cba-5d74-951f-3f233fe6c908", "Bookmarks bar"),
    "other": ("2", "82b081ec-3dd3-529c-8475-ab6c344590dd", "Other bookmarks"),
    "synced": ("3", "4cf2e351-0e85-532b-bb37-df045d8f8d0f", "Mobile bookmarks"),
}


# Versão mais nova do banco de histórico com que o Browmove foi testado.
HISTORY_VERSION = 70
HISTORY_COLUMNS = {
    "urls": {"id", "url", "title", "visit_count", "typed_count", "last_visit_time", "hidden"},
    "visits": {"id", "url", "visit_time", "from_visit", "transition", "visit_duration"},
}


class MigrationError(Exception):
    pass


class UnknownFormat(MigrationError):
    """O arquivo não é como o que foi testado: gravar às cegas poderia estragar o perfil."""


# ---------- formatos conhecidos ----------

def check_history(db):
    try:
        # Só esta chave: outras guardam valores binários, que não se leem como texto.
        compatible = db.execute("SELECT value FROM meta WHERE key = 'last_compatible_version'").fetchone()
        # O Chromium sobe este número quando versões antigas não podem mais usar o banco.
        if int(compatible[0]) > HISTORY_VERSION:
            raise UnknownFormat("histórico")
        for table, used in HISTORY_COLUMNS.items():
            columns = db.execute(f"PRAGMA table_info({table})").fetchall()
            mandatory = {name for _, name, _, required, default, pk in columns
                         if required and default is None and not pk}
            if not used <= {c[1] for c in columns} or not mandatory <= used:
                raise UnknownFormat("histórico")
    except (sqlite3.DatabaseError, KeyError, ValueError, TypeError) as error:
        raise UnknownFormat("histórico") from error


def load_bookmarks(path):
    """Lê o arquivo de favoritos e confere a estrutura inteira."""
    def check(node):
        if node["type"] == "folder":
            for kid in node["children"]:
                check(kid)
        elif node["type"] != "url" or not isinstance(node["url"], str):
            raise ValueError(node["type"])
        if not isinstance(node["name"], str):
            raise ValueError("name")
        int(node["id"])

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["version"] != 1:
            raise ValueError(data["version"])
        for native in ROOTS.values():
            if native in data["roots"]:
                check(data["roots"][native])
        return data
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise UnknownFormat("arquivo de favoritos") from error


def domain(url):
    parts = urlsplit(url)
    return "arquivos locais" if parts.scheme == "file" else (parts.hostname or "outros")


def importable(url):
    try:
        return urlsplit(url).scheme in SCHEMES
    except ValueError:
        return False


# ---------- leitura ----------

def read_bookmarks(profile):
    path = profile / "Bookmarks"
    if not path.exists():
        return []
    data = load_bookmarks(path)
    counter = iter(range(1, 1 << 40))

    def convert(node):
        base = {"key": next(counter), "type": node["type"], "name": node.get("name", ""),
                "added": max(0, int(node.get("date_added") or 0) - EPOCH)}
        if node["type"] == "url":
            return {**base, "url": node["url"]} if importable(node.get("url", "")) else None
        kids = [k for k in map(convert, node.get("children", [])) if k]
        return {**base, "children": kids}

    out = []
    for name, native in ROOTS.items():  # a lixeira do Vivaldi fica de fora
        root = data["roots"].get(native)
        if root:
            out.append({**convert(root), "root": name})
    return out


def _snapshot(source, folder):
    """Copia o banco e o journal: o navegador aberto trava o arquivo original."""
    copy = Path(folder) / "History"
    for attempt in range(4):
        for suffix in ("", "-journal", "-wal"):
            target = Path(f"{copy}{suffix}")
            target.unlink(missing_ok=True)
            try:
                shutil.copyfile(f"{source}{suffix}", target)
            except FileNotFoundError:
                pass
        try:
            db = sqlite3.connect(copy)
            if db.execute("PRAGMA quick_check").fetchone()[0] == "ok":
                return db
            db.close()
        except sqlite3.DatabaseError:
            pass
        time.sleep(0.4 * (attempt + 1))
    raise MigrationError("O histórico mudou durante a leitura. Feche o navegador de origem e tente de novo.")


def read_history(profile):
    source = profile / "History"
    if not source.exists():
        return []
    with tempfile.TemporaryDirectory(prefix="browmove-") as folder:
        db = _snapshot(source, folder)
        try:
            check_history(db)
            pages = {}
            for pid, url, title, typed, hidden in db.execute(
                    "SELECT id, url, title, typed_count, hidden FROM urls"):
                if url and importable(url):
                    pages[pid] = {"url": url, "title": title or "", "typed": typed,
                                  "hidden": hidden, "visits": []}
            columns = {r[1] for r in db.execute("PRAGMA table_info(visits)")}
            ntp = "consider_for_ntp_most_visited" if "consider_for_ntp_most_visited" in columns else "0"
            for vid, pid, when, origin, transition, duration, top in db.execute(
                    f"SELECT id, url, visit_time, from_visit, transition, visit_duration, {ntp} FROM visits"):
                if pid in pages:
                    pages[pid]["visits"].append({
                        "id": vid, "time": when - EPOCH, "from": origin or 0,
                        "transition": transition, "duration": duration, "ntp": top})
            return [p for p in pages.values() if p["visits"]]
        finally:
            db.close()


# ---------- seleção ----------

def bookmark_index(tree):
    """Conjunto (raiz, pasta..., url) do que já existe no destino."""
    seen = set()

    def walk(node, path):
        for kid in node["children"]:
            if kid["type"] == "url":
                seen.add((*path, kid["url"]))
            else:
                walk(kid, (*path, kid["name"]))
    for root in tree:
        walk(root, (root["root"],))
    return seen


def mark_existing(tree, seen):
    def walk(node, path):
        kids = []
        for kid in node["children"]:
            if kid["type"] == "url":
                kids.append({**kid, "exists": (*path, kid["url"]) in seen})
            else:
                kids.append(walk(kid, (*path, kid["name"])))
        return {**node, "children": kids}
    return [walk(root, (root["root"],)) for root in tree]


def filter_history(pages, days=None, skip_domains=(), skip_urls=(), now=None):
    since = ((now or time.time()) - days * 86400) * 1_000_000 if days else None
    skip_domains, skip_urls = set(skip_domains), set(skip_urls)
    out = []
    for page in pages:
        if page["url"] in skip_urls or domain(page["url"]) in skip_domains:
            continue
        visits = [v for v in page["visits"] if since is None or v["time"] >= since]
        if visits:
            out.append({**page, "visits": visits})
    return out


def visit_index(pages):
    return {(p["url"], v["time"]) for p in pages for v in p["visits"]}


# ---------- gravação ----------

def backup(profile, label):
    base = Path(os.environ.get("BROWMOVE_BACKUP_HOME") or Path.home() / ".local/share/browmove/backups")
    folder = base / f"{datetime.now():%Y-%m-%d_%H-%M-%S-%f}_{label}"
    folder.mkdir(parents=True, mode=0o700)
    for name in ("Bookmarks", "Bookmarks.bak", "History", "History-journal", "History-wal"):
        if (profile / name).exists():
            shutil.copy2(profile / name, folder / name)
    return folder


def prepare_bookmarks(profile, tree, selected, progress):
    """Mescla numa cópia ao lado do original e devolve (temporário, adicionados)."""
    path = profile / "Bookmarks"
    if path.exists():
        data = load_bookmarks(path)
    else:
        data = {"roots": {}, "version": 1}
    for native, (nid, guid, name) in SKELETON.items():
        data["roots"].setdefault(native, {
            "children": [], "date_added": "0", "date_last_used": "0", "date_modified": "0",
            "guid": guid, "id": nid, "name": name, "type": "folder"})
    data.pop("checksum", None)  # o navegador recalcula

    def max_id(node):
        return max([int(node.get("id", 0)), *map(max_id, node.get("children", []))])
    last = max(max_id(r) for r in data["roots"].values() if isinstance(r, dict))
    selected, added = set(selected), 0
    stamp = str(int(time.time() * 1_000_000) + EPOCH)

    def new(node):
        nonlocal last
        last += 1
        return {"date_added": str(node["added"] + EPOCH) if node["added"] else stamp,
                "date_last_used": "0", "guid": str(uuid.uuid4()), "id": str(last),
                "name": node["name"], "type": node["type"]}

    def wanted(node):
        if node["type"] == "url":
            return node["key"] in selected
        return any(map(wanted, node["children"]))

    def merge(source, target):
        nonlocal added
        urls = {k["url"] for k in target["children"] if k["type"] == "url"}
        folders = {}
        for kid in target["children"]:
            if kid["type"] == "folder":
                folders.setdefault(kid["name"], kid)
        for kid in filter(wanted, source["children"]):
            if kid["type"] == "url":
                if kid["url"] not in urls:
                    target["children"].append({**new(kid), "url": kid["url"]})
                    urls.add(kid["url"])
                    added += 1
                progress(kid["name"] or kid["url"])
            else:
                if kid["name"] not in folders:
                    folders[kid["name"]] = {**new(kid), "children": [], "date_modified": stamp}
                    target["children"].append(folders[kid["name"]])
                merge(kid, folders[kid["name"]])

    for root in tree:
        merge(root, data["roots"][ROOTS[root["root"]]])
    temp = profile / "Bookmarks.browmove"
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=3), encoding="utf-8")
    temp.chmod(0o600)
    return temp, added


def _insert(db, table, values):
    names = ", ".join(values)
    marks = ", ".join("?" * len(values))
    return db.execute(f"INSERT INTO {table} ({names}) VALUES ({marks})", list(values.values())).lastrowid


def prepare_history(profile, pages, progress):
    source = profile / "History"
    if not source.exists():
        raise MigrationError("O perfil de destino ainda não tem histórico. Abra-o uma vez, feche e tente de novo.")
    temp = profile / "History.browmove"
    if any((profile / f"History{s}").exists() and (profile / f"History{s}").stat().st_size
           for s in ("-journal", "-wal")):
        # O navegador fechou mal: o SQLite recupera a partir do journal, na cópia.
        for suffix in ("-journal", "-wal"):
            if (profile / f"History{suffix}").exists():
                shutil.copyfile(profile / f"History{suffix}", f"{temp}{suffix}")
    shutil.copyfile(source, temp)
    temp.chmod(0o600)
    db = sqlite3.connect(temp)
    try:
        check_history(db)
        visit_columns = {r[1] for r in db.execute("PRAGMA table_info(visits)")}
        known = {url: pid for pid, url in db.execute("SELECT id, url FROM urls")}
        seen = set(db.execute("SELECT url, visit_time FROM visits"))
        ids, links, added = {}, [], 0
        for page in pages:
            pid = known.get(page["url"])
            fresh = [v for v in page["visits"] if (pid, v["time"] + EPOCH) not in seen]
            if fresh:
                latest = max(v["time"] for v in fresh) + EPOCH
                typed = min(page["typed"], len(fresh))
                if pid is None:
                    pid = known[page["url"]] = _insert(db, "urls", {
                        "url": page["url"], "title": page["title"], "visit_count": len(fresh),
                        "typed_count": typed, "last_visit_time": latest, "hidden": page["hidden"]})
                else:
                    db.execute(
                        "UPDATE urls SET visit_count = visit_count + ?, typed_count = typed_count + ?,"
                        " last_visit_time = max(last_visit_time, ?), hidden = min(hidden, ?),"
                        " title = CASE WHEN title IS NULL OR title = '' THEN ? ELSE title END WHERE id = ?",
                        (len(fresh), typed, latest, page["hidden"], page["title"], pid))
                for visit in fresh:
                    row = {"url": pid, "visit_time": visit["time"] + EPOCH, "from_visit": 0,
                           "transition": visit["transition"], "visit_duration": visit["duration"]}
                    if "consider_for_ntp_most_visited" in visit_columns:
                        row["consider_for_ntp_most_visited"] = visit["ntp"]
                    ids[visit["id"]] = _insert(db, "visits", row)
                    seen.add((pid, visit["time"] + EPOCH))
                    if visit["from"]:
                        links.append((visit["from"], visit["id"]))
                added += len(fresh)
            progress(page["title"] or page["url"])
        db.executemany("UPDATE visits SET from_visit = ? WHERE id = ?",
                       [(ids[origin], ids[vid]) for origin, vid in links if origin in ids])
        db.commit()
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise MigrationError("O histórico gerado não passou na verificação. Nada foi alterado.")
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        db.close()
    return temp, added


def discard(profile):
    for path in profile.glob("*.browmove*"):
        path.unlink()


def commit(profile, temps):
    """Troca os arquivos de uma vez, só depois que tudo foi preparado."""
    for name, temp in temps.items():
        os.replace(temp, profile / name)
        if name == "History":
            for suffix in ("-journal", "-wal", "-shm"):
                (profile / f"History{suffix}").unlink(missing_ok=True)
