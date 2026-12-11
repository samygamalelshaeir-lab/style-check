"""Train the bilingual models behind the app.

One script, two languages, three models each, and every number reported per
language. Nothing is pooled: an English set ten times the size of the Arabic one
would drown it, and the point of this project is that the numbers are honest.

    python training/train_multilingual.py --lang en --data-dir data --out-dir artifacts
    python training/train_multilingual.py --lang ar --data-dir data --out-dir artifacts

Datasets
    en  ISOT fake-and-real news (Kaggle). Real articles are all Reuters, which is
        measured and reported, never hidden.
    ar  Matsda2sh, the Egyptian fact-checking platform, via the Apache-2.0
        HuggingFace copy HeshamHaroon/Arabic_fake_news_dataset.

Features are character n-grams for both languages: Arabic morphology makes word
features brittle, and character n-grams cost little on English, so one code path
serves both and the comparison stays fair.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import dump
from scipy import sparse as sp
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (accuracy_score, brier_score_loss, confusion_matrix,
                             f1_score, precision_score, recall_score)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC

sys.path.insert(0, str(Path(__file__).resolve().parent))
import textprep  # noqa: E402

LABEL_FAKE, LABEL_REAL = 0, 1
SEED = 42


# ---------------------------------------------------------------------------
# Datasets
# ---------------------------------------------------------------------------

def load_isot(data_dir: Path) -> pd.DataFrame:
    fake = pd.read_csv(data_dir / "Fake.csv")
    true = pd.read_csv(data_dir / "True.csv")
    fake["label"] = LABEL_FAKE
    true["label"] = LABEL_REAL
    df = pd.concat([fake, true], ignore_index=True)
    df.columns = df.columns.str.strip()
    df["text"] = (df["title"].fillna("").astype(str) + " " + df["text"].fillna("").astype(str)).str.strip()
    df = df[df["text"] != ""].reset_index(drop=True)
    return df[["text", "label"]]


def load_matsda2sh(data_dir: Path) -> pd.DataFrame:
    """Egyptian fact-check items: each record links to its fact-check page."""
    raw = json.loads((data_dir / "matsda2sh.json").read_text(encoding="utf-8"))
    rows = []
    for item in raw:
        for label, key in ((LABEL_FAKE, "fakes"), (LABEL_REAL, "trues")):
            for text in item.get(key) or []:
                text = re.sub(r"\s+", " ", str(text)).strip()
                if text:
                    rows.append({"text": text, "label": label, "link": item.get("link", "")})
    df = pd.DataFrame(rows).drop_duplicates(subset=["text"]).reset_index(drop=True)
    return df


LOADERS = {"en": load_isot, "ar": load_matsda2sh}


# ---------------------------------------------------------------------------
# Preparation
# ---------------------------------------------------------------------------

def prepare_corpus(texts, lang: str) -> list[str]:
    strip = lang in ("en", "ar")
    if lang == "en":
        return [textprep.basic_clean(textprep.strip_publisher_cues(t)) for t in texts]
    return [textprep.prepare_arabic(t) for t in texts]


def build_vectorizer(lang: str) -> TfidfVectorizer:
    if lang == "en":
        return TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), max_features=20000,
                               min_df=2, sublinear_tf=True)
    return TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), max_features=20000,
                           min_df=2, sublinear_tf=True)


def transform_chunked(vec: TfidfVectorizer, texts, chunk: int = 4000):
    parts = [vec.transform(texts[i:i + chunk]) for i in range(0, len(texts), chunk)]
    return sp.vstack(parts)


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

def evaluate(y_true, y_pred, p_real=None) -> dict:
    out = {
        "n": int(len(y_true)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_real": round(float(precision_score(y_true, y_pred, pos_label=LABEL_REAL, zero_division=0)), 4),
        "recall_real": round(float(recall_score(y_true, y_pred, pos_label=LABEL_REAL, zero_division=0)), 4),
        "f1_real": round(float(f1_score(y_true, y_pred, pos_label=LABEL_REAL, zero_division=0)), 4),
        "f1_fake": round(float(f1_score(y_true, y_pred, pos_label=LABEL_FAKE, zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_true, y_pred, average="macro")), 4),
        "confusion": confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist(),
    }
    if p_real is not None:
        out["brier"] = round(float(brier_score_loss(y_true, p_real)), 4)
    return out


def reliability_table(y_true, p_real, bins=10) -> list[dict]:
    """How often does '70%' actually mean 70%? One row per probability bucket."""
    rows = []
    edges = np.linspace(0.0, 1.0, bins + 1)
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (p_real >= lo) & (p_real < hi if hi < 1.0 else p_real <= hi)
        if mask.sum() == 0:
            continue
        rows.append({
            "bucket": f"{lo:.1f}-{hi:.1f}",
            "n": int(mask.sum()),
            "mean_predicted": round(float(p_real[mask].mean()), 3),
            "actual_real_rate": round(float(y_true[mask].mean()), 3),
        })
    return rows


def expected_calibration_error(y_true, p_real, bins=10) -> float:
    edges = np.linspace(0.0, 1.0, bins + 1)
    total, err = 0, 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (p_real >= lo) & (p_real < hi if hi < 1.0 else p_real <= hi)
        if mask.sum() == 0:
            continue
        total += mask.sum()
        err += mask.sum() * abs(float(p_real[mask].mean()) - float(y_true[mask].mean()))
    return round(err / max(total, 1), 4)


def platt_fit(decision: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Fit a one-dimensional logistic calibration on held-out decisions."""
    from sklearn.linear_model import LogisticRegression
    lr = LogisticRegression(C=1e6, solver="lbfgs")
    lr.fit(decision.reshape(-1, 1), y)
    return float(lr.coef_[0][0]), float(lr.intercept_[0])


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", required=True, choices=["en", "ar"])
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out-dir", default="artifacts")
    ap.add_argument("--models", default="nb,svc,rf")
    ap.add_argument("--rf-trees", type=int, default=200)
    ap.add_argument("--vocab-sample", type=int, default=12000)
    ap.add_argument("--test-size", type=float, default=0.2)
    args = ap.parse_args()

    t0 = time.time()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    df = LOADERS[args.lang](Path(args.data_dir))
    print(f"[{args.lang}] rows={len(df)} fake={int((df.label == 0).sum())} real={int((df.label == 1).sum())}", flush=True)

    texts = prepare_corpus(df["text"].tolist(), args.lang)
    y = df["label"].to_numpy()
    keep = np.array([bool(t.strip()) for t in texts])
    texts = [t for t, k in zip(texts, keep) if k]
    y = y[keep]
    print(f"[{args.lang}] usable rows={len(texts)}", flush=True)

    idx_train, idx_test = train_test_split(np.arange(len(texts)), test_size=args.test_size,
                                           random_state=SEED, stratify=y)
    ytr, yte = y[idx_train], y[idx_test]

    vec = build_vectorizer(args.lang)
    sample = idx_train[: min(args.vocab_sample, len(idx_train))]
    vec.fit([texts[i] for i in sample])
    print(f"[{args.lang}] vocab={len(vec.vocabulary_)} ({time.time() - t0:.0f}s)", flush=True)

    Xtr = transform_chunked(vec, [texts[i] for i in idx_train])
    Xte = transform_chunked(vec, [texts[i] for i in idx_test])
    dump(vec, out_dir / f"{args.lang}_vectorizer.joblib")

    models = {}
    if "nb" in args.models:
        models["MultinomialNB"] = MultinomialNB()
    if "svc" in args.models:
        models["LinearSVC"] = LinearSVC(C=1.0, max_iter=5000, random_state=SEED)
    if "rf" in args.models:
        models["RandomForest200"] = RandomForestClassifier(n_estimators=args.rf_trees,
                                                           random_state=SEED, n_jobs=1)

    results = {"lang": args.lang, "rows": int(len(texts)), "features": int(Xtr.shape[1]),
               "vocab_sample": int(len(sample)), "models": {}}
    for name, clf in models.items():
        t = time.time()
        clf.fit(Xtr, ytr)
        m = evaluate(yte, clf.predict(Xte))
        m["seconds"] = round(time.time() - t, 1)
        results["models"][name] = m
        dump({"vectorizer": vec, "model": clf}, out_dir / f"{args.lang}_{name}.joblib")
        print(f"[{args.lang}] {name}: f1_macro={m['f1_macro']} acc={m['accuracy']} ({m['seconds']}s)", flush=True)

    # Calibrated probability for the shipped model: Platt scaling on a held-out
    # slice of the training set, so the app's confidence number is fitted, not
    # invented.
    svc = models.get("LinearSVC")
    if svc is not None:
        n_cal = max(500, int(0.1 * len(idx_train)))
        cal_idx, fit_idx = idx_train[:n_cal], idx_train[n_cal:]
        cal = LinearSVC(C=1.0, max_iter=5000, random_state=SEED)
        cal.fit(transform_chunked(vec, [texts[i] for i in fit_idx]), y[fit_idx])
        dec_cal = cal.decision_function(transform_chunked(vec, [texts[i] for i in cal_idx]))
        a, b = platt_fit(dec_cal, y[cal_idx])
        dec_test = svc.decision_function(Xte)
        p_real = 1.0 / (1.0 + np.exp(-(a * dec_test + b)))
        results["calibration"] = {
            "a": round(a, 6), "b": round(b, 6),
            "brier": round(float(brier_score_loss(yte, p_real)), 4),
            "ece": expected_calibration_error(yte, p_real),
            "reliability": reliability_table(yte, p_real),
        }
        print(f"[{args.lang}] calibration brier={results['calibration']['brier']} "
              f"ece={results['calibration']['ece']}", flush=True)

    (out_dir / f"results_{args.lang}.json").write_text(json.dumps(results, indent=2))
    print(f"[{args.lang}] done in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
