#!/usr/bin/env bash
#
# Prints the notes of the release of <commit> (default HEAD) as Markdown, in
# pt-BR (docs/releases.md): one line per pull request merged since the last
# vX.Y.Z tag, named by the issue it closes, grouped by the pull request's
# Conventional Commits type. The release pull request itself (develop → main)
# is left out.
#
# Usage: scripts/release-notes.sh [commit] [version]
#
# Reads pull requests and issues through `gh api`: GH_TOKEN in Actions, the
# local gh login otherwise.

set -euo pipefail

target="${1:-HEAD}"
version="${2:-}"
strict='^v[0-9]+\.[0-9]+\.[0-9]+$'

repo="${GITHUB_REPOSITORY:-}"
if [[ -z "$repo" ]]; then
    repo="$(git remote get-url origin | sed -E 's#^(git@github\.com:|https://github\.com/)##; s#\.git$##')"
fi

last="$(git tag --merged "$target" --sort=-v:refname | grep -E "$strict" \
    | while read -r tag; do
        [[ "$(git rev-list -n 1 "$tag")" == "$(git rev-parse "$target^{commit}")" ]] || echo "$tag"
    done | head -1 || true)"
range="${last:+$last..}$target"

breaking=()
features=()
fixes=()
other=()
declare -A seen=()

numbers="$(git log --merges --format=%s "$range" | sed -nE 's/^Merge pull request #([0-9]+) from .*/\1/p' | sort -n)"

for number in $numbers; do
    pull="$(gh api "repos/$repo/pulls/$number" \
        --jq '[.title, .head.ref, .base.ref, (.body // "" | gsub("\r"; "") | @base64)] | join("\t")')"
    IFS=$'\t' read -r title head base body <<< "$pull"
    body="$(base64 -d <<< "$body")"

    if [[ "$base" == main && "$head" == develop ]]; then
        continue
    fi

    lines=()
    for issue in $(grep -oiE '\b(close[sd]?|fix(e[sd])?|resolve[sd]?) #[0-9]+' <<< "$body" | grep -oE '[0-9]+' || true); do
        [[ -n "${seen[$issue]:-}" ]] && continue
        seen[$issue]=1
        lines+=("- $(gh api "repos/$repo/issues/$issue" --jq .title) (#$issue)")
    done
    if [[ ${#lines[@]} -eq 0 ]]; then
        lines+=("- $title (#$number)")
    fi

    if [[ "$title" =~ ^[a-z]+(\([^\)]*\))?!: ]]; then
        breaking+=("${lines[@]}")
    elif [[ "$title" =~ ^feat(\([^\)]*\))?: ]]; then
        features+=("${lines[@]}")
    elif [[ "$title" =~ ^fix(\([^\)]*\))?: ]]; then
        fixes+=("${lines[@]}")
    else
        other+=("${lines[@]}")
    fi
done

section() {
    local heading="$1"
    shift
    [[ $# -eq 0 ]] && return
    printf '## %s\n\n' "$heading"
    printf '%s\n' "$@"
    printf '\n'
}

section "Quebras de compatibilidade" ${breaking[@]+"${breaking[@]}"}
section "Funcionalidades" ${features[@]+"${features[@]}"}
section "Correções" ${fixes[@]+"${fixes[@]}"}
section "Outras mudanças" ${other[@]+"${other[@]}"}

if [[ -z "$numbers" ]]; then
    printf 'Nenhum pull request neste release.\n\n'
fi

if [[ -n "$last" && -n "$version" ]]; then
    printf '**Comparação:** https://github.com/%s/compare/%s...%s\n' "$repo" "$last" "$version"
fi
