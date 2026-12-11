"""Pure-Python scorer for the exported models.

No numpy, no scikit-learn, nothing to install. This is the code that runs inside
the exe, so it has to reproduce scikit-learn's TF-IDF exactly: character
word-boundary n-grams, sublinear term frequency, idf weighting, L2 norm. The
parity test in tests/test_parity.py checks it against scikit-learn to 1e-4.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

_WHITESPACE = re.compile(r"\s\s+")


def _char_wb_ngrams(text: str, min_n: int, max_n: int) -> list[str]:
    """scikit-learn's analyzer='char_wb', reimplemented."""
    text = _WHITESPACE.sub(" ", text)
    out = []
    for word in text.split():
        word = " " + word + " "
        w_len = len(word)
        for n in range(min_n, max_n + 1):
            offset = 0
            out.append(word[offset:offset + n])
            while offset + n < w_len:
                offset += 1
                out.append(word[offset:offset + n])
            if offset == 0:  # a word shorter than n contributes once
                break
    return out


class Model:
    """One language model: vocabulary, idf, coefficients, calibration."""

    def __init__(self, data: dict):
        self.lang = data["lang"]
        feats = data["features"]
        self.min_n, self.max_n = feats["ngram_range"]
        self.sublinear = bool(feats.get("sublinear_tf"))
        self.vocab: dict[str, int] = data["vocab"]
        self.idf: list[float] = data["idf"]
        self.coef: list[float] = data["coef"]
        self.intercept: float = data["intercept"]
        self.cal_a: float = data["calibration"]["a"]
        self.cal_b: float = data["calibration"]["b"]
        self.metrics: dict = data.get("metrics", {})

    @classmethod
    def load(cls, path: str | Path) -> "Model":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def vector(self, text: str) -> dict[int, float]:
        counts: dict[int, int] = {}
        for gram in _char_wb_ngrams(text.lower(), self.min_n, self.max_n):
            idx = self.vocab.get(gram)
            if idx is not None:
                counts[idx] = counts.get(idx, 0) + 1
        if not counts:
            return {}
        vec = {}
        for idx, count in counts.items():
            tf = 1.0 + math.log(count) if self.sublinear else float(count)
            vec[idx] = tf * self.idf[idx]
        norm = math.sqrt(sum(v * v for v in vec.values()))
        if norm == 0:
            return {}
        return {k: v / norm for k, v in vec.items()}

    def score(self, text: str) -> dict:
        vec = self.vector(text)
        decision = self.intercept + sum(self.coef[i] * w for i, w in vec.items())
        p_real = 1.0 / (1.0 + math.exp(-(self.cal_a * decision + self.cal_b)))
        p_real = min(max(p_real, 0.0), 1.0)
        contrib = sorted(((self.coef[i] * w, i) for i, w in vec.items()), reverse=True)
        rev = {v: k for k, v in self.vocab.items()}
        return {
            "p_real": p_real,
            "p_fake": 1.0 - p_real,
            "decision": decision,
            "toward_real": [(rev[i], c) for c, i in contrib[:8] if c > 0],
            "toward_fake": [(rev[i], -c) for c, i in contrib[::-1][:8] if c < 0],
        }
