#!/usr/bin/env bash
#
# Prepara a pasta do pacote do AUR a partir do código-fonte de uma versão.
# Uso: scripts/aur-package.sh 0.1.0 browmove-0.1.0.tar.gz pasta

set -euo pipefail

version="${1:?informe a versão}"
tarball="${2:?informe o código-fonte}"
target="${3:?informe a pasta de destino}"
sum="$(sha256sum "$tarball" | cut -d' ' -f1)"
mkdir -p "$target"
sed -e "s/^pkgver=.*/pkgver=$version/" -e "s/^sha256sums=.*/sha256sums=('$sum')/" \
    "$(dirname "$0")/../packaging/aur/PKGBUILD" > "$target/PKGBUILD"
