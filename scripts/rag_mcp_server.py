"""
RAG MCP Server — exposes local document search as an MCP tool.

This script runs as a stdio MCP server managed by mcpd. It loads the
vector store created by ingest.py and exposes a `search_docs` tool
that agents can call to search your private documents.

The search flow:
1. Receive a query from the agent via MCP
2. Local retrieval first
3. Confidence check (max similarity score)
4. Internet fallback if score is below threshold
5. Llamafile synthesis using retrieved context

Usage (standalone for testing):
    uv run python scripts/rag_mcp_server.py

In production, mcpd manages this server via .mcpd.toml.

Environment variables:
    ENCODERFILE_URL  — URL of the encoderfile embedding server (default: http://localhost:8085)
    VECTOR_STORE     — Path to the vector store JSON file (default: ./vector_store.json)
    TOP_K            — Number of results to return (default: 5)
"""

import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import requests

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from agent.rag_utils import extractive_answer

# --- Logging Configuration ---
# MCP servers MUST log to stderr because stdout is reserved for JSON-RPC messages.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("rag_mcp_server")

# --- Configuration ---
ENCODERFILE_URL = os.environ.get("ENCODERFILE_URL", "http://localhost:8085")
_SCRIPT_ROOT = Path(__file__).resolve().parent.parent
_CWD_STORE = Path.cwd() / "vector_store.json"
_SCRIPT_STORE = _SCRIPT_ROOT / "vector_store.json"
_DEFAULT_STORE = _CWD_STORE if _CWD_STORE.exists() else _SCRIPT_STORE
VECTOR_STORE_PATH = os.environ.get("VECTOR_STORE", str(_DEFAULT_STORE))
TOP_K = int(os.environ.get("TOP_K", "5"))

# Confidence threshold for routing decision
CONFIDENCE_THRESHOLD = 0.5


def load_vector_store(path: str) -> dict:
    """Load the vector store from disk."""
    with open(path) as f:
        store = json.load(f)

    # Convert embeddings to numpy for fast similarity search
    store["_embeddings_np"] = np.array(store["embeddings"], dtype=np.float32)
    return store


def tokenize(text: str) -> list[str]:
    return re.findall(r"\b\w+\b", text.lower())


def embed_query_tfidf(query: str, store: dict) -> np.ndarray:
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


def embed_query(query: str, store: dict = None) -> np.ndarray:
    """Embed a query string using the encoderfile REST API with TF-IDF fallback."""
    try:
        response = requests.post(
            f"{ENCODERFILE_URL}/predict",
            json={"inputs": [query], "normalize": True},
            headers={"Content-Type": "application/json"},
            timeout=2,
        )
        response.raise_for_status()
        data = response.json()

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
        logger.warning(f"Could not connect to encoderfile embedding server ({e}). Using local TF-IDF fallback embedding.")
        if store:
            return embed_query_tfidf(query, store)
        else:
            dim = 384
            return np.ones(dim, dtype=np.float32) / np.sqrt(dim)


def search(store: dict, query: str, top_k: int = TOP_K) -> list[dict]:
    """Search the vector store for chunks similar to the query."""
    query_vec = embed_query(query, store)
    embeddings = store["_embeddings_np"]

    # Cosine similarity (vectors are already normalized)
    similarities = embeddings @ query_vec

    # Get top-k indices
    top_indices = np.argsort(similarities)[::-1][:top_k]

    results = []
    for idx in top_indices:
        chunk = store["chunks"][idx]
        results.append(
            {
                "source": chunk["source"],
                "chunk_id": chunk["id"],
                "text": chunk["text"],
                "score": float(similarities[idx]),
            }
        )

    return results


def direct_ddg_search(query: str) -> str:
    """Query DuckDuckGo Lite directly and extract text snippets if mcpd is offline.

    Args:
        query: Search query string.

    Returns:
        Concatenated text snippets from DuckDuckGo search.
    """
    logger.info(f"Initiating direct DDG search fallback for query: '{query}'")
    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            )
        }
        url = "https://lite.duckduckgo.com/lite/"
        response = requests.post(url, data={"q": query}, headers=headers, timeout=10)
        response.raise_for_status()

        # Extract result-snippets from class structure in the lite search version
        snippets = re.findall(
            r'<td class="result-snippet">\s*(.*?)\s*</td>', response.text, re.DOTALL
        )

        cleaned_snippets = []
        for snip in snippets[:3]:
            # Remove raw HTML tags
            clean = re.sub(r"<[^>]+>", "", snip).strip()
            # Unescape basic HTML entities
            clean = (
                clean.replace("&quot;", '"')
                .replace("&amp;", "&")
                .replace("&lt;", "<")
                .replace("&gt;", ">")
            )
            cleaned_snippets.append(clean)

        if cleaned_snippets:
            return "\n\n".join(cleaned_snippets)
    except Exception as e:
        logger.warning(f"Direct DuckDuckGo search fallback failed: {e}")
    return ""


def synthesize_answer(
    query: str,
    context: str,
    is_local: bool,
    model_api_base: str = None,
) -> str:
    """Synthesize a final response using LLM based on context.

    Args:
        query: The user query string.
        context: Context text retrieved from search results.
        is_local: Boolean indicating if context came from local documents.
        model_api_base: Base URL for LLM.

    Returns:
        The synthesized response text.
    """
    logger.info("Using extractive document-only synthesis")
    source_type = "internal documentation" if is_local else "public web search"
    label = "retrieved internal documentation" if is_local else "retrieved web context"
    return extractive_answer(query, context, source_label=label)


# --- MCP Server ---

app = Server("rag")

# Load vector store at startup
try:
    vector_store = load_vector_store(VECTOR_STORE_PATH)
    print(
        f"Loaded vector store: {vector_store['metadata']['num_chunks']} chunks",
        file=sys.stderr,
    )
except FileNotFoundError:
    print(
        f"WARNING: Vector store not found at {VECTOR_STORE_PATH}. "
        "Run scripts/ingest.py first.",
        file=sys.stderr,
    )
    vector_store = None


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="search_docs",
            description=(
                "Search through private local documents. If local documents do not "
                "contain the answer or have low confidence, it falls back to public web "
                "search. The output is synthesized using the local LLM."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Natural language search query",
                    },
                },
                "required": ["query"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    if name != "search_docs":
        return [TextContent(type="text", text=f"Unknown tool: {name}")]

    if vector_store is None:
        return [
            TextContent(
                type="text",
                text="Error: Vector store not loaded. Run scripts/ingest.py first.",
            )
        ]

    query = arguments.get("query", "")
    if not query:
        return [TextContent(type="text", text="Error: 'query' parameter is required.")]

    logger.info(f"Processing query: '{query}'")

    # 1. Local Retrieval First
    logger.info("Performing local vector search")
    try:
        local_results = search(vector_store, query)
    except Exception as e:
        logger.error(f"Local document retrieval failed: {e}")
        local_results = []

    # 2. Confidence Check
    confidence_score = 0.0
    if local_results:
        confidence_score = max(r["score"] for r in local_results)

    logger.info(f"Max local similarity score: {confidence_score:.3f}")

    is_local = True
    context_text = ""
    retrieved_info = ""

    if confidence_score >= CONFIDENCE_THRESHOLD:
        logger.info(
            f"Confidence score {confidence_score:.3f} >= threshold {CONFIDENCE_THRESHOLD:.3f}. "
            "Routing to local document context."
        )
        # Format local results for context
        formatted = []
        for r in local_results:
            formatted.append(
                f"[Source: {r['source']} | Score: {r['score']:.3f}]\n{r['text']}"
            )
        retrieved_info = "\n\n---\n\n".join(formatted)
        context_text = retrieved_info
    else:
        # 3. Internet Fallback
        logger.info(
            f"Confidence score {confidence_score:.3f} < threshold {CONFIDENCE_THRESHOLD:.3f}. "
            "Routing to internet fallback."
        )
        is_local = False

        mcpd_success = False
        try:
            # Query the ddgs server via mcpd endpoint
            # mcpd returns a plain JSON value (string, list, or dict) — not {"content": [...]}
            ddg_url = "http://localhost:8090/api/v1/servers/ddgs/tools/search_text"
            response = requests.post(
                ddg_url,
                json={"query": query},
                headers={"Content-Type": "application/json"},
                timeout=10,
            )
            logger.info(f"mcpd ddgs response status: {response.status_code}")
            if response.status_code == 200:
                raw = response.json()
                # mcpd wraps the MCP tool result as a plain JSON value:
                # - It may be a list of result dicts, a string, or a nested list
                if isinstance(raw, list) and raw:
                    # List of result dicts with 'title', 'href', 'body'
                    parts = []
                    for item in raw:
                        if isinstance(item, dict):
                            title = item.get("title", "")
                            body = item.get("body", item.get("snippet", ""))
                            href = item.get("href", item.get("url", ""))
                            parts.append(f"{title}\n{body}\nURL: {href}")
                        else:
                            parts.append(str(item))
                    web_text = "\n\n".join(parts)
                elif isinstance(raw, str) and raw.strip() and raw.strip() != '[]':
                    web_text = raw
                elif isinstance(raw, dict):
                    # MCP-style {"content": [{"text": ...}]}
                    if "content" in raw and isinstance(raw["content"], list):
                        web_text = raw["content"][0].get("text", "")
                    else:
                        web_text = str(raw)
                else:
                    web_text = ""
                    logger.warning(f"mcpd ddgs returned empty or unrecognised response: {raw!r}")

                if web_text:
                    retrieved_info = f"[Source: DuckDuckGo via mcpd.ddgs]\n{web_text}"
                    context_text = web_text
                    mcpd_success = True
                    logger.info("Successfully retrieved search results via mcpd ddgs server.")
        except Exception as e:
            logger.warning(f"Failed to query ddgs tool via mcpd: {e}")

        if not mcpd_success:
            logger.info("Falling back to direct DuckDuckGo search")
            direct_text = direct_ddg_search(query)
            if direct_text:
                retrieved_info = f"[Source: Direct DDG Search]\n{direct_text}"
                context_text = direct_text
                logger.info("Successfully retrieved search results via direct DDG fallback.")
            else:
                logger.warning("All internet retrieval fallback options failed.")
                retrieved_info = (
                    "[Source: Internet Fallback Failed] No public information could be retrieved."
                )
                context_text = "No public search results available."

    # 4. llamafile synthesis
    logger.info("Synthesizing final answer using llamafile")
    synthesized_answer = synthesize_answer(query, context_text, is_local)

    # Save to history database
    try:
        from database.history_db import add_history_entry
        urls = []
        if is_local:
            urls = [r["source"] for r in local_results]
        else:
            # Try to extract domain or search server name
            urls = ["mcpd.ddgs"]
        add_history_entry(
            question=query,
            answer=synthesized_answer,
            confidence=confidence_score,
            source_type="local" if is_local else "internet",
            urls_used=urls,
        )
    except Exception as e:
        logger.error(f"Failed to record history entry in MCP server: {e}")

    # Format the final response to preserve compatibility
    output = (
        f"=== SYNTHESIZED ANSWER ===\n"
        f"{synthesized_answer}\n\n"
        f"=== RETRIEVED CONTEXT ===\n"
        f"{retrieved_info}"
    )

    return [TextContent(type="text", text=output)]



async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


def sync_main():
    import asyncio

    asyncio.run(main())


if __name__ == "__main__":
    sync_main()

