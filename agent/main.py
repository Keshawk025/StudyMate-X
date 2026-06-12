"""
Know Your Docs — Agent

This script implements a Router Agent orchestration loop:
1. Runs the Local Agent to search local indexed documents.
2. If confidence (similarity score) is high, returns the local answer.
3. If confidence is low, falls back to the Internet Retrieval Agent.
"""

import argparse
import logging
import os
import sys
from pathlib import Path

# Add parent directory to path to support imports if run directly
sys.path.insert(0, str(Path(__file__).parent.parent))

from mcpd import McpdClient
from agent.local_agent import run_local_agent
from agent.internet_agent import run_internet_agent

# Set up logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION — edit these to customize your agent
# =============================================================================

# The mcpd daemon endpoint
MCPD_URL = "http://localhost:8090"

# Local vector store path
VECTOR_STORE_PATH = "./vector_store.json"

# Local encoderfile service URL
ENCODERFILE_URL = "http://localhost:8085"

# Local llamafile models configuration
MODEL_ID = "openai/local"
MODEL_API_BASE = "http://localhost:8086/v1"

# Default confidence threshold for routing
CONFIDENCE_THRESHOLD = 0.5


def run_agent(query: str, model_id: str, threshold: float = CONFIDENCE_THRESHOLD) -> None:
    """Run the Router Agent orchestration.

    Args:
        query: The question to ask.
        model_id: The model ID for LLM generation.
        threshold: Confidence threshold for routing decisions.
    """
    logger.info(f"Router Agent received query: '{query}'")

    # 1. Search local documents and measure confidence
    local_result = run_local_agent(
        query=query,
        vector_store_path=VECTOR_STORE_PATH,
        encoderfile_url=ENCODERFILE_URL,
        model_id=model_id,
        model_api_base=MODEL_API_BASE,
    )

    confidence = local_result.get("confidence_score", 0.0)

    # 2. Check confidence threshold
    if confidence >= threshold:
        logger.info(
            f"Local search confidence ({confidence:.3f}) >= threshold ({threshold:.3f}). "
            "Routing to local answer."
        )

        print("\nAgent Response:")
        print("=" * 60)
        print(f"[Source: {local_result['filename']} | Confidence: {confidence:.3f}]")
        print("\nAnswer:")
        print(local_result["answer"])

        try:
            from database.history_db import add_history_entry
            add_history_entry(
                question=query,
                answer=local_result["answer"],
                confidence=confidence,
                source_type="local",
                urls_used=[local_result["filename"]],
            )
        except Exception as e:
            logger.error(f"Failed to save history: {e}")
    else:
        logger.info(
            f"Local search confidence ({confidence:.3f}) < threshold ({threshold:.3f}). "
            "Routing to internet retrieval fallback."
        )

        client = McpdClient(api_endpoint=MCPD_URL)
        internet_result = run_internet_agent(
            query=query,
            client=client,
            local_confidence=confidence,
            threshold=threshold,
            model_id=model_id,
            model_api_base=MODEL_API_BASE,
        )

        print("\nAgent Response (Internet Retrieval):")
        print("=" * 60)
        print("\nSummary:")
        print(internet_result.get("summaries", ""))
        print("\nKey Facts:")
        for fact in internet_result.get("facts", []):
            print(f"- {fact}")
        print("\nSources:")
        for url in internet_result.get("urls", []):
            print(f"- {url}")

        try:
            from database.history_db import add_history_entry
            add_history_entry(
                question=query,
                answer=internet_result.get("summaries", ""),
                confidence=confidence,
                source_type="internet",
                urls_used=internet_result.get("urls", []),
            )
        except Exception as e:
            logger.error(f"Failed to save history: {e}")



def main():
    parser = argparse.ArgumentParser(description="Know Your Docs Router Agent")
    parser.add_argument(
        "query",
        nargs="?",
        default="What is our retry policy for failed payments?",
        help="Question to ask the agent",
    )
    parser.add_argument(
        "--model",
        default=MODEL_ID,
        help="Model ID for generation",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=CONFIDENCE_THRESHOLD,
        help="Confidence threshold for local search routing (default: 0.5)",
    )
    args = parser.parse_args()

    run_agent(args.query, args.model, args.threshold)


if __name__ == "__main__":
    main()
