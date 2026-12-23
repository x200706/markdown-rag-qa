import re
from models.chunk import Chunk, Document


def _split_long(text: str, limit: int) -> list[str]:
    """Prefer paragraphs, then sentence boundaries; only hard-wrap huge units."""
    # Keep fenced code as one unit, even if it contains blank lines.
    blocks, lines, fence = [], [], None
    for line in text.strip().splitlines():
        marker = re.match(r"^\s{0,3}(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if fence is None:
                if lines:
                    blocks.append(("\n".join(lines), False))
                    lines = []
                fence = (token[0], len(token))
            elif token[0] == fence[0] and len(token) >= fence[1]:
                lines.append(line)
                blocks.append(("\n".join(lines), True))
                lines, fence = [], None
                continue
        if not line.strip() and fence is None:
            if lines:
                blocks.append(("\n".join(lines), False))
                lines = []
        else:
            lines.append(line)
    if lines:
        blocks.append(("\n".join(lines), fence is not None))
    pieces, current = [], ""
    for block, code in blocks:
        if code:
            if current:
                pieces.append(current)
                current = ""
            pieces.append(block)
            continue
        units = [block] if len(block) <= limit else re.split(r"(?<=[。！？.!?])\s*|\n", block)
        for unit in units:
            if not unit.strip():
                continue
            for offset in range(0, len(unit), limit):
                part = unit[offset:offset + limit]
                if current and len(current) + len(part) + 2 > limit:
                    pieces.append(current)
                    current = ""
                current = f"{current}\n\n{part}".strip()
    if current:
        pieces.append(current)
    return pieces


def chunk_document(document: Document, max_chars: int = 1600) -> list[Chunk]:
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    sections, body, headings = [], [], []
    fence = None

    def flush():
        text = "\n".join(body).strip()
        if text:
            sections.append((" > ".join(h[1] for h in headings) or "全文", text))
        body.clear()

    for line in document.content.splitlines():
        marker = re.match(r"^\s{0,3}(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = (token[0], len(token))
            elif token[0] == fence[0] and len(token) >= fence[1]:
                fence = None
            body.append(line)
            continue
        match = re.match(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$", line) if fence is None else None
        if match:
            flush()
            level, label = len(match.group(1)), match.group(2)
            headings = [h for h in headings if h[0] < level] + [(level, label)]
        else:
            body.append(line)
    flush()
    chunks = []
    for section, text in sections:
        for part in _split_long(text, max_chars):
            chunks.append(Chunk(f"{document.filename[:-3]}-{len(chunks) + 1:03d}", document.filename, document.title, section, part))
    return chunks
