#!/usr/bin/env python3
"""
Revision Agent

This module implements an educational assistant that generates summaries,
bullet notes, flashcards, and key points from retrieved document context.
"""

import argparse
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

from tinyagent import AgentConfig, TinyAgent

# Set up logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Default model API base falling back to environment variables
DEFAULT_MODEL_API_BASE = os.environ.get("MODEL_API_BASE", os.environ.get("API_BASE", "http://localhost:8086/v1"))


def generate_summary(
    context: str,
    model_id: str = "openai/local",
    api_base: str = DEFAULT_MODEL_API_BASE,
) -> str:
    """Generate a clean and cohesive summary paragraph from context.

    Args:
        context: Retrieved document context.
        model_id: Model ID for generation.
        api_base: API base URL for the local LLM.

    Returns:
        The generated summary.
    """
    logger.info("Generating revision summary from context")

    instructions = (
        "You are a technical editor. Synthesize a clean, cohesive, and concise "
        "summary of the provided text. Highlight the main objective and overall structure."
    )

    try:
        agent = TinyAgent.create(
            AgentConfig(
                model_id=model_id,
                api_base=api_base,
                api_key="local",
                instructions=instructions,
                tools=[],
            ),
        )
        trace = agent.run(context)
        return getattr(trace, "final_output", str(trace))
    except Exception as e:
        logger.error(f"Failed to generate summary: {e}", exc_info=True)
        return f"Error: Failed to generate summary: {e}"


def generate_bullet_notes(
    context: str,
    model_id: str = "openai/local",
    api_base: str = DEFAULT_MODEL_API_BASE,
) -> List[str]:
    """Generate a list of structured study bullet notes from context.

    Args:
        context: Retrieved document context.
        model_id: Model ID for generation.
        api_base: API base URL for the local LLM.

    Returns:
        A list of study notes.
    """
    logger.info("Generating bullet notes from context")

    instructions = (
        "You are a study assistant. Generate a clear list of bulleted notes "
        "summarizing key technical details from the provided text.\n"
        "Each note should be a separate line starting with a bullet marker (e.g. '-')."
    )

    try:
        agent = TinyAgent.create(
            AgentConfig(
                model_id=model_id,
                api_base=api_base,
                api_key="local",
                instructions=instructions,
                tools=[],
            ),
        )
        trace = agent.run(context)
        output_text = getattr(trace, "final_output", str(trace))

        # Parse text into a list of bullet points
        lines = [line.strip() for line in output_text.split("\n") if line.strip()]
        notes = []
        for line in lines:
            # Strip common bullet symbols
            clean_line = re.sub(r"^[-*•\d\.\s]+", "", line).strip()
            if clean_line:
                notes.append(clean_line)

        return notes if notes else [output_text]
    except Exception as e:
        logger.error(f"Failed to generate bullet notes: {e}", exc_info=True)
        return [f"Error: Failed to generate bullet notes: {e}"]


def generate_flashcards(
    context: str,
    model_id: str = "openai/local",
    api_base: str = DEFAULT_MODEL_API_BASE,
) -> List[Dict[str, str]]:
    """Generate a list of flashcard Q&A objects from context.

    Args:
        context: Retrieved document context.
        model_id: Model ID for generation.
        api_base: API base URL for the local LLM.

    Returns:
        A list of dicts containing 'front' (question) and 'back' (answer).
    """
    logger.info("Generating flashcards from context")

    instructions = (
        "You are an educational designer. Generate flashcards (Question and Answer pairs) "
        "based on the provided text.\n"
        "You must output your final response as a JSON array where each element is an object "
        "containing exactly these keys:\n"
        "1. 'front': The question or term to review.\n"
        "2. 'back': The answer or explanation.\n\n"
        "Ensure your output is valid JSON and nothing else. Do not wrap it in markdown code blocks."
    )

    try:
        agent = TinyAgent.create(
            AgentConfig(
                model_id=model_id,
                api_base=api_base,
                api_key="local",
                instructions=instructions,
                tools=[],
            ),
        )
        trace = agent.run(context)
        response_text = getattr(trace, "final_output", str(trace)).strip()

        # Clean markdown code fences if present
        json_match = re.search(r"```json\s*(.*?)\s*```", response_text, re.DOTALL)
        if json_match:
            response_text = json_match.group(1)

        try:
            data = json.loads(response_text)
            if isinstance(data, list):
                validated = []
                for item in data:
                    if isinstance(item, dict) and "front" in item and "back" in item:
                        validated.append({
                            "front": item["front"],
                            "back": item["back"]
                        })
                return validated
        except json.JSONDecodeError:
            logger.warning("Failed to parse flashcards as JSON. Falling back to line-based parsing.")

        # Fallback line-based parsing
        cards = []
        lines = [line.strip() for line in response_text.split("\n") if line.strip()]
        current_card = {}
        for line in lines:
            if line.lower().startswith("q:") or line.lower().startswith("question:"):
                if "front" in current_card:
                    cards.append(current_card)
                current_card = {"front": re.sub(r"^(q:|question:)\s*", "", line, flags=re.IGNORECASE).strip()}
            elif (line.lower().startswith("a:") or line.lower().startswith("answer:")) and "front" in current_card:
                current_card["back"] = re.sub(r"^(a:|answer:)\s*", "", line, flags=re.IGNORECASE).strip()
                cards.append(current_card)
                current_card = {}

        if not cards:
            cards.append({
                "front": "Review key details in the context",
                "back": response_text[:150] + "..."
            })
        return cards

    except Exception as e:
        logger.error(f"Failed to generate flashcards: {e}", exc_info=True)
        return [{"front": f"Error generating flashcards", "back": str(e)}]


def generate_key_points(
    context: str,
    model_id: str = "openai/local",
    api_base: str = DEFAULT_MODEL_API_BASE,
) -> List[str]:
    """Generate a list of core key points and takeaways from context.

    Args:
        context: Retrieved document context.
        model_id: Model ID for generation.
        api_base: API base URL for the local LLM.

    Returns:
        A list of key points.
    """
    logger.info("Generating key points from context")

    instructions = (
        "You are a technical analyst. Identify and generate the core key points "
        "and takeaways from the provided text.\n"
        "Return each point on a new line starting with a number (e.g. '1. ')."
    )

    try:
        agent = TinyAgent.create(
            AgentConfig(
                model_id=model_id,
                api_base=api_base,
                api_key="local",
                instructions=instructions,
                tools=[],
            ),
        )
        trace = agent.run(context)
        output_text = getattr(trace, "final_output", str(trace))

        # Parse text into a list of key points
        lines = [line.strip() for line in output_text.split("\n") if line.strip()]
        points = []
        for line in lines:
            clean_line = re.sub(r"^\d+\.\s*", "", line).strip()
            if clean_line:
                points.append(clean_line)

        return points if points else [output_text]
    except Exception as e:
        logger.error(f"Failed to generate key points: {e}", exc_info=True)
        return [f"Error: Failed to generate key points: {e}"]


def main():
    parser = argparse.ArgumentParser(description="Revision Agent CLI")
    parser.add_argument(
        "action",
        choices=["summary", "notes", "flashcards", "points"],
        help="Revision format to generate",
    )
    parser.add_argument(
        "context",
        help="Context text or path to a text file to generate revision materials from",
    )
    parser.add_argument(
        "--model",
        default="openai/local",
        help="Model ID",
    )
    parser.add_argument(
        "--api-base",
        default=DEFAULT_MODEL_API_BASE,
        help="API base URL",
    )
    args = parser.parse_args()

    # Load context from file if path exists, otherwise treat as literal string
    context_text = args.context
    if os.path.exists(args.context):
        with open(args.context, "r", encoding="utf-8") as f:
            context_text = f.read()

    if args.action == "summary":
        result = generate_summary(context_text, model_id=args.model, api_base=args.api_base)
        print("\nSummary:")
        print("=" * 60)
        print(result)
    elif args.action == "notes":
        result = generate_bullet_notes(context_text, model_id=args.model, api_base=args.api_base)
        print("\nBullet Notes:")
        print("=" * 60)
        for note in result:
            print(f"- {note}")
    elif args.action == "flashcards":
        result = generate_flashcards(context_text, model_id=args.model, api_base=args.api_base)
        print("\nFlashcards:")
        print("=" * 60)
        print(json.dumps(result, indent=2))
    elif args.action == "points":
        result = generate_key_points(context_text, model_id=args.model, api_base=args.api_base)
        print("\nKey Points:")
        print("=" * 60)
        for i, point in enumerate(result, 1):
            print(f"{i}. {point}")


if __name__ == "__main__":
    main()
