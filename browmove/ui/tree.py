"""Árvore com caixas de seleção, usada por favoritos e histórico."""
from gi.repository import Gio, GObject, Gtk, Pango

from ..i18n import number, tr

OFF, ON, MIXED = range(3)


class Node(GObject.Object):
    """Item da árvore. `loader` cria os filhos só quando alguém abre o item."""
    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, title, subtitle="", weight=1, locked=False, kids=None, loader=None,
                 has=None, note="", icon=None, payload=None):
        super().__init__()
        self.title, self.subtitle, self.note, self.icon, self.payload = title, subtitle, note, icon, payload
        self.text = f"{title} {subtitle}".lower()
        self.weight, self.parent, self.shown = weight, None, None
        self._loader, self._has, self._kids = loader, has, None
        self.branch = kids is not None or loader is not None
        self.locked = locked
        self.state = OFF if locked else ON
        if kids is not None:
            self._adopt(kids)
            self.locked = all(k.locked for k in kids)
            self._recount()

    def _adopt(self, kids):
        self._kids = kids
        for kid in kids:
            kid.parent = self

    def kids(self):
        if self._kids is None and self._loader:
            self._adopt(self._loader())
            if self.state == OFF:
                for kid in self._kids:
                    kid.state = OFF
        return self._kids or []

    def visible(self):
        return self.kids() if self.shown is None else self.shown

    def _recount(self):
        states = {k.state for k in self._kids if not k.locked}
        self.state = states.pop() if len(states) == 1 else (MIXED if states else OFF)

    def _down(self, on):
        if self.locked:
            return
        if self._kids is None:
            self.state = ON if on else OFF
        else:
            for kid in self.visible():
                kid._down(on)
            self._recount()
        self.emit("changed")

    def set(self, on):
        """Com uma busca ativa, só mexe no que está aparecendo."""
        self._down(on)
        parent = self.parent
        while parent:
            parent._recount()
            parent.emit("changed")
            parent = parent.parent

    def total(self):
        """(marcado, disponível)"""
        if self._kids is None:
            available = 0 if self.locked else self.weight
            return (available if self.state == ON else 0), available
        pairs = [k.total() for k in self._kids]
        return sum(p[0] for p in pairs), sum(p[1] for p in pairs)

    def selected(self):
        """Itens marcados; um ramo nunca aberto e marcado vem inteiro, como ele mesmo."""
        if self._kids is None:
            if self.state == ON:
                yield self
        else:
            for kid in self._kids:
                yield from kid.selected()

    def filter(self, query):
        self.shown = None
        if not query or query in self.text:
            for kid in self._kids or ():
                kid.filter("")
            return True
        if self._kids is None and not (self._has and self._has(query)):
            return False
        self.shown = [k for k in self.kids() if k.filter(query)]
        return bool(self.shown)


class Row(Gtk.TreeExpander):
    def __init__(self):
        super().__init__()
        self.node = self.handler = None
        self.syncing = False
        self.check = Gtk.CheckButton(valign=Gtk.Align.CENTER)
        self.check.connect("toggled", self.on_toggled)
        self.icon = Gtk.Image(css_classes=["dim-label"])
        self.title = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        self.subtitle = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END,
                                  css_classes=["dim-label", "caption"])
        self.count = Gtk.Label(css_classes=["dim-label", "caption", "browmove-count"])
        box = Gtk.Box(spacing=10, hexpand=True)
        for child in (self.check, self.icon, self.title, self.subtitle, self.count):
            box.append(child)
        self.set_child(box)

    def bind(self, row):
        self.set_list_row(row)
        self.node = node = row.get_item()
        self.handler = node.connect("changed", self.sync)
        self.title.set_label(node.title)
        self.title.set_tooltip_text(node.title)
        self.subtitle.set_label(tr("already there") if node.locked and not node.branch else node.subtitle)
        self.icon.set_visible(bool(node.icon))
        self.icon.set_from_icon_name(node.icon)
        self.check.update_property([Gtk.AccessibleProperty.LABEL], [node.title])
        self.sync()

    def unbind(self):
        self.node.disconnect(self.handler)
        self.set_list_row(None)
        self.node = None

    def sync(self, *_):
        node, self.syncing = self.node, True
        self.check.set_active(node.state == ON)
        self.check.set_inconsistent(node.state == MIXED)
        self.check.set_sensitive(not node.locked)
        self.syncing = False
        self.title.set_css_classes(["dim-label"] if node.locked else [])
        if node.branch:
            on, available = node.total()
            self.count.set_label(tr("everything is already there") if node.locked else (node.note or tr("{on} of {available}")).format(
                on=number(on), available=number(available)))
        else:
            self.count.set_label(node.note)

    def on_toggled(self, _):
        if not self.syncing:
            self.node.set(self.node.state != ON)


class Tree(Gtk.ScrolledWindow):
    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, open_depth=0):
        super().__init__(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.roots, self.query, self.open_depth = [], "", open_depth
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", lambda _, item: item.set_child(Row()))
        factory.connect("bind", lambda _, item: item.get_child().bind(item.get_item()))
        factory.connect("unbind", lambda _, item: item.get_child().unbind())
        self.view = Gtk.ListView(factory=factory, single_click_activate=True, css_classes=["browmove-tree"])
        self.view.connect("activate", self.on_activate)
        self.set_child(self.view)

    def set_roots(self, roots):
        for root in roots:
            root.connect("changed", lambda *_: self.emit("changed"))
        self.roots = roots
        self.search(self.query)

    def search(self, query):
        self.query = query.strip().lower()
        shown = [r for r in self.roots if r.filter(self.query)]
        store = Gio.ListStore(item_type=Node)
        store.splice(0, 0, shown)

        def children(node):
            if not node.branch:
                return None
            kids = Gio.ListStore(item_type=Node)
            kids.splice(0, 0, node.visible())
            return kids
        model = Gtk.TreeListModel.new(store, False, False, children)
        self.view.set_model(Gtk.NoSelection(model=model))
        depth = 0
        while depth < self.open_depth:  # abre os primeiros níveis
            for i in reversed(range(model.get_n_items())):
                row = model.get_item(i)
                if row.get_depth() == depth and row.is_expandable():
                    row.set_expanded(True)
            depth += 1
        self.emit("changed")
        return bool(shown)

    def on_activate(self, _, position):
        row = self.view.get_model().get_item(position)
        node = row.get_item()
        if row.is_expandable():
            row.set_expanded(not row.get_expanded())
        elif not node.locked:
            node.set(node.state != ON)

    def set_all(self, on):
        for root in self.roots:
            if not self.query or root.filter(self.query):
                root.set(on)

    def total(self):
        pairs = [r.total() for r in self.roots]
        return sum(p[0] for p in pairs), sum(p[1] for p in pairs)

    def selected(self):
        return [node for root in self.roots for node in root.selected()]
