import os
import re
import json
import urllib.parse
import urllib.request
import streamlit as st
from google import genai
from pypdf import PdfReader
from youtube_transcript_api import YouTubeTranscriptApi

st.set_page_config(page_title="NEURO·NOTEBOOK", page_icon="🧠", layout="wide")
MODEL = "gemini-2.5-flash"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@600;800&family=Inter:wght@400;500;600&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.stApp {
  background:
    radial-gradient(900px 500px at 10% -10%, rgba(0,245,212,.14), transparent 60%),
    radial-gradient(800px 500px at 100% 0%, rgba(155,93,229,.18), transparent 60%),
    linear-gradient(rgba(255,255,255,.025) 1px, transparent 1px) 0 0/42px 42px,
    linear-gradient(90deg, rgba(255,255,255,.025) 1px, transparent 1px) 0 0/42px 42px,
    #060912;
  color: #dbe7f3;
}
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.2rem; max-width: 1500px; }
.brand { font-family: 'Orbitron', sans-serif; font-weight: 800; font-size: 1.6rem; letter-spacing: 3px;
  background: linear-gradient(90deg,#00f5d4,#9b5de5,#f15bb5); -webkit-background-clip: text;
  -webkit-text-fill-color: transparent; margin: 0; }
.tag { color:#6f86a0; font-size:.8rem; letter-spacing:2px; margin-bottom:.6rem; }
.ptitle { font-family:'Orbitron',sans-serif; font-size:.78rem; letter-spacing:2.5px; color:#00f5d4; margin-bottom:.5rem; }
div[data-testid="stVerticalBlockBorderWrapper"] {
  background: rgba(12,18,34,.72); backdrop-filter: blur(10px);
  border: 1px solid rgba(0,245,212,.22) !important; border-radius: 18px !important;
  box-shadow: 0 0 24px rgba(0,245,212,.06), inset 0 0 30px rgba(155,93,229,.05);
}
.stButton > button {
  width: 100%; background: linear-gradient(135deg, rgba(0,245,212,.10), rgba(155,93,229,.14));
  color: #e8f6ff; border: 1px solid rgba(0,245,212,.35); border-radius: 12px; transition: all .2s;
}
.stButton > button:hover { border-color:#00f5d4; box-shadow:0 0 16px rgba(0,245,212,.45); transform: translateY(-1px); color:#fff; }
.src { display:flex; gap:10px; align-items:center; padding:8px 10px; margin-bottom:6px;
  border:1px solid rgba(155,93,229,.35); border-radius:12px; background:rgba(155,93,229,.08); font-size:.85rem; }
.src small { color:#7e93ab; display:block; }
div[data-testid="stChatMessage"] { background: rgba(255,255,255,.03); border: 1px solid rgba(255,255,255,.06); border-radius: 14px; }
.stTabs [data-baseweb="tab"] { color:#8aa0b8; }
.stTabs [aria-selected="true"] { color:#00f5d4 !important; }
textarea, input { background:#0a1122 !important; color:#e8f6ff !important; border-radius:10px !important; }
.guard { font-size:.72rem; color:#f15bb5; letter-spacing:1px; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# ---------- state ----------
ss = st.session_state
ss.setdefault("sources", [])   # {name, kind, text}
ss.setdefault("chat", [])
ss.setdefault("studio", None)

api_key = st.sidebar.text_input("🔑 Gemini API Key", type="password",
                                value=os.getenv("GEMINI_API_KEY", ""))
st.sidebar.caption("Free key: aistudio.google.com/apikey")


# ---------- helpers ----------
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
        raise ValueError("Yeh valid YouTube link nahi hai")
    vid = m.group(1)
    snippets = YouTubeTranscriptApi().fetch(vid)
    lines, last = [], -999
    for s in snippets:  # timestamp har ~30 sec baad, taake citations ban saken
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


def pdf_load(f):
    pages = []
    for i, p in enumerate(PdfReader(f).pages, 1):
        pages.append(f"\n[Page {i}]\n{p.extract_text() or ''}")
    return "".join(pages)


def condense(text, name):
    """Bohat lambi sources (3-4 ghante ke podcasts) ko chunk karke notes banata hai."""
    chunks = [text[i:i + 150000] for i in range(0, len(text), 150000)]
    notes = [llm("Is part ke detailed notes banao. Saare important points, naam, numbers aur "
                 f"[timestamps/page] barkarar rakho:\n\n{c}") for c in chunks]
    return "\n".join(notes)


def context(selected):
    parts = [f"=== SOURCE: {s['name']} ===\n{s['text']}" for s in selected]
    ctx = "\n\n".join(parts)
    if len(ctx) > 700000:
        parts = [f"=== SOURCE: {s['name']} ===\n{condense(s['text'], s['name'])}" for s in selected]
        ctx = "\n\n".join(parts)
    return ctx


RULES = ("You are a source-grounded research assistant. Use ONLY the sources below. "
         "Never use outside knowledge. If the answer is not in the sources, reply exactly: "
         "'Yeh information aapke sources mein nahi hai.' "
         "Cite every claim like [Source name, 12:30] for videos or [Source name, Page 3] for PDFs. "
         "Reply in the same language/style as the user (Roman Urdu if they write Roman Urdu).")

STUDIO = {
    "📄 Summary": "Write a clear structured summary with key takeaways.",
    "🗂 Briefing Doc": "Write a briefing document: overview, main themes, key facts, conclusions.",
    "❓ FAQ": "Create 10 FAQs with answers.",
    "🧠 Quiz": "Create 8 multiple-choice questions with the correct answer and a short explanation.",
    "🕒 Timeline": "Create a chronological timeline with timestamps/pages where available.",
    "🕸 Mind Map": "MINDMAP",
}

# ---------- header ----------
st.markdown('<p class="brand">NEURO·NOTEBOOK</p><div class="tag">SOURCE-GROUNDED AI · YOUTUBE · PDF · PODCASTS</div>',
            unsafe_allow_html=True)

if not api_key:
    st.info("👈 Pehle sidebar mein Gemini API key daalein.")
    st.stop()

left, mid, right = st.columns([1.05, 2.2, 1.15], gap="medium")

# ---------- LEFT: sources ----------
with left:
    with st.container(border=True, height=700):
        st.markdown('<div class="ptitle">◈ SOURCES</div>', unsafe_allow_html=True)
        t1, t2, t3 = st.tabs(["▶ YouTube", "📄 PDF", "✍ Text"])
        with t1:
            url = st.text_input("Video / podcast link", label_visibility="collapsed",
                                placeholder="https://youtube.com/watch?v=...")
            if st.button("Add video", key="addyt") and url:
                try:
                    with st.spinner("Transcript nikal raha hoon..."):
                        name, text = yt_load(url)
                    ss.sources.append({"name": name, "kind": "▶", "text": text, "on": True})
                    st.rerun()
                except Exception as e:
                    st.error(f"Transcript nahi mili (captions on hone chahiye): {e}")
        with t2:
            f = st.file_uploader("PDF", type="pdf", label_visibility="collapsed")
            if st.button("Add PDF", key="addpdf") and f:
                ss.sources.append({"name": f.name, "kind": "📄", "text": pdf_load(f), "on": True})
                st.rerun()
        with t3:
            title = st.text_input("Title", placeholder="Note title")
            body = st.text_area("Paste text", height=120, label_visibility="collapsed")
            if st.button("Add text", key="addtxt") and body:
                ss.sources.append({"name": title or "Pasted text", "kind": "✍", "text": body, "on": True})
                st.rerun()

        st.markdown("---")
        if not ss.sources:
            st.caption("Abhi koi source nahi. Upar se add karein.")
        for i, s in enumerate(ss.sources):
            words = len(s["text"].split())
            st.markdown(f'<div class="src"><span style="font-size:1.2rem">{s["kind"]}</span>'
                        f'<div>{s["name"][:46]}<small>{words:,} words</small></div></div>',
                        unsafe_allow_html=True)
            c1, c2 = st.columns([3, 1])
            s["on"] = c1.checkbox("Use", value=s["on"], key=f"on{i}")
            if c2.button("✕", key=f"rm{i}"):
                ss.sources.pop(i)
                st.rerun()

selected = [s for s in ss.sources if s["on"]]

# ---------- MIDDLE: chat ----------
with mid:
    with st.container(border=True, height=700):
        h1, h2 = st.columns([4, 1])
        h1.markdown(f'<div class="ptitle">◈ CHAT · {len(selected)} SOURCE(S) ACTIVE</div>'
                    '<div class="guard">🔒 GROUNDED MODE: sirf aapke sources se jawab</div>',
                    unsafe_allow_html=True)
        if h2.button("Clear", key="clr"):
            ss.chat = []
            st.rerun()
        box = st.container(height=520, border=False)
        with box:
            if not ss.chat:
                st.caption("Source add karein aur sawal poochein. Jawab citations ke saath aayega, "
                           "aur jo cheez source mein nahi hogi wo bataya nahi jayega.")
            for m in ss.chat:
                with st.chat_message(m["role"]):
                    st.markdown(m["content"])
        q = st.chat_input("Apne sources se kuch bhi poochein...")
        if q:
            if not selected:
                st.warning("Kam az kam ek source select karein.")
            else:
                ss.chat.append({"role": "user", "content": q})
                hist = "\n".join(f"{m['role']}: {m['content']}" for m in ss.chat[-7:-1])
                with st.spinner("Sources parh raha hoon..."):
                    ans = llm(f"{RULES}\n\n{context(selected)}\n\nChat so far:\n{hist}\n\nQuestion: {q}")
                ss.chat.append({"role": "assistant", "content": ans})
                st.rerun()

# ---------- RIGHT: studio ----------
with right:
    with st.container(border=True, height=700):
        st.markdown('<div class="ptitle">◈ STUDIO</div>', unsafe_allow_html=True)
        keys = list(STUDIO)
        for a in range(0, len(keys), 2):
            cols = st.columns(2)
            for col, k in zip(cols, keys[a:a + 2]):
                if col.button(k, key=f"st{k}"):
                    if not selected:
                        st.warning("Source select karein.")
                    else:
                        with st.spinner(f"{k} ban raha hai..."):
                            ctx = context(selected)
                            if STUDIO[k] == "MINDMAP":
                                out = llm(f"{RULES}\n\n{ctx}\n\nReturn ONLY valid Graphviz DOT code for a mind "
                                          "map (no markdown fences). Start with: digraph G { rankdir=LR; "
                                          "bgcolor=transparent; node [shape=box style=\"rounded,filled\" "
                                          "fillcolor=\"#0b1d2a\" color=\"#00f5d4\" fontcolor=white]; "
                                          "edge [color=\"#9b5de5\"]; ...")
                                out = re.sub(r"```\w*", "", out).strip()
                            else:
                                out = llm(f"{RULES}\n\n{ctx}\n\nTask: {STUDIO[k]}")
                        ss.studio = {"title": k, "body": out, "map": STUDIO[k] == "MINDMAP"}
        if ss.studio:
            st.markdown("---")
            st.markdown(f'<div class="ptitle">{ss.studio["title"]}</div>', unsafe_allow_html=True)
            if ss.studio["map"]:
                try:
                    st.graphviz_chart(ss.studio["body"], use_container_width=True)
                except Exception:
                    st.code(ss.studio["body"])
            else:
                st.markdown(ss.studio["body"])
