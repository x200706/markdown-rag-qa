from dataclasses import dataclass


@dataclass(frozen=True)
class Document:
    filename: str
    title: str
    content: str
    raw: str


@dataclass(frozen=True)
class Chunk:
    id: str
    file: str
    title: str
    section: str
    text: str


@dataclass(frozen=True)
class Source:
    number: int
    chunk: Chunk


@dataclass(frozen=True)
class RAGResult:
    answer: str
    sources: tuple[Source, ...] = ()
