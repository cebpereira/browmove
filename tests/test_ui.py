"""Monta as telas de verdade, sem mostrá-las. Pulado sem ambiente gráfico."""
import os
import unittest

from tests.test_browmove import Base

try:
    from browmove import backups
    from browmove.ui import app, faces, move, tree
    from browmove.session import Session
    from gi.repository import Adw, GLib, Gtk
    AVAILABLE = Gtk.init_check()
except (ImportError, ValueError):
    AVAILABLE = False

if not AVAILABLE and os.environ.get("BROWMOVE_REQUIRE_UI"):
    raise RuntimeError("A interface não pôde ser carregada.")


@unittest.skipUnless(AVAILABLE, "sem ambiente gráfico")
class Interface(Base):
    def setUp(self):
        super().setUp()
        Adw.init()
        self.window = app.Window(None)
        self.addCleanup(self.window.destroy)

    def choose(self):
        route = self.window.route
        route.source.choose("vivaldi:Default")
        route.target.choose("chromium:Default")
        session = Session("vivaldi:Default", "chromium:Default")
        return move.ChoosePage(self.window, session, route.source.profile, route.target.profile)

    def test_selection_reaches_the_summary(self):
        page = self.choose()
        self.assertEqual(page.summary.get_label(), "2 favoritos e 2 visitas")
        page.marks.tree.set_all(False)
        self.assertEqual(page.summary.get_label(), "0 favoritos e 2 visitas")
        page.history.tree.set_all(False)
        self.assertFalse(page.go.get_sensitive())

    def test_search_limits_what_is_marked(self):
        page = self.choose()
        page.marks.search("b.com")
        page.marks.tree.set_all(False)
        page.marks.search("")
        self.assertEqual([n.title for n in page.marks.tree.selected()], ["A"])

    def test_same_profile_is_not_allowed(self):
        route = self.window.route
        route.source.choose("vivaldi:Default")
        route.target.choose("vivaldi:Default")
        self.assertFalse(route.next.get_sensitive())

    def test_unknown_format_is_explained_in_a_dialog(self):
        (self.dst / "Bookmarks").write_text("cifrado")
        self.window.present()
        route = self.window.route
        route.source.choose("vivaldi:Default")
        route.target.choose("chromium:Default")
        route.on_next(None)
        limit = GLib.get_monotonic_time() + 5_000_000
        while route.loading and GLib.get_monotonic_time() < limit:
            GLib.MainContext.default().iteration(False)
        self.assertFalse(route.loading)
        self.assertTrue(route.next.get_sensitive())
        dialog = self.window.get_visible_dialog()
        self.assertIn("favoritos do Chromium", dialog.get_body())
        self.assertIn("Atualize o Browmove", dialog.get_body())

    def test_restore_from_the_backups_page(self):
        before = (self.dst / "History").read_bytes()
        session = Session("vivaldi:Default", "chromium:Default")
        session.migrate([], [p for _, group in session.sites() for p in group])
        self.assertNotEqual((self.dst / "History").read_bytes(), before)
        self.window.on_backups()
        page = self.window.nav.get_visible_page()
        self.assertEqual([b.get_sensitive() for b in page.buttons], [True])
        page.start(backups.list_backups()[0])
        limit = GLib.get_monotonic_time() + 5_000_000
        while self.window.busy and GLib.get_monotonic_time() < limit:
            GLib.MainContext.default().iteration(False)
        self.assertEqual((self.dst / "History").read_bytes(), before)
        self.assertEqual(len(page.buttons), 2)

    def test_letters_become_a_valid_picture(self):
        from browmove.avatar import check_png
        check_png(faces.draw_letters("AB", faces.rgba("#1f5fd0")))

    def test_unopened_branch_counts_whole(self):
        site = tree.Node("site", weight=3, loader=lambda: [tree.Node("p", weight=1), tree.Node("q", weight=2)])
        self.assertEqual(site.total(), (3, 3))
        site.kids()[0].set(False)
        self.assertEqual((site.total(), site.state), ((2, 3), tree.MIXED))


if __name__ == "__main__":
    unittest.main()
