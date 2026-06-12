import os
import sys
import time
import subprocess
from pathlib import Path
import streamlit as st

# Connect to the parent directory to resolve imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.local_agent import run_local_agent
from agent.internet_agent import run_internet_agent
from mcpd import McpdClient
from database.history_db import add_history_entry, get_history, clear_history
from agent.quiz_agent import generate_quiz
from agent.revision_agent import (
    generate_summary,
    generate_bullet_notes,
    generate_flashcards,
    generate_key_points,
)

# =============================================================================
# STREAMLIT PAGE CONFIGURATION
# =============================================================================
st.set_page_config(
    page_title="StudyMate-X",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for modern dark-mode theme, ChatGPT + Perplexity inspired
st.markdown(
    """
    <style>
    /* Dark mode background override */
    .stApp {
        background-color: #0b0f19;
        color: #e2e8f0;
    }
    
    /* Custom Sidebar styling */
    section[data-testid="stSidebar"] {
        background-color: #0f172a !important;
        border-right: 1px solid #1e293b;
        padding-top: 1rem;
    }
    
    /* Header/Typography */
    h1, h2, h3, h4 {
        font-family: 'Inter', sans-serif;
        font-weight: 700;
        color: #f8fafc;
    }
    
    /* Chat Container styling */
    .chat-bubble-user {
        background-color: #1e293b;
        border-radius: 16px 16px 4px 16px;
        padding: 1rem;
        margin-bottom: 1rem;
        border: 1px solid #334155;
        max-width: 80%;
        margin-left: auto;
        color: #f8fafc;
    }
    
    .chat-bubble-assistant {
        background-color: #111c30;
        border-radius: 16px 16px 16px 4px;
        padding: 1rem;
        margin-bottom: 1rem;
        border: 1px solid #1e3a8a;
        max-width: 85%;
        margin-right: auto;
        color: #f8fafc;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
    }
    
    /* Perplexity source cards */
    .perplexity-meta {
        background: #1e293b80;
        border: 1px solid #334155;
        border-radius: 8px;
        padding: 0.75rem;
        margin-top: 0.5rem;
        font-size: 0.85rem;
    }
    
    .meta-badge {
        display: inline-block;
        padding: 0.2rem 0.5rem;
        border-radius: 6px;
        font-size: 0.75rem;
        font-weight: 600;
        margin-right: 0.5rem;
        text-transform: uppercase;
    }
    
    .badge-local { background-color: #047857; color: #ecfdf5; }
    .badge-internet { background-color: #0369a1; color: #f0f9ff; }
    
    .source-link {
        display: inline-block;
        background: #334155;
        color: #e2e8f0 !important;
        padding: 0.1rem 0.4rem;
        border-radius: 4px;
        text-decoration: none;
        margin: 0.2rem;
        font-size: 0.75rem;
    }
    
    .source-link:hover {
        background: #475569;
    }
    
    /* Streamlit overrides */
    .stTextInput>div>div>input {
        background-color: #1e293b;
        color: #e2e8f0;
        border: 1px solid #334155;
    }
    
    /* Styling headers in sidebar */
    .sidebar-header {
        border-bottom: 1px solid #1e293b;
        padding-bottom: 0.5rem;
        margin-top: 1rem;
        margin-bottom: 0.75rem;
        font-size: 0.95rem;
        text-transform: uppercase;
        color: #94a3b8;
        letter-spacing: 0.05em;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# =============================================================================
# STATE INITIALIZATION
# =============================================================================
if "messages" not in st.session_state:
    st.session_state.messages = []

# Paths configuration
WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
CORPUS_DIR = WORKSPACE_ROOT / "corpus"
VECTOR_STORE_PATH = str(WORKSPACE_ROOT / "vector_store.json")

# Ensure corpus dir exists
CORPUS_DIR.mkdir(parents=True, exist_ok=True)

# Client setup
MCPD_URL = "http://localhost:8090"
client = McpdClient(api_endpoint=MCPD_URL)

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================
def rebuild_vector_store():
    """Runs ingest.py script to parse updated corpus and rebuild vector_store."""
    logger_str = ""
    try:
        cmd = ["uv", "run", "scripts/ingest.py"]
        result = subprocess.run(
            cmd,
            cwd=str(WORKSPACE_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True,
        )
        return True, "Vector store successfully updated!"
    except subprocess.CalledProcessError as e:
        return False, f"Ingestion failed: {e.stderr}"
    except Exception as e:
        return False, f"Error launching ingestion: {e}"


# =============================================================================
# SIDEBAR INTERFACE
# =============================================================================
with st.sidebar:
    st.image(
        "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=120&auto=format&fit=crop",
        width=80,
    )
    st.title("StudyMate-X")
    st.caption("Local RAG + MCP Fallback Orchestrator")
    
    # --- SECTION 1: DOCUMENT UPLOADER ---
    st.markdown('<div class="sidebar-header">Upload Documents</div>', unsafe_allow_html=True)
    uploaded_files = st.file_uploader(
        "Add documents to your study corpus",
        type=["pdf", "docx", "txt", "md"],
        accept_multiple_files=True,
        key="doc_uploader",
    )
    
    if uploaded_files:
        save_triggered = st.button("Ingest Uploaded Documents")
        if save_triggered:
            with st.spinner("Saving and ingesting documents..."):
                saved_count = 0
                for f in uploaded_files:
                    target_path = CORPUS_DIR / f.name
                    with open(target_path, "wb") as dest:
                        dest.write(f.getbuffer())
                    saved_count += 1
                
                success, msg = rebuild_vector_store()
                if success:
                    st.success(f"Successfully loaded {saved_count} documents!")
                else:
                    st.error(msg)
                    
    # --- SECTION 2: REVISION MATERIAL GENERATOR ---
    st.markdown('<div class="sidebar-header">Study & Revision Tools</div>', unsafe_allow_html=True)
    tool_tab1, tool_tab2 = st.tabs(["Revision Notes", "Generate Quiz"])
    
    with tool_tab1:
        rev_format = st.selectbox(
            "Select Revision Format",
            ["Summary", "Bullet Notes", "Key Points", "Flashcards"],
            key="rev_format",
        )
        generate_rev_btn = st.button("Generate Revision Material", key="gen_rev_btn")
        
        if generate_rev_btn:
            # Fetch some context from vector store to generate notes
            if not os.path.exists(VECTOR_STORE_PATH):
                st.warning("Please upload documents and ingest them first.")
            else:
                with st.spinner("Generating revision materials..."):
                    try:
                        # Extract context from local RAG using a dummy query
                        local_res = run_local_agent(
                            query="Overview rules configuration contacts policy",
                            vector_store_path=VECTOR_STORE_PATH,
                        )
                        context = local_res.get("source_chunk", "")
                        
                        if not context:
                            context = "Default documentation overview context."

                        if rev_format == "Summary":
                            ans = generate_summary(context)
                            st.info(ans)
                        elif rev_format == "Bullet Notes":
                            notes = generate_bullet_notes(context)
                            for note in notes:
                                st.markdown(f"- {note}")
                        elif rev_format == "Key Points":
                            points = generate_key_points(context)
                            for i, point in enumerate(points, 1):
                                st.markdown(f"{i}. {point}")
                        elif rev_format == "Flashcards":
                            cards = generate_flashcards(context)
                            for card in cards:
                                with st.expander(f"🎴 Card: {card.get('front', 'Q')}"):
                                    st.write(card.get("back", "A"))
                    except Exception as e:
                        st.error(f"Failed to generate revision material: {e}")
                        
    with tool_tab2:
        num_q = st.number_input("Number of Questions", min_value=1, max_value=10, value=3)
        q_types = st.multiselect(
            "Question Types",
            ["mcq", "tf", "short"],
            default=["mcq", "tf", "short"],
        )
        gen_quiz_btn = st.button("Create Quiz", key="gen_quiz_btn")
        
        if gen_quiz_btn:
            if not os.path.exists(VECTOR_STORE_PATH):
                st.warning("Please upload documents and ingest them first.")
            else:
                with st.spinner("Creating custom quiz..."):
                    try:
                        local_res = run_local_agent(
                            query="Overview policy workflow approach rules config",
                            vector_store_path=VECTOR_STORE_PATH,
                        )
                        context = local_res.get("source_chunk", "")
                        if not context:
                            context = "Default documentation overview context."
                        
                        quiz = generate_quiz(context, num_questions=num_q, question_types=q_types)
                        
                        for i, q in enumerate(quiz, 1):
                            st.subheader(f"Q{i}. {q.get('question')}")
                            if q.get("type") == "mcq" and q.get("options"):
                                for opt in q["options"]:
                                    st.markdown(f"- {opt}")
                            
                            with st.expander("Show Correct Answer"):
                                st.markdown(f"**Answer**: {q.get('answer')}")
                                if q.get("explanation"):
                                    st.markdown(f"*Explanation*: {q['explanation']}")
                    except Exception as e:
                        st.error(f"Failed to generate quiz: {e}")

    # --- SECTION 3: RECENT INTERACTIONS HISTORY ---
    st.markdown('<div class="sidebar-header">Recent Interactions</div>', unsafe_allow_html=True)
    history_records = get_history(limit=5)
    
    if history_records:
        for record in history_records:
            badge_class = "badge-local" if record["source_type"] == "local" else "badge-internet"
            st.markdown(
                f"""
                <div style="font-size:0.85rem; border-bottom:1px solid #1e293b; padding:0.4rem 0;">
                    <span class="meta-badge {badge_class}">{record['source_type']}</span>
                    <strong>{record['question'][:40]}...</strong>
                </div>
                """,
                unsafe_allow_html=True,
            )
        
        if st.button("Clear Logs History"):
            clear_history()
            st.success("Interaction history cleared!")
            st.rerun()
    else:
        st.caption("No interactions recorded yet.")


# =============================================================================
# MAIN AREA CHAT INTERFACE
# =============================================================================
st.markdown("## 🎓 StudyMate-X: Interactive AI Document Assistant")
st.caption("Secure Local Retrieval-Augmented Generation with Intelligent Web Fallback")

# Display conversation history
for msg in st.session_state.messages:
    if msg["role"] == "user":
        st.markdown(
            f'<div class="chat-bubble-user">{msg["content"]}</div>',
            unsafe_allow_html=True,
        )
    else:
        # Build Perplexity metadata block
        badge_type = "badge-local" if msg["agent"] == "local" else "badge-internet"
        source_content = ""
        if msg["sources"]:
            source_content += "<strong>Sources Citations:</strong><br>"
            for source in msg["sources"]:
                source_content += f'<span class="source-link">{source}</span>'

        st.markdown(
            f"""
            <div class="chat-bubble-assistant">
                {msg["content"]}
                <div class="perplexity-meta">
                    <span class="meta-badge {badge_type}">{msg["agent"]} agent</span>
                    <span style="margin-right: 1rem;">Confidence Score: <strong>{msg["confidence"]:.3f}</strong></span>
                    <div style="margin-top:0.4rem;">
                        {source_content}
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

# Chat input block
if query := st.chat_input("Ask a question about your study documents..."):
    # Append user question
    st.session_state.messages.append({"role": "user", "content": query})
    st.markdown(
        f'<div class="chat-bubble-user">{query}</div>',
        unsafe_allow_html=True,
    )
    
    # Process through routing agent pipeline
    with st.spinner("Researching context..."):
        try:
            # 1. Local Retrieval first
            local_res = run_local_agent(
                query=query,
                vector_store_path=VECTOR_STORE_PATH,
            )
            confidence = local_res.get("confidence_score", 0.0)
            
            if confidence >= 0.5:
                # Local answer
                answer = local_res["answer"]
                agent_type = "local"
                sources = [local_res["filename"]]
                urls_used = [local_res["filename"]]
            else:
                # Internet fallback
                st.info("Low local confidence. Fallback to public web search...")
                
                try:
                    tools = client.agent_tools()
                except Exception:
                    tools = []
                
                internet_res = run_internet_agent(
                    query=query,
                    client=client,
                    local_confidence=confidence,
                    threshold=0.5,
                )
                
                answer = internet_res.get("summaries", "No web results found.")
                agent_type = "internet"
                sources = internet_res.get("urls", ["mcpd.ddgs"])
                urls_used = internet_res.get("urls", [])
                
            # Render response
            badge_type = "badge-local" if agent_type == "local" else "badge-internet"
            source_content = ""
            if sources:
                source_content += "<strong>Sources Citations:</strong><br>"
                for source in sources:
                    source_content += f'<span class="source-link">{source}</span>'

            st.markdown(
                f"""
                <div class="chat-bubble-assistant">
                    {answer}
                    <div class="perplexity-meta">
                        <span class="meta-badge {badge_type}">{agent_type} agent</span>
                        <span style="margin-right: 1rem;">Confidence Score: <strong>{confidence:.3f}</strong></span>
                        <div style="margin-top:0.4rem;">
                            {source_content}
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            
            # Save interaction in session state
            st.session_state.messages.append({
                "role": "assistant",
                "content": answer,
                "agent": agent_type,
                "confidence": confidence,
                "sources": sources,
            })
            
            # Save record to sqlite database history
            try:
                add_history_entry(
                    question=query,
                    answer=answer,
                    confidence=confidence,
                    source_type=agent_type,
                    urls_used=urls_used,
                )
            except Exception as e:
                st.error(f"Failed to record search history: {e}")
                
        except Exception as e:
            st.error(f"Pipeline error: {e}")
