#!/usr/bin/env bash
# Runs the whole pipeline on a sample project, without an API key.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cp -R "$here/cart/." "$work"
git -C "$work" init -q
git -C "$work" add -A
git -C "$work" -c user.name=demo -c user.email=demo@example.com commit -qm "Start"
cd "$here/.."
python -m factory.cli --repo "$work" --script examples/cart_script.json \
  --task "Add discounted(prices_cents, percent) to the cart. Half a cent rounds up."
