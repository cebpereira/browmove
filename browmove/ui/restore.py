"""Tela dos backups: ver e restaurar."""
from gi.repository import Adw, GLib, Gtk

from .. import backups, browsers
from ..i18n import date_time, tr
from ..restore import restore
from .common import background, explain

TITLES = {
    ("migration", "data"): tr("Before the move"),
    ("picture", "picture"): tr("Before changing the picture"),
    ("restore", "data"): tr("Before restoring bookmarks and history"),
    ("restore", "picture"): tr("Before restoring the picture"),
}


class BackupsPage(Adw.NavigationPage):
    def __init__(self, window):
        super().__init__(title=tr("Backups"), tag="backups")
        self.window = window
        folder = Gtk.Button(icon_name="folder-open-symbolic", tooltip_text=tr("Open the backups folder"))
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
                icon_name="document-open-recent-symbolic", title=tr("No backups yet"),
                description=tr("Browmove saves a copy of the profile before each change. It shows up here.")))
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
            row = Adw.ActionRow(title=TITLES.get((backup.reason, backup.content), "Backup"), subtitle=date_time(backup.created))
            button = Gtk.Button(label=tr("Restore"), valign=Gtk.Align.CENTER, sensitive=bool(browser) and not browser["running"])
            button.connect("clicked", self.ask, backup)
            row.add_suffix(button)
            groups[backup.profile].add(row)
            self.buttons.append(button)
        self.view.set_content(page)

    def state(self, backup, browser):
        if not browser:
            return tr("{browser}. This profile no longer exists.").format(browser=backup.browser)
        return tr("{browser}. Close the browser to restore.").format(browser=backup.browser) if browser["running"] else backup.browser

    def ask(self, _, backup):
        if backup.content == "data":
            text = tr("The bookmarks and the history go back to {date}. What was added or changed in this profile "
                      "after that leaves it, but is kept in a new backup.")
        else:
            text = tr("The picture goes back to {date}. The current one leaves the profile, but is kept in a new backup.")
        dialog = Adw.AlertDialog(
            heading=tr("Restore {name}, in {browser}?").format(name=backup.name, browser=backup.browser),
            body=text.format(date=date_time(backup.created)))
        dialog.add_response("cancel", tr("Cancel"))
        dialog.add_response("restore", tr("Restore"))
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
            self.window.toast(tr("{name} restored. Open {browser} to see it.").format(
                name=backup.name, browser=backup.browser))

        def failed(error):
            end()
            explain(self.window, tr("The backup was not restored"), error)
        background(lambda: restore(backup), done, failed)
