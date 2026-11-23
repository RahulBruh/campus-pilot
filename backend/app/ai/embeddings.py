"""Local text embeddings (fastembed / ONNX). Swappable for tests via set_embedder()."""

from functools import lru_cache
from typing import Protocol

from app.config import get_settings


class Embedder(Protocol):
    model_name: str

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class FastEmbedder:
    def __init__(self, model_name: str):
        from fastembed import TextEmbedding

        self.model_name = model_name
        self._model = TextEmbedding(model_name)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self._model.passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self._model.query_embed([text]))).tolist()


_override: Embedder | None = None


def set_embedder(e: Embedder | None) -> None:
    global _override
    _override = e


@lru_cache
def _default() -> FastEmbedder:
    return FastEmbedder(get_settings().embedding_model)


def get_embedder() -> Embedder:
    return _override or _default()
