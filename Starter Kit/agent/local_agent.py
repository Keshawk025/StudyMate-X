#!/usr/bin/env python3
"""
Local RAG Agent

This module implements a private local agent that searches local indexed documents,
calculates similarity scores using the local encoderfile embeddings, and generates
answers using the local llamafile LLM, without accessing the internet.
"""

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
DEFAULT_MODEL_API_BASE = os.environ.get("MODEL_API_BASE", os.environ.get("API_BASE", "http://localhost:8086/v1"))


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


def embed_query(query: str, encoderfile_url: str) -> np.ndarray:
    """Embed the query string using the local encoderfile REST API.

    Args:
        query: The question string.
        encoderfile_url: URL of the running encoderfile REST API server.

    Returns:
        A numpy array containing the query's embedding vector.

    Raises:
        requests.exceptions.RequestException: If the HTTP request fails.
        ValueError: If response structure is unexpected.
    """
    response = requests.post(
        f"{encoderfile_url}/predict",
        json={"inputs": [query], "normalize": True},
        headers={"Content-Type": "application/json"},
        timeout=10,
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


def generate_answer(
    query: str,
    chunk_text: str,
    source_filename: str,
    model_id: str,
    model_api_base: str,
) -> str:
    """Generate an answer using the local LLM using only the retrieved context.

    Args:
        query: The question string.
        chunk_text: Text content of the top matching chunk.
        source_filename: Name of the source file.
        model_id: Model ID for generation.
        model_api_base: API base URL for the local LLM.

    Returns:
        The generated answer string.
    """
    instructions = (
        "You are a helpful and private internal documentation assistant.\n"
        "Answer the user's question using ONLY the provided document context.\n"
        "If the answer cannot be found in the context, say that you don't know.\n"
        "Do not use any external information or access the internet.\n\n"
        f"Document Source: {source_filename}\n"
        f"Document Context:\n{chunk_text}"
    )

    agent = TinyAgent.create(
        AgentConfig(
            model_id=model_id,
            api_base=model_api_base,
            api_key="local",
            instructions=instructions,
            tools=[],  # No tools allowed, offline answering only
        ),
    )

    trace = agent.run(query)
    return getattr(trace, "final_output", str(trace))


def run_local_agent(
    query: str,
    vector_store_path: str = "./vector_store.json",
    encoderfile_url: str = DEFAULT_ENCODERFILE_URL,
    model_id: str = "openai/local",
    model_api_base: str = DEFAULT_MODEL_API_BASE,
) -> Dict[str, Any]:
    """Execute the local RAG agent pipeline.

    Args:
        query: The question asked by the user.
        vector_store_path: Path to the local vector store JSON file.
        encoderfile_url: URL of the running encoderfile server.
        model_id: Model ID for the local LLM.
        model_api_base: API base URL for the local LLM.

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
        query_vec = embed_query(query, encoderfile_url)

        # Search chunks
        logger.info("Searching local vector database")
        top_chunk, score = search_local_store(store, query_vec)
        logger.info(f"Top match found in '{top_chunk['source']}' with confidence score: {score:.3f}")

        # Generate local answer
        logger.info("Generating answer from local LLM")
        answer = generate_answer(
            query=query,
            chunk_text=top_chunk["text"],
            source_filename=top_chunk["source"],
            model_id=model_id,
            model_api_base=model_api_base,
        )

        return {
            "answer": answer,
            "confidence_score": score,
            "filename": top_chunk["source"],
            "source_chunk": top_chunk["text"],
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

