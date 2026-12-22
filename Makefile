# make install                               instala só para você, em ~/.local
# make install PREFIX=/usr DESTDIR=pacote    para empacotar
PREFIX ?= $(HOME)/.local
VERSION ?= $(shell git describe --tags --always --dirty 2>/dev/null | sed 's/^v//')
APP = io.github.cebpereira.Browmove
LIB = $(PREFIX)/lib/browmove
D = $(DESTDIR)

.PHONY: run test hooks install uninstall

run:
	python3 -m browmove

test:
	python3 -m unittest

hooks:
	git config core.hooksPath .githooks

install:
	rm -rf "$(D)$(LIB)/browmove"
	install -d "$(D)$(LIB)/browmove/ui" "$(D)$(PREFIX)/bin"
	install -m644 browmove/*.py "$(D)$(LIB)/browmove/"
	install -m644 browmove/ui/*.py browmove/ui/*.css "$(D)$(LIB)/browmove/ui/"
	printf '__version__ = "%s"\n' "$(or $(VERSION),dev)" > "$(D)$(LIB)/browmove/__init__.py"
	printf '#!/bin/sh\nPYTHONPATH="%s" exec python3 -P -m browmove "$$@"\n' "$(LIB)" > "$(D)$(PREFIX)/bin/browmove"
	chmod 755 "$(D)$(PREFIX)/bin/browmove"
	install -Dm644 data/$(APP).svg "$(D)$(PREFIX)/share/icons/hicolor/scalable/apps/$(APP).svg"
	install -d "$(D)$(PREFIX)/share/applications"
	sed 's|@BINDIR@|$(PREFIX)/bin|' data/$(APP).desktop.in > "$(D)$(PREFIX)/share/applications/$(APP).desktop"
	chmod 644 "$(D)$(LIB)/browmove/__init__.py" "$(D)$(PREFIX)/share/applications/$(APP).desktop"

uninstall:
	rm -rf "$(D)$(LIB)"
	rm -f "$(D)$(PREFIX)/bin/browmove" "$(D)$(PREFIX)/share/applications/$(APP).desktop"
	rm -f "$(D)$(PREFIX)/share/icons/hicolor/scalable/apps/$(APP).svg"
