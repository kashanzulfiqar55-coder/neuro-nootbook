import os
import re
import json
import math
from concurrent.futures import ThreadPoolExecutor
import time
import urllib.parse
import urllib.request
import streamlit as st
try:
    import httpx
except ImportError:
    httpx = None
from google import genai
from google.genai import types, errors
from pypdf import PdfReader
from youtube_transcript_api import YouTubeTranscriptApi

st.set_page_config(page_title="NEURO·NOTEBOOK", page_icon="🧠", layout="wide",
                   initial_sidebar_state="collapsed")
MODELS = ["gemini-flash-latest", "gemini-flash-lite-latest", "gemini-2.5-flash"]  # safe fallbacks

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
/* readable chat text */
div[data-testid="stChatMessage"], div[data-testid="stChatMessage"] * { color: #e8f6ff !important; text-transform: none !important; }
div[data-testid="stChatMessage"] code { color: #00f5d4 !important; }
/* dark chat input */
div[data-testid="stChatInput"] { background: #0a1122 !important; border: 1px solid rgba(0,245,212,.45) !important; border-radius: 14px !important; }
div[data-testid="stChatInput"] > div, div[data-testid="stChatInput"] div { background: transparent !important; }
div[data-testid="stChatInput"] textarea { color: #e8f6ff !important; -webkit-text-fill-color: #e8f6ff !important; }
div[data-testid="stChatInput"] textarea::placeholder { color: #7e93ab !important; -webkit-text-fill-color: #7e93ab !important; }
div[data-testid="stBottom"], div[data-testid="stBottomBlockContainer"] { background: transparent !important; }
/* dark uploader */
[data-testid="stFileUploaderDropzone"] { background: #0a1122 !important; border: 1px dashed rgba(0,245,212,.45) !important; border-radius: 12px; }
[data-testid="stFileUploaderDropzone"] * { color: #cfe3f5 !important; }
[data-testid="stFileUploaderFile"], [data-testid="stFileUploaderFile"] * { background: transparent !important; color: #e8f6ff !important; }
[data-testid="stFileUploader"] section + div { background: rgba(155,93,229,.10) !important; border-radius: 12px; }
label, [data-testid="stWidgetLabel"] p { color: #9fb4c9 !important; }
/* stop panels overflowing the screen */
[data-testid="stColumn"] { min-width: 0 !important; }
.st-key-left, .st-key-mid, .st-key-right { overflow-x: hidden; box-sizing: border-box; }
[data-testid="stFileUploader"] * { background-color: transparent !important; color: #dbe7f3 !important; }
[data-testid="stFileUploader"] svg { fill: #00f5d4 !important; }
[data-testid="stFileUploaderDropzone"] { background: #0a1122 !important; }
[data-testid="stFileUploaderFile"] { background: rgba(155,93,229,.14) !important; border-radius: 10px; }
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


class AppError(Exception):
    def __init__(self, msg, kind="other"):
        super().__init__(msg)
        self.kind = kind


def friendly(e):
    code = getattr(e, "code", None)
    msg = str(e)
    if code == 429 or "RESOURCE_EXHAUSTED" in msg:
        return ("Gemini free-tier limit reached (too many requests, or too much text per minute/day). "
                "Please wait about 1 minute and try again, or use fewer or shorter sources.")
    if "API key" in msg or code in (401, 403):
        return "Your Gemini API key is invalid or not allowed. Please check the key and try again."
    if code in (500, 503, 504):
        return "Gemini is busy right now. Please try again in a moment."
    if code == 400:
        return f"Gemini rejected this request (content may be too large or unsupported). Detail: {msg[:200]}"
    return f"Gemini error {code}: {msg[:220]}"


@st.cache_data(ttl=3600, show_spinner=False)
def available_models(key):
    client = make_client(key, 15)
    names = []
    for m in client.models.list():
        acts = getattr(m, "supported_actions", None) or []
        if "generateContent" in acts:
            names.append(m.name.replace("models/", ""))
    return names


AUTO = "Auto (newest Flash)"


def auto_models(key):
    """Ask Google which models this key can use; newest Flash first."""
    try:
        names = available_models(key)
    except Exception:
        return MODELS
    skip = ("image", "tts", "live", "audio", "embedding", "robotics", "computer", "imagen", "veo",
            "gemma", "learnlm", "native", "vision")
    ok = [n for n in names if n.startswith("gemini") and not any(b in n for b in skip)]

    def ver(n):
        m = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
        return float(m.group(1)) if m else 0.0

    def key_fn(n):
        group = 0 if ("flash" in n and "lite" not in n) else (1 if "flash-lite" in n else 2)
        unstable = 1 if ("preview" in n or "exp" in n) else 0
        return (group, -ver(n), unstable, n)

    ok.sort(key=key_fn)
    return ok[:3] + [m for m in MODELS if m not in ok[:3]]


def pick_models(key):
    """Order: your choice, last model that worked, then newest first. Slow/failing models are skipped for 10 min."""
    base = auto_models(key)
    state = st.session_state
    bad = {m for m, t in state.get("bad_models", {}).items() if time.time() - t < 600}
    choice = state.get("model_choice") or os.getenv("GEMINI_MODEL")
    order = []
    if choice and choice != AUTO:
        order.append(choice)
    if state.get("good_model"):
        order.append(state["good_model"])
    order += base
    out = list(dict.fromkeys(order))
    return [m for m in out if m not in bad] or out


def mark_bad(model):
    st.session_state.setdefault("bad_models", {})[model] = time.time()


def is_timeout(e):
    if httpx is not None and isinstance(e, httpx.TimeoutException):
        return True
    return isinstance(e, TimeoutError) or "Timeout" in type(e).__name__


def with_timeout(fn, seconds, *args):
    """Run fn but give up after `seconds` (YouTube blocking can otherwise hang forever)."""
    ex = ThreadPoolExecutor(1)
    try:
        return ex.submit(fn, *args).result(timeout=seconds)
    finally:
        ex.shutdown(wait=False)


def make_client(key, timeout=40):
    """Client with a hard time limit and no hidden retries (those caused endless waiting)."""
    try:
        opts = types.HttpOptions(timeout=int(timeout * 1000),
                                 retry_options=types.HttpRetryOptions(attempts=1))
    except Exception:
        try:
            opts = types.HttpOptions(timeout=int(timeout * 1000))
        except Exception:
            opts = None
    return genai.Client(api_key=key, http_options=opts)


def cfgs():
    """Settings that make the model answer fast (thinking off/low); last one = plain."""
    out = []
    for kw in ({"thinking_budget": 0}, {"thinking_level": "low"}):
        try:
            out.append(types.GenerateContentConfig(thinking_config=types.ThinkingConfig(**kw)))
        except Exception:
            pass
    return out + [None]


def stream_llm(prompt, timeout=12):
    """Yield the answer piece by piece. A slow or failing model is skipped quickly."""
    client = make_client(api_key, timeout)
    last = None
    for model in pick_models(api_key):
        for cfg in cfgs():
            got = False
            try:
                for ch in client.models.generate_content_stream(model=model, contents=prompt, config=cfg):
                    if ch.text:
                        if not got:
                            st.session_state["last_model"] = model
                            st.session_state["good_model"] = model
                        got = True
                        yield ch.text
                if got:
                    return
                break  # empty answer: try the next model
            except errors.APIError as e:
                last = e
                if got:
                    yield "\n\n*(connection interrupted, please ask again)*"
                    return
                if e.code == 400 and cfg is not None:
                    continue  # this model does not accept the fast setting: retry plain
                if e.code in (429, 500, 503, 504, 404):
                    mark_bad(model)
                    break
                raise AppError(friendly(e), "bad_request" if e.code in (400, 403) else "other")
            except Exception as e:
                if is_timeout(e):
                    last = e
                    mark_bad(model)
                    if got:
                        yield "\n\n*(connection interrupted, please ask again)*"
                        return
                    break
                raise AppError(f"Problem contacting Gemini ({type(e).__name__}: {str(e)[:150]}). Please try again.")
    if last is not None and is_timeout(last):
        raise AppError("Gemini did not respond in time on any model. Please try again in a minute.")
    if last is not None and getattr(last, "code", None) == 404:
        raise AppError("No compatible Gemini model was found for your API key. Create a new key at "
                       "aistudio.google.com/apikey and try again.")
    raise AppError(friendly(last) if last else "No answer received from Gemini. Please try again.")


def gen(contents, timeout=12):
    text = "".join(stream_llm(contents, timeout))
    if not text.strip():
        raise AppError("Gemini returned an empty answer. Please try again.")
    return text


STOP = set("the a an and or of to in on for is are was were be this that it with as at by from what who why how "
           "when which about tell me please give explain kya hai hain ka ki ke ko se mein me aur par ye wo yeh "
           "koi kuch batao bataye".split())


def split_chunks(text, size=2500):
    out, cur = [], ""
    for line in text.split("\n"):
        if cur and len(cur) + len(line) > size:
            out.append(cur)
            cur = ""
        cur += line + "\n"
    if cur.strip():
        out.append(cur)
    return out


def retrieve(selected, query, budget=60000):
    """Send Gemini only the most relevant parts of big sources (much faster than everything)."""
    total = sum(len(x["text"]) for x in selected)
    if total <= budget:
        return "\n\n".join(f"=== SOURCE: {x['name']} ===\n{x['text']}" for x in selected)
    items = []
    for si, x in enumerate(selected):
        if "chunks" not in x:
            x["chunks"] = split_chunks(x["text"])
        items += [(si, c) for c in x["chunks"]]
    n = len(items)
    words = [w for w in re.findall(r"\w+", query.lower()) if len(w) > 2 and w not in STOP]
    low = [c.lower() for _, c in items]
    idf = {w: math.log(1 + n / (1 + sum(1 for t in low if w in t))) for w in words}
    scores = [sum(t.count(w) * idf[w] for w in words) for t in low]
    chosen, used = [], 0
    for i in sorted(range(n), key=lambda i: -scores[i]):
        if scores[i] <= 0 or used + len(items[i][1]) > budget * 0.7:
            break
        chosen.append(i)
        used += len(items[i][1])
    for i in range(0, n, max(1, n // 12)):  # spread-out context, helps non-English questions
        if used + len(items[i][1]) > budget:
            break
        if i not in chosen:
            chosen.append(i)
            used += len(items[i][1])
    out, last_src = [], None
    for i in sorted(chosen):
        si, c = items[i]
        if si != last_src:
            out.append(f"=== SOURCE: {selected[si]['name']} ===")
            last_src = si
        out.append(c)
    return "\n".join(out)


def llm(prompt):
    return gen(prompt)


def add_source(name, kind, text):
    if not text or not text.strip():
        st.error("No readable text found in this source (a scanned PDF has no text).")
        return
    ss.sources.append({"name": name, "kind": kind, "text": text, "on": True})
    st.rerun()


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
        raise AppError("This is not a valid YouTube link.")
    vid = m.group(1)
    try:
        text = gen(types.Content(parts=[
            types.Part(file_data=types.FileData(file_uri=f"https://www.youtube.com/watch?v={vid}")),
            types.Part(text="Write very detailed notes of this ENTIRE video, from start to the very end. "
                            "Put a [MM:SS] (or [H:MM:SS]) timestamp at the start of every 1-2 minutes of content. "
                            "Keep all key statements, names, numbers, examples and who said what."),
        ]), timeout=120)
    except AppError as e:
        if e.kind == "bad_request":
            raise AppError("Gemini could not open this video. It may be private, age-restricted, deleted, "
                           "region-locked or too long. Try a public video, or paste its transcript "
                           "in the Text tab.")
        raise
    try:
        o = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url)
        title = json.loads(urllib.request.urlopen(o, timeout=6).read())["title"]
    except Exception:
        title = f"YouTube {vid}"
    return title, text


def pdf_load(f):
    return "".join(f"\n[Page {i}]\n{p.extract_text() or ''}" for i, p in enumerate(PdfReader(f).pages, 1))


def condense(text):
    chunks = [text[i:i + 150000] for i in range(0, len(text), 150000)]
    return "\n".join(llm("Write detailed notes for this part. Keep all key points, names, numbers and "
                         f"[timestamps/pages]:\n\n{c}") for c in chunks)


def context(selected):
    total = sum(len(x["text"]) for x in selected)
    parts = []
    for x in selected:
        body = x["text"]
        if total > 400000:  # too big: use cached condensed notes
            if "notes" not in x:
                x["notes"] = condense(x["text"]) if len(x["text"]) > 100000 else x["text"]
            body = x["notes"]
        parts.append("=== SOURCE: " + x["name"] + " ===\n" + body)
    return "\n\n".join(parts)[:500000]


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
                            name, text = with_timeout(yt_load, 15, url)
                    except Exception:
                        with st.spinner("YouTube blocked the transcript. Gemini is watching the video "
                                        "instead (can take 1-3 minutes for long videos)..."):
                            name, text = yt_gemini(url)
                    add_source(name, "▶", text)
                except AppError as e:
                    st.error(str(e))
                except Exception:
                    st.error("Could not load this video. Use a public video, or paste its transcript "
                             "in the Text tab.")
        with t2:
            f = st.file_uploader("Upload a PDF", type="pdf")
            if st.button("Add PDF", key="addpdf") and f:
                try:
                    pdf_text = pdf_load(f)
                except Exception:
                    pdf_text = ""
                add_source(f.name, "📄", pdf_text)
        with t3:
            title = st.text_input("Title", placeholder="Note title")
            body = st.text_area("Paste your text", height=120)
            if st.button("Add text", key="addtxt") and body:
                add_source(title or "Pasted text", "✍", body)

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
        h1, hm, h2 = st.columns([3, 1.5, 1])
        try:
            model_opts = [AUTO] + available_models(api_key)
        except Exception:
            model_opts = [AUTO]
        hm.selectbox("Gemini model", model_opts, key="model_choice", label_visibility="collapsed",
                     help="Pick a model, e.g. a Gemini 3.5 one if your key has it. Auto = newest Flash.")
        h1.markdown(f'<div class="ptitle">◈ CHAT · {len(selected)} SOURCE(S) ACTIVE</div>'
                    '<div class="guard">🔒 GROUNDED MODE: answers come only from your sources</div>',
                    unsafe_allow_html=True)
        if h2.button("Clear chat", key="clr"):
            ss.chat = []
            st.rerun()
        chatbox = st.container(key="chatbox")
        with chatbox:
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
                hist = "\n".join(f"{m['role']}: {m['content']}" for m in ss.chat[-6:])
                prompt = f"{RULES}\n\n{retrieve(selected, q)}\n\nChat so far:\n{hist}\n\nQuestion: {q}"
                try:
                    with chatbox:
                        with st.chat_message("user"):
                            st.markdown(q)
                        with st.chat_message("assistant"):
                            ph = st.empty()
                            ph.caption("⏳ Reading your sources...")

                            def pieces():
                                try:
                                    for t in stream_llm(prompt):
                                        ph.empty()
                                        yield t
                                finally:
                                    ph.empty()

                            ans = st.write_stream(pieces())
                            st.caption(f"Model: {ss.get('last_model', '?')}")
                except AppError as e:
                    st.error(str(e))
                else:
                    ss.chat.append({"role": "user", "content": q})
                    ss.chat.append({"role": "assistant", "content": ans})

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
                            try:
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
                            except AppError as e:
                                st.error(str(e))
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
