#!/usr/bin/env bash
# Generate the stable editor inventory from the locked runtime dependencies.
set -euo pipefail

out=${1:-dist}
manifest=editors/vscode/package.json
version=$(jq -er .version "$manifest")
name=$(jq -er .name "$manifest")
archive="$out/$name-$version.vsix"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# npm requires a versioned root. Keep the build manifest version-independent.
mkdir "$tmp/$name"
jq --arg name "$name" --arg version "$version" \
  '.name = $name | .version = $version' tools/client/package.json > "$tmp/$name/package.json"
jq --arg name "$name" --arg version "$version" \
  '(.name, .packages[""].name) = $name | (.version, .packages[""].version) = $version' \
  tools/client/package-lock.json > "$tmp/$name/package-lock.json"
(cd "$tmp/$name" && npm sbom --package-lock-only --omit=dev --sbom-format=cyclonedx) > "$tmp/editor.json"

# Check the actual package, including its bundled code and license inventory.
unzip -p "$archive" extension/package.json | cmp - "$manifest"
unzip -p "$archive" extension/extension.js | cmp - editors/vscode/extension.js
unzip -p "$archive" extension/THIRD_PARTY.md |
  sed -n 's/^## `\([^`]*\)` \([^ ]*\)$/\1@\2/p' | LC_ALL=C sort > "$tmp/notices"
jq -er '.components[] | "\(.name)@\(.version)"' "$tmp/editor.json" |
  LC_ALL=C sort | diff -u "$tmp/notices" -

# The extension itself is not an npm package.
jq -e --arg name "$name" --arg version "$version" '
  select(.bomFormat == "CycloneDX" and .metadata.component.name == $name
    and .metadata.component.version == $version) |
  .metadata.component.type = "application" |
  del(.metadata.component.purl, .metadata.component.properties)
' "$tmp/editor.json" > "$tmp/verified.json"
cp "$tmp/verified.json" "$out/editor-sbom.json"
