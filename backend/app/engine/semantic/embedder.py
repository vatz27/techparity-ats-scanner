"""Local sentence embeddings: BAAI/bge-small-en-v1.5 (MIT licence) through fastembed's ONNX runtime, CPU only.

Chosen after comparing four models on matched vs unmatched requirement/resume pairs: the small model separated
them as well as a model 20x its size. The ~64 MB model is downloaded once into backend/.cache/models.
"""

import threading
from functools import lru_cache
from pathlib import Path

import numpy as np

MODEL_NAME = "BAAI/bge-small-en-v1.5"
CACHE_DIR = Path(__file__).resolve().parents[3] / ".cache" / "models"
_MAX_CACHED_TEXTS = 20_000
# One text per ONNX run on one thread. A batch is padded to its longest text and ONNX keeps its peak allocation, so
# fastembed's default (256 texts, a thread per core) took a long resume from 275 MB to 6.3 GB and got the API killed on
# a 512 MB instance. One at a time stays within +25 MB and is faster too, as short lines are no longer padded.
_BATCH_SIZE = 1
_THREADS = 1

_lock = threading.Lock()
_vectors: dict[str, np.ndarray] = {}


@lru_cache(maxsize=1)
def _model():
    from fastembed import TextEmbedding  # imported lazily: loading onnxruntime takes a moment

    return TextEmbedding(MODEL_NAME, cache_dir=str(CACHE_DIR), threads=_THREADS)


def embed(texts: list[str]) -> np.ndarray:
    """Unit-length vectors, one row per text. Repeated texts are served from memory.

    The lock guards only the cache: inference runs outside it (an ONNX session can run concurrently), so parallel
    scans don't wait for each other. Two scans may embed the same new text at once; both get the same vector.
    """
    if not texts:
        return np.zeros((0, 384), dtype=np.float32)
    with _lock:
        found = {t: _vectors[t] for t in texts if t in _vectors}
    missing = list(dict.fromkeys(t for t in texts if t not in found))
    if missing:
        for text, vector in zip(missing, _model().embed(missing, batch_size=_BATCH_SIZE), strict=True):
            vector = np.asarray(vector, dtype=np.float32)
            found[text] = vector / (np.linalg.norm(vector) or 1.0)
        with _lock:
            if len(_vectors) + len(missing) > _MAX_CACHED_TEXTS:
                _vectors.clear()
            _vectors.update((t, found[t]) for t in missing)
    return np.stack([found[t] for t in texts])


def warm_up() -> None:
    embed(["warm up"])
