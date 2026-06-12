#!/usr/bin/env python3
"""
Quiz Generator Agent

This module implements a quiz agent that uses llamafile to generate MCQs,
True/False, and Short-Answer questions based on a provided document context.
"""

import agent.patch
import argparse
import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from tinyagent import AgentConfig, TinyAgent

# Default endpoints falling back to environment variables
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

QUIZ_AGENT_INSTRUCTIONS = """\
You are an expert technical educator and quiz generator.
Your job is to generate a set of educational questions based ONLY on the provided document context.

Supported question types:
- "mcq": Multiple-choice question with exactly 4 options.
- "tf": True or False question.
- "short": Short-answer question.

You must output your final response as a JSON array where each element is a question object with the following keys:
1. "type": "mcq", "tf", or "short"
2. "question": The question text
3. "options": List of 4 option strings (only required for "mcq", leave empty or omit for other types)
4. "answer": The correct answer string
5. "explanation": A brief explanation of the correct answer based on the context

Ensure your output is valid JSON and nothing else. Do not wrap it in markdown code blocks unless they are specifically `json` fenced code blocks.

Example output:
[
  {
    "type": "mcq",
    "question": "What is the default rate limit of Stripe?",
    "options": ["10 requests/sec", "50 requests/sec", "100 requests/sec", "500 requests/sec"],
    "answer": "100 requests/sec",
    "explanation": "Stripe has a default rate limit of 100 requests/sec per merchant."
  },
  {
    "type": "tf",
    "question": "True or False: The circuit breaker resets after 3 consecutive successful probes.",
    "answer": "True",
    "explanation": "According to the circuit breaker configuration, the breaker resets after 3 consecutive successful probes."
  }
]
"""

# =============================================================================
# QUIZ AGENT IMPLEMENTATION
# =============================================================================

def parse_quiz_response(response_text: str) -> List[Dict[str, Any]]:
    """Parse the JSON response from the quiz agent or fall back to heuristic parsing.

    Args:
        response_text: The raw response string from the agent.

    Returns:
        A list of dictionaries representing the quiz questions.
    """
    clean_text = response_text.strip()

    # Try to find a JSON block if wrapped in markdown code blocks
    json_match = re.search(r"```json\s*(.*?)\s*```", clean_text, re.DOTALL)
    if json_match:
        clean_text = json_match.group(1)

    try:
        data = json.loads(clean_text)
        if isinstance(data, list):
            # Validate structure of elements
            validated = []
            for item in data:
                if isinstance(item, dict) and "type" in item and "question" in item and "answer" in item:
                    validated.append({
                        "type": item["type"],
                        "question": item["question"],
                        "options": item.get("options", []),
                        "answer": item["answer"],
                        "explanation": item.get("explanation", ""),
                    })
            return validated
    except json.JSONDecodeError:
        logger.warning("Failed to parse quiz response as JSON. Falling back to simple heuristic parsing.")

    # Heuristic fallback if JSON parsing fails
    lines = [line.strip() for line in response_text.split("\n") if line.strip()]
    questions = []
    current_q = None

    for line in lines:
        if line.lower().startswith("question:") or line.startswith("?") or line.startswith("-"):
            if current_q:
                questions.append(current_q)
            current_q = {
                "type": "short",
                "question": line,
                "options": [],
                "answer": "Please see context.",
                "explanation": "",
            }
        elif current_q and line.lower().startswith("answer:"):
            current_q["answer"] = line

    if current_q:
        questions.append(current_q)

    if not questions:
        questions.append({
            "type": "short",
            "question": "Could not parse quiz. Please review the raw output.",
            "options": [],
            "answer": response_text[:100] + "...",
            "explanation": "",
        })

    return questions


def generate_quiz(
    context: str,
    num_questions: int = 3,
    question_types: List[str] = ["mcq", "tf", "short"],
    model_id: str = DEFAULT_MODEL_ID,
    api_base: str = DEFAULT_MODEL_API_BASE,
) -> List[Dict[str, Any]]:
    """Generate quiz questions based on the provided document context.

    Args:
        context: Document text to base the quiz questions on.
        num_questions: Number of questions to generate.
        question_types: List of question types to generate ("mcq", "tf", "short").
        model_id: Model ID for generation.
        api_base: API base URL for the local LLM.

    Returns:
        A list of dictionaries representing the quiz questions.
    """
    logger.info(f"Generating a quiz with {num_questions} questions from types: {question_types}")

    prompt = (
        f"Generate exactly {num_questions} questions of types: {question_types} "
        f"based ONLY on the following context. Ensure all questions are solvable "
        f"from the context provided.\n\n"
        f"Context:\n{context}"
    )

    try:
        api_key = "local"
        if "groq.com" in api_base:
            api_key = os.environ.get("GROQ_API_KEY", "")

        agent = TinyAgent.create(
            AgentConfig(
                model_id=model_id,
                api_base=api_base,
                api_key=api_key,
                instructions=QUIZ_AGENT_INSTRUCTIONS,
                tools=[],  # Offline generation
            ),
        )

        logger.info("Running quiz generator agent...")
        trace = agent.run(prompt)
        response_text = getattr(trace, "final_output", str(trace))

        return parse_quiz_response(response_text)

    except Exception as e:
        logger.error(f"Quiz generator failed: {e}", exc_info=True)
        return [
            {
                "type": "short",
                "question": f"Error: Failed to generate quiz: {e}",
                "options": [],
                "answer": "N/A",
                "explanation": "Llamafile service may be offline or misconfigured.",
            }
        ]


def main():
    parser = argparse.ArgumentParser(description="Quiz Generator CLI")
    parser.add_argument(
        "context",
        help="Context text or path to a text file to generate the quiz from",
    )
    parser.add_argument(
        "--num-questions",
        type=int,
        default=3,
        help="Number of questions to generate (default: 3)",
    )
    parser.add_argument(
        "--types",
        nargs="+",
        default=["mcq", "tf", "short"],
        help="Question types to generate (default: mcq tf short)",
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

    result = generate_quiz(
        context=context_text,
        num_questions=args.num_questions,
        question_types=args.types,
        model_id=args.model,
        api_base=args.api_base,
    )

    print("\nQuiz Agent Results:")
    print("=" * 60)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
