import threading

from gi.repository import Adw, Gdk, GLib, GObject, Gtk

from .. import avatar


class Profile(GObject.Object):
    def __init__(self, browser, data):
        super().__init__()
        self.id, self.name, self.managed = data["id"], data["name"], data["managed"]
        self.key, self.browser, self.running = browser["key"], browser["label"], browser["running"]
        self.texture = None
        if data["picture"]:
            try:
                self.texture = Gdk.Texture.new_from_filename(str(data["picture"]))
            except GLib.Error:
                pass

    def face(self, size):
        face = Adw.Avatar(size=size, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.show_in(face)
        return face

    def show_in(self, face):
        face.set_text(self.name)
        face.set_show_initials(True)
        face.set_custom_image(self.texture)


def load_profiles():
    return [Profile(b, p) for b in avatar.overview() for p in b["profiles"]]


def background(work, done, failed):
    """Roda `work` fora da interface e entrega o resultado de volta nela."""
    def run():
        try:
            result = work()
        except Exception as error:  # noqa: BLE001 - tudo vira aviso na tela
            deliver(failed, error)
        else:
            deliver(done, result)

    def deliver(callback, value):
        def call():
            callback(value)
            return GLib.SOURCE_REMOVE
        GLib.idle_add(call)
    threading.Thread(target=run, daemon=True).start()


def message(error):
    return str(error) or type(error).__name__


def explain(window, heading, error):
    """Mostra o erro inteiro: um aviso de uma linha cortaria o que fazer."""
    dialog = Adw.AlertDialog(heading=heading, body=message(error))
    dialog.add_response("ok", "Entendi")
    dialog.present(window)


def number(n):
    return f"{n:,}".replace(",", ".")


def switcher_bars(stack, title):
    """Cabeçalho com abas e a barra que as substitui em janelas estreitas."""
    header, bar = Adw.HeaderBar(), Adw.ViewSwitcherBar(stack=stack)
    wide = Adw.ViewSwitcher(stack=stack, policy=Adw.ViewSwitcherPolicy.WIDE)

    def set_compact(on):
        header.set_title_widget(Adw.WindowTitle(title=title) if on else wide)
        bar.set_reveal(on)
    bar.set_compact = set_compact
    set_compact(False)
    return header, bar
