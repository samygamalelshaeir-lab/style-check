"""Build the combined Arabic training set and evaluate it honestly.

Arabic has no large article-level fake/real dataset with a usable licence. What
exists is fact-checking data, and each fact-checking desk writes in its own
house style, so a model trained on one desk scores 99% in-dataset and then has
no idea what to do with a claim written by another desk. Measured, not guessed:
the Matsda2sh-trained model called 67.7% of AraFacts' false claims "fake" and
64.1% of its true claims "fake" as well.

So the Arabic model is trained on several desks at once, and the number that
gets published is leave-one-source-out: train without a desk, test on that desk.

    python training/build_arabic.py --data-dir data --out data/arabic_combined.csv
    python training/build_arabic.py --loso --data-dir data
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd

LABEL_FAKE, LABEL_REAL = 0, 1

# AraFacts labels -> binary. "Partly-false" and "Sarcasm" are dropped from
# training: one is not clearly fake or clearly real, and mixing it in would put
# noise into the exact number this project is trying to keep clean. They are
# still scored in evaluation, as their own bucket.
ARAFACTS_MAP = {"False": LABEL_FAKE, "True": LABEL_REAL}


def _fix_mojibake(s: str) -> str:
    """AraFacts on HuggingFace stores UTF-8 bytes decoded as latin-1."""
    try:
        return s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def load_matsda2sh(path: Path) -> pd.DataFrame:
    raw = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for item in raw:
        for label, key in ((LABEL_FAKE, "fakes"), (LABEL_REAL, "trues")):
            for text in item.get(key) or []:
                text = re.sub(r"\s+", " ", str(text)).strip()
                if text:
                    rows.append({"text": text, "label": label, "source": "matsda2sh",
                                 "label_raw": key[:-1]})
    return pd.DataFrame(rows)


def load_arafacts(path: Path) -> pd.DataFrame:
    d = pd.read_parquet(path)
    d["claim"] = d["claim"].astype(str).map(_fix_mojibake)
    d["text"] = d["claim"].map(lambda s: re.sub(r"\s+", " ", s).strip())
    d["label"] = d["normalized_label"].map(ARAFACTS_MAP)
    d["source"] = d["source"].astype(str).str.lower().str.replace(" ", "-")
    d["label_raw"] = d["normalized_label"]
    d = d[d["text"] != ""]
    return d[["text", "label", "source", "label_raw"]]


def build(data_dir: Path) -> pd.DataFrame:
    mats = load_matsda2sh(data_dir / "matsda2sh.json")
    ara = load_arafacts(data_dir / "arafacts.parquet")
    df = pd.concat([mats, ara], ignore_index=True)
    df = df.drop_duplicates(subset=["text"]).reset_index(drop=True)
    return df


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out", default="data/arabic_combined.csv")
    ap.add_argument("--loso", action="store_true")
    args = ap.parse_args()

    df = build(Path(args.data_dir))
    if not args.loso:
        df.to_csv(args.out, index=False)
        print(df.groupby(["source", "label"]).size())
        print(f"total {len(df)} rows -> {args.out}")
        return

    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.svm import LinearSVC
    from sklearn.metrics import f1_score, accuracy_score
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from app.preprocess import prepare_arabic

    trainable = df[df["label"].notna()].reset_index(drop=True)
    trainable["prepared"] = trainable["text"].map(prepare_arabic)
    trainable = trainable[trainable["prepared"].str.split().map(len) >= 3]

    results = {}
    for source in sorted(trainable["source"].unique()):
        test = trainable["source"] == source
        if test.sum() < 50 or (~test).sum() < 200:
            print(f"skip {source}: {int(test.sum())} rows")
            continue
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), max_features=10000,
                              min_df=2, sublinear_tf=True)
        Xtr = vec.fit_transform(trainable.loc[~test, "prepared"])
        Xte = vec.transform(trainable.loc[test, "prepared"])
        clf = LinearSVC(C=1.0, max_iter=5000, random_state=42,
                        class_weight="balanced").fit(Xtr, trainable.loc[~test, "label"])
        pred = clf.predict(Xte)
        yte = trainable.loc[test, "label"]
        r = {
            "n_test": int(test.sum()),
            "f1_macro": round(float(f1_score(yte, pred, average="macro")), 4),
            "accuracy": round(float(accuracy_score(yte, pred)), 4),
            "called_fake_rate": round(float((pred == 0).mean()), 3),
            "actual_fake_rate": round(float((yte == 0).mean()), 3),
        }
        results[source] = r
        print(source, json.dumps(r), flush=True)

    Path("artifacts/arabic_loso.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
