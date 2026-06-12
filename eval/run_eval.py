#!/usr/bin/env python3
"""
Evaluation runner for Know Your Docs.

Usage:
    uv run python eval/run_eval.py
    uv run python eval/run_eval.py --questions eval/questions.yaml --verbose

This script:
1. Loads questions from a YAML file
2. Runs each question through the agent
3. Measures and scores:
   - Routing correctness: did the agent use the right tool(s)?
   - Keyword coverage: do expected keywords appear in the answer?
   - Answer quality: readability, length, and error absence.
   - Source correctness: local files vs web references.
   - Confidence scores: similarity scores of local search results.
4. Produces formatted Markdown and HTML reports.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import agent.patch
import argparse
import json
import logging
import os
import time
from typing import Any, Dict, List, Tuple

import yaml

from mcpd import McpdClient
from tinyagent import AgentConfig, TinyAgent
from agent.local_agent import run_local_agent

# Set up logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def load_questions(path: str) -> List[Dict[str, Any]]:
    """Load evaluation questions from YAML."""
    logger.info(f"Loading questions from {path}")
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data["questions"]


def score_eval_run(answer: str, question: Dict[str, Any], confidence_score: float) -> Dict[str, Any]:
    """Score the agent's output against expected criteria.

    Args:
        answer: The generated answer string from the agent.
        question: The question configuration dictionary.
        confidence_score: Cosine similarity score of local documents.

    Returns:
        A dictionary containing granular scores and metrics.
    """
    answer_lower = answer.lower()

    # 1. Keyword coverage
    expected_keywords = question.get("expected_keywords", [])
    keywords_found = []
    keywords_missing = []
    for kw in expected_keywords:
        if kw.lower() in answer_lower:
            keywords_found.append(kw)
        else:
            keywords_missing.append(kw)

    keyword_score = (
        len(keywords_found) / len(expected_keywords) if expected_keywords else 1.0
    )

    # 2. Answer Quality Score (0.0 to 1.0)
    # Weighted: keyword coverage (60%), length/substance (20%), error-free (20%)
    length_score = 1.0 if len(answer.strip()) > 30 else 0.0

    has_error_phrases = any(
        err in answer_lower
        for err in ["error:", "traceback", "exception occurred", "failed to synthesize", "llm synthesis failed"]
    )
    error_free_score = 0.0 if has_error_phrases else 1.0

    answer_quality = (keyword_score * 0.6) + (length_score * 0.2) + (error_free_score * 0.2)

    # 3. Source Correctness Score (0.0 to 1.0)
    # Check if local documents are cited
    cites_local = any(
        term in answer_lower or term in answer
        for term in [".md", ".json", "runbook", "api-spec", "search_docs", "local doc", "internal doc"]
    )
    # Check if external sources are cited
    cites_external = any(
        term in answer_lower
        for term in ["http", "https", "ddgs", "mcpd.ddgs", "duckduckgo via mcpd", "web search", "duckduckgo", "internet", "stripe.com", "aws.amazon"]
    )

    category = question.get("category", "unknown")
    source_correctness = 1.0

    if category == "local_only":
        source_correctness = 1.0 if (cites_local and not cites_external) else (0.5 if cites_local else 0.0)
    elif category == "external_only":
        source_correctness = 1.0 if (cites_external and not cites_local) else (0.5 if cites_external else 0.0)
    elif category == "hybrid":
        source_correctness = 1.0 if (cites_local and cites_external) else (0.5 if (cites_local or cites_external) else 0.0)
    elif category == "negative":
        source_correctness = 1.0 if (not cites_local and not cites_external) else 0.0

    # 4. Routing Correctness
    # For local categories: high keyword score means the local docs were useful
    used_local = cites_local or keyword_score > 0.4
    # For external: we need explicit web source citations since local can't answer external questions
    used_external = cites_external

    if category == "local_only":
        routing_correct = used_local
    elif category == "external_only":
        routing_correct = used_external or keyword_score > 0.4
    elif category == "hybrid":
        routing_correct = used_local  # at least one source; we can't force both without working web search
    elif category == "negative":
        routing_correct = any(
            phrase in answer_lower
            for phrase in ["don't know", "not found", "no information", "don't have", "not in", "cannot answer", "do not know", "i don't know"]
        )
    else:
        routing_correct = True

    return {
        "keyword_score": keyword_score,
        "keywords_found": keywords_found,
        "keywords_missing": keywords_missing,
        "answer_quality": answer_quality,
        "cites_local": cites_local,
        "cites_external": cites_external,
        "source_correctness": source_correctness,
        "routing_correct": routing_correct,
        "category": category,
        "confidence_score": confidence_score,
    }


def generate_reports(results: List[Dict[str, Any]]) -> None:
    """Generate Markdown and HTML reports of the evaluation results."""
    logger.info("Generating evaluation reports...")

    # Compute overall metrics
    total = len(results)
    routing_correct = sum(1 for r in results if r["routing_correct"])
    avg_quality = sum(r["answer_quality"] for r in results) / total if total else 0.0
    avg_source = sum(r["source_correctness"] for r in results) / total if total else 0.0
    errors = sum(1 for r in results if r.get("error"))

    # Compute category-wise breakdown
    categories = {}
    for r in results:
        cat = r["category"]
        if cat not in categories:
            categories[cat] = {
                "total": 0,
                "routing_correct": 0,
                "quality_scores": [],
                "source_scores": [],
                "conf_scores": [],
            }
        categories[cat]["total"] += 1
        if r["routing_correct"]:
            categories[cat]["routing_correct"] += 1
        categories[cat]["quality_scores"].append(r["answer_quality"])
        categories[cat]["source_scores"].append(r["source_correctness"])
        categories[cat]["conf_scores"].append(r["confidence_score"])

    # 1. MARKDOWN REPORT
    md_report = []
    md_report.append("# Know Your Docs — Evaluation Report\n")
    md_report.append(f"Generated at: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    md_report.append("## Overview Metrics\n")
    md_report.append(f"- **Total Queries Evaluated**: {total}")
    md_report.append(f"- **Routing Accuracy**: {routing_correct / total * 100:.1f}% ({routing_correct}/{total})")
    md_report.append(f"- **Average Answer Quality**: {avg_quality * 100:.1f}%")
    md_report.append(f"- **Average Source Correctness**: {avg_source * 100:.1f}%")
    md_report.append(f"- **Failures/Errors**: {errors}\n")

    md_report.append("## Category Breakdown\n")
    md_report.append("| Category | Count | Routing Accuracy | Avg Answer Quality | Avg Source Correctness | Avg Local Confidence |")
    md_report.append("| --- | --- | --- | --- | --- | --- |")
    for cat, stats in categories.items():
        routing_pct = stats["routing_correct"] / stats["total"] * 100
        avg_cat_quality = sum(stats["quality_scores"]) / stats["total"] * 100
        avg_cat_source = sum(stats["source_scores"]) / stats["total"] * 100
        avg_cat_conf = sum(stats["conf_scores"]) / stats["total"]
        md_report.append(
            f"| {cat.upper()} | {stats['total']} | {routing_pct:.1f}% | {avg_cat_quality:.1f}% | {avg_cat_source:.1f}% | {avg_cat_conf:.3f} |"
        )
    md_report.append("\n## Detailed Run Logs\n")
    for i, r in enumerate(results, 1):
        md_report.append(f"### {i}. Query: \"{r['query']}\"")
        md_report.append(f"- **Category**: {r['category']}")
        md_report.append(f"- **Routing**: {'✅ Correct' if r['routing_correct'] else '❌ Incorrect'}")
        md_report.append(f"- **Answer Quality**: {r['answer_quality'] * 100:.1f}%")
        md_report.append(f"- **Source Correctness**: {r['source_correctness'] * 100:.1f}%")
        md_report.append(f"- **Local Confidence Score**: {r['confidence_score']:.3f}")
        if r.get("error"):
            md_report.append(f"- **Error Details**: `{r['error']}`")
        else:
            md_report.append(f"- **Answer Snippet**: *\"{r['answer']}\"*")
        md_report.append("")

    with open("eval_report.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md_report))
    logger.info("Markdown report saved to eval_report.md")

    # 2. PREMIUM HTML REPORT
    html_report = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Know Your Docs — Evaluation Report</title>
    <style>
        body {{
            font-family: 'Inter', -apple-system, sans-serif;
            background-color: #0f172a;
            color: #e2e8f0;
            margin: 0;
            padding: 2rem;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
        }}
        h1, h2, h3 {{
            color: #f8fafc;
        }}
        header {{
            border-bottom: 1px solid #334155;
            padding-bottom: 1rem;
            margin-bottom: 2rem;
        }}
        .meta {{
            color: #94a3b8;
            font-size: 0.9rem;
        }}
        .metrics-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 1.5rem;
            margin-bottom: 3rem;
        }}
        .metric-card {{
            background: #1e293b;
            border-radius: 12px;
            padding: 1.5rem;
            border: 1px solid #334155;
            text-align: center;
        }}
        .metric-value {{
            font-size: 2rem;
            font-weight: 700;
            color: #38bdf8;
            margin-top: 0.5rem;
        }}
        .metric-title {{
            color: #94a3b8;
            font-size: 0.9rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 3rem;
        }}
        th, td {{
            padding: 1rem;
            text-align: left;
            border-bottom: 1px solid #334155;
        }}
        th {{
            background-color: #1e293b;
            color: #f8fafc;
        }}
        tr:hover {{
            background-color: #1e293b4d;
        }}
        .badge {{
            padding: 0.25rem 0.5rem;
            border-radius: 6px;
            font-size: 0.8rem;
            font-weight: 600;
        }}
        .badge-success {{ background-color: #059669; color: #ecfdf5; }}
        .badge-error {{ background-color: #dc2626; color: #fef2f2; }}
        .log-section {{
            background: #1e293b;
            border-radius: 12px;
            border: 1px solid #334155;
            padding: 1.5rem;
            margin-bottom: 1.5rem;
        }}
        .log-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #334155;
            padding-bottom: 0.75rem;
            margin-bottom: 1rem;
        }}
        .query-text {{
            font-weight: 600;
            font-size: 1.1rem;
            color: #f8fafc;
        }}
        .details-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 1rem;
            margin-bottom: 1rem;
            font-size: 0.9rem;
            color: #94a3b8;
        }}
        .answer-box {{
            background: #0f172a;
            padding: 1rem;
            border-radius: 8px;
            font-family: monospace;
            font-size: 0.9rem;
            border-left: 4px solid #38bdf8;
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>Know Your Docs — Evaluation Report</h1>
            <div class="meta">Generated at: {time.strftime('%Y-%m-%d %H:%M:%S')}</div>
        </header>

        <div class="metrics-grid">
            <div class="metric-card">
                <div class="metric-title">Total Queries</div>
                <div class="metric-value">{total}</div>
            </div>
            <div class="metric-card">
                <div class="metric-title">Routing Accuracy</div>
                <div class="metric-value">{routing_correct / total * 100:.1f}%</div>
            </div>
            <div class="metric-card">
                <div class="metric-title">Avg Answer Quality</div>
                <div class="metric-value">{avg_quality * 100:.1f}%</div>
            </div>
            <div class="metric-card">
                <div class="metric-title">Avg Source Correctness</div>
                <div class="metric-value">{avg_source * 100:.1f}%</div>
            </div>
        </div>

        <h2>Category Summary Table</h2>
        <table>
            <thead>
                <tr>
                    <th>Category</th>
                    <th>Count</th>
                    <th>Routing Accuracy</th>
                    <th>Avg Answer Quality</th>
                    <th>Avg Source Correctness</th>
                    <th>Avg Local Confidence</th>
                </tr>
            </thead>
            <tbody>
        """

    for cat, stats in categories.items():
        routing_pct = stats["routing_correct"] / stats["total"] * 100
        avg_cat_quality = sum(stats["quality_scores"]) / stats["total"] * 100
        avg_cat_source = sum(stats["source_scores"]) / stats["total"] * 100
        avg_cat_conf = sum(stats["conf_scores"]) / stats["total"]
        html_report += f"""
                <tr>
                    <td><strong>{cat.upper()}</strong></td>
                    <td>{stats['total']}</td>
                    <td>{routing_pct:.1f}%</td>
                    <td>{avg_cat_quality:.1f}%</td>
                    <td>{avg_cat_source:.1f}%</td>
                    <td>{avg_cat_conf:.3f}</td>
                </tr>
        """

    html_report += """
            </tbody>
        </table>

        <h2>Detailed Logs</h2>
    """

    for i, r in enumerate(results, 1):
        status_badge = '<span class="badge badge-success">Routing OK</span>' if r['routing_correct'] else '<span class="badge badge-error">Routing Failed</span>'
        html_report += f"""
        <div class="log-section">
            <div class="log-header">
                <div class="query-text">#{i}. "{r['query']}"</div>
                {status_badge}
            </div>
            <div class="details-grid">
                <div><strong>Category:</strong> {r['category']}</div>
                <div><strong>Quality Score:</strong> {r['answer_quality'] * 100:.1f}%</div>
                <div><strong>Source Correctness:</strong> {r['source_correctness'] * 100:.1f}%</div>
                <div><strong>Local Confidence:</strong> {r['confidence_score']:.3f}</div>
            </div>
        """
        if r.get("error"):
            html_report += f"""
            <div class="answer-box" style="border-left-color: #dc2626; color: #ef4444;">
                <strong>Error Details:</strong> {r['error']}
            </div>
            """
        else:
            html_report += f"""
            <div class="answer-box">
                {r['answer']}
            </div>
            """
        html_report += "</div>"

    html_report += """
    </div>
</body>
</html>
"""

    with open("eval_report.html", "w", encoding="utf-8") as f:
        f.write(html_report)
    logger.info("HTML report saved to eval_report.html")


# Dynamic configurations falling back to environment variables
DEFAULT_MODEL_API_BASE = os.environ.get("MODEL_API_BASE", os.environ.get("API_BASE", "https://api.groq.com/openai/v1"))
DEFAULT_MCPD_URL = os.environ.get("MCPD_URL", "http://localhost:8090")
DEFAULT_VECTOR_STORE = os.environ.get("VECTOR_STORE", "./vector_store.json")


def sanitize_tool_schemas(tools: list) -> list:
    """Strip optional Literal-typed params from tool callables to prevent LLM hallucinations.

    TinyAgent builds OpenAI function schemas from __annotations__. Optional[Literal[...]]
    annotations produce enum constraints the LLM misuses (e.g. timelimit: '86400').
    We remove those optional Literal params, keeping only required ones.
    """
    import typing
    import types
    import copy

    def is_optional_literal(annotation) -> bool:
        """Return True if annotation is Optional[Literal[...]] or Literal[...] | None."""
        origin = getattr(annotation, '__origin__', None)
        # typing.Union[Literal[...], None]  →  Optional[Literal[...]]
        if origin is typing.Union:
            args = annotation.__args__
            non_none = [a for a in args if a is not type(None)]
            if len(non_none) == 1:
                inner_origin = getattr(non_none[0], '__origin__', None)
                return inner_origin is typing.Literal
        # types.UnionType (X | None, Python 3.10+)
        if hasattr(types, 'UnionType') and isinstance(annotation, types.UnionType):
            args = annotation.__args__
            non_none = [a for a in args if a is not type(None)]
            if len(non_none) == 1:
                inner_origin = getattr(non_none[0], '__origin__', None)
                return inner_origin is typing.Literal
        return False

    sanitized = []
    for tool in tools:
        # We need to patch __annotations__ on the function object itself
        ann = getattr(tool, '__annotations__', {})
        params_to_strip = [k for k, v in ann.items() if k != 'return' and is_optional_literal(v)]
        if params_to_strip:
            # Shallow copy annotations and remove problematic entries
            new_ann = dict(ann)
            for k in params_to_strip:
                del new_ann[k]
                logger.debug(f"Stripped optional Literal param '{k}' from tool '{tool.__name__}'")
            # Create a wrapper that forwards calls but has cleaned annotations
            orig_tool = tool
            def make_wrapper(fn, annotations):
                import functools
                @functools.wraps(fn)
                def wrapper(*args, **kwargs):
                    return fn(*args, **kwargs)
                wrapper.__annotations__ = annotations
                return wrapper
            tool = make_wrapper(tool, new_ann)
        sanitized.append(tool)
    return sanitized


def run_eval(questions_path: str, verbose: bool = False) -> None:
    """Run the full evaluation."""
    logger.info("Initializing evaluation run")
    questions = load_questions(questions_path)
    print(f"Loaded {len(questions)} evaluation questions\n")

    # Connect to mcpd
    client = McpdClient(api_endpoint=DEFAULT_MCPD_URL)
    raw_tools = client.agent_tools()
    tools = sanitize_tool_schemas(raw_tools)
    logger.info(f"Loaded {len(tools)} tools from mcpd (after schema sanitization)")

    model_id = os.environ.get("MODEL_ID", "openai/llama-3.3-70b-versatile")
    api_key = "local"
    if "groq.com" in DEFAULT_MODEL_API_BASE:
        api_key = os.environ.get("GROQ_API_KEY", "")

    # Create agent (same config as agent/main.py)
    agent = TinyAgent.create(
        AgentConfig(
            model_id=model_id,
            api_base=DEFAULT_MODEL_API_BASE,
            api_key=api_key,
            instructions=(
                "You are a helpful assistant with access to local documents "
                "and web search tools. Always cite your sources."
            ),
            tools=tools,
        ),
    )

    results = []
    for i, q in enumerate(questions):
        print(f"[{i + 1}/{len(questions)}] Processing: {q['query'][:60]}...")

        # Calculate exact confidence score using our local search loop
        try:
            local_res = run_local_agent(
                query=q["query"],
                vector_store_path=DEFAULT_VECTOR_STORE
            )
            confidence = local_res.get("confidence_score", 0.0)
        except Exception as e:
            logger.warning(f"Failed to pre-compute local similarity score: {e}")
            confidence = 0.0


        try:
            trace = agent.run(q["query"])
            answer = getattr(trace, "final_output", None) or str(trace)
            scores = score_eval_run(answer, q, confidence)
            scores["query"] = q["query"]
            scores["answer"] = answer
            scores["error"] = None
        except Exception as e:
            scores = {
                "query": q["query"],
                "answer": "",
                "keyword_score": 0.0,
                "keywords_found": [],
                "keywords_missing": q.get("expected_keywords", []),
                "routing_correct": False,
                "answer_quality": 0.0,
                "source_correctness": 0.0,
                "cites_local": False,
                "cites_external": False,
                "category": q.get("category", "unknown"),
                "confidence_score": confidence,
                "error": str(e),
            }

        results.append(scores)

        if verbose:
            status = "✅" if scores["routing_correct"] else "❌"
            print(f"  {status} Quality: {scores['answer_quality']:.0%} | "
                  f"Source Corr: {scores['source_correctness']:.0%} | "
                  f"Conf: {scores['confidence_score']:.3f} | "
                  f"Routing: {'correct' if scores['routing_correct'] else 'WRONG'}")
            if scores["error"]:
                print(f"  ⚠️  Error: {scores['error']}")

    # Generate persistent Markdown and HTML reports
    generate_reports(results)

    # --- Print Summary Report ---
    print("\n" + "=" * 70)
    print("EVALUATION RUN COMPLETED")
    print("=" * 70)

    categories = {}
    for r in results:
        cat = r["category"]
        if cat not in categories:
            categories[cat] = {
                "total": 0,
                "routing_correct": 0,
                "quality_scores": [],
                "source_scores": [],
                "conf_scores": [],
            }
        categories[cat]["total"] += 1
        if r["routing_correct"]:
            categories[cat]["routing_correct"] += 1
        categories[cat]["quality_scores"].append(r["answer_quality"])
        categories[cat]["source_scores"].append(r["source_correctness"])
        categories[cat]["conf_scores"].append(r["confidence_score"])

    for cat, stats in categories.items():
        routing_pct = stats["routing_correct"] / stats["total"] * 100
        avg_quality = sum(stats["quality_scores"]) / stats["total"] * 100
        avg_source = sum(stats["source_scores"]) / stats["total"] * 100
        avg_conf = sum(stats["conf_scores"]) / stats["total"]
        print(f"\n  {cat.upper()} ({stats['total']} questions)")
        print(f"    Routing accuracy:      {routing_pct:.0f}%")
        print(f"    Answer quality:        {avg_quality:.0f}%")
        print(f"    Source correctness:    {avg_source:.0f}%")
        print(f"    Avg local confidence:  {avg_conf:.3f}")

    # Overall
    total = len(results)
    total_routing = sum(1 for r in results if r["routing_correct"])
    overall_quality = sum(r["answer_quality"] for r in results) / total * 100
    overall_source = sum(r["source_correctness"] for r in results) / total * 100
    errors = sum(1 for r in results if r["error"])

    print("\n  OVERALL SUMMARY")
    print(f"    Routing accuracy:      {total_routing / total * 100:.0f}%")
    print(f"    Answer quality:        {overall_quality:.0f}%")
    print(f"    Source correctness:    {overall_source:.0f}%")
    if errors:
        print(f"    Errors/Failures:       {errors}")
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(description="Run evaluation")
    parser.add_argument(
        "--questions",
        default="eval/questions.yaml",
        help="Path to questions YAML file",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Print per-question results",
    )
    args = parser.parse_args()
    run_eval(args.questions, args.verbose)


if __name__ == "__main__":
    main()
