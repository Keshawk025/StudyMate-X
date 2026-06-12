#!/usr/bin/env python3
"""
FastAPI Backend — StudyMate-X

Exposes REST APIs for document chat routing, upload ingestion,
quiz generation, revision note creation, and SQLite history query logs.
"""

import os
import sys
import logging
import subprocess
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware

# Connect to the parent directory to resolve imports
WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE_ROOT))

import agent.patch
from agent.local_agent import run_local_agent
from mcpd import McpdClient
from database.history_db import add_history_entry, get_history, clear_history
from agent.quiz_agent import generate_quiz
from agent.revision_agent import (
    generate_summary,
    generate_bullet_notes,
    generate_flashcards,
    generate_key_points,
)

# Set up logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("backend_app")

# Initialize FastAPI App
app = FastAPI(title="StudyMate-X Backend", version="1.0.0")

# Enable CORS for Next.js app communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify frontend URLs
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Paths config
CORPUS_DIR = WORKSPACE_ROOT / "corpus"
VECTOR_STORE_PATH = str(WORKSPACE_ROOT / "vector_store.json")
CORPUS_DIR.mkdir(parents=True, exist_ok=True)

# MCPD daemon URL
MCPD_URL = os.environ.get("MCPD_URL", "http://localhost:8090")
mcp_client = McpdClient(api_endpoint=MCPD_URL)


# --- Request/Response Models ---
class ChatRequest(BaseModel):
    query: str
    threshold: Optional[float] = 0.5


class QuizRequest(BaseModel):
    context: Optional[str] = None
    num_questions: int = 3
    question_types: List[str] = ["mcq", "tf", "short"]


class RevisionRequest(BaseModel):
    context: Optional[str] = None
    format: str  # "summary", "notes", "points", "flashcards"


# --- Background Tasks ---
def rebuild_vector_store_background():
    """Trigger ingest.py execution in background."""
    logger.info("Starting background vector store rebuild...")
    try:
        cmd = ["uv", "run", "scripts/ingest.py", "--corpus-dir", "corpus"]
        result = subprocess.run(
            cmd,
            cwd=str(WORKSPACE_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True,
        )
        logger.info("Background vector store rebuild finished successfully.")
    except Exception as e:
        logger.error(f"Background vector store ingestion failed: {e}")


def is_greeting(query: str) -> bool:
    """Detect simple greetings and small talk that should bypass RAG."""
    text = query.strip().lower()
    if not text:
        return True

    greeting_patterns = [
        r"^(hi|hello|hey|yo|good morning|good afternoon|good evening)\b",
        r"^(thanks|thank you|thx)\b",
        r"^(how are you|how's it going|what's up)\b",
    ]
    return any(re.match(pattern, text) for pattern in greeting_patterns)


# --- Endpoints ---

@app.get("/api/history")
def api_get_history(limit: int = 20):
    """Retrieve database logs history."""
    try:
        return get_history(limit=limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/history/clear")
def api_clear_history():
    """Clear database history logs."""
    try:
        success = clear_history()
        return {"success": success}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/files")
def api_get_files():
    """Retrieve list of files in the corpus directory with metadata."""
    try:
        files = []
        if CORPUS_DIR.exists():
            for p in CORPUS_DIR.iterdir():
                if p.is_file() and not p.name.startswith("."):
                    import datetime
                    mtime = p.stat().st_mtime
                    dt = datetime.datetime.fromtimestamp(mtime)
                    date_str = dt.strftime("%-d %b")
                    ext = p.suffix.lower().replace(".", "")
                    files.append({
                        "name": p.name,
                        "date": date_str,
                        "type": ext,
                        "size": p.stat().st_size
                    })
        return {"files": files}
    except Exception as e:
        logger.error(f"Failed to list corpus files: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/files/{filename}")
def api_delete_file(filename: str, background_tasks: BackgroundTasks):
    """Delete a document from corpus directory and trigger background ingestion rebuild."""
    try:
        target_path = CORPUS_DIR / filename
        # Security check: verify no path traversal
        if not target_path.resolve().is_relative_to(CORPUS_DIR.resolve()):
            raise HTTPException(status_code=400, detail="Invalid filename path traversal attempt.")

        if not target_path.exists():
            raise HTTPException(status_code=404, detail="File not found.")

        target_path.unlink()
        logger.info(f"Successfully deleted file: {filename}")

        # Trigger background task to rebuild vector database
        background_tasks.add_task(rebuild_vector_store_background)

        return {
            "success": True,
            "message": f"Successfully deleted '{filename}' and triggered vector store rebuild."
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete file {filename}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/chat")
def api_chat(payload: ChatRequest):
    """Process user queries with document-first routing.

    - No documents uploaded -> answer directly with Groq
    - Documents uploaded -> answer from retrieved local passages only
    """
    query = payload.query
    logger.info(f"Received API chat query: '{query}'")

    try:
        if is_greeting(query):
            logger.info("Greeting detected. Answering directly with Groq and skipping RAG.")
            answer = _ask_groq_direct(query)
            agent_type = "groq_direct"
            confidence = 0.0
            sources = ["Groq AI (greeting)"]
            urls_used = []
            add_history_entry(
                question=query,
                answer=answer,
                confidence=confidence,
                source_type=agent_type,
                urls_used=urls_used,
            )
            return {
                "answer": answer,
                "confidence": confidence,
                "agent": agent_type,
                "sources": sources,
            }

        # --- Check whether any documents have been uploaded ---
        corpus_files = [
            p for p in CORPUS_DIR.iterdir()
            if p.is_file() and not p.name.startswith(".")
        ] if CORPUS_DIR.exists() else []

        has_docs = len(corpus_files) > 0 and Path(VECTOR_STORE_PATH).exists()

        if not has_docs:
            # ── Path 1: No documents uploaded ──────────────────────────────
            # Answer directly via Groq without any local search
            logger.info("No documents in corpus. Answering directly with Groq.")
            answer = _ask_groq_direct(query)
            agent_type = "groq_direct"
            confidence = 0.0
            sources = ["Groq AI (llama-3.3-70b-versatile)"]
            urls_used = []

        else:
            # ── Documents exist: answer from local RAG only ────────────────
            local_res = run_local_agent(
                query=query,
                vector_store_path=VECTOR_STORE_PATH,
                confidence_threshold=payload.threshold if payload.threshold is not None else 0.5,
            )
            confidence = local_res.get("confidence_score", 0.0)
            answer = local_res["answer"]
            agent_type = "local"
            sources = [local_res["filename"]]
            urls_used = [local_res["filename"]]

        # Persist to SQLite history
        add_history_entry(
            question=query,
            answer=answer,
            confidence=confidence,
            source_type=agent_type,
            urls_used=urls_used,
        )

        return {
            "answer": answer,
            "confidence": confidence,
            "agent": agent_type,
            "sources": sources,
        }

    except Exception as e:
        logger.error(f"Chat pipeline execution failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


def _ask_groq_direct(query: str, model_id: str | None = None) -> str:
    """Call Groq directly without any document context.

    Used when:
    - No documents have been uploaded yet, OR
    - Local document search confidence is too low to be useful.

    Automatically falls back to a smaller/cheaper model if rate limited.
    """
    import requests as _req

    groq_api_base = os.environ.get(
        "MODEL_API_BASE",
        os.environ.get("API_BASE", "https://api.groq.com/openai/v1")
    )
    groq_api_key = os.environ.get(
        "GROQ_API_KEY",
        ""
    )

    # Ordered list of models to try — start with best, fall back to smaller
    if model_id is None:
        env_model = os.environ.get("MODEL_ID", "llama-3.3-70b-versatile")
        for prefix in ("openai/", "groq/"):
            if env_model.startswith(prefix):
                env_model = env_model[len(prefix):]
                break
        model_id = env_model
    else:
        for prefix in ("openai/", "groq/"):
            if model_id.startswith(prefix):
                model_id = model_id[len(prefix):]
                break

    fallback_models = [model_id, "llama-3.1-8b-instant", "gemma2-9b-it"]

    system_prompt = (
        "You are StudyMate-X, a helpful AI study assistant. "
        "Answer the user's question clearly and concisely. "
        "If the question is about a specific document the user may have uploaded, "
        "let them know you don't have access to any documents yet and suggest they upload one."
    )

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {groq_api_key}",
    }

    last_error = None
    for attempt_model in fallback_models:
        body = {
            "model": attempt_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": query},
            ],
            "temperature": 0.4,
        }
        try:
            resp = _req.post(
                f"{groq_api_base}/chat/completions",
                json=body,
                headers=headers,
                timeout=30,
            )
            if resp.status_code == 429:
                logger.warning(f"Rate limit hit for model '{attempt_model}', trying next fallback...")
                last_error = resp.text
                continue
            resp.raise_for_status()
            answer = resp.json()["choices"][0]["message"]["content"].strip()
            if attempt_model != model_id:
                logger.info(f"Answered using fallback model: {attempt_model}")
            return answer
        except Exception as e:
            logger.error(f"Groq call failed with model '{attempt_model}': {type(e).__name__}: {e}", exc_info=False)
            last_error = str(e)

    # All models exhausted
    logger.error(f"All Groq models rate-limited or failed. Last error: {last_error}")
    return (
        "⚠️ The AI service is temporarily rate-limited due to high usage. "
        "Please wait a few minutes and try again, or upgrade the Groq plan for higher limits."
    )



@app.post("/api/upload")
async def api_upload_files(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
):
    """Upload document files into corpus directory and launch background ingestion."""
    saved_files = []
    for file in files:
        if not file.filename:
            continue
        try:
            target_path = CORPUS_DIR / file.filename
            with open(target_path, "wb") as dest:
                dest.write(await file.read())
            saved_files.append(file.filename)
        except Exception as e:
            logger.error(f"Failed to save uploaded file {file.filename}: {e}")
            raise HTTPException(status_code=500, detail=f"Failed to save {file.filename}")

    # Launch ingestion asynchronously to avoid blocking API thread
    background_tasks.add_task(rebuild_vector_store_background)

    return {
        "message": f"Successfully uploaded {len(saved_files)} files. Ingestion triggered in the background.",
        "files": saved_files,
    }


@app.post("/api/quiz")
def api_generate_quiz(payload: QuizRequest):
    """Generate quiz questions from corpus context or provided custom context."""
    context = payload.context

    # Extract default corpus context if not provided
    if not context:
        if not os.path.exists(VECTOR_STORE_PATH):
            raise HTTPException(
                status_code=400,
                detail="Vector store index not found. Please upload documents first.",
            )
        try:
            local_res = run_local_agent(
                query="Overview rules configuration contacts policy",
                vector_store_path=VECTOR_STORE_PATH,
            )
            context = local_res.get("source_chunk", "")
        except Exception as e:
            logger.error(f"Failed to pull context for quiz: {e}")
            context = ""

    if not context:
        context = "Default configuration rules and instructions context."

    try:
        quiz = generate_quiz(
            context=context,
            num_questions=payload.num_questions,
            question_types=payload.question_types,
        )
        return {"quiz": quiz}
    except Exception as e:
        logger.error(f"Quiz generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/revision")
def api_generate_revision(payload: RevisionRequest):
    """Create revision study notes from corpus context."""
    context = payload.context

    if not context:
        if not os.path.exists(VECTOR_STORE_PATH):
            raise HTTPException(
                status_code=400,
                detail="Vector store index not found. Please upload documents first.",
            )
        try:
            local_res = run_local_agent(
                query="Overview rules configuration contacts policy",
                vector_store_path=VECTOR_STORE_PATH,
            )
            context = local_res.get("source_chunk", "")
        except Exception as e:
            logger.error(f"Failed to pull context for revision: {e}")
            context = ""

    if not context:
        context = "Default documentation overview context."

    fmt = payload.format.lower()
    try:
        if fmt == "summary":
            result = generate_summary(context)
        elif fmt == "notes":
            result = generate_bullet_notes(context)
        elif fmt == "points":
            result = generate_key_points(context)
        elif fmt == "flashcards":
            result = generate_flashcards(context)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported format: {fmt}")

        return {"result": result}
    except Exception as e:
        logger.error(f"Revision note generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
