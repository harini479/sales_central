import glob
import os
from functools import lru_cache
from typing import List, Optional
from sentence_transformers import SentenceTransformer
from app.core.config import settings

def _find_cached_snapshot(model_name: str) -> Optional[str]:
    """
    Finds a complete local HuggingFace snapshot directory for the model
    so SentenceTransformer loads offline without attempting duplicate weight downloads.
    """
    cache_key = "models--" + model_name.replace("/", "--")
    hub_dir = os.path.expanduser(os.path.join("~", ".cache", "huggingface", "hub", cache_key, "snapshots", "*"))
    for snap_dir in sorted(glob.glob(hub_dir)):
        has_modules = os.path.isfile(os.path.join(snap_dir, "modules.json"))
        has_weights = (
            os.path.isfile(os.path.join(snap_dir, "pytorch_model.bin"))
            or os.path.isfile(os.path.join(snap_dir, "model.safetensors"))
        )
        if has_modules and has_weights:
            return snap_dir
    return None

@lru_cache(maxsize=1)
def _load_embedding_model(model_name: str) -> SentenceTransformer:
    """
    Loads SentenceTransformer('BAAI/bge-m3') once per process via @lru_cache(maxsize=1),
    with configurable fallback via LOCAL_EMBEDDING_MODEL (e.g. sentence-transformers/all-MiniLM-L6-v2).
    """
    cached_path = _find_cached_snapshot(model_name)
    if cached_path:
        return SentenceTransformer(cached_path, local_files_only=True)
    return SentenceTransformer(model_name)

def get_local_embedding(text: str) -> List[float]:
    """
    Computes an L2-normalized embedding vector locally with zero external API keys.
    """
    model_name = settings.LOCAL_EMBEDDING_MODEL or "BAAI/bge-m3"
    model = _load_embedding_model(model_name)
    vector = model.encode(text, normalize_embeddings=True)
    return [float(x) for x in vector.tolist()]
