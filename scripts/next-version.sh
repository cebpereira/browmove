#!/usr/bin/env bash
#
# Prints the version a release of <commit> (default HEAD) gets, as vX.Y.Z, from
# the Conventional Commits since the last vX.Y.Z tag (docs/releases.md):
#
#   type! or a "BREAKING CHANGE:" footer  major  (minor while the version is 0.x)
#   feat                                  minor
#   anything else                         patch
#
# A "Release-As: X.Y.Z" footer sets the version explicitly (v1.0.0 at launch);
# it must be greater than the last one. With no tag yet, the version is v0.1.0.
#
# Exit codes: 0 printed, 3 the commit is already tagged with a version, 1 error.

set -euo pipefail

target="${1:-HEAD}"
strict='^v[0-9]+\.[0-9]+\.[0-9]+$'

if ! git rev-parse --verify --quiet "$target^{commit}" > /dev/null; then
    echo "next-version: unknown commit $target" >&2
    exit 1
fi

tagged="$(git tag --points-at "$target" | grep -E "$strict" | head -1 || true)"
if [[ -n "$tagged" ]]; then
    echo "next-version: $target is already released as $tagged" >&2
    exit 3
fi

last="$(git tag --merged "$target" --sort=-v:refname | grep -E "$strict" | head -1 || true)"
if [[ -z "$last" ]]; then
    echo v0.1.0
    exit 0
fi

if [[ ! "$last" =~ ^v([0-9]+)\.([0-9]+)\.([0-9]+)$ ]]; then
    echo "next-version: last tag $last is not vX.Y.Z" >&2
    exit 1
fi
major="${BASH_REMATCH[1]}"
minor="${BASH_REMATCH[2]}"
patch="${BASH_REMATCH[3]}"

bump="patch"
release_as=""

while IFS= read -r -d '' message; do
    message="${message#$'\n'}"
    subject="${message%%$'\n'*}"

    if [[ "$subject" =~ ^[a-z]+(\([^\)]*\))?!: ]] || grep -qE '^BREAKING[ -]CHANGE:' <<< "$message"; then
        bump=major
    elif [[ "$bump" == patch && "$subject" =~ ^feat(\([^\)]*\))?: ]]; then
        bump=minor
    fi

    forced="$(sed -nE 's/^Release-As: v?([0-9]+\.[0-9]+\.[0-9]+)[[:space:]]*$/\1/p' <<< "$message" | tail -1)"
    if [[ -n "$forced" && -z "$release_as" ]]; then
        release_as="$forced"
    fi
done < <(git log --no-merges --format='%B%x00' "$last..$target")

if [[ -n "$release_as" ]]; then
    current="$major.$minor.$patch"
    highest="$(printf '%s\n%s\n' "$current" "$release_as" | sort -V | tail -1)"
    if [[ "$release_as" == "$current" || "$highest" != "$release_as" ]]; then
        echo "next-version: Release-As $release_as is not greater than $last" >&2
        exit 1
    fi
    echo "v$release_as"
    exit 0
fi

if [[ "$bump" == major && "$major" == 0 ]]; then
    bump=minor
fi

case "$bump" in
    major) echo "v$((major + 1)).0.0" ;;
    minor) echo "v$major.$((minor + 1)).0" ;;
    patch) echo "v$major.$minor.$((patch + 1))" ;;
esac
