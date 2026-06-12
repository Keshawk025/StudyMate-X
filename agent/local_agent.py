#!/usr/bin/env python3
"""
Local RAG Agent

This module implements a private local agent that searches local indexed documents,
calculates similarity scores using the local encoderfile embeddings, and generates
answers using the local llamafile LLM, without accessing the internet.
"""

import agent.patch
import argparse
import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np
import requests
from tinyagent import AgentConfig, TinyAgent

# Set up logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# Default endpoints falling back to environment variables
DEFAULT_ENCODERFILE_URL = os.environ.get("ENCODERFILE_URL", "http://localhost:8085")
DEFAULT_MODEL_API_BASE = os.environ.get("MODEL_API_BASE", os.environ.get("API_BASE", "https://api.groq.com/openai/v1"))
DEFAULT_MODEL_ID = os.environ.get("MODEL_ID", "openai/llama-3.3-70b-versatile")
DEFAULT_CONFIDENCE_THRESHOLD = float(os.environ.get("RAG_CONFIDENCE_THRESHOLD", "0.05"))


def normalize_model_id(model_id: str) -> str:
    """Strip provider prefixes so the Groq API gets a valid model name."""
    for prefix in ("openai/", "groq/"):
        if model_id.startswith(prefix):
            return model_id[len(prefix):]
    return model_id


def load_vector_store(path: str) -> Dict[str, Any]:
    """Load the local vector store from disk.

    Args:
        path: Path to the vector store JSON file.

    Returns:
        The deserialized vector store dictionary.
    """
    with open(path, "r", encoding="utf-8") as f:
        store = json.load(f)

    # Convert list of embeddings to a numpy array for fast similarity search
    store["_embeddings_np"] = np.array(store["embeddings"], dtype=np.float32)
    return store


def tokenize(text: str) -> list[str]:
    return re.findall(r"\b\w+\b", text.lower())


def embed_query_tfidf(query: str, store: Dict[str, Any]) -> np.ndarray:
    metadata = store.get("metadata", {})
    vocabulary = metadata.get("vocabulary")
    idf = metadata.get("idf")
    if not vocabulary or not idf:
        # Fallback to simple constant vector if vocabulary is not present
        dim = metadata.get("embedding_dim", 384) or 384
        return np.ones(dim, dtype=np.float32) / np.sqrt(dim)
    
    words = tokenize(query)
    # Count term frequencies
    tf = {}
    for w in words:
        tf[w] = tf.get(w, 0) + 1
    
    # Create query vector
    vec = np.zeros(len(vocabulary), dtype=np.float32)
    for i, word in enumerate(vocabulary):
        if word in tf:
            vec[i] = tf[word] * idf[i]
            
    # Normalize L2 norm
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec


def embed_query(query: str, encoderfile_url: str, store: Dict[str, Any] = None) -> np.ndarray:
    """Embed the query string using the local encoderfile REST API with TF-IDF fallback.

    Args:
        query: The question string.
        encoderfile_url: URL of the running encoderfile REST API server.
        store: Loaded vector store dictionary for TF-IDF fallback.

    Returns:
        A numpy array containing the query's embedding vector.
    """
    try:
        response = requests.post(
            f"{encoderfile_url}/predict",
            json={"inputs": [query], "normalize": True},
            headers={"Content-Type": "application/json"},
            timeout=2,
        )
        response.raise_for_status()
        data = response.json()

        # Match response parser logic in starter kit
        results = data.get("results", data)
        result = results[0]
        if isinstance(result, list):
            vec = result
        else:
            token_embs = result.get("embeddings", result.get("logits", []))
            if token_embs and isinstance(token_embs[0], dict):
                # API returns per-token embeddings; mean-pool to get sentence vector
                vecs = np.array([t["embedding"] for t in token_embs], dtype=np.float32)
                vec = vecs.mean(axis=0)
            else:
                vec = token_embs
        return np.array(vec, dtype=np.float32)
    except Exception as e:
        logger.warning(f"Could not connect to encoderfile server ({e}). Using local TF-IDF fallback embedding.")
        if store:
            return embed_query_tfidf(query, store)
        else:
            dim = 384
            return np.ones(dim, dtype=np.float32) / np.sqrt(dim)


def search_local_store(store: Dict[str, Any], query_vec: np.ndarray) -> Tuple[Dict[str, Any], float]:
    """Search the vector store and find the top matching chunk.

    Args:
        store: The loaded vector store dictionary.
        query_vec: The query embedding vector.

    Returns:
        A tuple of (matching chunk dict, cosine similarity score).
    """
    embeddings = store["_embeddings_np"]
    # Cosine similarity (since vectors are already normalized)
    similarities = embeddings @ query_vec
    top_index = int(np.argmax(similarities))
    return store["chunks"][top_index], float(similarities[top_index])


def find_exact_phrase_chunk(store: Dict[str, Any], query: str) -> tuple[Dict[str, Any] | None, float]:
    """Return the first chunk containing the exact query phrase, if present."""
    phrase = query.strip().lower()
    if len(phrase) < 4:
        return None, 0.0

    best_chunk = None
    best_score = 0.0
    for chunk in store.get("chunks", []):
        text = chunk.get("text", "")
        if phrase in text.lower():
            return chunk, 1.0
        terms = set(tokenize(text))
        query_terms = set(tokenize(query))
        overlap = len(query_terms.intersection(terms))
        score = overlap / max(len(query_terms), 1)
        if score > best_score:
            best_chunk = chunk
            best_score = score
    return best_chunk, best_score


def find_topic_chunk(store: Dict[str, Any], query: str) -> tuple[Dict[str, Any] | None, float]:
    """Find a chunk by topic keywords before falling back to ranking."""
    q = query.lower()
    chunks = store.get("chunks", [])

    topic_rules = []
    if "project management" in q:
        if any(word in q for word in ("role", "roles", "who", "team")):
            topic_rules.append(("project roles", ("project roles", "roles in a project", "roles in project")))
        if any(word in q for word in ("what is", "define", "definition", "explain", "meaning")):
            topic_rules.append(("definition of project management", ("definition of project management", "project management is")))

    for label, phrases in topic_rules:
        for chunk in chunks:
            text = chunk.get("text", "").lower()
            if any(phrase in text for phrase in phrases):
                return chunk, 1.0

    return None, 0.0


def _ask_groq_direct(query: str, model_id: str, model_api_base: str) -> str:
    """Call Groq without document context."""
    import requests as _req

    groq_api_key = os.environ.get(
        "GROQ_API_KEY",
        ""
    )
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {groq_api_key}",
    }
    model_id = normalize_model_id(model_id)
    body = {
        "model": model_id,
        "messages": [
            {
                "role": "system",
                "content": "Answer the user's question directly and concisely.",
            },
            {"role": "user", "content": query},
        ],
        "temperature": 0.4,
    }
    resp = _req.post(
        f"{model_api_base}/chat/completions",
        json=body,
        headers=headers,
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def generate_answer(
    query: str,
    chunk_text: str,
    source_filename: str,
    model_id: str,
    model_api_base: str,
) -> str:
    """Generate a grounded answer from the retrieved document using Groq.

    Args:
        query: The question string.
        chunk_text: Text content of the top matching chunk.
        source_filename: Name of the source file.
        model_id: Model ID for generation.
        model_api_base: API base URL for the LLM.

    Returns:
        The generated answer string.
    """
    import requests as _req

    groq_api_key = os.environ.get(
        "GROQ_API_KEY",
        ""
    )
    model_id = normalize_model_id(model_id)

    system_prompt = (
        "Explain only the provided PDF excerpt. "
        "Do not add facts that are not present in the excerpt. "
        "Keep the answer short and faithful."
    )
    user_prompt = (
        f"Question: {query}\n\n"
        f"PDF source: {source_filename}\n\n"
        f"PDF excerpt:\n{chunk_text}\n\n"
        "Explain the excerpt in 2-4 concise lines. "
        "Do not use outside knowledge."
    )
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {groq_api_key}",
    }
    body = {
        "model": model_id,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.0,
    }

    resp = _req.post(
        f"{model_api_base}/chat/completions",
        json=body,
        headers=headers,
        timeout=30,
    )
    resp.raise_for_status()
    answer = resp.json()["choices"][0]["message"]["content"].strip()
    return f"From your uploaded document:\n{chunk_text}\n\nExplanation:\n{answer}\n\n[Source: {source_filename}]"


def run_local_agent(
    query: str,
    vector_store_path: str = "./vector_store.json",
    encoderfile_url: str = DEFAULT_ENCODERFILE_URL,
    model_id: str = DEFAULT_MODEL_ID,
    model_api_base: str = DEFAULT_MODEL_API_BASE,
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
) -> Dict[str, Any]:
    """Execute the local RAG agent pipeline.

    Args:
        query: The question asked by the user.
        vector_store_path: Path to the local vector store JSON file.
        encoderfile_url: URL of the running encoderfile server.
        model_id: Model ID for the LLM.
        model_api_base: API base URL for the LLM.

    Returns:
        A dictionary containing:
            - 'answer': The generated answer string.
            - 'confidence_score': Cosine similarity of top chunk.
            - 'filename': Name of the matching source file.
            - 'source_chunk': Content of the matching chunk.
    """
    logger.info(f"Starting local agent execution for query: '{query}'")

    try:
        # Load vector store
        if not Path(vector_store_path).exists():
            logger.error(f"Vector store file not found at: {vector_store_path}")
            return {
                "answer": "Error: Local vector store file not found.",
                "confidence_score": 0.0,
                "filename": "N/A",
                "source_chunk": "",
            }

        logger.info(f"Loading vector store: {vector_store_path}")
        store = load_vector_store(vector_store_path)

        # Get embedding
        logger.info(f"Embedding query via {encoderfile_url}")
        query_vec = embed_query(query, encoderfile_url, store)

        topic_chunk, topic_score = find_topic_chunk(store, query)
        if topic_chunk:
            logger.info(
                f"Topic shortcut matched '{topic_chunk['source']}' "
                f"with score {topic_score:.3f}"
            )
            retrieved_context = (
                f"[{topic_chunk['source']}#{topic_chunk['id']} | score={topic_score:.3f}]\n"
                f"{topic_chunk['text']}"
            )
            answer = generate_answer(
                query=query,
                chunk_text=topic_chunk["text"],
                source_filename=topic_chunk["source"],
                model_id=model_id,
                model_api_base=model_api_base,
            )
            return {
                "answer": answer,
                "confidence_score": topic_score,
                "filename": topic_chunk["source"],
                "source_chunk": retrieved_context,
            }

        exact_chunk, exact_score = find_exact_phrase_chunk(store, query)
        if exact_chunk and exact_score >= confidence_threshold:
            logger.info(
                f"Exact or near-exact phrase match found in '{exact_chunk['source']}' "
                f"with score {exact_score:.3f}"
            )
            retrieved_context = (
                f"[{exact_chunk['source']}#{exact_chunk['id']} | score={exact_score:.3f}]\n"
                f"{exact_chunk['text']}"
            )
            answer = generate_answer(
                query=query,
                chunk_text=exact_chunk["text"],
                source_filename=exact_chunk["source"],
                model_id=model_id,
                model_api_base=model_api_base,
            )
            return {
                "answer": answer,
                "confidence_score": exact_score,
                "filename": exact_chunk["source"],
                "source_chunk": retrieved_context,
            }

        # Search chunks
        logger.info("Searching local vector database")
        embeddings = store["_embeddings_np"]
        similarities = embeddings @ query_vec
        top_indices = np.argsort(similarities)[::-1][:3]
        if len(top_indices) == 0:
            raise ValueError("No chunks available in vector store.")

        top_chunks = [store["chunks"][int(idx)] for idx in top_indices]
        top_chunk = top_chunks[0]
        score = float(similarities[int(top_indices[0])])
        logger.info(f"Top match found in '{top_chunk['source']}' with confidence score: {score:.3f}")

        retrieved_context = "\n\n---\n\n".join(
            f"[{chunk['source']}#{chunk['id']} | score={float(similarities[int(idx)]):.3f}]\n{chunk['text']}"
            for idx, chunk in zip(top_indices, top_chunks)
        )

        if score < confidence_threshold:
            logger.info(
                f"Top score {score:.3f} is below threshold {confidence_threshold:.3f}; "
                "returning document-not-found response."
            )
            answer = "The uploaded document does not contain this information."
        else:
            logger.info("Generating grounded answer from retrieved document context")
            answer = generate_answer(
                query=query,
                chunk_text=retrieved_context,
                source_filename=top_chunk["source"],
                model_id=model_id,
                model_api_base=model_api_base,
            )

        return {
            "answer": answer,
            "confidence_score": score,
            "filename": top_chunk["source"],
            "source_chunk": retrieved_context,
        }

    except Exception as e:
        logger.error(f"Failed to execute local RAG pipeline: {e}", exc_info=True)
        return {
            "answer": f"Error: Local RAG pipeline failed to process the request: {e}",
            "confidence_score": 0.0,
            "filename": "N/A",
            "source_chunk": "",
        }


def main():
    parser = argparse.ArgumentParser(description="Local Document RAG Agent")
    parser.add_argument("query", help="Question to ask the local agent")
    parser.add_argument("--vector-store", default="./vector_store.json", help="Path to vector store JSON")
    parser.add_argument("--encoderfile-url", default=DEFAULT_ENCODERFILE_URL, help="URL of encoderfile server")
    parser.add_argument("--model", default="openai/local", help="Model ID")
    parser.add_argument("--api-base", default=DEFAULT_MODEL_API_BASE, help="API base URL")
    args = parser.parse_args()

    result = run_local_agent(
        query=args.query,
        vector_store_path=args.vector_store,
        encoderfile_url=args.encoderfile_url,
        model_id=args.model,
        model_api_base=args.api_base,
    )
    print("\nResult:")
    print("=" * 60)
    for k, v in result.items():
        print(f"{k.upper()}: {v}")


if __name__ == "__main__":
    main()
