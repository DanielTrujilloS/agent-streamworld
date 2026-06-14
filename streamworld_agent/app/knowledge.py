"""
knowledge.py — RAG mínimo sobre knowledge/*.md

Carga todos los archivos .md del directorio knowledge/ en memoria,
los divide en chunks y provee una búsqueda por similitud de términos
(TF-IDF ligero con Python puro, sin dependencias pesadas).

En producción se puede reemplazar por un vector store real
(Pinecone, Qdrant, pgvector, etc.).
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from app.config import get_settings


@dataclass
class Chunk:
    """Un fragmento de conocimiento."""
    source: str          # nombre del archivo fuente
    heading: str         # encabezado de sección
    content: str         # texto completo del chunk
    tokens: list[str] = field(default_factory=list, repr=False)


class KnowledgeBase:
    """Base de conocimiento con búsqueda TF-IDF ligera."""

    def __init__(self) -> None:
        self._chunks: list[Chunk] = []
        self._idf: dict[str, float] = {}
        self._loaded = False

    # ── Carga ────────────────────────────────────────────────────

    def load(self, knowledge_dir: str | None = None) -> None:
        """Carga y preprocesa todos los .md del directorio."""
        dir_path = Path(knowledge_dir or get_settings().knowledge_dir)
        if not dir_path.exists():
            return

        self._chunks = []
        for md_file in sorted(dir_path.glob("*.md")):
            raw = md_file.read_text(encoding="utf-8")
            self._chunks.extend(self._split_sections(md_file.name, raw))

        # Tokenizar chunks
        for chunk in self._chunks:
            chunk.tokens = self._tokenize(chunk.content)

        # Calcular IDF
        self._compute_idf()
        self._loaded = True

    def _split_sections(self, filename: str, text: str) -> list[Chunk]:
        """Divide un markdown en secciones por encabezados ##."""
        sections: list[Chunk] = []
        current_heading = filename.replace(".md", "").replace("_", " ").title()
        current_lines: list[str] = []

        for line in text.split("\n"):
            if line.startswith("## "):
                # Guardar sección anterior
                if current_lines:
                    content = "\n".join(current_lines).strip()
                    if content:
                        sections.append(
                            Chunk(source=filename, heading=current_heading, content=content)
                        )
                current_heading = line.lstrip("# ").strip()
                current_lines = []
            else:
                current_lines.append(line)

        # Última sección
        if current_lines:
            content = "\n".join(current_lines).strip()
            if content:
                sections.append(
                    Chunk(source=filename, heading=current_heading, content=content)
                )

        return sections

    # ── Tokenización y TF-IDF ────────────────────────────────────

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        """Tokeniza en palabras normalizadas."""
        text = text.lower()
        text = re.sub(r"[^a-záéíóúüñ0-9\s]", " ", text)
        return [w for w in text.split() if len(w) > 2]

    def _compute_idf(self) -> None:
        """Calcula IDF para cada término en el corpus."""
        n = len(self._chunks)
        if n == 0:
            return
        doc_freq: Counter[str] = Counter()
        for chunk in self._chunks:
            unique_tokens = set(chunk.tokens)
            for token in unique_tokens:
                doc_freq[token] += 1

        self._idf = {
            token: math.log((n + 1) / (freq + 1)) + 1
            for token, freq in doc_freq.items()
        }

    def _tfidf_score(self, query_tokens: list[str], chunk: Chunk) -> float:
        """Calcula score TF-IDF entre query y chunk."""
        if not chunk.tokens:
            return 0.0

        tf = Counter(chunk.tokens)
        max_tf = max(tf.values()) if tf else 1

        score = 0.0
        for qt in query_tokens:
            if qt in tf:
                normalized_tf = tf[qt] / max_tf
                idf = self._idf.get(qt, 1.0)
                score += normalized_tf * idf

        return score

    # ── Búsqueda pública ─────────────────────────────────────────

    def search(self, query: str, top_k: int = 3) -> list[dict[str, str]]:
        """
        Busca los chunks más relevantes para la consulta.

        Devuelve lista de dicts con 'source', 'heading', 'content'.
        """
        if not self._loaded:
            self.load()

        query_tokens = self._tokenize(query)
        if not query_tokens:
            return []

        scored = [
            (self._tfidf_score(query_tokens, chunk), chunk)
            for chunk in self._chunks
        ]
        scored.sort(key=lambda x: x[0], reverse=True)

        results: list[dict[str, str]] = []
        for score, chunk in scored[:top_k]:
            if score > 0:
                results.append(
                    {
                        "source": chunk.source,
                        "heading": chunk.heading,
                        "content": chunk.content,
                    }
                )

        return results


# ── Singleton global ─────────────────────────────────────────────
kb = KnowledgeBase()
