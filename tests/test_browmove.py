import json
import os
import socket
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

from browmove import avatar, backups, browsers, chromium as c
from browmove.restore import restore
from browmove.session import MigrationError, Session

SCHEMA = """
CREATE TABLE urls(id INTEGER PRIMARY KEY AUTOINCREMENT,url LONGVARCHAR,title LONGVARCHAR,visit_count INTEGER DEFAULT 0 NOT NULL,typed_count INTEGER DEFAULT 0 NOT NULL,last_visit_time INTEGER NOT NULL,hidden INTEGER DEFAULT 0 NOT NULL);
CREATE TABLE visits(id INTEGER PRIMARY KEY AUTOINCREMENT,url INTEGER NOT NULL,visit_time INTEGER NOT NULL,from_visit INTEGER,transition INTEGER DEFAULT 0 NOT NULL,visit_duration INTEGER DEFAULT 0 NOT NULL,consider_for_ntp_most_visited BOOLEAN DEFAULT FALSE NOT NULL,future TEXT);
CREATE TABLE meta(key LONGVARCHAR NOT NULL UNIQUE PRIMARY KEY, value LONGVARCHAR);
INSERT INTO meta VALUES ('version', '70'), ('last_compatible_version', '16');
"""
NOW = int(time.time()) * 1_000_000


def url(name, address, nid):
    return {"type": "url", "name": name, "url": address, "id": str(nid), "date_added": str(NOW + c.EPOCH)}


def folder(name, nid, *kids):
    return {"type": "folder", "name": name, "id": str(nid), "date_added": "0", "children": list(kids)}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        for key, value in (("BROWMOVE_CONFIG_HOME", self.home), ("BROWMOVE_BACKUP_HOME", self.home / "backups")):
            os.environ[key] = str(value)
            self.addCleanup(os.environ.pop, key)
        self.src = self.profile("vivaldi")
        self.dst = self.profile("chromium")
        (self.src / "Bookmarks").write_text(json.dumps({"version": 1, "checksum": "x", "roots": {
            "bookmark_bar": folder("Bar", 1, url("A", "https://a.com/", 4),
                                   folder("Dev", 5, url("B", "https://b.com/", 6), url("JS", "javascript:x", 7))),
            "other": folder("Other", 2), "synced": folder("Mobile", 3),
            "trash": folder("Trash", 8, url("Lixo", "https://lixo.com/", 9))}}))
        self.history(self.src, [("https://a.com/", 1, 0), ("https://b.com/x", 2, 1), ("https://old.com/", 200, 0),
                                ("chrome://settings/", 1, 0)])
        self.history(self.dst, [("https://a.com/", 5, 0)])

    def profile(self, sub):
        path = self.home / sub / "Default"
        path.mkdir(parents=True)
        (path / "Preferences").write_text("{}")
        return path

    def history(self, profile, rows):
        db = sqlite3.connect(profile / "History")
        db.executescript(SCHEMA)
        for n, (address, days, origin) in enumerate(rows, 1):
            when = NOW + c.EPOCH - days * 86_400_000_000
            db.execute("INSERT INTO urls VALUES (?,?,?,1,0,?,0)", (n, address, "", when))
            db.execute("INSERT INTO visits VALUES (?,?,?,?,1,0,1,NULL)", (n, n, when, origin))
        db.commit()
        db.close()

    def rows(self, sql):
        db = sqlite3.connect(self.dst / "History")
        try:
            return db.execute(sql).fetchall()
        finally:
            db.close()


class Migration(Base):
    def session(self):
        return Session("vivaldi:Default", "chromium:Default")

    def keys(self, session):
        return [n["key"] for root in session.tree for n in self.flat(root)]

    def flat(self, node):
        for kid in node["children"]:
            yield from [kid] if kid["type"] == "url" else self.flat(kid)

    def pages(self, session, days=None):
        return [p for _, pages in session.sites(days) for p in pages]

    def test_full_migration_is_idempotent(self):
        before = [(p.name, p.read_bytes()) for p in sorted(self.src.iterdir())]
        session, steps = self.session(), []
        result = session.migrate(self.keys(session), self.pages(session, 90), lambda *a: steps.append(a))
        self.assertEqual((result.bookmarks, result.visits), (2, 2))
        self.assertEqual(steps[-1][1:3], (4, 4))
        self.assertEqual(self.rows("SELECT url, visit_count FROM urls ORDER BY url"),
                         [("https://a.com/", 2), ("https://b.com/x", 1)])
        # a visita a b.com continua ligada à visita a a.com que a originou
        self.assertEqual(self.rows("SELECT u.url FROM visits v JOIN visits o ON o.id=v.from_visit JOIN urls u ON u.id=o.url"),
                         [("https://a.com/",)])
        self.assertNotIn("lixo.com", (self.dst / "Bookmarks").read_text())
        self.assertTrue((result.backup / "History").exists())
        again = self.session()
        self.assertTrue(all(n["exists"] for root in again.tree for n in self.flat(root)))
        self.assertEqual([p["fresh"] for p in self.pages(again, 90)], [0, 0])
        result = again.migrate(self.keys(again), self.pages(again, 90))
        self.assertEqual((result.bookmarks, result.visits), (0, 0))
        self.assertEqual(before, [(p.name, p.read_bytes()) for p in sorted(self.src.iterdir())])
        self.assertEqual(list(self.dst.glob("*.browmove*")), [])

    def test_selection(self):
        session = self.session()
        pages = [p for p in self.pages(session) if "b.com" in p["url"]]
        result = session.migrate(self.keys(session)[1:], pages)
        self.assertEqual((result.bookmarks, result.visits), (1, 1))
        bar = json.loads((self.dst / "Bookmarks").read_text())["roots"]["bookmark_bar"]
        self.assertEqual([k["name"] for k in bar["children"]], ["Dev"])

    def test_refuses_open_target(self):
        (self.dst.parent / "SingletonLock").symlink_to(f"{socket.gethostname()}-{os.getpid()}")
        before = (self.dst / "History").read_bytes()
        session = self.session()
        with self.assertRaisesRegex(MigrationError, "Feche"):
            session.migrate(self.keys(session), [])
        self.assertEqual(before, (self.dst / "History").read_bytes())

    def refused(self, label, action=None):
        before = {p.name: p.read_bytes() for p in self.dst.iterdir()}
        with self.assertRaisesRegex(MigrationError, f"{label}.*Nada foi alterado"):
            (action or self.session)()
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.dst.iterdir()})

    def alter(self, profile, *statements):
        db = sqlite3.connect(profile / "History")
        for statement in statements:
            db.execute(statement)
        db.commit()
        db.close()

    def test_refuses_unknown_history(self):
        changes = {
            "versão incompatível": "UPDATE meta SET value = '71' WHERE key = 'last_compatible_version'",
            "sem versão": "DELETE FROM meta",
            "sem coluna usada": "ALTER TABLE visits RENAME COLUMN visit_time TO happened_at",
            "sem tabela": "DROP TABLE visits",
        }
        original = {p: (p / "History").read_bytes() for p in (self.src, self.dst)}
        for name, statement in changes.items():
            for profile, label in ((self.src, "Vivaldi"), (self.dst, "Chromium")):
                with self.subTest(name, browser=label):
                    self.alter(profile, statement)
                    self.refused(f"histórico do {label}")
                    (profile / "History").write_bytes(original[profile])

    def test_refuses_new_mandatory_column(self):
        self.alter(self.dst, "ALTER TABLE visits RENAME TO old",
                   "CREATE TABLE visits(id INTEGER PRIMARY KEY, url INTEGER NOT NULL, visit_time INTEGER NOT NULL,"
                   " from_visit INTEGER, transition INTEGER DEFAULT 0, visit_duration INTEGER DEFAULT 0, extra INTEGER NOT NULL)")
        self.refused("histórico do Chromium")

    def test_newer_compatible_history_is_accepted(self):
        self.alter(self.dst, "UPDATE meta SET value = '75' WHERE key = 'version'", "ALTER TABLE urls ADD COLUMN extra TEXT")
        session = self.session()
        self.assertEqual(session.migrate(self.keys(session), self.pages(session, 90)).visits, 2)

    def test_binary_value_in_meta_is_accepted(self):
        for profile in (self.src, self.dst):
            self.alter(profile, "INSERT INTO meta VALUES ('other', CAST(x'0a0a08ffba' AS TEXT))")
        session = self.session()
        self.assertEqual(session.migrate(self.keys(session), self.pages(session, 90)).visits, 2)

    def test_refuses_unknown_bookmarks(self):
        good = json.loads((self.src / "Bookmarks").read_text())
        for name, text in {
            "versão": json.dumps({**good, "version": 2}),
            "sem raízes": json.dumps({"version": 1}),
            "tipo novo": json.dumps(good).replace('"type": "url"', '"type": "note"'),
            "não é JSON": "cifrado",
        }.items():
            for profile, label in ((self.src, "Vivaldi"), (self.dst, "Chromium")):
                with self.subTest(name, browser=label):
                    (profile / "Bookmarks").write_text(text)
                    self.refused(f"favoritos do {label}")
                    (self.src / "Bookmarks").write_text(json.dumps(good))
                    (self.dst / "Bookmarks").unlink(missing_ok=True)

    def test_refuses_format_that_changes_midway(self):
        session = self.session()
        self.alter(self.dst, "UPDATE meta SET value = '71' WHERE key = 'last_compatible_version'")
        self.refused("histórico do Chromium", lambda: session.migrate(self.keys(session), self.pages(session)))

    def test_unknown_profile(self):
        with self.assertRaises(ValueError):
            browsers.resolve("vivaldi:../../etc")


class Restore(Base):
    def migrate(self):
        session = Session("vivaldi:Default", "chromium:Default")
        marks, pages = [], [p for _, group in session.sites() for p in group]

        def walk(nodes):
            for node in nodes:
                marks.append(node["key"])
                walk(node.get("children") or [])
        for root in session.tree:
            walk(root["children"])
        session.migrate(marks, pages)

    def data(self):
        return {n: (self.dst / n).read_bytes() for n in (*backups.DATA_FILES, "History-shm") if (self.dst / n).exists()}

    def lock(self, on):
        lock = self.home / "chromium/SingletonLock"
        if on:
            lock.symlink_to(f"{socket.gethostname()}-{os.getpid()}")
        else:
            lock.unlink()

    def test_goes_back_and_forth(self):
        before = self.data()
        self.migrate()
        after = self.data()
        self.assertNotEqual(before, after)
        self.assertIn("Bookmarks", after)
        restore(backups.list_backups()[0])
        self.assertEqual(self.data(), before)  # inclusive sem o Bookmarks, que não existia
        newest = backups.list_backups()[0]
        self.assertEqual((newest.reason, newest.content, newest.browser), ("restore", "data", "Chromium"))
        restore(newest)
        self.assertEqual(self.data(), after)

    def test_leftover_journals_go_away(self):
        self.migrate()
        for name in ("History-journal", "History-wal", "History-shm"):
            (self.dst / name).write_bytes(b"velho")
        restore(backups.list_backups()[0])
        self.assertEqual(list(self.data()), ["History"])

    def test_refuses_open_browser_and_incomplete_backup(self):
        self.migrate()
        after, backup = self.data(), backups.list_backups()[0]
        self.lock(True)
        with self.assertRaisesRegex(MigrationError, "Feche o Chromium"):
            restore(backup)
        self.lock(False)
        (backup.folder / "History").unlink()
        with self.assertRaisesRegex(MigrationError, "incompleto"):
            restore(backup)
        backup.files = ["../fora"]
        with self.assertRaisesRegex(MigrationError, "incompleto"):
            restore(backup)
        self.assertEqual(self.data(), after)
        self.assertEqual(len(backups.list_backups()), 1)

    def test_list_ignores_other_folders(self):
        (backups.home() / "antigo").mkdir(parents=True)
        (backups.home() / "quebrado").mkdir()
        (backups.home() / "quebrado" / backups.MANIFEST).write_text("[]")
        self.assertEqual(backups.list_backups(), [])


class Avatar(Base):
    PNG = b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + (64).to_bytes(4, "big") * 2 + b"resto"

    def state(self, sub, **entry):
        path = self.home / sub / "Local State"
        path.write_text(json.dumps({"keep": 1, "profile": {"info_cache": {"Default": {"name": "Eu", **entry}}}}))
        return path

    def picture(self, key):
        return next(b for b in avatar.overview() if b["key"] == key)["profiles"][0]["picture"]

    def test_set_and_remove(self):
        for key in ("vivaldi", "chromium"):
            with self.subTest(key):
                state = self.state(key)
                self.assertIsNone(self.picture(key))
                saved = avatar.set_avatar(f"{key}:Default", self.PNG)
                self.assertEqual(self.picture(key).read_bytes(), self.PNG)
                self.assertTrue((saved / "Local State").exists())
                avatar.set_avatar(f"{key}:Default")
                self.assertIsNone(self.picture(key))
                self.assertEqual(json.loads(state.read_text())["keep"], 1)

    def test_restore_brings_only_the_picture_back(self):
        other = self.PNG + b"2"
        for key in ("vivaldi", "chromium"):
            with self.subTest(key):
                state = self.state(key)
                avatar.set_avatar(f"{key}:Default", self.PNG)
                avatar.set_avatar(f"{key}:Default", other)
                second, first = backups.list_backups()[:2]
                data = json.loads(state.read_text())
                data["profile"]["info_cache"]["Default"]["name"] = "Nome novo"
                state.write_text(json.dumps(data))
                restore(second)
                self.assertEqual(self.picture(key).read_bytes(), self.PNG)
                restore(first)
                self.assertIsNone(self.picture(key))
                self.assertEqual(json.loads(state.read_text())["profile"]["info_cache"]["Default"], {"name": "Nome novo"})
                restore(backups.list_backups()[0])
                self.assertEqual(self.picture(key).read_bytes(), self.PNG)

    def test_vivaldi_picture_chosen_in_the_browser_comes_back(self):
        own = self.home / "minha.jpg"
        own.write_bytes(b"jpg")
        state = self.state("vivaldi")
        data = json.loads(state.read_text())
        data["vivaldi"] = {"profile_image_path": [{"profile_path": str(self.src), "image_path": str(own)}]}
        state.write_text(json.dumps(data))
        avatar.set_avatar("vivaldi:Default", self.PNG)
        restore(backups.list_backups()[0])
        self.assertEqual(self.picture("vivaldi"), own)

    def test_refusals(self):
        state = self.state("chromium", gaia_id="123")
        before = state.read_bytes()
        with self.assertRaisesRegex(ValueError, "Google"):
            avatar.set_avatar("chromium:Default", self.PNG)
        with self.assertRaisesRegex(ValueError, "PNG"):
            avatar.set_avatar("chromium:Default", b"GIF89a")
        (state.parent / "SingletonLock").symlink_to(f"{socket.gethostname()}-{os.getpid()}")
        with self.assertRaisesRegex(ValueError, "Feche"):
            avatar.set_avatar("chromium:Default", self.PNG)
        self.assertEqual(state.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
