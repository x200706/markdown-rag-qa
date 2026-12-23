from abc import ABC, abstractmethod
from collections.abc import Sequence
from models.chunk import Chunk


class BaseRetriever(ABC):
    @abstractmethod
    def build_index(self, chunks: Sequence[Chunk]) -> None: ...

    @abstractmethod
    def retrieve(self, query: str, top_k: int = 4) -> list[Chunk]: ...
