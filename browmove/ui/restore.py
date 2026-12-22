"""Tela dos backups: ver e restaurar."""
from gi.repository import Adw, GLib, Gtk

from .. import backups, browsers
from ..restore import restore
from .common import background, explain

TITLES = {
    ("migration", "data"): "Antes da mudança",
    ("picture", "picture"): "Antes de trocar a foto",
    ("restore", "data"): "Antes de restaurar favoritos e histórico",
    ("restore", "picture"): "Antes de restaurar a foto",
}


def when(backup):
    return f"{backup.created:%d/%m/%Y às %H:%M}"


class BackupsPage(Adw.NavigationPage):
    def __init__(self, window):
        super().__init__(title="Backups", tag="backups")
        self.window = window
        folder = Gtk.Button(icon_name="folder-open-symbolic", tooltip_text="Abrir pasta de backups")
        folder.connect("clicked", lambda _: window.open_folder(backups.home()))
        header = Adw.HeaderBar()
        header.pack_end(folder)
        self.view = Adw.ToolbarView()
        self.view.add_top_bar(header)
        self.set_child(self.view)
        self.refresh()

    def refresh(self):
        self.buttons = []
        saved = backups.list_backups()
        if not saved:
            self.view.set_content(Adw.StatusPage(
                icon_name="document-open-recent-symbolic", title="Ainda não há backups",
                description="O Browmove salva uma cópia do perfil antes de cada alteração. Ela aparece aqui."))
            return
        known = {p["id"]: (b, p) for b in browsers.list_browsers() for p in b["profiles"]}
        page, groups = Adw.PreferencesPage(), {}
        for backup in saved:
            browser, profile = known.get(backup.profile, (None, None))
            if backup.profile not in groups:
                groups[backup.profile] = Adw.PreferencesGroup(
                    title=GLib.markup_escape_text(profile["name"] if profile else backup.name),
                    description=GLib.markup_escape_text(self.state(backup, browser)))
                page.add(groups[backup.profile])
            row = Adw.ActionRow(title=TITLES.get((backup.reason, backup.content), "Backup"), subtitle=when(backup))
            button = Gtk.Button(label="Restaurar", valign=Gtk.Align.CENTER, sensitive=bool(browser) and not browser["running"])
            button.connect("clicked", self.ask, backup)
            row.add_suffix(button)
            groups[backup.profile].add(row)
            self.buttons.append(button)
        self.view.set_content(page)

    def state(self, backup, browser):
        if not browser:
            return f"{backup.browser}. Este perfil não existe mais."
        return f"{backup.browser}. Feche o navegador para restaurar." if browser["running"] else backup.browser

    def ask(self, _, backup):
        if backup.content == "data":
            what = (f"Os favoritos e o histórico voltam a ser os de {when(backup)}. "
                    "O que entrou ou mudou neste perfil depois disso sai dele")
        else:
            what = f"A foto volta a ser a de {when(backup)}. A foto atual sai do perfil"
        dialog = Adw.AlertDialog(
            heading=f"Restaurar {backup.name}, no {backup.browser}?",
            body=f"{what}, mas fica guardado em um novo backup.")
        dialog.add_response("cancel", "Cancelar")
        dialog.add_response("restore", "Restaurar")
        dialog.set_response_appearance("restore", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", lambda _, answer: self.start(backup) if answer == "restore" else None)
        dialog.present(self.window)

    def start(self, backup):
        self.window.busy = True
        self.view.set_sensitive(False)

        def end():
            self.window.busy = False
            self.view.set_sensitive(True)
            self.window.reload()

        def done(_):
            end()
            self.window.toast(f"{backup.name} restaurado. Abra o {backup.browser} para ver.")

        def failed(error):
            end()
            explain(self.window, "O backup não foi restaurado", error)
        background(lambda: restore(backup), done, failed)
