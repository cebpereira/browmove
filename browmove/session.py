"""Uma migração entre dois perfis, sem nada de interface."""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from . import backups, browsers, chromium
from .chromium import MigrationError, UnknownFormat
from .i18n import tr


@dataclass
class Result:
    bookmarks: int
    visits: int
    backup: Path


@contextmanager
def explaining(browser):
    """Troca o aviso de formato desconhecido por um que diz qual navegador e o que fazer."""
    try:
        yield
    except UnknownFormat as error:
        if error.args[0] == "history":
            text = tr("This version of Browmove does not know the format of the {browser} history yet. "
                      "Nothing was changed. Update Browmove and try again.")
        else:
            text = tr("This version of Browmove does not know the format of the {browser} bookmarks yet. "
                      "Nothing was changed. Update Browmove and try again.")
        raise MigrationError(text.format(browser=browser["label"])) from error


class Session:
    """Guarda o que foi lido: a migração usa exatamente o que apareceu na tela."""

    def __init__(self, source_id, target_id):
        if source_id == target_id:
            raise MigrationError(tr("The source and the destination are the same profile."))
        self.target_id = target_id
        origin, _, source = browsers.resolve(source_id)
        browser, _, target = browsers.resolve(target_id)
        if not (target / "History").exists():
            raise MigrationError(tr("Open {browser} once in this profile, close it and try again.").format(browser=browser['label']))
        with explaining(browser):
            seen = chromium.bookmark_index(chromium.read_bookmarks(target))
            self._visits = chromium.visit_index(chromium.read_history(target))
        with explaining(origin):
            self.tree = chromium.mark_existing(chromium.read_bookmarks(source), seen)
            self.history = chromium.read_history(source)
        # Chromium apaga visitas com mais de 90 dias; o Vivaldi deixa configurar.
        self.keeps90 = browser["key"] != "vivaldi"

    def sites(self, days=None):
        """[(domínio, [páginas])], dos mais visitados aos menos; cada página com 'fresh' visitas novas."""
        groups = {}
        for page in chromium.filter_history(self.history, days):
            page["fresh"] = sum((page["url"], v["time"]) not in self._visits for v in page["visits"])
            page["last"] = max(v["time"] for v in page["visits"])
            groups.setdefault(chromium.domain(page["url"]), []).append(page)
        for pages in groups.values():
            pages.sort(key=lambda p: p["last"], reverse=True)
        return sorted(groups.items(), key=lambda g: -sum(len(p["visits"]) for p in g[1]))

    def migrate(self, bookmarks, pages, progress=lambda phase, done, total, label: None):
        if not bookmarks and not pages:
            raise MigrationError(tr("Nothing is selected to move."))
        browser, root, target = browsers.resolve(self.target_id)
        total, done, phase = len(bookmarks) + len(pages), 0, ""

        def must_be_closed():
            if browsers.running(root):
                raise MigrationError(tr("Close {browser} and try again. Nothing was changed.").format(browser=browser['label']))

        def step(label):
            nonlocal done
            done += 1
            progress(phase, done, total, label)

        def enter(name):
            nonlocal phase
            phase = name
            progress(phase, done, total, "")

        must_be_closed()
        try:
            enter(tr("Saving a copy of the destination"))
            backup = backups.create(
                browser, self.target_id, "migration", "data", [target / name for name in backups.DATA_FILES])
            chromium.discard(target)
            temps, marks, visits = {}, 0, 0
            if bookmarks:
                enter(tr("Moving the bookmarks"))
                with explaining(browser):
                    temps["Bookmarks"], marks = chromium.prepare_bookmarks(target, self.tree, bookmarks, step)
            if pages:
                enter(tr("Moving the history"))
                with explaining(browser):
                    temps["History"], visits = chromium.prepare_history(target, pages, step)
            enter(tr("Writing to the destination"))
            must_be_closed()
            chromium.commit(target, temps)
        finally:
            chromium.discard(target)
        return Result(marks, visits, backup)
