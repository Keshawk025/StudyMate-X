#!/usr/bin/env python3
"""
Teacher Agent

This module implements a teacher agent that uses llamafile to explain technical
concepts simply, provide examples, rewrite difficult text, and answer follow-up questions.
"""

import argparse
import logging
import os
from typing import Any, Dict, List, Optional

from tinyagent import AgentConfig, TinyAgent

# Default endpoints falling back to environment variables
DEFAULT_MODEL_API_BASE = os.environ.get("MODEL_API_BASE", os.environ.get("API_BASE", "http://localhost:8086/v1"))

# Set up logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def explain_concept(
    concept: str,
    level: str = "simple",
    model_id: str = "openai/local",
    api_base: str = DEFAULT_MODEL_API_BASE,
) -> str:
    """Explain a technical concept simply using analogies.

    Args:
        concept: The concept to explain (e.g. "recursion").
        level: Simplicity level ("simple", "beginner", "intermediate").
        model_id: Model ID for generation.
        api_base: API base URL for the local LLM.

    Returns:
        The simplified explanation text.
    """
    logger.info(f"Explaining concept: '{concept}' at level '{level}'")

    instructions = (
        "You are an expert technical teacher who excels at explaining complex topics simply.\n"
        f"Explain the following concept for a level of '{level}'.\n"
        "Avoid heavy jargon. Use friendly analogies and relatable real-world examples. "
        "Keep the explanation clear, engaging, and well-structured."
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
        trace = agent.run(concept)
        return getattr(trace, "final_output", str(trace))
    except Exception as e:
        logger.error(f"Failed to explain concept: {e}", exc_info=True)
        return (
            f"Error: Could not explain concept. Llamafile service may be offline.\n"
            f"Details: {e}"
        )


def provide_examples(
    concept: str,
    num_examples: int = 2,
    model_id: str = "openai/local",
    api_base: str = DEFAULT_MODEL_API_BASE,
) -> str:
    """Provide clear, step-by-step examples for a concept.

    Args:
        concept: The technical concept.
        num_examples: Number of examples to generate.
        model_id: Model ID for generation.
        api_base: API base URL for the local LLM.

    Returns:
        A list of examples with explanations.
    """
    logger.info(f"Generating {num_examples} examples for concept: '{concept}'")

    instructions = (
        "You are a teaching assistant. Your goal is to provide clear, concrete, "
        "and practical examples for a technical concept.\n"
        f"Provide exactly {num_examples} distinct examples with step-by-step explanations.\n"
        "Make sure the code snippets or scenarios are easy to follow and walk through."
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
        trace = agent.run(f"Provide examples of {concept}")
        return getattr(trace, "final_output", str(trace))
    except Exception as e:
        logger.error(f"Failed to generate examples: {e}", exc_info=True)
        return (
            f"Error: Could not generate examples. Llamafile service may be offline.\n"
            f"Details: {e}"
        )


def rewrite_explanation(
    text: str,
    target_audience: str = "beginner",
    model_id: str = "openai/local",
    api_base: str = DEFAULT_MODEL_API_BASE,
) -> str:
    """Rewrite a difficult or dense explanation to be more understandable.

    Args:
        text: The original dense technical text.
        target_audience: The audience to target ("beginner", "junior developer", "non-technical").
        model_id: Model ID for generation.
        api_base: API base URL for the local LLM.

    Returns:
        The rewritten simplified text.
    """
    logger.info(f"Rewriting explanation for target audience: '{target_audience}'")

    instructions = (
        "You are a technical editor. Your job is to simplify dense or difficult explanations.\n"
        f"Rewrite the user's text to make it extremely easy to understand for a '{target_audience}'.\n"
        "Break down complex sentences, explain technical terms, and improve overall readability."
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
        trace = agent.run(text)
        return getattr(trace, "final_output", str(trace))
    except Exception as e:
        logger.error(f"Failed to rewrite explanation: {e}", exc_info=True)
        return (
            f"Error: Could not rewrite explanation. Llamafile service may be offline.\n"
            f"Details: {e}"
        )


def answer_followup(
    question: str,
    history: List[Dict[str, str]],
    model_id: str = "openai/local",
    api_base: str = DEFAULT_MODEL_API_BASE,
) -> str:
    """Answer a follow-up question in the context of previous conversation history.

    Args:
        question: The new follow-up question.
        history: A list of dicts representing conversation turns,
                 e.g. [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
        model_id: Model ID for generation.
        api_base: API base URL for the local LLM.

    Returns:
        The answer to the follow-up question.
    """
    logger.info(f"Answering follow-up question: '{question}' with {len(history)} history turns")

    # Format history into a clean string context
    history_lines = []
    for turn in history:
        role = turn.get("role", "user").capitalize()
        content = turn.get("content", "")
        history_lines.append(f"{role}: {content}")
    history_str = "\n".join(history_lines)

    instructions = (
        "You are an engaging teacher answering a student's follow-up question.\n"
        "Use the provided conversation history to maintain context and continuity. "
        "Keep your answer simple, encouraging, and accurate.\n\n"
        f"Conversation History:\n{history_str}"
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
        trace = agent.run(question)
        return getattr(trace, "final_output", str(trace))
    except Exception as e:
        logger.error(f"Failed to answer follow-up: {e}", exc_info=True)
        return (
            f"Error: Could not answer follow-up question. Llamafile service may be offline.\n"
            f"Details: {e}"
        )


def main():
    parser = argparse.ArgumentParser(description="Teacher Agent CLI")
    parser.add_argument(
        "action",
        choices=["explain", "example", "rewrite", "followup"],
        help="Action to perform",
    )
    parser.add_argument(
        "text",
        help="The concept name, explanation text, or question to process",
    )
    parser.add_argument(
        "--level",
        default="simple",
        help="Simplicity level or target audience (default: simple)",
    )
    parser.add_argument(
        "--num-examples",
        type=int,
        default=2,
        help="Number of examples to generate (default: 2)",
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

    if args.action == "explain":
        res = explain_concept(args.text, level=args.level, model_id=args.model, api_base=args.api_base)
    elif args.action == "example":
        res = provide_examples(args.text, num_examples=args.num_examples, model_id=args.model, api_base=args.api_base)
    elif args.action == "rewrite":
        res = rewrite_explanation(args.text, target_audience=args.level, model_id=args.model, api_base=args.api_base)
    elif args.action == "followup":
        # Simulate simple history for demonstration purposes
        mock_history = [
            {"role": "user", "content": "What is recursion?"},
            {"role": "assistant", "content": "Recursion is when a function calls itself to solve a problem."},
        ]
        res = answer_followup(args.text, mock_history, model_id=args.model, api_base=args.api_base)

    print("\nTeacher Agent Response:")
    print("=" * 60)
    print(res)


if __name__ == "__main__":
    main()

