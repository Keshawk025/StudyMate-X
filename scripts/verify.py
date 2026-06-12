"""
Verify the RAG pipeline works end-to-end.

Usage:
    uv run python scripts/verify.py "What is the retry policy?"

This script:
1. Embeds the query via encoderfile
2. Searches the local vector store
3. Sends the retrieved context + query to llamafile for generation
4. Prints the grounded answer

This does NOT use mcpd or tinyagent — it's a direct pipeline test
to confirm your models and vector store are working before you
build the agent.
"""

import agent.patch
import argparse
import os
import sys

from agent.local_agent import run_local_agent


def main():
    parser = argparse.ArgumentParser(description="Verify RAG pipeline")
    parser.add_argument("query", help="Question to ask")
    parser.add_argument(
        "--encoderfile-url", default=os.environ.get("ENCODERFILE_URL", "http://localhost:8085")
    )
    parser.add_argument(
        "--model-api-base", default=os.environ.get("MODEL_API_BASE", os.environ.get("API_BASE", "https://api.groq.com/openai/v1"))
    )
    parser.add_argument(
        "--vector-store", default="./vector_store.json"
    )
    parser.add_argument(
        "--model", default=os.environ.get("MODEL_ID", "openai/llama-3.3-70b-versatile")
    )
    args = parser.parse_args()

    print(f"Running end-to-end local RAG pipeline verification for query: '{args.query}'")
    result = run_local_agent(
        query=args.query,
        vector_store_path=args.vector_store,
        encoderfile_url=args.encoderfile_url,
        model_id=args.model,
        model_api_base=args.model_api_base,
    )

    print("\n" + "=" * 60)
    print("VERIFICATION RESULT:")
    print("=" * 60)
    for k, v in result.items():
        print(f"{k.upper()}: {v}")


if __name__ == "__main__":
    main()
