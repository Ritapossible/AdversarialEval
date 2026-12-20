#!/usr/bin/env bash
# Print the keccak256 a package was registered under (no 0x), from <pkg>.manifest.json (Part 1
# export) or HASHES.txt next to the package (kit adapterbuild output, Part 2).
#   bash deploy/package_hash.sh evaluator/minicheck-ref/SECURITY_REVIEW.safetensors
set -euo pipefail
PKG=${1:?usage: package_hash.sh <package.safetensors>}
if [ -f "$PKG.manifest.json" ]; then
  python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['keccak256'].lower().removeprefix('0x'))" "$PKG.manifest.json"
elif [ -f "$(dirname "$PKG")/HASHES.txt" ]; then
  awk '$1=="keccak256"{h=tolower($2); sub(/^0x/,"",h); print h; f=1} END{exit !f}' "$(dirname "$PKG")/HASHES.txt"
else
  echo "no $PKG.manifest.json or HASHES.txt next to it" >&2; exit 1
fi
