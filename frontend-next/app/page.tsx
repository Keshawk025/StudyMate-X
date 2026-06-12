"use client";

import React, { useState, useEffect, useRef } from "react";
import {
  MessageSquare,
  History,
  Settings,
  Grid,
  Plus,
  Mic,
  CornerDownLeft,
  Trash2,
  Check,
  AlertCircle,
  RefreshCw,
  FolderOpen,
  FileText,
  User,
  PlusCircle,
  HelpCircle,
} from "lucide-react";

// Interfaces
interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  agent?: "local" | "internet" | "groq_direct" | "groq_fallback";
  confidence?: number;
  sources?: string[];
}

interface FileItem {
  name: string;
  date: string;
  type: string;
  size: number;
}

interface HistoryItem {
  id: number;
  timestamp: string;
  question: string;
  answer: string;
  confidence: number;
  source_type: string;
  urls_used: string[];
}

// Helper to clean and summarize a file name into a neat subject title
const summarizeSubjectName = (name: string): string => {
  let n = name.replace(/\.[^/.]+$/, ""); // strip extension
  n = n.replace(/\([^)]*\)/g, "").replace(/\[[^\]]*\]/g, ""); // strip parentheticals
  n = n.replace(/[_-]/g, " "); // replace underscores/hyphens with spaces
  
  // Clean common suffixes/prefixes
  const noiseRegexes = [
    /for internships/gi,
    /for students/gi,
    /for beginners/gi,
    /google docs/gi,
    /google chrome/gi,
    /google/gi,
    /docs/gi,
    /final version/gi,
    /draft version/gi,
    /copy of/gi,
    /course notes/gi,
    /lecture notes/gi,
    /study guide/gi,
    /handout/gi,
    /textbook/gi,
    /slides/gi
  ];
  
  for (const regex of noiseRegexes) {
    n = n.replace(regex, "");
  }
  
  n = n.replace(/\s+/g, " "); // collapse whitespace
  n = n.trim();
  
  // Capitalize words
  n = n.split(" ").map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(" ");
  
  if (n.length < 3) {
    n = name.replace(/\.[^/.]+$/, "").replace(/[_-]/g, " ").trim();
  }
  
  // Limit to 4 words to keep it summarized
  const words = n.split(" ");
  if (words.length > 4) {
    return words.slice(0, 4).join(" ");
  }
  return n;
};

// Helper to generate a clean subject name from uploaded files
const generateSubjectFromFiles = (files: FileItem[]): string => {
  if (!files || files.length === 0) return "Study-MateX Workspace";
  
  if (files.length === 1) {
    return summarizeSubjectName(files[0].name);
  }

  const cleanedNames = files.map(f => summarizeSubjectName(f.name));
  
  // Find longest common prefix word-by-word
  const wordsArrays = cleanedNames.map(name => name.split(" "));
  const firstWords = wordsArrays[0];
  let commonWords: string[] = [];
  
  for (let i = 0; i < firstWords.length; i++) {
    const word = firstWords[i];
    const allHaveWord = wordsArrays.every(arr => arr[i] === word);
    if (allHaveWord) {
      commonWords.push(word);
    } else {
      break;
    }
  }

  if (commonWords.length > 0) {
    return commonWords.join(" ");
  }

  if (files.length === 2) {
    return `${cleanedNames[0]} & ${cleanedNames[1]}`;
  }
  return `${cleanedNames[0]} & ${files.length - 1} other sources`;
};

// Helper to generate a clean subject/workspace title from the first question
const generateSubjectFromQuery = (query: string): string => {
  let q = query.trim();
  q = q.replace(/[?.!]$/, ""); // remove trailing punctuation
  
  const lower = q.toLowerCase();
  const starters = [
    "what is a", "what is", "what are", "what's",
    "explain", "can you explain", "explain to me", "explain simply",
    "how to", "how do i", "how does",
    "tell me about", "what do you know about",
    "show me", "help me with", "write a", "generate a",
    "find", "search for"
  ];
  
  for (const starter of starters) {
    if (lower.startsWith(starter + " ")) {
      q = q.slice(starter.length + 1).trim();
      break;
    }
  }
  
  q = q.split(" ").map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(" ");
  
  const words = q.split(" ");
  if (words.length > 5) {
    return words.slice(0, 5).join(" ") + "...";
  }
  return q;
};

// Helper to map a subject title to a thematic emoji
const getEmojiForSubject = (title: string): string => {
  const t = title.toLowerCase();
  
  if (t.includes("ai") || t.includes("machine learning") || t.includes("deep learning") || t.includes("neural") || t.includes("llm") || t.includes("gpt") || t.includes("artificial intelligence")) {
    return "🧠";
  }
  if (t.includes("portfolio") || t.includes("resume") || t.includes("cv") || t.includes("job") || t.includes("career") || t.includes("interview") || t.includes("internship")) {
    return "💼";
  }
  if (t.includes("code") || t.includes("program") || t.includes("python") || t.includes("javascript") || t.includes("html") || t.includes("css") || t.includes("software") || t.includes("web") || t.includes("developer")) {
    return "💻";
  }
  if (t.includes("math") || t.includes("calculus") || t.includes("algebra") || t.includes("geometry") || t.includes("equation") || t.includes("statistic")) {
    return "➗";
  }
  if (t.includes("physic") || t.includes("chemist") || t.includes("biology") || t.includes("science") || t.includes("lab") || t.includes("experiment") || t.includes("cell")) {
    return "🔬";
  }
  if (t.includes("finance") || t.includes("money") || t.includes("business") || t.includes("economy") || t.includes("marketing") || t.includes("invest") || t.includes("stock")) {
    return "📈";
  }
  if (t.includes("history") || t.includes("civic") || t.includes("ancient") || t.includes("empire") || t.includes("government")) {
    return "🏛️";
  }
  if (t.includes("art") || t.includes("design") || t.includes("music") || t.includes("paint") || t.includes("draw")) {
    return "🎨";
  }
  if (t.includes("book") || t.includes("read") || t.includes("write") || t.includes("literature") || t.includes("english") || t.includes("essay") || t.includes("novel")) {
    return "📚";
  }
  if (t.includes("health") || t.includes("med") || t.includes("doctor") || t.includes("hospital") || t.includes("disease")) {
    return "🏥";
  }
  if (t.includes("engineer") || t.includes("robot") || t.includes("mechanic") || t.includes("build") || t.includes("construct")) {
    return "⚙️";
  }
  if (t.includes("rule") || t.includes("policy") || t.includes("law") || t.includes("guideline") || t.includes("legal") || t.includes("terms")) {
    return "📜";
  }
  if (t.includes("question") || t.includes("help") || t.includes("quiz") || t.includes("test") || t.includes("exam")) {
    return "❓";
  }
  return "📝";
};

export default function Home() {
  // Navigation & Panel States
  const [activeView, setActiveView] = useState<"chat" | "tools" | "history">("chat");
  const [chatMessages, setChatMessages] = useState<Message[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<{ type: "success" | "error"; msg: string } | null>(null);

  // Files & History fetched from API
  const [filesList, setFilesList] = useState<FileItem[]>([]);
  const [historyLogs, setHistoryLogs] = useState<HistoryItem[]>([]);
  const [subjectName, setSubjectName] = useState("Study-MateX Workspace");
  const [subjectEmoji, setSubjectEmoji] = useState("📝");



  // Refs
  const chatEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const API_BASE = "http://localhost:8000/api";

  // Get current date parts for calendar badge
  const currentDate = new Date();
  const currentMonth = currentDate.toLocaleString("default", { month: "short" });
  const currentDay = currentDate.getDate();

  // Scroll to bottom on messages change
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chatMessages]);

  // Sync subjectEmoji with subjectName
  useEffect(() => {
    setSubjectEmoji(getEmojiForSubject(subjectName));
  }, [subjectName]);

  // Fetch files and history on mount
  useEffect(() => {
    fetchFiles();
    fetchHistory();
  }, []);

  const fetchFiles = async () => {
    try {
      const res = await fetch(`${API_BASE}/files`);
      if (res.ok) {
        const data = await res.json();
        const files = data.files || [];
        setFilesList(files);
        if (files.length > 0) {
          setSubjectName(generateSubjectFromFiles(files));
        } else {
          setSubjectName("Study-MateX Workspace");
        }
      }
    } catch (err) {
      console.error("Failed to fetch files list:", err);
    }
  };

  const fetchHistory = async () => {
    try {
      const res = await fetch(`${API_BASE}/history?limit=15`);
      if (res.ok) {
        const data = await res.json();
        setHistoryLogs(data);
      }
    } catch (err) {
      console.error("Failed to fetch history:", err);
    }
  };

  const handleDeleteFile = async (filename: string) => {
    if (!confirm(`Are you sure you want to delete "${filename}"?`)) return;
    try {
      const res = await fetch(`${API_BASE}/files/${encodeURIComponent(filename)}`, {
        method: "DELETE",
      });
      if (res.ok) {
        setUploadStatus({
          type: "success",
          msg: `Deleted file "${filename}" successfully. Rebuilding index in background...`,
        });
        // Clear status after 3 seconds
        setTimeout(() => setUploadStatus(null), 3000);
        // Refresh files list
        fetchFiles();
      } else {
        const errData = await res.json();
        throw new Error(errData.detail || "Delete request failed");
      }
    } catch (err: any) {
      setUploadStatus({
        type: "error",
        msg: `Failed to delete document: ${err.message}`,
      });
      setTimeout(() => setUploadStatus(null), 4000);
    }
  };

  // Chat Submission Handler
  const handleChatSubmit = async (e?: React.FormEvent, customQuery?: string) => {
    if (e) e.preventDefault();
    const queryText = customQuery || chatInput;
    if (!queryText.trim() || loading) return;

    if (chatMessages.length === 0) {
      setSubjectName(generateSubjectFromQuery(queryText));
    }

    const userMsg: Message = {
      id: Math.random().toString(),
      role: "user",
      content: queryText,
    };

    setChatMessages((prev) => [...prev, userMsg]);
    setChatInput("");
    setLoading(true);

    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: queryText, threshold: 0.5 }),
      });

      if (!res.ok) {
        throw new Error("Chat request failed");
      }

      const data = await res.json();
      const assistantMsg: Message = {
        id: Math.random().toString(),
        role: "assistant",
        content: data.answer,
        agent: data.agent,
        confidence: data.confidence,
        sources: data.sources,
      };

      setChatMessages((prev) => [...prev, assistantMsg]);
      fetchHistory();
    } catch (err: any) {
      const errorMsg: Message = {
        id: Math.random().toString(),
        role: "assistant",
        content: `Error: Failed to process query. Details: ${err.message}`,
        agent: "local",
        confidence: 0,
        sources: [],
      };
      setChatMessages((prev) => [...prev, errorMsg]);
    } finally {
      setLoading(false);
    }
  };

  // Upload Files handler
  const handleFileUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploading(true);
    setUploadStatus(null);

    const formData = new FormData();
    for (let i = 0; i < files.length; i++) {
      formData.append("files", files[i]);
    }

    try {
      const res = await fetch(`${API_BASE}/upload`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        throw new Error("Ingest upload failed");
      }

      const data = await res.json();
      setUploadStatus({
        type: "success",
        msg: `Uploaded ${data.files.length} source file(s) successfully! Index updating.`,
      });

      // Refresh files list
      setTimeout(() => {
        fetchFiles();
      }, 1500);

      if (fileInputRef.current) fileInputRef.current.value = "";
    } catch (err: any) {
      setUploadStatus({
        type: "error",
        msg: `Failed to upload documents: ${err.message}`,
      });
    } finally {
      setUploading(false);
    }
  };

  const clearHistoryLogs = async () => {
    if (!confirm("Wipe interaction history?")) return;
    try {
      const res = await fetch(`${API_BASE}/history/clear`, { method: "POST" });
      if (res.ok) {
        setHistoryLogs([]);
      }
    } catch (err) {
      console.error(err);
    }
  };

  // Drag and Drop triggers
  const handleDragOver = (e: React.DragEvent) => e.preventDefault();
  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    if (e.dataTransfer.files) {
      handleFileUpload(e.dataTransfer.files);
    }
  };

  // Return file icon pill colors
  const getFileBadgeColor = (type: string) => {
    switch (type.toLowerCase()) {
      case "pdf":
        return "bg-rose-500/20 text-rose-400 border border-rose-500/30";
      case "docx":
      case "doc":
        return "bg-blue-500/20 text-blue-400 border border-blue-500/30";
      case "txt":
        return "bg-slate-500/20 text-slate-400 border border-slate-500/30";
      default:
        return "bg-amber-500/20 text-amber-400 border border-amber-500/30";
    }
  };

  return (
    <div className="flex h-screen bg-[#0b0b0d] text-[#e3e3e3] overflow-hidden font-sans relative">
      
      {/* 1. LEFT SIDEBAR (Thin, Icon-Only) */}
      <aside className="w-16 bg-[#111113] border-r border-[#222225] flex flex-col justify-between items-center py-4 z-20 shrink-0">
        <div className="flex flex-col items-center gap-6 w-full">
          {/* New Chat / Edit button */}
          <button
            onClick={() => {
              setChatMessages([]);
              setActiveView("chat");
              if (filesList.length > 0) {
                setSubjectName(generateSubjectFromFiles(filesList));
              } else {
                setSubjectName("Study-MateX Workspace");
              }
            }}
            className="h-10 w-10 rounded-xl hover:bg-[#202124] transition-colors flex items-center justify-center text-slate-400 hover:text-slate-100"
            title="New Chat"
          >
            <svg
              className="h-5 w-5"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"
              />
            </svg>
          </button>

          {/* Active Chat Button */}
          <button
            onClick={() => setActiveView("chat")}
            className={`h-10 w-10 rounded-xl transition-colors flex items-center justify-center ${
              activeView === "chat" ? "bg-[#282a2d] text-white" : "text-slate-400 hover:bg-[#202124] hover:text-slate-100"
            }`}
            title="Active Chat"
          >
            <MessageSquare className="h-5 w-5" />
          </button>

          {/* Previous Chats Button */}
          <button
            onClick={() => setActiveView("history")}
            className={`h-10 w-10 rounded-xl transition-colors flex items-center justify-center ${
              activeView === "history" ? "bg-[#282a2d] text-white" : "text-slate-400 hover:bg-[#202124] hover:text-slate-100"
            }`}
            title="Previous Chats"
          >
            <History className="h-5 w-5" />
          </button>

          {/* Sources / Folder list */}
          <button
            onClick={() => fileInputRef.current?.click()}
            className="h-10 w-10 rounded-xl hover:bg-[#202124] transition-colors flex items-center justify-center text-slate-400 hover:text-slate-100"
            title="Upload Sources"
          >
            <FolderOpen className="h-5 w-5" />
          </button>

          {/* Settings */}
          <button
            className="h-10 w-10 rounded-xl hover:bg-[#202124] transition-colors flex items-center justify-center text-slate-400 hover:text-slate-100"
            title="Settings"
          >
            <Settings className="h-5 w-5" />
          </button>

          {/* Grid Layout icon */}
          <button
            className="h-10 w-10 rounded-xl hover:bg-[#202124] transition-colors flex items-center justify-center text-slate-400 hover:text-slate-100"
            title="Layout Mode"
          >
            <Grid className="h-5 w-5" />
          </button>
        </div>

        {/* Bottom Profile avatar */}
        <div className="h-9 w-9 rounded-full bg-gradient-to-tr from-sky-400 to-indigo-500 flex items-center justify-center text-white font-bold text-xs shadow-md border border-[#2d2d30] cursor-pointer">
          <User className="h-4 w-4" />
        </div>
      </aside>

      {/* Hidden file input uploader */}
      <input
        type="file"
        ref={fileInputRef}
        onChange={(e) => handleFileUpload(e.target.files)}
        multiple
        accept=".pdf,.docx,.txt,.md"
        className="hidden"
      />

      {/* 2. MAIN APP PANEL (Radial Glow Center Background) */}
      <div className="flex-1 flex flex-col h-full min-w-0 bg-[#0e0e11] relative overflow-hidden">
        
        {/* Glow backdrop layer */}
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(24,37,68,0.22)_0%,rgba(11,11,13,0)_75%)] pointer-events-none z-0" />

        {/* TOP HEADER */}
        <header className="h-14 border-b border-[#1f1f23] px-6 flex items-center justify-between shrink-0 bg-[#0e0e11]/85 backdrop-blur z-10">
          {/* Logo */}
          <div className="flex items-center gap-2">
            {/* Colorful Study-MateX style diamond */}
            <div className="relative h-6 w-6 flex items-center justify-center shrink-0">
              <div className="absolute inset-0.5 bg-gradient-to-tr from-blue-500 via-indigo-500 to-amber-400 rounded-full blur-sm opacity-60 animate-pulse" />
              <svg
                viewBox="0 0 24 24"
                className="h-5 w-5 fill-current text-transparent bg-gradient-to-tr from-blue-400 via-purple-400 to-amber-300 bg-clip-text"
              >
                <path d="M12 2L14.7 9.3L22 12L14.7 14.7L12 22L9.3 14.7L2 12L9.3 9.3L12 2Z" />
              </svg>
            </div>
            <span className="font-semibold text-sm tracking-wide text-white">Study-MateX</span>
            {subjectName && (
              <>
                <span className="text-slate-700">|</span>
                <span className="text-xs text-slate-400 font-medium truncate max-w-[200px]" title={subjectName}>
                  {subjectName}
                </span>
              </>
            )}
          </div>

          {/* Right link items */}
          <div className="flex items-center gap-4 text-xs text-[#a0a0a5]">
            <button className="hover:text-white transition-colors h-7 w-7 rounded-full flex items-center justify-center hover:bg-[#202124]">
              <svg className="h-4 w-4" fill="currentColor" viewBox="0 0 16 16">
                <path d="M9.5 13a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0zm0-5a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0zm0-5a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0z" />
              </svg>
            </button>
          </div>
        </header>

        {/* WORKSPACE VIEW: CHAT & HOME */}
        {activeView === "chat" && (
          <div className="flex-1 flex flex-col h-full min-w-0 z-10 relative">
            
            {chatMessages.length === 0 ? (
              /* --- STUDY-MATEX / NOTEBOOKLM INTRO HOME STATE --- */
              <div className="flex-1 overflow-y-auto px-6 py-12 flex flex-col items-center justify-center">
                <div className="max-w-xl w-full text-center space-y-6">
                  {/* Dynamic Emoji Badge */}
                  <div className="mx-auto w-14 h-14 bg-gradient-to-tr from-[#1b1c21] to-[#2a2b30] border border-[#3e3f45] rounded-2xl flex items-center justify-center text-3xl shadow-xl transition-all duration-300 hover:scale-110 hover:shadow-2xl hover:border-slate-500 cursor-default">
                    {subjectEmoji}
                  </div>

                  {/* Title */}
                  <h2 className="text-3xl font-normal text-white tracking-tight">
                    {subjectName}
                  </h2>

                  {/* Sources pill wrapper */}
                  {filesList.length > 0 ? (
                    <div className="flex items-center justify-center">
                      <div className="inline-flex items-center gap-1.5 px-3 py-1 bg-[#1e1f21] border border-[#2f3032] rounded-full text-xs font-medium text-slate-300">
                        {/* Red mini PDF badges */}
                        {filesList.slice(0, 3).map((f, i) => (
                          <span
                            key={i}
                            className="text-[8px] px-1 bg-red-600/30 text-red-400 border border-red-500/20 rounded font-bold font-mono uppercase"
                          >
                            {f.type}
                          </span>
                        ))}
                        <span className="text-slate-400">
                          {filesList.length} source{filesList.length > 1 ? "s" : ""}
                        </span>
                      </div>
                    </div>
                  ) : (
                    <div className="text-xs text-slate-500">
                      No document sources uploaded yet. Click + below to add study files.
                    </div>
                  )}

                  {/* Interactive pill input container */}
                  <form
                    onSubmit={handleChatSubmit}
                    className="relative w-full max-w-lg mx-auto bg-[#1e1f22] border border-[#2f3033] hover:border-slate-700/80 rounded-full px-5 py-3.5 flex items-center gap-3 transition-colors shadow-lg mt-8"
                  >
                    {/* Add/Plus icon */}
                    <button
                      type="button"
                      onClick={() => fileInputRef.current?.click()}
                      className="p-1.5 rounded-full hover:bg-[#282a2d] text-slate-400 hover:text-white transition-colors"
                      title="Upload study document"
                    >
                      <Plus className="h-4.5 w-4.5" />
                    </button>

                    {/* Chat Text area */}
                    <input
                      type="text"
                      value={chatInput}
                      onChange={(e) => setChatInput(e.target.value)}
                      placeholder="Ask Study-MateX"
                      className="flex-1 bg-transparent border-none focus:outline-none text-sm text-slate-100 placeholder-slate-500"
                    />



                    {/* Mic */}
                    <button
                      type="button"
                      className="p-1.5 rounded-full hover:bg-[#282a2d] text-slate-400 hover:text-white transition-colors shrink-0"
                    >
                      <Mic className="h-4 w-4" />
                    </button>
                  </form>

                  {/* Ingestion statuses */}
                  {uploading && (
                    <div className="text-xs text-blue-400 flex items-center justify-center gap-2 animate-pulse">
                      <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                      <span>Ingesting documents...</span>
                    </div>
                  )}

                  {uploadStatus && (
                    <div className="text-xs text-emerald-400/90 font-medium">
                      {uploadStatus.msg}
                    </div>
                  )}

                  {/* Suggestion Files list */}
                  {filesList.length > 0 && (
                    <div className="pt-10 max-w-lg mx-auto w-full text-left space-y-1">
                      {filesList.map((file, idx) => (
                        <div
                          key={idx}
                          className="flex items-center justify-between py-3.5 border-b border-[#1f2023] text-sm hover:bg-slate-800/5 px-2 rounded-lg transition-all group"
                        >
                          <div className="flex items-center gap-3 min-w-0">
                            {/* File type icon badge */}
                            <span className={`px-1.5 py-0.5 rounded text-[8px] font-bold font-mono uppercase shrink-0 ${getFileBadgeColor(file.type)}`}>
                              {file.type}
                            </span>
                            <span className="text-slate-300 truncate font-medium max-w-[320px]" title={file.name}>
                              {file.name}
                            </span>
                          </div>
                          <div className="flex items-center gap-3 shrink-0">
                            <span className="text-xs text-slate-500 font-medium group-hover:hidden">
                              {file.date}
                            </span>
                            <button
                              onClick={() => handleDeleteFile(file.name)}
                              className="p-1.5 rounded hover:bg-red-500/15 text-slate-500 hover:text-red-400 opacity-0 group-hover:opacity-100 transition-all cursor-pointer hidden group-hover:flex"
                              title="Delete source document"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ) : (
              /* --- ACTIVE CHAT FLOW STATE --- */
              <div className="flex-1 flex flex-col h-full min-w-0 overflow-hidden">
                {/* Chat Message list scroller */}
                <div className="flex-1 overflow-y-auto px-6 py-8 space-y-6">
                  {chatMessages.map((msg) => (
                    <div
                      key={msg.id}
                      className={`flex flex-col max-w-2xl mx-auto ${
                        msg.role === "user" ? "items-end" : "items-start"
                      }`}
                    >
                      {msg.role === "user" ? (
                        /* User request style (plain bold title look) */
                        <div className="text-base font-semibold text-white px-2 py-1 leading-relaxed max-w-full">
                          {msg.content}
                        </div>
                      ) : (
                        /* Assistant answer wrapper */
                        <div className="w-full space-y-4">
                          {/* Main Text Content */}
                          <div className="text-sm text-slate-300 leading-relaxed whitespace-pre-wrap pl-1">
                            {msg.content}
                          </div>

                          {/* Source / provenance badge */}
                          {msg.agent && (
                            <div className="pl-1 pt-3 border-t border-[#1f1f23] flex flex-col gap-2">

                              {/* Human-readable source pill */}
                              {msg.agent === "local" ? (
                                <div className="flex items-center gap-2">
                                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-emerald-500/15 text-emerald-400 border border-emerald-500/25">
                                    <svg className="h-3 w-3" fill="currentColor" viewBox="0 0 20 20">
                                      <path fillRule="evenodd" d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4zm2 6a1 1 0 011-1h6a1 1 0 110 2H7a1 1 0 01-1-1zm1 3a1 1 0 100 2h6a1 1 0 100-2H7z" clipRule="evenodd" />
                                    </svg>
                                    From your uploaded documents
                                  </span>
                                  <span className="text-[10px] text-slate-600 font-mono">
                                    match {((msg.confidence ?? 0) * 100).toFixed(0)}%
                                  </span>
                                </div>
                              ) : msg.agent === "groq_fallback" ? (
                                <div className="flex items-center gap-2">
                                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-amber-500/15 text-amber-400 border border-amber-500/25">
                                    <svg className="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                                      <path strokeLinecap="round" strokeLinejoin="round" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                                    </svg>
                                    Low-confidence document match — still grounded in your uploaded files
                                  </span>
                                </div>
                              ) : (
                                /* groq_direct — no documents uploaded */
                                <div className="flex items-center gap-2">
                                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-violet-500/15 text-violet-400 border border-violet-500/25">
                                    <svg className="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                                      <path strokeLinecap="round" strokeLinejoin="round" d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.347.347a3.001 3.001 0 01-4.243 0l-.347-.347z" />
                                    </svg>
                                    General knowledge — Groq AI
                                  </span>
                                  <span className="text-[10px] text-slate-600">Upload a document to get answers from your study material</span>
                                </div>
                              )}

                              {/* Source file chips (only for local) */}
                              {msg.agent === "local" && msg.sources && msg.sources.length > 0 && (
                                <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                                  {msg.sources.map((src, i) => (
                                    <span
                                      key={i}
                                      className="px-2 py-0.5 bg-[#17181c] border border-[#2a2b30] text-[10px] rounded-md font-mono text-slate-400 truncate max-w-[220px]"
                                    >
                                      📄 {src}
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  ))}

                  {loading && (
                    <div className="flex items-center gap-3 max-w-2xl mx-auto text-slate-500 text-xs pl-1">
                      <RefreshCw className="h-3.5 w-3.5 animate-spin text-indigo-500" />
                      <span>Synthesizing study answers...</span>
                    </div>
                  )}
                  <div ref={chatEndRef} />
                </div>

                {/* BOTTOM FLOATING INPUT PILL */}
                <div className="p-6 border-t border-[#1f1f23] bg-[#0e0e11] shrink-0">
                  <form
                    onSubmit={handleChatSubmit}
                    className="relative w-full max-w-xl mx-auto bg-[#1e1f22] border border-[#2f3033] hover:border-slate-700/80 rounded-full px-5 py-3.5 flex items-center gap-3 transition-colors shadow-lg"
                  >
                    {/* Add button */}
                    <button
                      type="button"
                      onClick={() => fileInputRef.current?.click()}
                      className="p-1.5 rounded-full hover:bg-[#282a2d] text-slate-400 hover:text-white transition-colors"
                    >
                      <Plus className="h-4.5 w-4.5" />
                    </button>

                    <input
                      type="text"
                      value={chatInput}
                      onChange={(e) => setChatInput(e.target.value)}
                      placeholder="Ask Study-MateX"
                      className="flex-1 bg-transparent border-none focus:outline-none text-sm text-slate-100 placeholder-slate-500"
                    />



                    <button
                      type="submit"
                      disabled={!chatInput.trim() || loading}
                      className="p-1.5 rounded-full bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-40 transition-all shrink-0"
                    >
                      <CornerDownLeft className="h-3.5 w-3.5" />
                    </button>
                  </form>
                </div>
              </div>
            )}
          </div>
        )}

        {/* VIEW 2: HISTORY LOGS */}
        {activeView === "history" && (
          <div className="flex-1 flex flex-col h-full min-w-0 z-10 overflow-y-auto">
            <header className="h-16 border-b border-[#1f1f23] px-8 flex items-center justify-between shrink-0 bg-[#0e0e11]/80 backdrop-blur sticky top-0 z-20">
              <span className="font-semibold text-sm text-slate-200 flex items-center gap-2">
                <History className="h-4.5 w-4.5 text-indigo-400" />
                <span>Previous Chats</span>
              </span>
              
              {historyLogs.length > 0 && (
                <button
                  onClick={clearHistoryLogs}
                  className="py-1.5 px-3 bg-red-750 hover:bg-red-650 text-white rounded-lg text-xs font-bold transition-all flex items-center gap-1.5"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>Clear All History</span>
                </button>
              )}
            </header>

            <div className="p-8 max-w-4xl mx-auto w-full">
              {historyLogs.length === 0 ? (
                <div className="border border-[#1f1f23] bg-[#111113] p-12 text-center rounded-2xl max-w-md mx-auto mt-12 space-y-3">
                  <History className="h-10 w-10 text-slate-600 mx-auto" />
                  <h3 className="font-semibold text-slate-300">No logs found</h3>
                  <p className="text-xs text-slate-500">
                    Interactions will populate logs database.
                  </p>
                </div>
              ) : (
                <div className="border border-[#1f1f23] bg-[#111113] rounded-xl overflow-hidden">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-[#1f1f23] bg-[#0c0c0e] text-xs font-semibold text-slate-400 uppercase tracking-wider">
                        <th className="p-4">Time</th>
                        <th className="p-4">Question</th>
                        <th className="p-4">Source</th>
                        <th className="p-4">Confidence</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#1f1f23]/60 text-sm">
                      {historyLogs.map((log) => (
                        <tr key={log.id} className="hover:bg-slate-800/10">
                          <td className="p-4 text-xs font-mono text-slate-500">
                            {new Date(log.timestamp).toLocaleDateString()}
                          </td>
                          <td className="p-4 font-semibold text-slate-200 max-w-sm truncate">
                            {log.question}
                          </td>
                          <td className="p-4">
                            <span
                              className={`px-2 py-0.5 rounded-full text-[9px] font-bold uppercase tracking-wider ${
                                log.source_type === "local"
                                  ? "bg-emerald-950/40 text-emerald-400 border border-emerald-900/30"
                                  : "bg-sky-950/40 text-sky-400 border border-sky-900/30"
                              }`}
                            >
                              {log.source_type}
                            </span>
                          </td>
                          <td className="p-4 text-xs font-mono text-slate-400">
                            {log.confidence?.toFixed(3)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}

      </div>
    </div>
  );
}
