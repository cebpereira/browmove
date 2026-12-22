"""Fluxo da mudança: escolher perfis, escolher itens, acompanhar, concluir."""
from datetime import datetime

from gi.repository import Adw, Gio, GLib, GObject, Gtk, Pango

from .. import browsers
from ..session import Session
from .common import Profile, background, message, number, switcher_bars
from .tree import Node, Tree

ROOT_NAMES = {"bar": "Barra de favoritos", "other": "Outros favoritos", "mobile": "Favoritos do celular"}
PERIODS = [("Últimos 7 dias", 7), ("Últimos 30 dias", 30), ("Últimos 90 dias", 90), ("Último ano", 365), ("Tudo", None)]
GAP = 24


def plural(n, one, many):
    return f"{number(n)} {one if n == 1 else many}"


class End(Gtk.Box):
    """Uma ponta da mudança: foto grande e seletor de perfil."""
    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, title):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10, hexpand=True, css_classes=["card", "browmove-end"])
        self.store = Gio.ListStore(item_type=Profile)
        self.face = Adw.Avatar(size=104, show_initials=True, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.status = Gtk.Label(css_classes=["browmove-status"], wrap=True, justify=Gtk.Justification.CENTER)
        self.picker = Gtk.DropDown(model=self.store, factory=self.factory(24), hexpand=True)
        self.picker.update_property([Gtk.AccessibleProperty.LABEL], [title])
        self.picker.connect("notify::selected-item", self.on_selected)
        for child in (Gtk.Label(label=title, css_classes=["heading"]), self.face, self.picker, self.status):
            self.append(child)

    def factory(self, size):
        def setup(_, item):
            box = Gtk.Box(spacing=10)
            box.append(Adw.Avatar(size=size, show_initials=True, valign=Gtk.Align.CENTER))
            box.append(Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END))
            item.set_child(box)

        def bind(_, item):
            face, profile = item.get_child().get_first_child(), item.get_item()
            profile.show_in(face)
            face.get_next_sibling().set_label(f"{profile.name}, {profile.browser}")
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", setup)
        factory.connect("bind", bind)
        return factory

    @property
    def profile(self):
        return self.picker.get_selected_item()

    def fill(self, profiles, wanted):
        self.store.splice(0, self.store.get_n_items(), profiles)
        self.choose(wanted)

    def choose(self, wanted):
        for i, profile in enumerate(self.store):
            if profile.id == wanted:
                self.picker.set_selected(i)
        self.on_selected()

    def on_selected(self, *_):
        if self.profile:
            self.profile.show_in(self.face)
            self.emit("changed")

    def say(self, text, warn=False):
        self.status.set_label(text)
        self.status.set_css_classes(["browmove-status", "warning" if warn else "dim-label"])


class RoutePage(Gtk.Box):
    """Primeira tela."""

    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, spacing=GAP,
                         margin_top=GAP, margin_bottom=GAP, margin_start=18, margin_end=18)
        self.window = window
        heading = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        heading.append(Gtk.Label(label="Mudança de navegador", css_classes=["title-1"], wrap=True))
        heading.append(Gtk.Label(label="Leve favoritos e histórico de um perfil para outro.", css_classes=["dim-label"], wrap=True))
        self.source, self.target = End("Sai de"), End("Vai para")
        swap = Gtk.Button(icon_name="object-flip-horizontal-symbolic", tooltip_text="Inverter origem e destino",
                          valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER, css_classes=["circular"])
        swap.connect("clicked", self.on_swap)
        self.route = Gtk.Box(spacing=16)
        self.sizes = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.BOTH)
        self.sizes.add_widget(self.source)
        self.sizes.add_widget(self.target)
        for child in (self.source, swap, self.target):
            self.route.append(child)
        self.next = Gtk.Button(label="Escolher o que levar", halign=Gtk.Align.CENTER, css_classes=["pill", "suggested-action"])
        self.next.connect("clicked", self.on_next)
        self.loading = False
        for child in (heading, Adw.Clamp(child=self.route, maximum_size=780), self.next):
            self.append(child)
        self.source.connect("changed", self.refresh)
        self.target.connect("changed", self.refresh)

    def fill(self, profiles):
        ids = [p.id for p in profiles]
        source = self.source.profile.id if self.source.profile else ids[0]
        target = self.target.profile.id if self.target.profile else next(
            (i for i in ids if i.startswith("brave:")), next((i for i in ids if i != source), source))
        self.source.fill(profiles, source)
        self.target.fill(profiles, target)

    def on_swap(self, _):
        source, target = self.source.profile.id, self.target.profile.id
        self.source.choose(target)
        self.target.choose(source)

    def refresh(self, *_):
        source, target = self.source.profile, self.target.profile
        if not source or not target:
            return
        same = source.id == target.id
        self.source.say("Aberto, sem problema: é só leitura" if source.running else "Nada muda neste perfil")
        if same:
            self.target.say("Escolha um perfil diferente da origem", True)
        elif target.running:
            self.target.say(f"Feche o {target.browser} antes de migrar", True)
        else:
            self.target.say("Fechado, pronto para receber")
        self.next.set_sensitive(not same and not self.loading)

    def busy(self, on):
        self.loading = on
        self.next.set_child(Adw.Spinner(width_request=20, height_request=20) if on else None)
        if not on:
            self.next.set_label("Escolher o que levar")
        self.refresh()

    def on_next(self, _):
        source, target = self.source.profile, self.target.profile
        self.busy(True)

        def done(session):
            self.busy(False)
            self.window.nav.push(ChoosePage(self.window, session, source, target))

        def failed(error):
            self.busy(False)
            self.window.toast(message(error))
        background(lambda: Session(source.id, target.id), done, failed)


def bookmark_nodes(tree):
    def convert(node):
        name = ROOT_NAMES.get(node.get("root")) or node["name"]
        if node["type"] == "url":
            return Node(name or node["url"], node["url"], locked=node["exists"], payload=node["key"])
        return Node(name or "Sem nome", kids=[convert(k) for k in node["children"]], icon="folder-symbolic")

    def filled(node):
        return node["type"] == "url" or any(map(filled, node["children"]))
    return [convert(root) for root in tree if filled(root)]


def site_node(domain, pages):
    def load():
        return [Node(p["title"] or p["url"], p["url"], weight=p["fresh"], locked=not p["fresh"], payload=[p],
                     note=f"{datetime.fromtimestamp(p['last'] / 1e6):%d/%m/%Y}") for p in pages]
    fresh = sum(p["fresh"] for p in pages)
    return Node(domain, weight=fresh, locked=not fresh, loader=load, note=" visitas", payload=pages,
                has=lambda q: any(q in p["url"].lower() or q in p["title"].lower() for p in pages))


class Section(Gtk.Box):
    """Busca, marcar e desmarcar, e a árvore."""

    def __init__(self, placeholder, empty_title, empty_icon, open_depth=0, extra=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.tree = Tree(open_depth)
        self.empty = Adw.StatusPage(title=empty_title, icon_name=empty_icon, vexpand=True, css_classes=["compact"])
        self.empty_title = empty_title
        search = Gtk.SearchEntry(placeholder_text=placeholder, hexpand=True, search_delay=200)
        search.connect("search-changed", lambda e: self.search(e.get_text()))
        every = Gtk.Button(label="Marcar todos", css_classes=["flat"])
        none = Gtk.Button(label="Desmarcar todos", css_classes=["flat"])
        every.connect("clicked", lambda _: self.tree.set_all(True))
        none.connect("clicked", lambda _: self.tree.set_all(False))
        tools = Adw.WrapBox(child_spacing=6, line_spacing=6, margin_top=12, margin_bottom=8, margin_start=12, margin_end=12)
        for child in filter(None, (search, extra, every, none)):
            tools.append(child)
        self.stack = Gtk.Stack()
        self.stack.add_named(self.tree, "tree")
        self.stack.add_named(self.empty, "empty")
        self.append(tools)
        self.append(self.stack)

    def search(self, text):
        found = self.tree.search(text)
        self.empty.set_title("Nada com esse texto" if self.tree.roots else self.empty_title)
        self.stack.set_visible_child_name("tree" if found else "empty")

    def fill(self, roots):
        self.tree.set_roots(roots)
        self.search(self.tree.query)


def passwords_page(window, source, target):
    def address(profile):
        return ("chrome" if profile.key == "chromium" else profile.key) + "://password-manager/settings"
    page = Adw.PreferencesPage()
    group = Adw.PreferencesGroup(
        title="Senhas vão por um arquivo CSV",
        description="O Browmove não lê suas senhas. Os próprios navegadores exportam e importam.")
    steps = [
        (f"Exporte no {source.browser}", f"No perfil {source.name}, abra {address(source)}", address(source)),
        (f"Importe no {target.browser}", f"No perfil {target.name}, abra {address(target)}", address(target)),
        ("Confira algumas senhas no destino", "Entre em um ou dois sites para ter certeza", None),
        ("Apague o arquivo CSV e esvazie a lixeira", "Ele guarda todas as senhas em texto puro", None)]
    for number, (title, subtitle, copy) in enumerate(steps, 1):
        row = Adw.ActionRow(title=title, subtitle=GLib.markup_escape_text(subtitle))
        row.add_prefix(Gtk.Label(label=str(number), css_classes=["title-4", "accent"], width_chars=2))
        if copy:
            button = Gtk.Button(icon_name="edit-copy-symbolic", tooltip_text="Copiar endereço",
                                valign=Gtk.Align.CENTER, css_classes=["flat"])

            def on_copy(_, text=copy):
                window.get_clipboard().set(text)
                window.toast("Endereço copiado. Cole na barra do navegador.")
            button.connect("clicked", on_copy)
            row.add_suffix(button)
        group.add(row)
    page.add(group)
    return page


class ChoosePage(Adw.NavigationPage):
    def __init__(self, window, session, source, target):
        super().__init__(title="O que vai na mudança?")
        self.window, self.session, self.source, self.target = window, session, source, target
        self.marks = Section("Buscar favorito", "Este perfil não tem favoritos", "user-bookmarks-symbolic", open_depth=1)
        self.period = Gtk.DropDown.new_from_strings([p[0] for p in PERIODS])
        self.period.set_tooltip_text("Período do histórico")
        self.period.set_selected(2 if session.keeps90 else 4)
        self.period.connect("notify::selected", lambda *_: self.fill_history())
        self.history = Section("Buscar site ou página", "Nenhuma visita nesse período", "document-open-recent-symbolic", extra=self.period)
        self.expiry = Adw.Banner(title=f"O {target.browser} apaga sozinho visitas com mais de 90 dias")
        history = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        history.append(self.expiry)
        history.append(self.history)

        self.stack = Adw.ViewStack(vexpand=True)
        self.stack.add_titled_with_icon(self.clamp(self.marks), "bookmarks", "Favoritos", "user-bookmarks-symbolic")
        self.stack.add_titled_with_icon(self.clamp(history), "history", "Histórico", "document-open-recent-symbolic")
        self.stack.add_titled_with_icon(passwords_page(window, source, target), "passwords", "Senhas", "dialog-password-symbolic")

        self.warning = Adw.Banner(title=f"Feche o {target.browser} para poder migrar")
        self.summary = Gtk.Label(xalign=0, css_classes=["browmove-summary"], ellipsize=Pango.EllipsizeMode.END)
        route = Gtk.Label(xalign=0, css_classes=["dim-label", "caption"], ellipsize=Pango.EllipsizeMode.END,
                          label=f"De {source.name} ({source.browser}) para {target.name} ({target.browser})")
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        text.append(self.summary)
        text.append(route)
        self.go = Gtk.Button(label="Migrar", css_classes=["pill", "suggested-action"])
        self.go.connect("clicked", self.on_go)
        bottom = Gtk.Box(spacing=12, margin_top=10, margin_bottom=10, margin_start=18, margin_end=18)
        bottom.append(text)
        bottom.append(self.go)

        view = Adw.ToolbarView(content=self.stack, bottom_bar_style=Adw.ToolbarStyle.RAISED)
        header, self.switcher = switcher_bars(self.stack, self.get_title())
        self.switcher.set_compact(window.compact)
        view.add_top_bar(header)
        view.add_top_bar(self.warning)
        view.add_bottom_bar(bottom)
        view.add_bottom_bar(self.switcher)
        self.set_child(view)

        self.marks.tree.connect("changed", self.refresh)
        self.history.tree.connect("changed", self.refresh)
        self.marks.fill(bookmark_nodes(session.tree))
        self.fill_history()

    @staticmethod
    def clamp(child):
        return Adw.Clamp(child=child, maximum_size=900)

    def fill_history(self):
        days = PERIODS[self.period.get_selected()][1]
        off = {n.title for n in self.history.tree.roots if not n.locked and n.state == 0}
        nodes = [site_node(domain, pages) for domain, pages in self.session.sites(days)]
        for node in nodes:
            if node.title in off:
                node.set(False)
        self.history.fill(nodes)
        self.expiry.set_revealed(self.session.keeps90 and (days is None or days > 90))

    def refresh(self, *_):
        marks, visits = self.marks.tree.total()[0], self.history.tree.total()[0]
        self.summary.set_label(f"{plural(marks, 'favorito', 'favoritos')} e {plural(visits, 'visita', 'visitas')}"
                               if marks or visits else "Nada marcado")
        self.warning.set_revealed(self.target.running)
        self.go.set_sensitive(bool(marks or visits) and not self.target.running)

    def on_go(self, _):
        marks = [n.payload for n in self.marks.tree.selected()]
        pages = [p for n in self.history.tree.selected() for p in n.payload if p["fresh"]]
        self.window.nav.push(ProgressPage(self.window, self.session, self.source, self.target, marks, pages))


class ProgressPage(Adw.NavigationPage):
    def __init__(self, window, session, source, target, marks, pages):
        super().__init__(title="Em mudança", can_pop=False)
        self.window, self.source, self.target = window, source, target
        self.state, self.result, self.shown = ("Preparando", 0, 1, ""), None, 0.0
        self.percent = Gtk.Label(label="0%", css_classes=["browmove-percent"])
        self.phase = Gtk.Label(css_classes=["heading"])
        self.item = Gtk.Label(css_classes=["dim-label"], ellipsize=Pango.EllipsizeMode.END, max_width_chars=60)
        self.bar = Gtk.ProgressBar(hexpand=True, valign=Gtk.Align.CENTER, css_classes=["browmove-tape"])
        road = Gtk.Box(spacing=14)
        for child in (source.face(80), self.bar, target.face(80)):
            road.append(child)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, valign=Gtk.Align.CENTER,
                      margin_start=24, margin_end=24, margin_bottom=48)
        for child in (self.percent, Adw.Clamp(child=road, maximum_size=640), self.phase, self.item):
            box.append(child)
        view = Adw.ToolbarView(content=box)
        view.add_top_bar(Adw.HeaderBar(show_back_button=False))
        self.set_child(view)

        window.busy = True
        background(lambda: session.migrate(marks, pages, self.on_progress), self.on_done, self.on_failed)
        self.add_tick_callback(self.tick)

    def on_progress(self, *state):  # chamado pela outra thread: só guarda
        self.state = state

    def tick(self, *_):
        phase, done, total, label = self.state
        goal = 1.0 if self.result else min(0.99, done / total)
        self.shown += min(0.03, goal - self.shown)  # a fita avança suave, sem pular
        self.bar.set_fraction(self.shown)
        self.percent.set_label(f"{self.shown:.0%}")
        self.phase.set_label(phase)
        self.item.set_label(label)
        if self.result and self.shown >= 0.999:
            self.window.finish(DonePage(self.window, self.result, self.target))
            return GLib.SOURCE_REMOVE
        return GLib.SOURCE_CONTINUE if self.window.busy else GLib.SOURCE_REMOVE

    def on_done(self, result):
        self.result = result

    def on_failed(self, error):
        self.window.busy = False
        self.window.nav.pop()
        dialog = Adw.AlertDialog(heading="A mudança não aconteceu", body=message(error))
        dialog.add_response("ok", "Entendi")
        dialog.present(self.window)


class DonePage(Adw.NavigationPage):
    def __init__(self, window, result, target):
        super().__init__(title="Mudança concluída")
        texts = [plural(result.bookmarks, "favorito", "favoritos"), plural(result.visits, "visita", "visitas")]
        status = Adw.StatusPage(
            icon_name="object-select-symbolic", title="Mudança concluída", css_classes=["browmove-done"],
            description=GLib.markup_escape_text(f"{texts[0]} e {texts[1]} já estão em {target.name}, no {target.browser}."))
        again = Gtk.Button(label="Levar outro perfil", css_classes=["pill", "suggested-action"])
        again.connect("clicked", lambda _: window.nav.pop_to_tag("home"))
        folder = Gtk.Button(label="Ver backup do destino", css_classes=["pill"])
        folder.connect("clicked", lambda _: window.open_folder(result.backup))
        buttons = Adw.WrapBox(child_spacing=12, line_spacing=12, align=0.5)
        buttons.append(again)
        buttons.append(folder)
        status.set_child(buttons)
        view = Adw.ToolbarView(content=status)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)
