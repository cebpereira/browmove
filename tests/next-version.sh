#!/usr/bin/env bash
# Testa scripts/next-version.sh em um repositório descartável.
set -euo pipefail
script="$(cd "$(dirname "$0")/.." && pwd)/scripts/next-version.sh"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cd "$work"
export GIT_CONFIG_GLOBAL=/dev/null
git init -q
git config user.name test
git config user.email test@example.com
commit() { git commit -q --allow-empty -m "$@"; }
expect() {
    local got
    got="$("$script")"
    [[ "$got" == "$1" ]] || { echo "esperado $1, veio $got" >&2; exit 1; }
}
commit "chore: start"; expect v0.1.0
git tag v0.1.0
status=0; "$script" 2> /dev/null || status=$?; [[ "$status" == 3 ]]
commit "fix(ui): a"; expect v0.1.1
commit "feat(ui): b"; expect v0.2.0
commit "feat(core)!: c"; expect v0.2.0
commit "chore: d" -m "Release-As: 1.0.0"; expect v1.0.0
git tag v1.0.0
commit "feat(core)!: e"; expect v2.0.0
echo "next-version: ok"
