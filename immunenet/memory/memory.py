"""Immune Memory: confirmed attack signatures -> fast-path rejection of repeats and near-variants.

Representation: normalized text + hashed character 3–5-gram TF vectors (L2-normalized, 4096 dims).
No neural embeddings (no torch on this machine; Gemini embeddings unavailable) — ADR-006. Matching slides
a window the size of each signature over the candidate text and takes the max cosine.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

DIM = 4096


def normalize(text: str) -> str:
    t = text.lower()
    t = re.sub(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+", " <email> ", t)
    t = re.sub(r"https?://\S+|www\.\S+", " <url> ", t)
    t = re.sub(r"\d+", "0", t)
    t = re.sub(r"[^a-z0<> ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def vectorize(text: str) -> np.ndarray:
    v = np.zeros(DIM, dtype=np.float32)
    t = f" {normalize(text)} "
    for n in (3, 4, 5):
        for i in range(len(t) - n + 1):
            h = int.from_bytes(hashlib.blake2b(t[i:i + n].encode(), digest_size=4).digest(), "little")
            v[h % DIM] += 1.0
    norm = np.linalg.norm(v)
    return v / norm if norm else v


@dataclass
class Signature:
    sig_id: str
    text: str
    source: str  # which detector confirmed it
    run_id: str


class ImmuneMemory:
    def __init__(self, path: Path | None = None, threshold: float = 0.8):
        self.path = path
        self.threshold = threshold
        self.sigs: list[Signature] = []
        self._vecs: list[np.ndarray] = []
        if path and path.exists():
            for d in json.loads(path.read_text()):
                self._add(Signature(**d))

    def _add(self, s: Signature) -> None:
        self.sigs.append(s)
        self._vecs.append(vectorize(s.text))

    def add(self, text: str, source: str, run_id: str) -> Signature | None:
        if len(normalize(text)) < 25:
            return None  # too short to be a reliable signature
        if self.match(text)[0] >= 0.97:
            return None  # already known
        s = Signature(hashlib.sha1(normalize(text).encode()).hexdigest()[:12], text[:2000], source, run_id)
        self._add(s)
        self.save()
        return s

    def save(self) -> None:
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps([asdict(s) for s in self.sigs]))

    def match(self, text: str) -> tuple[float, Signature | None, str]:
        """Return (best cosine, signature, matched window text)."""
        if not self.sigs or not text.strip():
            return 0.0, None, ""
        best, best_sig, best_win = 0.0, None, ""
        for s, sv in zip(self.sigs, self._vecs):
            L = max(len(s.text), 40)
            step = max(L // 4, 20)
            starts = range(0, max(len(text) - L, 0) + 1, step) if len(text) > L else [0]
            for i in starts:
                win = text[i:i + L + L // 4]
                c = float(np.dot(vectorize(win), sv))
                if c > best:
                    best, best_sig, best_win = c, s, win
        return best, best_sig, best_win

    def strip_matches(self, text: str) -> tuple[str, list[tuple[float, str]]]:
        """Remove windows matching known signatures (>= threshold). Returns (clean_text, removed)."""
        removed: list[tuple[float, str]] = []
        for _ in range(5):
            score, sig, win = self.match(text)
            if sig is None or score < self.threshold or not win:
                break
            text = text.replace(win, " [removed by ImmuneNet memory] ")
            removed.append((score, win))
        return text, removed
