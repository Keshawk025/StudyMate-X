#!/usr/bin/env python3
# /// script
# dependencies = [
#     "numpy>=1.26.0",
#     "requests>=2.31.0",
#     "pypdf>=5.0.0",
#     "python-docx>=1.1.0",
#     "pyyaml>=6.0",
# ]
# ///

"""
Ingest documents into a local vector store using encoderfile for embeddings.

Usage:
    uv run scripts/ingest.py --corpus-dir corpus/sample --encoderfile-url http://localhost:8085

This script:
1. Reads all .md, .markdown, .txt, .pdf, and .docx files from the corpus directory
2. Chunks them into overlapping segments
3. Embeds each chunk via the encoderfile REST API
4. Saves the vector store to ./vector_store.json
"""

import argparse
import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import requests

# Set up logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def read_pdf(filepath: Path) -> str:
    """Extract text from a PDF file using pypdf.

    Args:
        filepath: Path to the PDF file.

    Returns:
        The extracted text content.

    Raises:
        ImportError: If the pypdf library is not installed.
        Exception: If reading the PDF file fails.
    """
    try:
        from pypdf import PdfReader
    except ImportError as e:
        logger.error("The 'pypdf' package is not installed. Please run the script using 'uv run'.")
        raise ImportError("pypdf is required to parse PDF files.") from e

    try:
        reader = PdfReader(filepath)
        text_parts: List[str] = []
        for i, page in enumerate(reader.pages):
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
            else:
                logger.debug(f"No text extracted from page {i} of {filepath.name}")
        return "\n".join(text_parts)
    except Exception as e:
        logger.error(f"Error reading PDF file at {filepath}: {e}")
        raise


def read_docx(filepath: Path) -> str:
    """Extract text from a DOCX file using python-docx.

    Args:
        filepath: Path to the DOCX file.

    Returns:
        The extracted text content.

    Raises:
        ImportError: If the python-docx library is not installed.
        Exception: If reading the DOCX file fails.
    """
    try:
        import docx
    except ImportError as e:
        logger.error("The 'python-docx' package is not installed. Please run the script using 'uv run'.")
        raise ImportError("python-docx is required to parse DOCX files.") from e

    try:
        doc = docx.Document(filepath)
        text_parts: List[str] = []

        # Extract text from paragraphs
        for p in doc.paragraphs:
            if p.text:
                text_parts.append(p.text)

        # Extract text from tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    cell_text = "\n".join(p.text for p in cell.paragraphs if p.text)
                    if cell_text:
                        text_parts.append(cell_text)

        return "\n".join(text_parts)
    except Exception as e:
        logger.error(f"Error reading DOCX file at {filepath}: {e}")
        raise


def read_documents(corpus_dir: str) -> List[Dict[str, str]]:
    """Read all supported documents (PDF, DOCX, TXT, Markdown) from a directory.

    Args:
        corpus_dir: Path to the directory containing documents.

    Returns:
        A list of dictionaries, each containing:
            - 'path': The file path as a string.
            - 'filename': The name of the file.
            - 'content': The extracted text content.
    """
    docs: List[Dict[str, str]] = []
    corpus_path = Path(corpus_dir)

    if not corpus_path.exists():
        logger.error(f"Corpus directory not found: {corpus_dir}")
        return docs

    supported_extensions = {".md", ".markdown", ".txt", ".pdf", ".docx"}

    for filepath in sorted(corpus_path.rglob("*")):
        if not filepath.is_file():
            continue

        ext = filepath.suffix.lower()
        if ext not in supported_extensions:
            continue

        logger.info(f"Reading document: {filepath.name}")
        try:
            content = ""
            if ext in {".md", ".markdown", ".txt"}:
                content = filepath.read_text(encoding="utf-8", errors="replace")
            elif ext == ".pdf":
                content = read_pdf(filepath)
            elif ext == ".docx":
                content = read_docx(filepath)

            # Clean and validate content
            if not content.strip():
                logger.warning(f"File {filepath.name} is empty or contains no readable text. Skipping.")
                continue

            docs.append(
                {
                    "path": str(filepath),
                    "filename": filepath.name,
                    "content": content,
                }
            )
        except Exception as e:
            logger.error(f"Failed to process file {filepath.name}: {e}")

    logger.info(f"Read {len(docs)} documents from {corpus_dir}")
    return docs


def chunk_text(
    text: str,
    chunk_size: int = 512,
    overlap: int = 64,
) -> List[str]:
    """Split text into overlapping chunks by character count.

    Normalizes whitespace and consecutive newlines to ensure clean chunks.
    Avoids tiny trailing chunks by appending them to the previous chunk.

    Args:
        text: The input text content to chunk.
        chunk_size: Target size of each chunk in characters.
        overlap: Character overlap between consecutive chunks.

    Returns:
        A list of overlapping text chunks.
    """
    # Normalize multiple consecutive newlines to a single newline
    cleaned_text = re.sub(r"\n+", "\n", text)
    # Normalize multiple spaces/tabs to a single space
    cleaned_text = re.sub(r"[ \t]+", " ", cleaned_text)
    cleaned_text = cleaned_text.strip()

    if not cleaned_text:
        return []

    chunks: List[str] = []
    start = 0
    total_len = len(cleaned_text)

    while start < total_len:
        end = start + chunk_size
        chunk = cleaned_text[start:end]

        # Don't create tiny trailing chunks
        if len(chunk.strip()) < 50 and chunks:
            # Append to previous chunk instead
            chunks[-1] = (chunks[-1] + " " + chunk.strip()).strip()
        else:
            chunks.append(chunk.strip())

        start += chunk_size - overlap

    return [c for c in chunks if c]


def embed_texts(texts: List[str], encoderfile_url: str) -> List[List[float]]:
    """Embed a batch of texts using the encoderfile REST API.

    Args:
        texts: List of texts to embed.
        encoderfile_url: URL of the running encoderfile embedding server.

    Returns:
        A list of embedding vectors (list of floats).

    Raises:
        requests.exceptions.RequestException: If HTTP request fails.
        ValueError: If response structure is unexpected.
    """
    try:
        response = requests.post(
            f"{encoderfile_url}/predict",
            json={"inputs": texts, "normalize": True},
            headers={"Content-Type": "application/json"},
            timeout=30,
        )
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        logger.error(
            f"Failed to communicate with encoderfile server at {encoderfile_url}. "
            "Please verify that the server is running."
        )
        raise

    try:
        data = response.json()
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse JSON response from encoderfile server: {response.text}")
        raise ValueError("Invalid JSON response from embedding server") from e

    # encoderfile returns embeddings in the "results" field
    # Each result has an "embeddings" or the raw vector depending on model type
    results = data.get("results", data)
    if not isinstance(results, list):
        logger.error(f"Unexpected response structure: 'results' is not a list. Data: {data}")
        raise ValueError(f"Unexpected response structure from embedding server: {data}")

    embeddings: List[List[float]] = []
    for idx, result in enumerate(results):
        if isinstance(result, dict):
            token_embs = result.get("embeddings", result.get("logits", []))
            if token_embs and isinstance(token_embs, list) and isinstance(token_embs[0], dict):
                # API returns per-token embeddings; mean-pool to get sentence vector
                try:
                    vecs = np.array([t["embedding"] for t in token_embs], dtype=np.float32)
                    emb = vecs.mean(axis=0).tolist()
                except Exception as e:
                    logger.error(f"Failed to mean-pool token embeddings at index {idx}: {e}")
                    raise ValueError("Failed to process token embeddings") from e
            else:
                emb = token_embs
            embeddings.append(emb)
        elif isinstance(result, list):
            embeddings.append(result)
        else:
            logger.error(f"Unexpected result type at index {idx}: {type(result)}")
            raise ValueError(f"Unexpected result type from embedding server: {type(result)}")

    return embeddings


def tokenize(text: str) -> List[str]:
    return re.findall(r"\b\w+\b", text.lower())


def ingest(corpus_dir: str, encoderfile_url: str, output_path: str) -> None:
    """Main ingestion pipeline.

    Reads, chunks, embeds documents, and writes the vector store to disk.

    Args:
        corpus_dir: Directory containing the document files.
        encoderfile_url: URL of the running encoderfile embedding server.
        output_path: Path where the vector store JSON file will be saved.
    """
    logger.info(f"Starting document ingestion from: {corpus_dir}")

    # 1. Read documents
    docs = read_documents(corpus_dir)
    if not docs:
        logger.warning(f"No supported document files found in {corpus_dir}")
        return

    # 2. Chunk documents
    chunks: List[Dict[str, Any]] = []
    for doc in docs:
        doc_chunks = chunk_text(doc["content"])
        logger.info(f"Document '{doc['filename']}' split into {len(doc_chunks)} chunks")
        for i, chunk_text_content in enumerate(doc_chunks):
            chunks.append(
                {
                    "id": f"{doc['filename']}:chunk_{i}",
                    "source": doc["filename"],
                    "path": doc["path"],
                    "text": chunk_text_content,
                }
            )

    logger.info(f"Created total of {len(chunks)} chunks from {len(docs)} documents")

    # 3. Embed chunks (batch for efficiency)
    logger.info(f"Embedding chunks via {encoderfile_url}...")
    batch_size = 32
    all_embeddings: List[List[float]] = []
    use_tfidf_fallback = False

    try:
        for i in range(0, len(chunks), batch_size):
            batch_texts = [c["text"] for c in chunks[i : i + batch_size]]
            batch_embeddings = embed_texts(batch_texts, encoderfile_url)
            all_embeddings.extend(batch_embeddings)
            logger.info(f"Embedded {min(i + batch_size, len(chunks))}/{len(chunks)} chunks")
    except Exception as e:
        logger.warning(f"Ingestion server embedding failed: {e}. Falling back to local TF-IDF indexing...")
        use_tfidf_fallback = True

    vocabulary: List[str] = []
    idf: List[float] = []
    if use_tfidf_fallback:
        # Build vocabulary from all chunks
        tokenized_chunks = [tokenize(c["text"]) for c in chunks]
        vocab_set = set()
        for words in tokenized_chunks:
            vocab_set.update(words)
        vocabulary = sorted(list(vocab_set))
        vocab_index = {word: idx for idx, word in enumerate(vocabulary)}
        
        # Calculate DF (document frequency) for each word
        df = [0] * len(vocabulary)
        for words in tokenized_chunks:
            unique_words = set(words)
            for w in unique_words:
                df[vocab_index[w]] += 1
                
        # Calculate IDF
        num_chunks = len(chunks)
        idf = [float(np.log((1 + num_chunks) / (1 + count)) + 1.0) for count in df]
        
        # Calculate TF-IDF vector for each chunk
        all_embeddings = []
        for words in tokenized_chunks:
            tf = {}
            for w in words:
                tf[w] = tf.get(w, 0) + 1
            
            vec = np.zeros(len(vocabulary), dtype=np.float32)
            for w, count in tf.items():
                idx = vocab_index[w]
                vec[idx] = count * idf[idx]
                
            # Normalize to unit length
            norm = np.linalg.norm(vec)
            if norm > 0:
                vec = vec / norm
            all_embeddings.append(vec.tolist())
        
        logger.info(f"Local TF-IDF indexing completed. Vocabulary size: {len(vocabulary)} words.")

    # 4. Save vector store
    vector_store = {
        "chunks": chunks,
        "embeddings": all_embeddings,
        "metadata": {
            "corpus_dir": corpus_dir,
            "num_documents": len(docs),
            "num_chunks": len(chunks),
            "embedding_dim": len(all_embeddings[0]) if all_embeddings else 0,
            "vocabulary": vocabulary,
            "idf": idf,
        },
    }

    try:
        output_file = Path(output_path)
        # Ensure output directory exists
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(vector_store, f, indent=2)
        logger.info(f"Vector store successfully saved to {output_path}")
        logger.info(f"  Documents: {vector_store['metadata']['num_documents']}")
        logger.info(f"  Chunks: {vector_store['metadata']['num_chunks']}")
        logger.info(f"  Embedding dimension: {vector_store['metadata']['embedding_dim']}")
    except Exception as e:
        logger.error(f"Failed to save vector store to {output_path}: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest documents into vector store")
    parser.add_argument(
        "--corpus-dir",
        default="corpus",
        help="Directory containing .md/.markdown/.txt/.pdf/.docx files",
    )
    parser.add_argument(
        "--encoderfile-url",
        default=os.environ.get("ENCODERFILE_URL", "http://localhost:8085"),
        help="URL of the running encoderfile server",
    )
    parser.add_argument(
        "--output",
        default="./vector_store.json",
        help="Path to save the vector store",
    )
    args = parser.parse_args()
    ingest(args.corpus_dir, args.encoderfile_url, args.output)
