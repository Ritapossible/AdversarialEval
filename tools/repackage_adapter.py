#!/usr/bin/env python3
"""Re-package an adapter under a new hash without touching its weights.

The registry refuses a package hash it has seen before (`duplicate wasm hash`), and a registration
cannot be edited. When a registration failed before the node ever scored it (for example its
executor was unreachable), the same adapter can only be registered again as a package with
different bytes. This tool makes that package honestly: it adds `x-*` extension keys to the
safetensors `__metadata__` (allowed by the kit's LoRA format, see kit
pkg/wasm/runtime/lora_adapter.go) that say what it supersedes and why, and copies every tensor
byte for byte. It then checks that the tensor data and every required metadata key are unchanged
and writes HASHES.txt (keccak256 for registration, sha256) next to the new package.

    python tools/repackage_adapter.py OLD.safetensors NEW_DIR --version 1.0.1 \
        --supersedes "registration 1277 ..."
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

from eth_utils import keccak


def read(path: Path) -> tuple[dict, bytes, bytes]:
    b = path.read_bytes()
    n = struct.unpack("<Q", b[:8])[0]
    return json.loads(b[8:8 + n]), b[8 + n:], b


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("package", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--version", required=True)
    ap.add_argument("--supersedes", required=True)
    a = ap.parse_args()

    header, data, old_bytes = read(a.package)
    meta = dict(header["__metadata__"])
    if any(k.startswith("x-") for k in meta):
        raise SystemExit("the package already has x- keys; re-package from the original")
    extra = {"x-package-version": a.version,
             "x-weights-sha256": hashlib.sha256(data).hexdigest(),
             "x-supersedes": a.supersedes,
             "x-note": "Same LoRA weights and reward head as the superseded package; only x- metadata differs."}
    new_header = {"__metadata__": {**meta, **extra}, **{k: v for k, v in header.items() if k != "__metadata__"}}
    raw = json.dumps(new_header, separators=(",", ":")).encode()
    raw += b" " * (-len(raw) % 8)                       # keep the data section 8-byte aligned
    new_bytes = struct.pack("<Q", len(raw)) + raw + data

    out = a.out_dir / a.package.name
    a.out_dir.mkdir(parents=True, exist_ok=True)
    out.write_bytes(new_bytes)

    h2, d2, _ = read(out)                              # re-read and check what we promised
    assert d2 == data, "tensor data changed"
    assert {k: v for k, v in h2.items() if k != "__metadata__"} == {k: v for k, v in header.items() if k != "__metadata__"}
    assert {k: v for k, v in h2["__metadata__"].items() if not k.startswith("x-")} == meta
    k_old, k_new = keccak(old_bytes).hex(), keccak(new_bytes).hex()
    assert k_old != k_new
    (a.out_dir / "HASHES.txt").write_text(
        f"keccak256 0x{k_new}  (public-constant: the registered adapter hash)\n"
        f"sha256 {hashlib.sha256(new_bytes).hexdigest()}\n"
        f"weights-sha256 {extra['x-weights-sha256']}  (identical to the superseded package's tensor data)\n"
        f"supersedes-keccak256 0x{k_old}  (public-constant: the superseded registration hash)\n")
    print(f"wrote {out} ({len(new_bytes)} bytes)\n  keccak256 0x{k_new}\n  superseded 0x{k_old}\n"
          f"  tensors identical: {len(data)} bytes, sha256 {extra['x-weights-sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
