"""Build the input for tests/test_js_parity.js.

Takes real articles (never seen by the model's evaluation), runs them through the
Python scorer, and writes {text, p_py} rows. The node test then scores the same
text in the browser code and fails if the two disagree at all.

    python tests/make_js_parity_input.py --data-dir data --out /tmp/parity_input.json
    node tests/test_js_parity.js
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from app import preprocess  # noqa: E402
from app.scorer import Model  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out", default="/tmp/parity_input.json")
    ap.add_argument("--per-class", type=int, default=100)
    args = ap.parse_args()

    data = Path(args.data_dir)
    rows = []
    en = Model.load(ROOT / "models" / "model_en.json")
    ar = Model.load(ROOT / "models" / "model_ar.json")

    for name, label in (("True.csv", 1), ("Fake.csv", 0)):
        path = data / name
        if not path.exists():
            continue
        df = pd.read_csv(path).sample(min(args.per_class, 200), random_state=7)
        for text in df["text"].astype(str):
            rows.append({"lang": "en", "text": text,
                         "p_py": en.score(preprocess.prepare(text, strip_cues=True))["p_real"]})

    raw = data / "matsda2sh.json"
    if raw.exists():
        items = []
        for item in json.loads(raw.read_text(encoding="utf-8")):
            items += (item.get("fakes") or [])[:1] + (item.get("trues") or [])[:1]
        random.Random(7).shuffle(items)
        for text in items[: 2 * args.per_class]:
            rows.append({"lang": "ar", "text": str(text),
                         "p_py": ar.score(preprocess.prepare_arabic(str(text)))["p_real"]})

    Path(args.out).write_text(json.dumps(rows, ensure_ascii=False))
    print(f"wrote {len(rows)} rows to {args.out}")


if __name__ == "__main__":
    main()
