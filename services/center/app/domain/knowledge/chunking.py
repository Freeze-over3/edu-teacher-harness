"""文本分块：按段落切，保留就近标题。

为什么要分块而不是整篇入索引：检索要返回"哪一段"，模型引用也要能指到具体位置
（ADR-0013 不变式 6：每次生成可追溯）。块大小取 600 字左右、重叠 80 字，
中文教材段落基本一段一块，跨段重叠避免把定义和例子切散。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MAX_CHARS = 600
OVERLAP_CHARS = 80
HEADING = re.compile(r"^\s{0,3}(?:#{1,4}\s+.+|第[一二三四五六七八九十百]+[章节讲单元]|[一二三四五六七八九十]+、)")


@dataclass(frozen=True)
class Chunk:
    ordinal: int
    heading: str
    text: str


def split(body: str) -> list[Chunk]:
    text = (body or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return []
    paragraphs = [block.strip() for block in re.split(r"\n\s*\n", text) if block.strip()]
    chunks: list[Chunk] = []
    heading = ""
    buffer: list[str] = []
    length = 0

    def flush() -> None:
        nonlocal buffer, length
        if not buffer:
            return
        chunks.append(Chunk(ordinal=len(chunks), heading=heading, text="\n".join(buffer)))
        tail = "\n".join(buffer)[-OVERLAP_CHARS:]
        buffer = [tail] if tail.strip() else []
        length = len(tail)

    for paragraph in paragraphs:
        if HEADING.match(paragraph) and len(paragraph) <= 60:
            flush()
            heading = paragraph.lstrip("#").strip()
            continue
        if len(paragraph) <= MAX_CHARS:
            if length + len(paragraph) + 1 > MAX_CHARS:
                flush()
            buffer.append(paragraph)
            length += len(paragraph) + 1
            continue
        flush()
        for start in range(0, len(paragraph), MAX_CHARS - OVERLAP_CHARS):
            piece = paragraph[start : start + MAX_CHARS]
            if not piece.strip():
                continue
            chunks.append(Chunk(ordinal=len(chunks), heading=heading, text=piece))
    flush()
    return [chunk for chunk in chunks if chunk.text.strip()]


__all__ = ["Chunk", "MAX_CHARS", "OVERLAP_CHARS", "split"]
