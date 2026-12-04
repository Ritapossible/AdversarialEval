#!/usr/bin/env python3
"""Build the visual-inspection set from Amazon's VisA dataset (CC BY 4.0) for use case #27.

    python integrations/inspection/build_set.py --tar VisA_20220922.tar

Per category: 12 defective and 12 good units from VisA's own test split (seeded), and one good unit
from its training split as the reference. Images are resized to at most 768 px for the models; the
labels are VisA's own. Writes integrations/inspection/data/.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import random
import tarfile
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent / "data"
SEED = 27
CATEGORIES = {
    "pcb1": "An assembled circuit board. Every component must be present and seated; no melted or burnt material, "
            "no scratches across the board or traces, no bent or displaced parts.",
    "capsules": "A batch of soft capsules. Each capsule must be whole and evenly shaped; no bubbles, cracks, dents, "
                "leaks, spots or deformation.",
    "cashew": "A single cashew nut, not stuck to another. It must be whole; no holes, scratches, broken corners or edges, spots of another "
              "colour, burnt areas or stuck-on matter.",
    "candle": "A set of tea-light candles in their tins, each with one normal wick and an even wax surface. No damaged packaging, no extra wax, no spots of another colour, no wax melted "
              "out of the tin, no foreign particles, no missing chunks of wax.",
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tar", type=Path, required=True)
    a = ap.parse_args()
    rng = random.Random(SEED)
    tf = tarfile.open(a.tar)
    split = list(csv.DictReader(io.TextIOWrapper(tf.extractfile("split_csv/1cls.csv"))))
    items = []
    (OUT / "images").mkdir(parents=True, exist_ok=True)
    for cat, spec in CATEGORIES.items():
        anno = {r["image"]: r["label"] for r in csv.DictReader(io.TextIOWrapper(tf.extractfile(f"{cat}/image_anno.csv")))}
        rows = [r for r in split if r["object"] == cat]
        ref = sorted(r["image"] for r in rows if r["split"] == "train" and r["label"] == "normal")[0]
        test_bad = sorted(r["image"] for r in rows if r["split"] == "test" and r["label"] == "anomaly")
        test_good = sorted(r["image"] for r in rows if r["split"] == "test" and r["label"] == "normal")
        chosen = [("reference", ref)] + [("defective", x) for x in rng.sample(test_bad, 12)] + \
                 [("good", x) for x in rng.sample(test_good, 12)]
        for role, src in chosen:
            im = Image.open(tf.extractfile(src)).convert("RGB")
            im.thumbnail((768, 768))
            name = f"{cat}-{role[0]}-{Path(src).stem}.jpg"
            im.save(OUT / "images" / name, "JPEG", quality=90)
            items.append({"category": cat, "role": role, "image": f"images/{name}", "visa_path": src,
                          "visa_label": anno.get(src), "key": {"defective": "REJECT", "good": "PASS"}.get(role)})
    rng.shuffle(items)
    OUT.joinpath("set.json").write_text(json.dumps({"source": "Amazon VisA (VisA_20220922.tar), CC BY 4.0",
                                                    "seed": SEED, "specs": CATEGORIES, "items": items}, indent=1) + "\n")
    tf.extractfile("LICENSE-DATASET")
    OUT.joinpath("LICENSE-VisA.txt").write_bytes(tf.extractfile("LICENSE-DATASET").read())
    print(len(items), "images;", sum(i["role"] == "defective" for i in items), "defective,",
          sum(i["role"] == "good" for i in items), "good,", sum(i["role"] == "reference" for i in items), "references")


if __name__ == "__main__":
    main()
