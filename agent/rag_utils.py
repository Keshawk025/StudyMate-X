"""Shared helpers for grounded RAG fallbacks."""

from __future__ import annotations

import re
from typing import List

_TOKEN_RE = re.compile(r"\b\w+\b")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_BULLET_LINE_RE = re.compile(r"^\s*(?:[-*•]+|\d+[.)])\s*(.+?)\s*$")
_HEADING_RE = re.compile(r"^\s*[A-Za-z][A-Za-z0-9 ,:/&()\-]{2,}\s*$")

_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "how",
    "i",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "our",
    "please",
    "should",
    "that",
    "the",
    "their",
    "this",
    "to",
    "what",
    "when",
    "where",
    "who",
    "why",
    "with",
    "you",
}


def tokenize(text: str) -> List[str]:
    return _TOKEN_RE.findall(text.lower())


def split_sentences(text: str) -> List[str]:
    parts = [part.strip() for part in _SENTENCE_SPLIT_RE.split(text.strip()) if part.strip()]
    if parts:
        return parts
    if text.strip():
        return [text.strip()]
    return []


def extract_bullet_lines(text: str) -> List[str]:
    lines: List[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = _BULLET_LINE_RE.match(line)
        if match:
            lines.append(match.group(1).strip())
    return lines


def extract_heading_block(text: str, query_terms: List[str]) -> List[str]:
    """Return a heading and its nearby lines when the heading matches the query."""
    lines = [line.rstrip() for line in text.splitlines()]
    if not lines:
        return []

    query_set = set(query_terms)
    for index, raw_line in enumerate(lines):
        line = raw_line.strip()
        if not line or not _HEADING_RE.match(line):
            continue
        heading_terms = set(tokenize(line))
        overlap = len(query_set.intersection(heading_terms))
        if overlap == 0:
            continue

        block: List[str] = [line]
        for follower in lines[index + 1 :]:
            follower = follower.strip()
            if not follower:
                if block:
                    break
                continue
            if _HEADING_RE.match(follower) and not _BULLET_LINE_RE.match(follower):
                break
            block.append(follower)
            if len(block) >= 8:
                break
        return block

    return []


def extract_phrase_block(text: str, phrase: str) -> List[str]:
    """Return the heading block around an exact phrase if present."""
    if phrase.lower() not in text.lower():
        return []

    lines = [line.rstrip() for line in text.splitlines()]
    for index, raw_line in enumerate(lines):
        line = raw_line.strip()
        if not line:
            continue
        if phrase.lower() in line.lower():
            block: List[str] = [line]
            for follower in lines[index + 1 :]:
                follower = follower.strip()
                if not follower:
                    if block:
                        break
                    continue
                if _HEADING_RE.match(follower) and not _BULLET_LINE_RE.match(follower):
                    break
                block.append(follower)
                if len(block) >= 8:
                    break
            return block
    return []


def extractive_answer(query: str, context: str, source_label: str | None = None, max_sentences: int = 2) -> str:
    """Build a grounded answer from the most relevant bullet lines or sentences in context."""

    query_terms = [term for term in tokenize(query) if term not in _STOPWORDS and len(term) > 2]
    if not query_terms:
        query_terms = [term for term in tokenize(query) if len(term) > 2] or tokenize(query)

    phrase_terms = " ".join(query_terms[:3]).strip()
    if len(query_terms) >= 2:
        phrase_match = extract_phrase_block(context, phrase_terms)
        if not phrase_match:
            phrase_match = extract_phrase_block(context, " ".join(query_terms[:2]))
        if phrase_match:
            answer = "\n".join(phrase_match[: max_sentences + 1]).strip()
            if source_label and answer:
                return f"{answer}\n[Source: {source_label}]"
            return answer or "No relevant context found in the retrieved document."

    sentences = split_sentences(context)
    bullet_lines = extract_bullet_lines(context)
    heading_block = extract_heading_block(context, query_terms)

    if heading_block:
        answer = "\n".join(heading_block[: max_sentences + 1]).strip()
        if source_label and answer:
            return f"{answer}\n[Source: {source_label}]"
        return answer or "No relevant context found in the retrieved document."

    if bullet_lines:
        query_set = set(query_terms)
        scored_bullets: List[tuple[int, int, int, str]] = []
        for index, line in enumerate(bullet_lines):
            line_terms = set(tokenize(line))
            overlap = len(query_set.intersection(line_terms))
            if overlap:
                scored_bullets.append((overlap, len(line_terms), -index, line.strip()))

        if scored_bullets:
            scored_bullets.sort(reverse=True)
            chosen: List[str] = []
            seen = set()
            for _, _, _, line in scored_bullets:
                if line and line not in seen:
                    seen.add(line)
                    chosen.append(line)
                if len(chosen) >= max_sentences:
                    break
            answer = "\n".join(f"- {line}" for line in chosen)
        else:
            answer = "\n".join(f"- {line}" for line in bullet_lines[:max_sentences])
        if source_label and answer:
            return f"{answer}\n[Source: {source_label}]"
        return answer or "No relevant context found in the retrieved document."

    if not sentences:
        fallback = context.strip()
        if source_label and fallback:
            return f"Based on {source_label}, {fallback}"
        return fallback or "No relevant context found in the retrieved document."

    query_set = set(query_terms)
    scored: List[tuple[int, int, int, str]] = []

    for index, sentence in enumerate(sentences):
        sentence_terms = set(tokenize(sentence))
        overlap = len(query_set.intersection(sentence_terms))
        if overlap:
            scored.append((overlap, len(sentence_terms), -index, sentence.strip()))

    if scored:
        scored.sort(reverse=True)
        chosen: List[str] = []
        seen = set()
        for _, _, _, sentence in scored:
            if sentence and sentence not in seen:
                seen.add(sentence)
                chosen.append(sentence)
            if len(chosen) >= max_sentences:
                break
        answer = " ".join(chosen)
    else:
        answer = " ".join(sentences[:max_sentences])

    answer = answer.strip()
    if source_label and answer and not answer.lower().startswith(f"based on {source_label.lower()}"):
        return f"Based on {source_label}, {answer} [{source_label}]"
    return answer or "No relevant context found in the retrieved document."
