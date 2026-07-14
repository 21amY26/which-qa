"""Local ingestion: chunk + embed files under data/policies/ into a cached vector index.

No database required. This is the `local` retrieval backend's index builder. Swapping in
real files (PDFs, real Office docs) under the same `data/policies/...` tree, or pointing
`RETRIEVAL_BACKEND=postgres` at a real `DATABASE_URL`, requires no code changes here — see
`data/policies/README.md`.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

TEXT_EXTENSIONS = {".txt", ".md"}
PDF_EXTENSIONS = {".pdf"}
# Assets that are never text-extractable / never indexed for extractive QA.
NON_TEXT_EXTENSIONS = {".mp4", ".xspf", ".mov", ".avi", ".mkv", ".pptx", ".ppt"}

CHUNK_TARGET_WORDS = 90
CHUNK_MIN_WORDS = 20
CHUNK_OVERLAP_WORDS = 20

CACHE_CHUNKS_FILE = "chunks.jsonl"
CACHE_EMBEDDINGS_FILE = "embeddings.npy"
CACHE_META_FILE = "meta.json"


@dataclass
class Chunk:
    chunk_id: str
    document_title: str
    source_path: str
    section_heading: str | None
    chunk_text: str
    source_type: str = "local_txt"

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "document_title": self.document_title,
            "source_path": self.source_path,
            "section_heading": self.section_heading,
            "chunk_text": self.chunk_text,
            "source_type": self.source_type,
        }


def iter_source_files(policies_dir: Path) -> list[Path]:
    if not policies_dir.exists():
        return []
    out: list[Path] = []
    for path in sorted(policies_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.name.startswith("."):
            continue
        if ".index_cache" in path.parts:
            continue
        if path.name.upper() in {"README.MD", "README.TXT"}:
            continue
        ext = path.suffix.lower()
        if ext in NON_TEXT_EXTENSIONS:
            logger.info("Skipping non-text asset (out of extractive QA scope): %s", path)
            continue
        if ext in TEXT_EXTENSIONS or ext in PDF_EXTENSIONS:
            out.append(path)
    return out


def _extract_pdf_text(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        logger.warning("pypdf not installed; cannot extract text from %s", path)
        return ""
    reader = PdfReader(str(path))
    return "\n\n".join(page.extract_text() or "" for page in reader.pages)


def _prettify_title(path: Path) -> str:
    stem = path.stem
    stem = re.sub(r"[_\-]+", " ", stem)
    return stem.strip().title()


def _parse_sectioned_text(raw_text: str) -> list[tuple[str | None, str]]:
    """Split text into (section_heading, paragraph_text) pairs.

    Lines starting with `## ` set the current heading. Lines starting with a bare
    `# ` (but not `## `) are treated as file-level comments/metadata and dropped
    (used for the "SYNTHETIC PLACEHOLDER DOCUMENT" notices in the demo corpus).
    Paragraphs are blank-line-separated runs of text within a section.
    """
    current_heading: str | None = None
    paragraphs: list[tuple[str | None, str]] = []
    buffer: list[str] = []

    def flush() -> None:
        text = " ".join(buffer).strip()
        buffer.clear()
        if text:
            paragraphs.append((current_heading, text))

    for line in raw_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            flush()
            current_heading = stripped[3:].strip()
            continue
        if stripped.startswith("# "):
            # File-level comment/metadata line — not indexed content.
            continue
        if not stripped:
            flush()
            continue
        buffer.append(stripped)
    flush()
    return paragraphs


def _chunk_paragraphs(
    paragraphs: list[tuple[str | None, str]],
    target_words: int = CHUNK_TARGET_WORDS,
    min_words: int = CHUNK_MIN_WORDS,
    overlap_words: int = CHUNK_OVERLAP_WORDS,
) -> list[tuple[str | None, str]]:
    """Merge short paragraphs and split long ones so chunks land near target_words."""
    chunks: list[tuple[str | None, str]] = []
    pending_heading: str | None = None
    pending_words: list[str] = []

    def flush() -> None:
        nonlocal pending_words, pending_heading
        if pending_words:
            chunks.append((pending_heading, " ".join(pending_words)))
        pending_words = []

    for heading, text in paragraphs:
        words = text.split()
        if len(words) > target_words * 1.4:
            # Split an overly long paragraph into overlapping windows.
            flush()
            step = max(target_words - overlap_words, 1)
            for start in range(0, len(words), step):
                window = words[start : start + target_words]
                if window:
                    chunks.append((heading, " ".join(window)))
                if start + target_words >= len(words):
                    break
            continue

        if pending_words and heading != pending_heading and len(pending_words) >= min_words:
            flush()

        pending_heading = heading
        pending_words.extend(words)
        if len(pending_words) >= target_words:
            flush()

    flush()
    return chunks


def build_chunks_for_file(path: Path, policies_dir: Path) -> list[Chunk]:
    ext = path.suffix.lower()
    if ext in TEXT_EXTENSIONS:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    elif ext in PDF_EXTENSIONS:
        raw_text = _extract_pdf_text(path)
    else:
        return []

    if not raw_text.strip():
        logger.warning("No extractable text in %s", path)
        return []

    paragraphs = _parse_sectioned_text(raw_text)
    merged = _chunk_paragraphs(paragraphs)
    rel_path = path.relative_to(policies_dir).as_posix()
    title = _prettify_title(path)

    chunks: list[Chunk] = []
    for i, (heading, text) in enumerate(merged):
        if len(text.split()) < 5:
            continue
        chunk_id = f"{path.stem}-{i:03d}"
        chunks.append(
            Chunk(
                chunk_id=chunk_id,
                document_title=title,
                source_path=rel_path,
                section_heading=heading,
                chunk_text=text,
                source_type="local_pdf" if ext in PDF_EXTENSIONS else "local_txt",
            )
        )
    return chunks


def build_all_chunks(policies_dir: Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in iter_source_files(policies_dir):
        chunks.extend(build_chunks_for_file(path, policies_dir))
    return chunks


def _fingerprint(policies_dir: Path) -> dict[str, float]:
    return {
        str(p.relative_to(policies_dir)): p.stat().st_mtime
        for p in iter_source_files(policies_dir)
    }


def _cache_is_fresh(cache_dir: Path, policies_dir: Path, embedding_model_id: str) -> bool:
    meta_path = cache_dir / CACHE_META_FILE
    chunks_path = cache_dir / CACHE_CHUNKS_FILE
    emb_path = cache_dir / CACHE_EMBEDDINGS_FILE
    if not (meta_path.exists() and chunks_path.exists() and emb_path.exists()):
        return False
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if meta.get("embedding_model_id") != embedding_model_id:
        return False
    return meta.get("fingerprint") == _fingerprint(policies_dir)


def build_index(
    policies_dir: Path,
    cache_dir: Path,
    embedding_model_id: str,
    device: str = "cpu",
    force: bool = False,
) -> tuple[list[dict[str, Any]], np.ndarray]:
    """Build (or load cached) chunk list + embedding matrix for the local corpus."""
    cache_dir.mkdir(parents=True, exist_ok=True)

    if not force and _cache_is_fresh(cache_dir, policies_dir, embedding_model_id):
        logger.info("Using cached local index at %s", cache_dir)
        chunks = [
            json.loads(line)
            for line in (cache_dir / CACHE_CHUNKS_FILE).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        embeddings = np.load(cache_dir / CACHE_EMBEDDINGS_FILE)
        return chunks, embeddings

    logger.info("Building local index from %s", policies_dir)
    chunk_objs = build_all_chunks(policies_dir)
    if not chunk_objs:
        logger.warning("No source documents found under %s", policies_dir)
        chunks = []
        embeddings = np.zeros((0, 384), dtype=np.float32)
    else:
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer(embedding_model_id, device=device)
        texts = [c.chunk_text for c in chunk_objs]
        vecs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        embeddings = np.asarray(vecs, dtype=np.float32)
        chunks = [c.to_dict() for c in chunk_objs]

    with open(cache_dir / CACHE_CHUNKS_FILE, "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    np.save(cache_dir / CACHE_EMBEDDINGS_FILE, embeddings)
    (cache_dir / CACHE_META_FILE).write_text(
        json.dumps(
            {
                "embedding_model_id": embedding_model_id,
                "fingerprint": _fingerprint(policies_dir),
                "num_chunks": len(chunks),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    logger.info("Indexed %d chunks from %s", len(chunks), policies_dir)
    return chunks, embeddings


def main() -> None:
    """CLI: rebuild the local index from data/policies/. Usage: python -m app.knowledge.ingest"""
    import argparse

    from app.config import get_settings

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Build the local policy corpus index.")
    parser.add_argument("--force", action="store_true", help="Force rebuild even if cache is fresh")
    args = parser.parse_args()

    settings = get_settings()
    chunks, embeddings = build_index(
        policies_dir=settings.policies_dir,
        cache_dir=settings.policies_index_cache_dir,
        embedding_model_id=settings.embedding_model_id,
        device=settings.device,
        force=args.force,
    )
    print(f"Indexed {len(chunks)} chunks -> embeddings shape {embeddings.shape}")


if __name__ == "__main__":
    main()
