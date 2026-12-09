import re

import streamlit as st

import audio_overview, briefing, chat, core, faq, flashcards, mindmap, quiz, study_guide, video_overview

st.set_page_config(page_title="StudyLM", page_icon="📚", layout="wide")

@st.cache_data(show_spinner="Fetching page…", ttl=3600)
def fetch_cached(u):
    return core.fetch_url(u)


MODELS = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "openai/gpt-oss-120b", "openai/gpt-oss-20b"]

try:
    key = st.secrets.get("GROQ_API_KEY", "")
except Exception:
    key = ""

# ---------------- Sidebar ----------------
with st.sidebar:
    st.title("📚 StudyLM")
    st.caption("Notebook-style study tools powered by Groq")

    if not key:
        key = st.text_input("Groq API key", type="password", help="Free at console.groq.com")

    core.MODEL = st.selectbox("Model", MODELS)
    max_chars = st.slider("Max source size (characters)", 4000, 30000, 14000, step=1000,
                          help="Longer sources use more tokens. Lower this if you hit Groq rate limits.")
    core.VOICE_ENGINE = st.selectbox(
        "Voice engine (audio/video)", ["auto", "gTTS", "edge-tts"],
        help="auto tries edge-tts (better voices) and falls back to gTTS.")

    st.divider()
    st.subheader("Sources")
    files = st.file_uploader("Upload files", type=["pdf", "docx", "txt", "md"], accept_multiple_files=True)
    url = st.text_input("Web page URL", help="Press Enter after pasting the link")
    pasted = st.text_area("Or paste text", height=120, help="Click outside the box (or Ctrl+Enter) to apply")

    # Sources load automatically: no button needed, and uploads + URL + pasted text can be combined.
    parts, errors = [], []
    for f in files or []:
        try:
            parts.append(f"## {f.name}\n" + core.extract_text(f.name, f.getvalue()))
        except Exception as e:
            errors.append(f"{f.name}: {e}")
    if url.strip():
        try:
            parts.append(f"## {url.strip()}\n" + fetch_cached(url.strip()))
        except Exception as e:
            errors.append(f"URL: {e}")
    if pasted.strip():
        parts.append("## Pasted text\n" + pasted)
    for e in errors:
        st.error(e)

    full = "\n\n".join(parts)
    new_src = re.sub(r"[ \t]+", " ", full).strip()[:max_chars] if full.strip() else None
    if new_src != st.session_state.get("src"):  # sources changed -> reset generated content
        st.session_state.src = new_src
        st.session_state.out = {}
        st.session_state.chat = []
    if new_src:
        st.success(f"Loaded {len(new_src):,} characters from {len(parts)} source(s)")
        if len(full) > max_chars:
            st.info(f"Source is long; using the first {max_chars:,} characters.")

# ---------------- Main ----------------
st.header("Your notebook")

FEATURES = [
    ("💬 Chat", chat), ("📖 Study guide", study_guide), ("📄 Briefing", briefing),
    ("❓ FAQ", faq), ("📝 Quiz", quiz), ("🃏 Flashcards", flashcards),
    ("🧠 Mind map", mindmap), ("🎧 Audio overview", audio_overview),
    ("🎬 Video overview", video_overview),
]
tabs = st.tabs([n for n, _ in FEATURES])

src = st.session_state.get("src")
if not src or not key:
    for tab in tabs:
        with tab:
            if not key:
                st.warning("Add your Groq API key in the sidebar (or set GROQ_API_KEY in Streamlit secrets).")
            else:
                st.info("Add at least one source in the sidebar to get started.")
    st.stop()

from groq import Groq

client = Groq(api_key=key)
out = st.session_state.setdefault("out", {})
for tab, (_, module) in zip(tabs, FEATURES):
    with tab:
        module.render(st, client, src, out)
