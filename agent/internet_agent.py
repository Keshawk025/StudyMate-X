#!/usr/bin/env python3
"""
Internet Retrieval Agent

This module implements an agent that uses mcpd's web search tools to retrieve
public information from the internet. It operates strictly as a fallback agent
and is never run first.
"""

import agent.patch
import argparse
import json
import logging
import re
from typing import Any, Dict, List

import os
from mcpd import McpdClient
from tinyagent import AgentConfig, TinyAgent

# Default endpoints falling back to environment variables
DEFAULT_MCPD_URL = os.environ.get("MCPD_URL", "http://localhost:8090")
DEFAULT_MODEL_API_BASE = os.environ.get("MODEL_API_BASE", os.environ.get("API_BASE", "https://api.groq.com/openai/v1"))
DEFAULT_MODEL_ID = os.environ.get("MODEL_ID", "openai/llama-3.3-70b-versatile")

# Set up logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# =============================================================================
# AGENT CONFIGURATION
# =============================================================================

INTERNET_AGENT_INSTRUCTIONS = """\
You are an expert web research assistant.
You have access to web search tools (like `ddgs`) to search the web and extract contents.

Your goal is to answer the user's query by searching the web and compiling the results.
You must output your final response as a JSON object containing exactly the following keys:
1. "facts": A list of key factual points answering the query.
2. "urls": A list of source URLs that you visited or retrieved information from.
3. "summaries": A short summary paragraph of the retrieved information.

Ensure your output is valid JSON and nothing else. Do not wrap it in markdown code blocks unless they are specifically `json` fenced code blocks.

Example output:
{
  "facts": [
    "Stripe rate limit is 100 requests per second in production.",
    "Stripe returns HTTP status code 429 when limits are exceeded."
  ],
  "urls": [
    "https://stripe.com/docs/rate-limits"
  ],
  "summaries": "Stripe enforces a standard rate limit of 100 requests per second for most API endpoints, returning a 429 error code when limits are exceeded."
}
"""

# =============================================================================
# INTERNET AGENT IMPLEMENTATION
# =============================================================================

def parse_agent_response(response_text: str) -> Dict[str, Any]:
    """Parse the JSON response from the agent or fall back to regex/defaults.

    Args:
        response_text: The raw response string from the agent.

    Returns:
        A dictionary containing 'facts', 'urls', and 'summaries'.
    """
    clean_text = response_text.strip()

    # Try to find a JSON block if wrapped in markdown code blocks
    json_match = re.search(r"```json\s*(.*?)\s*```", clean_text, re.DOTALL)
    if json_match:
        clean_text = json_match.group(1)

    try:
        data = json.loads(clean_text)
        if isinstance(data, dict):
            # Ensure all required keys exist
            return {
                "facts": data.get("facts", []),
                "urls": data.get("urls", []),
                "summaries": data.get("summaries", ""),
            }
    except json.JSONDecodeError:
        logger.warning("Failed to parse agent response as JSON. Falling back to heuristic parsing.")

    # Heuristic fallback if JSON parsing fails
    # Extract URLs
    urls = re.findall(r"https?://[^\s()<>]+(?:\([\w\d]+\)|([^[:punct:]\s]|/))", response_text)

    # Extract lines as facts
    lines = [line.strip() for line in response_text.split("\n") if line.strip()]
    facts = [
        line
        for line in lines
        if line.startswith("-") or line.startswith("*") or any(char.isdigit() for char in line[:2])
    ]
    if not facts:
        facts = [response_text[:100] + "..."]

    return {
        "facts": facts,
        "urls": list(set(urls)),
        "summaries": response_text,
    }


def run_internet_agent(
    query: str,
    client: McpdClient,
    local_confidence: float,
    threshold: float = 0.5,
    model_id: str = DEFAULT_MODEL_ID,
    model_api_base: str = DEFAULT_MODEL_API_BASE,
) -> Dict[str, Any]:
    """Execute the internet retrieval agent workflow.

    IMPORTANT: This agent should never be run first. It must only be activated
    if local search confidence is below the threshold.

    Args:
        query: The user question.
        client: The mcpd client instance.
        local_confidence: The confidence score from the local document search.
        threshold: The confidence threshold.
        model_id: The LLM model ID.
        model_api_base: The LLM API base URL.

    Returns:
        A dictionary containing:
            - 'facts': List of facts retrieved from the internet.
            - 'urls': List of source URLs.
            - 'summaries': Summary of the retrieved information.

    Raises:
        ValueError: If called with a confidence score equal to or above the threshold.
    """
    # Enforce "Never run first" requirement
    if local_confidence >= threshold:
        logger.error(
            f"Violation: Internet agent called with high local confidence ({local_confidence:.3f} >= {threshold:.3f}). "
            "Local search should have handled this query."
        )
        raise ValueError("Internet agent cannot be run first or when local confidence is high.")

    logger.info(f"Internet agent activated for query: '{query}' (local confidence: {local_confidence:.3f})")

    try:
        # Load all tools from mcpd but filter out the local RAG tool
        all_tools = client.agent_tools()
        tools = [t for t in all_tools if getattr(t, "_server_name", "") != "rag"]
        logger.info(f"Loaded {len(tools)} internet retrieval tools (excluding 'rag' tools).")
    except Exception as e:
        logger.error(f"Failed to load tools from mcpd: {e}")
        tools = []

    try:
        logger.info(f"Creating internet retrieval agent with model {model_id}...")
        api_key = "local"
        if "groq.com" in model_api_base:
            api_key = os.environ.get("GROQ_API_KEY", "")

        agent = TinyAgent.create(
            AgentConfig(
                model_id=model_id,
                api_base=model_api_base,
                api_key=api_key,
                instructions=INTERNET_AGENT_INSTRUCTIONS,
                tools=tools,
            ),
        )

        logger.info("Running internet retrieval agent...")
        agent_trace = agent.run(query)
        response_text = getattr(agent_trace, "final_output", str(agent_trace))

        return parse_agent_response(response_text)

    except Exception as e:
        logger.error(f"Internet retrieval agent failed: {e}", exc_info=True)
        return {
            "facts": [f"Error: Internet retrieval failed: {e}"],
            "urls": [],
            "summaries": "Failed to retrieve information from the web due to an internal error.",
        }


def main():
    parser = argparse.ArgumentParser(description="Internet Retrieval Agent (Fallback)")
    parser.add_argument("query", help="Question to ask the internet agent")
    parser.add_argument("--mcpd-url", default=DEFAULT_MCPD_URL, help="URL of the mcpd daemon")
    parser.add_argument("--local-confidence", type=float, default=0.1, help="Mocked local confidence score")
    parser.add_argument("--threshold", type=float, default=0.5, help="Confidence threshold")
    parser.add_argument("--model", default="openai/local", help="Model ID")
    parser.add_argument("--api-base", default=DEFAULT_MODEL_API_BASE, help="API base URL")
    args = parser.parse_args()

    client = McpdClient(api_endpoint=args.mcpd_url)
    try:
        result = run_internet_agent(
            query=args.query,
            client=client,
            local_confidence=args.local_confidence,
            threshold=args.threshold,
            model_id=args.model,
            model_api_base=args.api_base,
        )
        print("\nResult:")
        print("=" * 60)
        for k, v in result.items():
            print(f"{k.upper()}: {v}")
    except ValueError as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    main()
