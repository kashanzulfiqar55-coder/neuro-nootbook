import os
import re
import json
import urllib.parse
import urllib.request
import streamlit as st
from google import genai
from google.genai import types
from pypdf import PdfReader
from youtube_transcript_api import YouTubeTranscriptApi

st.set_page_config(page_title="NEURO·NOTEBOOK", page_icon="🧠", layout="wide",
                   initial_sidebar_state="collapsed")
MODEL = "gemini-2.5-flash"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@600;800&family=Inter:wght@400;500;600&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.stApp {
  background:
    radial-gradient(900px 500px at 8% -10%, rgba(0,245,212,.14), transparent 60%),
    radial-gradient(800px 500px at 100% 0%, rgba(155,93,229,.18), transparent 60%),
    linear-gradient(rgba(255,255,255,.025) 1px, transparent 1px) 0 0/42px 42px,
    linear-gradient(90deg, rgba(255,255,255,.025) 1px, transparent 1px) 0 0/42px 42px,
    #060912;
  color: #dbe7f3;
}
header[data-testid="stHeader"] { background: transparent; height: 0; }
#MainMenu, footer { visibility: hidden; }
.block-container { padding: 0.8rem 1.2rem 0 1.2rem; max-width: 100% !important; }
.brand { font-family: 'Orbitron', sans-serif; font-weight: 800; font-size: 1.5rem; letter-spacing: 3px;
  background: linear-gradient(90deg,#00f5d4,#9b5de5,#f15bb5); -webkit-background-clip: text;
  -webkit-text-fill-color: transparent; margin: 0; line-height: 1.2; }
.tag { color:#6f86a0; font-size:.75rem; letter-spacing:2px; margin-bottom:.5rem; }
.ptitle { font-family:'Orbitron',sans-serif; font-size:.78rem; letter-spacing:2.5px; color:#00f5d4; margin-bottom:.4rem; }

/* full-height panels */
.st-key-left, .st-key-mid, .st-key-right {
  height: calc(100vh - 105px); overflow-y: auto;
  background: rgba(12,18,34,.75); border: 1px solid rgba(0,245,212,.25); border-radius: 18px;
  padding: 14px; box-shadow: 0 0 24px rgba(0,245,212,.07), inset 0 0 30px rgba(155,93,229,.05);
}
.st-key-chatbox { height: calc(100vh - 290px); overflow-y: auto; padding-right: 6px; }

.stButton > button {
  width: 100%; background: linear-gradient(135deg, rgba(0,245,212,.10), rgba(155,93,229,.14));
  color: #e8f6ff; border: 1px solid rgba(0,245,212,.35); border-radius: 12px; transition: all .2s;
}
.stButton > button:hover { border-color:#00f5d4; box-shadow:0 0 16px rgba(0,245,212,.45); transform: translateY(-1px); color:#fff; }
.src { display:flex; gap:10px; align-items:center; padding:8px 10px; margin:6px 0 2px 0;
  border:1px solid rgba(155,93,229,.4); border-radius:12px; background:rgba(155,93,229,.1); font-size:.85rem; }
.src small { color:#7e93ab; display:block; }
.tile { text-align:center; padding:12px 6px 8px 6px; margin-bottom:4px; border-radius:14px;
  border:1px solid rgba(0,245,212,.28); background:rgba(0,245,212,.05); }
.tile .ic { font-size:1.9rem; line-height:1.2; }
.tile .nm { font-weight:600; font-size:.92rem; color:#e8f6ff; margin-top:2px; }
.tile .ds { font-size:.72rem; color:#7e93ab; }
div[data-testid="stChatMessage"] { background: rgba(255,255,255,.03); border: 1px solid rgba(255,255,255,.07); border-radius: 14px; }
.stTabs [data-baseweb="tab"] { color:#8aa0b8; }
.stTabs [aria-selected="true"] { color:#00f5d4 !important; }
textarea, input { background:#0a1122 !important; color:#e8f6ff !important; border-radius:10px !important; }
.guard { font-size:.72rem; color:#f15bb5; letter-spacing:1px; margin-bottom:.4rem; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("sources", [])
ss.setdefault("chat", [])
ss.setdefault("studio", None)


def secret_key():
    try:
        return st.secrets["GEMINI_API_KEY"]
    except Exception:
        return os.getenv("GEMINI_API_KEY", "")


api_key = secret_key() or ss.get("key", "")

st.markdown('<p class="brand">NEURO·NOTEBOOK</p>'
            '<div class="tag">SOURCE-GROUNDED AI · YOUTUBE · PDF · PODCASTS</div>', unsafe_allow_html=True)

if not api_key:
    k = st.text_input("Enter your Gemini API key to start", type="password",
                      help="Free key: aistudio.google.com/apikey")
    if k:
        ss["key"] = k
        st.rerun()
    st.stop()


def llm(prompt):
    client = genai.Client(api_key=api_key)
    return client.models.generate_content(model=MODEL, contents=prompt).text


def stamp(t):
    t = int(t)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def yt_load(url):
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url)
    if not m:
        raise ValueError("This is not a valid YouTube link")
    vid = m.group(1)
    snippets = YouTubeTranscriptApi().fetch(vid)
    lines, last = [], -999
    for s in snippets:
        if s.start - last >= 30:
            lines.append(f"\n[{stamp(s.start)}] ")
            last = s.start
        lines.append(s.text + " ")
    try:
        o = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url)
        title = json.loads(urllib.request.urlopen(o, timeout=6).read())["title"]
    except Exception:
        title = f"YouTube {vid}"
    return title, "".join(lines)


def yt_gemini(url):
    """Fallback: Gemini watches the public video itself (no transcript needed)."""
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url)
    if not m:
        raise ValueError("This is not a valid YouTube link")
    vid = m.group(1)
    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content(model=MODEL, contents=types.Content(parts=[
        types.Part(file_data=types.FileData(file_uri=f"https://www.youtube.com/watch?v={vid}")),
        types.Part(text="Write very detailed notes of this ENTIRE video, from start to the very end. "
                        "Put a [MM:SS] (or [H:MM:SS]) timestamp at the start of every 1-2 minutes of content. "
                        "Keep all key statements, names, numbers, examples and who said what."),
    ]))
    try:
        o = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url)
        title = json.loads(urllib.request.urlopen(o, timeout=6).read())["title"]
    except Exception:
        title = f"YouTube {vid}"
    return title, resp.text


def pdf_load(f):
    return "".join(f"\n[Page {i}]\n{p.extract_text() or ''}" for i, p in enumerate(PdfReader(f).pages, 1))


def condense(text):
    chunks = [text[i:i + 150000] for i in range(0, len(text), 150000)]
    return "\n".join(llm("Write detailed notes for this part. Keep all key points, names, numbers and "
                         f"[timestamps/pages]:\n\n{c}") for c in chunks)


def context(selected):
    ctx = "\n\n".join(f"=== SOURCE: {s['name']} ===\n{s['text']}" for s in selected)
    if len(ctx) > 700000:
        ctx = "\n\n".join(f"=== SOURCE: {s['name']} ===\n{condense(s['text'])}" for s in selected)
    return ctx


RULES = ("You are a source-grounded research assistant. Use ONLY the sources below. Never use outside "
         "knowledge. If the answer is not in the sources, reply exactly: 'This information is not in your "
         "sources.' Cite every claim like [Source name, 12:30] for videos or [Source name, Page 3] for PDFs. "
         "Reply in the same language the user writes in.")

STUDIO = [
    ("📄", "Summary", "Key takeaways", "Write a clear structured summary with key takeaways."),
    ("🗂", "Briefing Doc", "Overview and facts", "Write a briefing document: overview, main themes, key facts, conclusions."),
    ("❓", "FAQ", "10 questions", "Create 10 FAQs with answers."),
    ("🧠", "Quiz", "8 MCQs", "Create 8 multiple-choice questions with the correct answer and a short explanation."),
    ("🕒", "Timeline", "Events in order", "Create a chronological timeline with timestamps/pages where available."),
    ("🕸", "Mind Map", "Visual topic map", "MINDMAP"),
]

left, mid, right = st.columns([1.05, 2.3, 1.15], gap="medium")

# ---------------- LEFT: SOURCES ----------------
with left:
    with st.container(key="left"):
        st.markdown('<div class="ptitle">◈ SOURCES</div>', unsafe_allow_html=True)
        t1, t2, t3 = st.tabs(["▶ YouTube", "📄 PDF", "✍ Text"])
        with t1:
            url = st.text_input("YouTube link", placeholder="https://youtube.com/watch?v=...")
            if st.button("Add video", key="addyt") and url:
                try:
                    try:
                        with st.spinner("Fetching transcript..."):
                            name, text = yt_load(url)
                    except Exception:
                        with st.spinner("YouTube blocked the transcript. Gemini is watching the video "
                                        "instead (can take 1-3 minutes for long videos)..."):
                            name, text = yt_gemini(url)
                    ss.sources.append({"name": name, "kind": "▶", "text": text, "on": True})
                    st.rerun()
                except Exception as e:
                    st.error("Could not load this video. It must be public (not private or age-restricted). "
                             f"Tip: paste the transcript in the Text tab instead. Details: {e}")
        with t2:
            f = st.file_uploader("Upload a PDF", type="pdf")
            if st.button("Add PDF", key="addpdf") and f:
                ss.sources.append({"name": f.name, "kind": "📄", "text": pdf_load(f), "on": True})
                st.rerun()
        with t3:
            title = st.text_input("Title", placeholder="Note title")
            body = st.text_area("Paste your text", height=120)
            if st.button("Add text", key="addtxt") and body:
                ss.sources.append({"name": title or "Pasted text", "kind": "✍", "text": body, "on": True})
                st.rerun()

        st.markdown("---")
        st.markdown('<div class="ptitle">YOUR SOURCES</div>', unsafe_allow_html=True)
        if not ss.sources:
            st.caption("No sources yet. Add a video, PDF or text above.")
        for i, s in enumerate(ss.sources):
            st.markdown(f'<div class="src"><span style="font-size:1.2rem">{s["kind"]}</span>'
                        f'<div>{s["name"][:44]}<small>{len(s["text"].split()):,} words</small></div></div>',
                        unsafe_allow_html=True)
            c1, c2 = st.columns([3, 2])
            s["on"] = c1.checkbox("Use in chat", value=s["on"], key=f"on{i}")
            if c2.button("Remove", key=f"rm{i}"):
                ss.sources.pop(i)
                st.rerun()

selected = [s for s in ss.sources if s["on"]]

# ---------------- MIDDLE: CHAT ----------------
with mid:
    with st.container(key="mid"):
        h1, h2 = st.columns([4, 1])
        h1.markdown(f'<div class="ptitle">◈ CHAT · {len(selected)} SOURCE(S) ACTIVE</div>'
                    '<div class="guard">🔒 GROUNDED MODE: answers come only from your sources</div>',
                    unsafe_allow_html=True)
        if h2.button("Clear chat", key="clr"):
            ss.chat = []
            st.rerun()
        with st.container(key="chatbox"):
            if not ss.chat:
                st.caption("Add a source, then ask a question. Every answer includes citations, and "
                           "anything not found in your sources will not be answered.")
            for m in ss.chat:
                with st.chat_message(m["role"]):
                    st.markdown(m["content"])
        q = st.chat_input("Ask anything about your sources...")
        if q:
            if not selected:
                st.warning("Select at least one source first.")
            else:
                ss.chat.append({"role": "user", "content": q})
                hist = "\n".join(f"{m['role']}: {m['content']}" for m in ss.chat[-7:-1])
                with st.spinner("Reading your sources..."):
                    ans = llm(f"{RULES}\n\n{context(selected)}\n\nChat so far:\n{hist}\n\nQuestion: {q}")
                ss.chat.append({"role": "assistant", "content": ans})
                st.rerun()

# ---------------- RIGHT: STUDIO ----------------
with right:
    with st.container(key="right"):
        st.markdown('<div class="ptitle">◈ STUDIO</div>', unsafe_allow_html=True)
        for a in range(0, len(STUDIO), 2):
            cols = st.columns(2)
            for col, (icon, name, desc, task) in zip(cols, STUDIO[a:a + 2]):
                with col:
                    st.markdown(f'<div class="tile"><div class="ic">{icon}</div>'
                                f'<div class="nm">{name}</div><div class="ds">{desc}</div></div>',
                                unsafe_allow_html=True)
                    if st.button("Generate", key=f"st{name}"):
                        if not selected:
                            st.warning("Select a source first.")
                        else:
                            with st.spinner(f"Creating {name}..."):
                                ctx = context(selected)
                                if task == "MINDMAP":
                                    out = llm(f"{RULES}\n\n{ctx}\n\nReturn ONLY valid Graphviz DOT code for a "
                                              "mind map (no markdown fences). Start with: digraph G { rankdir=LR; "
                                              "bgcolor=transparent; node [shape=box style=\"rounded,filled\" "
                                              "fillcolor=\"#0b1d2a\" color=\"#00f5d4\" fontcolor=white]; "
                                              "edge [color=\"#9b5de5\"]; ...")
                                    out = re.sub(r"```\w*", "", out).strip()
                                else:
                                    out = llm(f"{RULES}\n\n{ctx}\n\nTask: {task}")
                            ss.studio = {"title": f"{icon} {name}", "body": out, "map": task == "MINDMAP"}
        if ss.studio:
            st.markdown("---")
            st.markdown(f'<div class="ptitle">{ss.studio["title"].upper()}</div>', unsafe_allow_html=True)
            if ss.studio["map"]:
                try:
                    st.graphviz_chart(ss.studio["body"], use_container_width=True)
                except Exception:
                    st.code(ss.studio["body"])
            else:
                st.markdown(ss.studio["body"])
