"""Idioma do aplicativo. O texto no código é em inglês; as traduções ficam em po/."""
import gettext
import os
from pathlib import Path

CATALOGS = Path(__file__).with_name("locale")


def choose(environ, available):
    """O primeiro idioma pedido pelo sistema que existe aqui, ou None para o inglês."""
    wanted = next(filter(None, map(environ.get, ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"))), "")
    for name in wanted.split(":"):
        code = name.split(".")[0].split("@")[0]
        for option in (code, code.split("_")[0]):
            if option in ("en", "C", "POSIX"):
                return None
            if option in available:
                return option
    return None


def load(language):
    if language is None:
        return gettext.NullTranslations()
    return gettext.translation("browmove", CATALOGS, [language])


_catalog = load(choose(os.environ, {p.parent.parent.name for p in CATALOGS.glob("*/LC_MESSAGES/browmove.mo")}))
tr, ntr = _catalog.gettext, _catalog.ngettext


def number(n):
    # Tradutores: separador de milhar do idioma, como em 1,234.
    return f"{n:,}".replace(",", tr(","))


def date(moment):
    # Tradutores: formato de data do strftime.
    return moment.strftime(tr("%d %b %Y"))


def date_time(moment):
    # Tradutores: formato de data e hora do strftime.
    return moment.strftime(tr("%d %b %Y at %H:%M"))


def bookmarks(n):
    return ntr("{n} bookmark", "{n} bookmarks", n).format(n=number(n))


def visits(n):
    return ntr("{n} visit", "{n} visits", n).format(n=number(n))
