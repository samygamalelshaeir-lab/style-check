"""Check that the app's pure-Python scorer reproduces scikit-learn exactly.

Run after training (needs the joblib artifacts and scikit-learn installed):

    python tests/test_parity.py

It compares the decision value and the calibrated probability from
app/scorer.py against TfidfVectorizer + LinearSVC + the fitted sigmoid on 200
held-out articles per language. Anything above 1e-4 means the exported JSON and
the trained model disagree, which would make every number in the README wrong.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from joblib import load

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.scorer import Model  # noqa: E402

TOLERANCE = 1e-4


def check(lang: str) -> float:
    art = load(ROOT / "artifacts" / f"shipped_{lang}.joblib")
    vec, clf = art["vectorizer"], art["model"]
    a, b = art["calibration"]
    texts, idx = art["texts"], art["idx_test"]
    model = Model.load(ROOT / "models" / f"model_{lang}.json")

    sample = idx[:200]
    X = vec.transform([texts[i] for i in sample])
    decision_sk = clf.decision_function(X)
    p_sk = 1.0 / (1.0 + np.exp(-(a * decision_sk + b)))

    decision_py = np.array([model.score(texts[i])["decision"] for i in sample])
    p_py = np.array([model.score(texts[i])["p_real"] for i in sample])

    d_decision = float(np.max(np.abs(decision_sk - decision_py)))
    d_p = float(np.max(np.abs(p_sk - p_py)))
    print(f"{lang}: max |decision| diff {d_decision:.2e}, max |p| diff {d_p:.2e}")
    assert d_decision < TOLERANCE, f"{lang} decision mismatch {d_decision}"
    assert d_p < TOLERANCE, f"{lang} probability mismatch {d_p}"
    return d_p


if __name__ == "__main__":
    worst = max(check(lang) for lang in ("en", "ar"))
    print(f"OK: pure-Python scorer matches scikit-learn within {worst:.1e}")
