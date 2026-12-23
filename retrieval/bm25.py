import math
import re
from collections import Counter
from collections.abc import Sequence
from threading import RLock
from models.chunk import Chunk
from retrieval.base import BaseRetriever


def tokenize(text: str) -> list[str]:
    # English words + CJK single characters and bigrams; no heavyweight segmenter.
    tokens = re.findall(r"[a-z0-9_]+", text.lower())
    for run in re.findall(r"[\u3400-\u9fff]+", text):
        tokens.extend(run)
        tokens.extend(run[i:i + 2] for i in range(len(run) - 1))
    return tokens


class BM25Retriever(BaseRetriever):
    """Small in-memory Okapi BM25, positive smoothed IDF, k1=1.5 / b=.75."""
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.lock = RLock()
        self.build_index([])

    def build_index(self, chunks: Sequence[Chunk]) -> None:
        chunks = tuple(chunks)
        counts = [Counter(tokenize(f"{c.title} {c.section} {c.text}")) for c in chunks]
        lengths = [sum(c.values()) for c in counts]
        frequencies = Counter(token for count in counts for token in count)
        idf = {token: math.log(1 + (len(chunks) - df + .5) / (df + .5)) for token, df in frequencies.items()}
        with self.lock:
            self.chunks, self.counts, self.lengths, self.idf = chunks, counts, lengths, idf
            self.average = sum(lengths) / len(lengths) if lengths else 1

    def retrieve(self, query: str, top_k: int = 4) -> list[Chunk]:
        terms = set(tokenize(query))
        if not terms or top_k <= 0:
            return []
        with self.lock:
            scores = []
            for i, count in enumerate(self.counts):
                score = 0.0
                for token in terms:
                    tf = count.get(token, 0)
                    if tf:
                        norm = self.k1 * (1 - self.b + self.b * self.lengths[i] / (self.average or 1))
                        score += self.idf[token] * tf * (self.k1 + 1) / (tf + norm)
                if score > 0:
                    scores.append((score, i))
            scores.sort(key=lambda item: (-item[0], item[1]))
            return [self.chunks[i] for _, i in scores[:top_k]]
