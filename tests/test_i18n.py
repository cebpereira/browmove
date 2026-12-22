"""Nenhum texto fixo no código e nenhuma tradução faltando."""
import ast
import json
import string
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from browmove import i18n

ROOT = Path(__file__).parents[1]
SOURCES = sorted((ROOT / "browmove").rglob("*.py"))
LANGUAGES = [p.stem for p in (ROOT / "po").glob("*.po")]
SHOWN = {"label", "title", "subtitle", "tooltip_text", "placeholder_text", "heading", "body", "description", "comments", "help"}
METHODS = {"set_label": 0, "set_title": 0, "set_text": 0, "set_tooltip_text": 0, "say": 0, "toast": 0, "complain": 0,
           "add_response": 1, "add_titled_with_icon": 2, "explain": 1, "enter": 0, "End": 0, "Node": 0, "Section": 0,
           "MigrationError": 0, "ValueError": 0}
ALLOWED = {"Browmove", "0%", "PNG, JPG, WebP...", "name"}  # "name" é um erro interno, traduzido antes de aparecer


def calls(path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call):
            yield getattr(node.func, "attr", getattr(node.func, "id", "")), node


def fixed(node):
    """O texto escrito direto no código, se houver letras nele."""
    parts = [node] if isinstance(node, ast.Constant) else node.values if isinstance(node, ast.JoinedStr) else []
    text = "".join(p.value for p in parts if isinstance(p, ast.Constant) and isinstance(p.value, str))
    return text if any(c.isalpha() for c in text) and text not in ALLOWED else ""


def fields(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


class Translations(unittest.TestCase):
    def test_no_text_outside_the_translations(self):
        for path in SOURCES:
            for name, node in calls(path):
                shown = [k.value for k in node.keywords if k.arg in SHOWN]
                shown += node.args[METHODS[name]:][:1] if name in METHODS else []
                for value in shown:
                    if text := fixed(value):
                        self.fail(f"{path.name}:{value.lineno}: use tr() em {text!r}")

    def test_every_text_is_translated(self):
        self.assertIn("pt", LANGUAGES)
        for language in LANGUAGES:
            catalog = i18n.load(language)
            for path in SOURCES:
                for name, node in calls(path):
                    if name not in ("tr", "ntr"):
                        continue
                    texts = [ast.literal_eval(a) for a in node.args[:1 if name == "tr" else 2]]
                    keys = texts if name == "tr" else [(texts[0], 0), (texts[0], 1)]
                    for text, key in zip(texts, keys):
                        with self.subTest(language=language, file=path.name, text=text):
                            self.assertIn(key, catalog._catalog, "rode make po e traduza em po/")
                            self.assertEqual(fields(catalog._catalog[key]), fields(text))

    def test_language_follows_the_system(self):
        for environ, expected in (
                ({"LANG": "pt_BR.UTF-8"}, "pt"), ({"LANG": "pt_PT.UTF-8"}, "pt"), ({"LANG": "en_US.UTF-8"}, None),
                ({"LANG": "de_DE.UTF-8"}, None), ({}, None), ({"LANG": "C"}, None),
                ({"LANG": "en_US.UTF-8", "LANGUAGE": "pt_BR"}, "pt"), ({"LANG": "pt_BR.UTF-8", "LANGUAGE": "en:pt"}, None),
                ({"LANG": "de_DE.UTF-8", "LANGUAGE": "de:pt"}, "pt"), ({"LANG": "en_US.UTF-8", "LC_ALL": "pt_BR.UTF-8"}, "pt")):
            with self.subTest(json.dumps(environ)):
                self.assertEqual(i18n.choose(environ, {"pt"}), expected)

    def test_numbers_dates_and_plurals(self):
        moment = datetime(2026, 12, 3, 9, 5)
        self.assertEqual((i18n.number(1234567), i18n.visits(1), i18n.visits(0)), ("1,234,567", "1 visit", "0 visits"))
        self.assertIn("2026", i18n.date(moment))
        catalog = i18n.load("pt")
        with mock.patch.multiple(i18n, tr=catalog.gettext, ntr=catalog.ngettext):
            self.assertEqual(i18n.number(1234567), "1.234.567")
            self.assertEqual((i18n.bookmarks(0), i18n.bookmarks(1), i18n.visits(2000)), ("0 favoritos", "1 favorito", "2.000 visitas"))
            self.assertEqual((i18n.date(moment), i18n.date_time(moment)), ("03/12/2026", "03/12/2026 às 09:05"))

    def test_menu_entry_is_translated(self):
        entry = (ROOT / "data/io.github.cebpereira.Browmove.desktop.in").read_text(encoding="utf-8")
        for key in ("Comment", "Keywords"):
            for suffix in ("", "[pt]", "[pt_BR]"):
                self.assertIn(f"\n{key}{suffix}=", entry)


if __name__ == "__main__":
    unittest.main()
