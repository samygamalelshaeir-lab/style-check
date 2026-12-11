"""Train the model that ships inside the app, and export it as plain JSON.

The app must not need scikit-learn at runtime: a 240 MB exe that takes half a
minute to start is not something you hand to a friend. So this script trains
with scikit-learn, then writes everything the app needs (vocabulary, idf,
coefficients, calibration) into one JSON file that a 60-line pure-Python scorer
can read. `tests/test_parity.py` checks the two agree.

    python training/train_shipped.py --lang en --data-dir data --out models/model_en.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from joblib import dump
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import brier_score_loss
from sklearn.model_selection import train_test_split
from sklearn.svm import LinearSVC

sys.path.insert(0, str(Path(__file__).resolve().parent))
import train_multilingual as M  # noqa: E402

SEED = 42


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", required=True, choices=["en", "ar"])
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-train-rows", type=int, default=25000)
    ap.add_argument("--vocab-sample", type=int, default=8000)
    ap.add_argument("--ngram-max", type=int, default=4)
    ap.add_argument("--features", type=int, default=10000)
    ap.add_argument("--artifact-dir", default="artifacts")
    args = ap.parse_args()

    t0 = time.time()
    df = M.LOADERS[args.lang](Path(args.data_dir))
    texts = M.prepare_corpus(df["text"].tolist(), args.lang)
    y = df["label"].to_numpy()
    keep = np.array([bool(t.strip()) for t in texts])
    texts = [t for t, k in zip(texts, keep) if k]
    y = y[keep]

    idx_train, idx_test = train_test_split(np.arange(len(texts)), test_size=0.2,
                                           random_state=SEED, stratify=y)
    if len(idx_train) > args.max_train_rows:
        idx_train = np.random.RandomState(SEED).permutation(idx_train)[: args.max_train_rows]
    print(f"[{args.lang}] rows={len(texts)} train={len(idx_train)} test={len(idx_test)}", flush=True)

    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, args.ngram_max),
                          max_features=args.features, min_df=2, sublinear_tf=True)
    vec.fit([texts[i] for i in idx_train[: args.vocab_sample]])
    Xtr = M.transform_chunked(vec, [texts[i] for i in idx_train])
    Xte = M.transform_chunked(vec, [texts[i] for i in idx_test])
    ytr, yte = y[idx_train], y[idx_test]
    print(f"[{args.lang}] matrix {Xtr.shape} ({time.time() - t0:.0f}s)", flush=True)

    # Calibration slice: the last 10% of the training rows is not used to fit
    # the classifier, only to fit the sigmoid that turns its margin into a
    # probability.
    n_cal = max(400, int(0.1 * len(idx_train)))
    fit_rows = slice(n_cal, None)
    cal_rows = slice(0, n_cal)

    clf = LinearSVC(C=1.0, max_iter=5000, random_state=SEED)
    clf.fit(Xtr[fit_rows], ytr[fit_rows])
    a, b = M.platt_fit(clf.decision_function(Xtr[cal_rows]), ytr[cal_rows])

    dec = clf.decision_function(Xte)
    p_real = 1.0 / (1.0 + np.exp(-(a * dec + b)))
    metrics = M.evaluate(yte, clf.predict(Xte), p_real)
    metrics["brier"] = round(float(brier_score_loss(yte, p_real)), 4)
    metrics["ece"] = M.expected_calibration_error(yte, p_real)
    metrics["reliability"] = M.reliability_table(yte, p_real)
    metrics["train_rows"] = int(len(idx_train))
    metrics["calibration_rows"] = int(n_cal)
    print(f"[{args.lang}] f1_macro={metrics['f1_macro']} acc={metrics['accuracy']} "
          f"brier={metrics['brier']} ece={metrics['ece']}", flush=True)

    names = np.array(vec.get_feature_names_out())
    coef = clf.coef_.ravel()
    order = np.argsort(coef)

    model = {
        "format": 1,
        "lang": args.lang,
        "created": time.strftime("%Y-%m-%d"),
        "features": {"analyzer": "char_wb", "ngram_range": [2, args.ngram_max],
                     "sublinear_tf": True, "max_features": args.features},
        "vocab": {str(n): int(i) for i, n in enumerate(names)},
        "idf": [round(float(v), 6) for v in vec.idf_],
        "coef": [round(float(v), 6) for v in coef],
        "intercept": round(float(clf.intercept_[0]), 6),
        "calibration": {"a": round(float(a), 6), "b": round(float(b), 6)},
        "labels": {"0": "fake", "1": "real"},
        "metrics": {k: v for k, v in metrics.items()},
        "top_features": {
            "toward_fake": [str(n) for n in names[order[:12]]],
            "toward_real": [str(n) for n in names[order[::-1][:12]]],
        },
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(model, ensure_ascii=False))
    print(f"[{args.lang}] wrote {out} ({out.stat().st_size / 1e6:.1f} MB) in {time.time() - t0:.0f}s", flush=True)

    art = Path(args.artifact_dir)
    art.mkdir(exist_ok=True)
    dump({"vectorizer": vec, "model": clf, "calibration": (a, b), "idx_test": idx_test,
          "y": y, "texts": texts}, art / f"shipped_{args.lang}.joblib")
    (art / f"shipped_{args.lang}_metrics.json").write_text(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
