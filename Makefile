# make install                               instala só para você, em ~/.local
# make install PREFIX=/usr DESTDIR=pacote    para empacotar
PREFIX ?= $(HOME)/.local
VERSION ?= $(shell git describe --tags --always --dirty 2>/dev/null | sed 's/^v//')
APP = io.github.cebpereira.Browmove
LIB = $(PREFIX)/lib/browmove
D = $(DESTDIR)
# a data nova na pasta do tema faz o sistema ignorar um cache de ícones antigo
ICONS = $(D)$(PREFIX)/share/icons/hicolor

CATALOGS = $(patsubst po/%.po,browmove/locale/%/LC_MESSAGES/browmove.mo,$(wildcard po/*.po))

.PHONY: run test hooks translations po install uninstall

run: translations
	python3 -m browmove

test: translations
	python3 -m unittest

translations: $(CATALOGS)

browmove/locale/%/LC_MESSAGES/browmove.mo: po/%.po
	mkdir -p $(@D)
	msgfmt --check --output-file=$@ $<

# leva os textos novos do código para os arquivos de tradução
po:
	xgettext --from-code=UTF-8 --language=Python --keyword=tr --keyword=ntr:1,2 --add-comments=Tradutores \
		--package-name=Browmove --msgid-bugs-address=https://github.com/cebpereira/browmove/issues \
		--add-location=file --sort-by-file --output=- $$(find browmove -name '*.py' | sort) \
		| sed 's/charset=CHARSET/charset=UTF-8/' > po/browmove.pot
	for file in po/*.po; do msgmerge --quiet --update --backup=none --no-fuzzy-matching --add-location=file "$$file" po/browmove.pot; done
	rm po/browmove.pot

hooks:
	git config core.hooksPath .githooks

install: translations
	rm -rf "$(D)$(LIB)/browmove"
	install -d "$(D)$(LIB)/browmove/ui" "$(D)$(PREFIX)/bin"
	install -m644 browmove/*.py "$(D)$(LIB)/browmove/"
	install -m644 browmove/ui/*.py browmove/ui/*.css "$(D)$(LIB)/browmove/ui/"
	for file in $(CATALOGS); do install -Dm644 "$$file" "$(D)$(LIB)/$$file" || exit 1; done
	printf '__version__ = "%s"\n' "$(or $(VERSION),dev)" > "$(D)$(LIB)/browmove/__init__.py"
	printf '#!/bin/sh\nPYTHONPATH="%s" exec python3 -P -m browmove "$$@"\n' "$(LIB)" > "$(D)$(PREFIX)/bin/browmove"
	chmod 755 "$(D)$(PREFIX)/bin/browmove"
	install -Dm644 data/$(APP).svg "$(ICONS)/scalable/apps/$(APP).svg"
	for size in 16x16 24x24 32x32; do install -Dm644 data/$(APP)-small.svg "$(ICONS)/$$size/apps/$(APP).svg" || exit 1; done
	touch -c "$(ICONS)"
	install -d "$(D)$(PREFIX)/share/applications"
	sed 's|@BINDIR@|$(PREFIX)/bin|' data/$(APP).desktop.in > "$(D)$(PREFIX)/share/applications/$(APP).desktop"
	chmod 644 "$(D)$(LIB)/browmove/__init__.py" "$(D)$(PREFIX)/share/applications/$(APP).desktop"

uninstall:
	rm -rf "$(D)$(LIB)"
	rm -f "$(D)$(PREFIX)/bin/browmove" "$(D)$(PREFIX)/share/applications/$(APP).desktop"
	for size in scalable 16x16 24x24 32x32; do rm -f "$(ICONS)/$$size/apps/$(APP).svg"; done
	touch -c "$(ICONS)"
