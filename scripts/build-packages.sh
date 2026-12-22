#!/usr/bin/env bash
#
# Monta o .deb, o .rpm e o código-fonte de uma versão em dist/. Precisa do nfpm.
# Uso: scripts/build-packages.sh 0.1.0

set -euo pipefail

version="${1:?informe a versão, como 0.1.0}"
cd "$(dirname "$0")/.."
rm -rf dist
mkdir -p dist
make -s install PREFIX=/usr DESTDIR=dist/root VERSION="$version"
export VERSION="$version"
nfpm package --config packaging/nfpm.yaml --packager deb --target dist/
nfpm package --config packaging/nfpm.yaml --packager rpm --target dist/
git archive --format=tar.gz --prefix="browmove-$version/" -o "dist/browmove-$version.tar.gz" HEAD
rm -rf dist/root
ls dist
