from pathlib import Path

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from .. import __version__, browsers
from ..i18n import tr
from .common import load_profiles, switcher_bars
from .faces import COLORS, FacesPage
from .move import ChoosePage, RoutePage
from .restore import BackupsPage

APP_ID = "io.github.cebpereira.Browmove"


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Browmove", default_width=920, default_height=720,
                         width_request=360, height_request=420)
        self.busy, self.signature, self.compact = False, None, False
        self.route, self.faces = RoutePage(self), FacesPage(self)
        self.stack = Adw.ViewStack()
        self.stack.add_titled_with_icon(
            Gtk.ScrolledWindow(child=self.route, hscrollbar_policy=Gtk.PolicyType.NEVER), "move", tr("Move"), "send-to-symbolic")
        self.stack.add_titled_with_icon(self.faces, "faces", tr("Profile pictures"), "avatar-default-symbolic")

        menu = Gio.Menu()
        menu.append(tr("Backups"), "win.backups")
        menu.append(tr("About Browmove"), "win.about")
        header, self.switcher = switcher_bars(self.stack, "Browmove")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text=tr("Menu"), primary=True))
        view = Adw.ToolbarView(content=self.stack)
        view.add_top_bar(header)
        view.add_bottom_bar(self.switcher)
        self.nav = Adw.NavigationView()
        self.nav.add(Adw.NavigationPage(title="Browmove", tag="home", child=view))
        self.empty = Adw.StatusPage(
            icon_name="web-browser-symbolic", title=tr("No pair of profiles found"),
            description=tr("Install the destination browser, open it once and close it. It shows up here by itself."))
        self.pages = Gtk.Stack()
        self.pages.add_named(self.nav, "main")
        empty = Adw.ToolbarView(content=self.empty)
        empty.add_top_bar(Adw.HeaderBar())
        self.pages.add_named(empty, "empty")
        self.toasts = Adw.ToastOverlay(child=self.pages)
        self.set_content(self.toasts)

        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 620sp"))
        narrow.add_setter(self.route.route, "orientation", Gtk.Orientation.VERTICAL)
        narrow.connect("apply", lambda _: self.set_compact(True))
        narrow.connect("unapply", lambda _: self.set_compact(False))
        self.add_breakpoint(narrow)

        for name, run in (("backups", self.on_backups), ("about", self.on_about)):
            action = Gio.SimpleAction.new(name)
            action.connect("activate", run)
            self.add_action(action)
        self.connect("close-request", self.on_close)
        self.reload()
        GLib.timeout_add_seconds(2, self.poll)

    def set_compact(self, on):
        """Em janela estreita, as abas descem para o rodapé."""
        self.compact = on
        self.switcher.set_compact(on)
        page = self.nav.get_visible_page()
        if isinstance(page, ChoosePage):
            page.switcher.set_compact(on)

    def snapshot_browsers(self):
        return [(b["key"], b["running"], [(p["id"], p["name"]) for p in b["profiles"]]) for b in browsers.list_browsers()]

    def reload(self):
        self.signature = self.snapshot_browsers()
        profiles = load_profiles()
        self.pages.set_visible_child_name("main" if len(profiles) > 1 else "empty")
        if len(profiles) > 1:
            self.route.fill(profiles)
            self.faces.fill(profiles)
        page = self.nav.get_visible_page()
        if isinstance(page, ChoosePage):
            page.target = next((p for p in profiles if p.id == page.target.id), page.target)
            page.refresh()
        elif isinstance(page, BackupsPage):
            page.refresh()

    def poll(self):
        """Percebe navegadores abrindo e fechando."""
        if not self.busy and not self.route.loading and self.snapshot_browsers() != self.signature:
            self.reload()
        return GLib.SOURCE_CONTINUE

    def finish(self, page):
        self.busy = False
        self.reload()
        self.nav.replace([self.nav.find_page("home"), page])

    def toast(self, text):
        self.toasts.dismiss_all()  # o aviso novo não espera o anterior sair
        self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(text), timeout=5))

    def open_folder(self, path):
        def opened(launcher, result):
            try:
                launcher.launch_finish(result)
            except GLib.Error:
                self.toast(tr("Could not open {path}").format(path=path))
        Gtk.FileLauncher(file=Gio.File.new_for_path(str(path))).launch(self, None, opened)

    def on_backups(self, *_):
        if not self.busy and not isinstance(self.nav.get_visible_page(), BackupsPage):
            self.nav.push(BackupsPage(self))

    def on_about(self, *_):
        Adw.AboutDialog(application_name="Browmove", application_icon=APP_ID, version=__version__, developer_name="Carlos Elandro",
                        license_type=Gtk.License.GPL_3_0, website="https://github.com/cebpereira/browmove",
                        issue_url="https://github.com/cebpereira/browmove/issues",
                        comments=tr("Moves bookmarks and history from one browser to another.")).present(self)

    def on_close(self, _):
        if self.busy:
            self.toast(tr("Wait until it finishes to close."))
        return self.busy


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.set_accels_for_action("window.close", ["<Ctrl>w", "<Ctrl>q"])

    def do_startup(self):
        Adw.Application.do_startup(self)
        css = Path(__file__).with_name("style.css").read_text()
        css += "".join(f".browmove-swatch-{i} {{ background: {value}; }}\n" for i, (value, _) in enumerate(COLORS))
        provider = Gtk.CssProvider()
        provider.load_from_string(css)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_activate(self):
        (self.get_active_window() or Window(self)).present()


def main():
    return App().run(None)
