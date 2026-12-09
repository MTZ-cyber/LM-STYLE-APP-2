# StudyLM - SINGLE FILE VERSION (everything inside app.py, no other .py files needed)
import importlib
import importlib.util
import subprocess
import sys
import types

# ---- Self-installing dependencies: works even if requirements.txt is wrong or missing ----
_NEEDED = {"groq": "groq", "pypdf": "pypdf", "docx": "python-docx", "bs4": "beautifulsoup4",
           "requests": "requests", "gtts": "gTTS", "edge_tts": "edge-tts", "PIL": "Pillow"}


def _missing():
    return [pkg for mod, pkg in _NEEDED.items() if importlib.util.find_spec(mod) is None]


def _ensure_packages():
    todo = _missing()
    if not todo or getattr(sys, "_studylm_tried", False):  # try only once per server process
        return todo
    sys._studylm_tried = True
    for cmd in ([sys.executable, "-m", "pip", "install", "-q", *todo],
                ["uv", "pip", "install", "--python", sys.executable, "-q", *todo]):
        try:
            subprocess.check_call(cmd, timeout=240)
            break
        except Exception:
            continue
    importlib.invalidate_caches()
    return _missing()


_STILL_MISSING = _ensure_packages()

_MODULES = {}
_MODULES['core'] = r'''
"""Shared helpers used by every feature file."""
import io
import json
import re

MODEL = "llama-3.3-70b-versatile"  # app.py overwrites this from the sidebar
MAX_CHARS = 14000  # default; the sidebar slider overrides it
VOICE_ENGINE = "auto"  # auto | gTTS | edge-tts
GROUND = "Use ONLY the provided source. If something is not in the source, say so. "


# ---------- Sources ----------
def extract_text(name: str, data: bytes) -> str:
    n = name.lower()
    if n.endswith(".pdf"):
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(data))
        text = "\n".join((p.extract_text() or "") for p in r.pages)
        if len(text.strip()) < 20:
            raise ValueError("no readable text found (scanned/image-only PDF?). Try a text PDF or paste the text.")
        return text
    if n.endswith(".docx"):
        import docx
        d = docx.Document(io.BytesIO(data))
        return "\n".join(p.text for p in d.paragraphs)
    return data.decode("utf-8", errors="ignore")


def fetch_url(url: str) -> str:
    import requests
    from bs4 import BeautifulSoup
    html = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"}).text
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "nav", "footer", "header"]):
        t.decompose()
    return re.sub(r"\n{3,}", "\n\n", soup.get_text("\n"))


def clip(text: str, limit: int = None) -> str:
    return re.sub(r"[ \t]+", " ", text).strip()[: limit or MAX_CHARS]


# ---------- LLM ----------
def llm(client, system: str, user: str, json_mode: bool = False, temperature: float = 0.4) -> str:
    kwargs = dict(
        model=MODEL,
        temperature=temperature,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
    )
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    return client.chat.completions.create(**kwargs).choices[0].message.content


def parse_json(raw: str):
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    return json.loads(raw)


# ---------- Audio ----------
GTTS_TLD = {"A": "com", "B": "co.uk"}  # two accents = two "voices"
EDGE_VOICE = {"A": "en-US-GuyNeural", "B": "en-US-JennyNeural"}


def _tts_gtts(text, who):
    from gtts import gTTS
    buf = io.BytesIO()
    gTTS(text=text, lang="en", tld=GTTS_TLD[who]).write_to_fp(buf)
    return buf.getvalue()


def _tts_edge(text, who):
    import asyncio
    import edge_tts

    async def run():
        data = b""
        async for chunk in edge_tts.Communicate(text, EDGE_VOICE[who]).stream():
            if chunk["type"] == "audio":
                data += chunk["data"]
        return data

    data = asyncio.run(run())
    if not data:
        raise RuntimeError("edge-tts returned no audio")
    return data


def tts(text: str, who: str = "A") -> bytes:
    """who = 'A' or 'B'. Engine is chosen in the sidebar; 'auto' tries edge-tts then gTTS."""
    engine = VOICE_ENGINE
    if engine in ("auto", "edge-tts"):
        try:
            return _tts_edge(text, who)
        except Exception:
            if engine == "edge-tts":
                raise
    return _tts_gtts(text, who)


# ---------- Streamlit helper ----------
def generate_once(st, out: dict, name: str, fn, *args, client=None, src=None):
    """Show a Generate button, run fn(client, src, *args) once, cache in `out`."""
    if st.button(f"Generate {name}", key=f"gen_{name}"):
        with st.spinner(f"Generating {name}…"):
            try:
                out[name] = fn(client, src, *args)
            except Exception as e:
                st.error(f"Failed: {e}")
    return out.get(name)
'''

_MODULES['chat'] = r'''
import core


def ask(client, src, history, question):
    msgs = [{"role": "system", "content": core.GROUND +
             "Answer the user's questions about the source, concisely.\n\nSOURCE:\n" + src}]
    msgs += history[-6:] + [{"role": "user", "content": question}]
    return client.chat.completions.create(model=core.MODEL, messages=msgs, temperature=0.2).choices[0].message.content


def render(st, client, src, out):
    hist = st.session_state.setdefault("chat", [])
    for m in hist:
        st.chat_message(m["role"]).write(m["content"])
    if q := st.chat_input("Ask about your sources"):
        st.chat_message("user").write(q)
        with st.spinner("Thinking…"):
            ans = ask(client, src, hist, q)
        st.chat_message("assistant").write(ans)
        hist += [{"role": "user", "content": q}, {"role": "assistant", "content": ans}]
'''

_MODULES['study_guide'] = r'''
import core


def generate(client, src):
    return core.llm(
        client, core.GROUND + "You are a study-guide writer. Output Markdown.",
        "Create a study guide with: Key Concepts (with definitions), Short-Answer Questions "
        "(with answers), Essay Questions, and a Glossary.\n\nSOURCE:\n" + src)


def render(st, client, src, out):
    res = core.generate_once(st, out, "Study guide", generate, client=client, src=src)
    if res:
        st.markdown(res)
        st.download_button("Download .md", res, "study_guide.md", key="dl_study")
'''

_MODULES['briefing'] = r'''
import core


def generate(client, src):
    return core.llm(
        client, core.GROUND + "You write executive briefing documents in Markdown.",
        "Write a briefing doc with: Overview, Key Points, Important Details, Implications.\n\nSOURCE:\n" + src)


def render(st, client, src, out):
    res = core.generate_once(st, out, "Briefing", generate, client=client, src=src)
    if res:
        st.markdown(res)
        st.download_button("Download .md", res, "briefing.md", key="dl_briefing")
'''

_MODULES['faq'] = r'''
import core


def generate(client, src):
    return core.llm(
        client, core.GROUND + "Output Markdown.",
        "Write 8-10 FAQs a newcomer would ask, each as a bold question followed by a concise answer.\n\nSOURCE:\n" + src)


def render(st, client, src, out):
    res = core.generate_once(st, out, "FAQ", generate, client=client, src=src)
    if res:
        st.markdown(res)
        st.download_button("Download .md", res, "faq.md", key="dl_faq")
'''

_MODULES['quiz'] = r'''
import core


def generate(client, src, n=5):
    raw = core.llm(
        client, core.GROUND + "Return only JSON.",
        f'Make {n} multiple-choice questions. JSON format: {{"questions":[{{"q":"...",'
        f'"options":["A","B","C","D"],"answer_index":0,"explanation":"..."}}]}}\n\nSOURCE:\n{src}',
        json_mode=True)
    qs = core.parse_json(raw)["questions"]
    return [q for q in qs if len(q.get("options", [])) >= 2 and 0 <= q.get("answer_index", -1) < len(q["options"])]


def render(st, client, src, out):
    qs = core.generate_once(st, out, "Quiz", generate, client=client, src=src)
    if not qs:
        return
    score = answered = 0
    for i, q in enumerate(qs):
        choice = st.radio(f"**{i + 1}. {q['q']}**", q["options"], index=None, key=f"quiz_{i}")
        if choice is not None:
            answered += 1
            ok = q["options"].index(choice) == q["answer_index"]
            score += ok
            msg = "Correct! " if ok else f"Not quite. Answer: {q['options'][q['answer_index']]}. "
            (st.success if ok else st.error)(msg + q.get("explanation", ""))
    if answered == len(qs):
        st.metric("Score", f"{score}/{len(qs)}")
'''

_MODULES['flashcards'] = r'''
import csv
import io
import random

import core


def generate(client, src, n=12):
    raw = core.llm(
        client, core.GROUND + "Return only JSON.",
        f'Make {n} study flashcards. JSON: {{"cards":[{{"front":"question or term","back":"short answer"}}]}}'
        "\n\nSOURCE:\n" + src, json_mode=True)
    return [c for c in core.parse_json(raw)["cards"] if c.get("front") and c.get("back")]


def to_csv(cards) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    for c in cards:
        w.writerow([c["front"], c["back"]])
    return buf.getvalue()  # importable into Anki / Quizlet


def render(st, client, src, out):
    cards = core.generate_once(st, out, "Flashcards", generate, client=client, src=src)
    if not cards:
        return
    s = st.session_state
    s.setdefault("fc_i", 0)
    s.setdefault("fc_flip", False)
    s["fc_i"] %= len(cards)
    card = cards[s["fc_i"]]
    st.caption(f"Card {s['fc_i'] + 1} of {len(cards)}")
    text = card["back"] if s["fc_flip"] else card["front"]
    label = "ANSWER" if s["fc_flip"] else "QUESTION"
    st.markdown(
        f"<div style='padding:48px 24px;border-radius:16px;border:2px solid #6366f1;text-align:center;"
        f"font-size:24px'><div style='font-size:12px;opacity:.6'>{label}</div>{text}</div>",
        unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    if c1.button("⬅️ Prev"):
        s["fc_i"] -= 1; s["fc_flip"] = False; st.rerun()
    if c2.button("🔄 Flip"):
        s["fc_flip"] = not s["fc_flip"]; st.rerun()
    if c3.button("Next ➡️"):
        s["fc_i"] += 1; s["fc_flip"] = False; st.rerun()
    if c4.button("🔀 Shuffle"):
        random.shuffle(cards); s["fc_i"] = 0; s["fc_flip"] = False; st.rerun()
    st.download_button("Download CSV (Anki/Quizlet)", to_csv(cards), "flashcards.csv", key="dl_fc")
'''

_MODULES['mindmap'] = r'''
import core


def _esc(s):
    return str(s).replace('"', "'").replace("\\", "")


def to_dot(m: dict) -> str:
    lines = ["digraph G {", "rankdir=LR;",
             'node [shape=box, style="rounded,filled", fillcolor="#eef2ff", fontname="Helvetica"];',
             f'root [label="{_esc(m["root"])}", fillcolor="#c7d2fe", fontsize=16];']
    for i, b in enumerate(m.get("branches", [])):
        lines.append(f'b{i} [label="{_esc(b["name"])}", fillcolor="#e0f2fe"];')
        lines.append(f"root -> b{i};")
        for j, c in enumerate(b.get("children", [])):
            lines.append(f'c{i}_{j} [label="{_esc(c)}", fillcolor="#f0fdf4"];')
            lines.append(f"b{i} -> c{i}_{j};")
    lines.append("}")
    return "\n".join(lines)


def generate(client, src):
    raw = core.llm(
        client, core.GROUND + "Return only JSON.",
        'Build a mind map. JSON: {"root":"title","branches":[{"name":"...","children":["...","..."]}]} '
        "with 4-7 branches, 2-4 short children each (max 5 words per label).\n\nSOURCE:\n" + src,
        json_mode=True)
    return to_dot(core.parse_json(raw))


def render(st, client, src, out):
    dot = core.generate_once(st, out, "Mind map", generate, client=client, src=src)
    if dot:
        st.graphviz_chart(dot, use_container_width=True)
'''

_MODULES['audio_overview'] = r'''
import core

VOICES = {"Alex": "A", "Sam": "B"}


def generate(client, src):
    raw = core.llm(
        client, core.GROUND + "Return only JSON.",
        'Write a lively two-host podcast dialogue (about 12-16 turns) explaining the source. '
        'Hosts: "Alex" and "Sam". JSON: {"lines":[{"speaker":"Alex","text":"..."}]}\n\nSOURCE:\n' + src,
        json_mode=True, temperature=0.7)
    return [l for l in core.parse_json(raw)["lines"] if l.get("text")]


def make_audio(lines) -> bytes:
    return b"".join(core.tts(l["text"], VOICES.get(l["speaker"], "A")) for l in lines)


def render(st, client, src, out):
    st.caption("Two-host podcast. Voice engine is set in the sidebar.")
    lines = core.generate_once(st, out, "Audio script", generate, client=client, src=src)
    if not lines:
        return
    if st.button("🔊 Create audio"):
        with st.spinner("Recording…"):
            out["audio"] = make_audio(lines)
    if out.get("audio"):
        st.audio(out["audio"], format="audio/mp3")
        st.download_button("Download MP3", out["audio"], "audio_overview.mp3", key="dl_audio")
    with st.expander("Transcript"):
        for l in lines:
            st.markdown(f"**{l['speaker']}:** {l['text']}")
'''

_MODULES['video_overview'] = r'''
import io
import textwrap

import core


def generate(client, src):
    raw = core.llm(
        client, core.GROUND + "Return only JSON.",
        'Create a 5-7 slide video overview. JSON: {"slides":[{"title":"...","bullets":["..",".."],'
        '"narration":"2-3 spoken sentences"}]}\n\nSOURCE:\n' + src, json_mode=True)
    return core.parse_json(raw)["slides"]


def _font(size):
    from PIL import ImageFont
    for p in ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default(size=size)


def render_slide(slide: dict, idx: int, total: int) -> bytes:
    from PIL import Image, ImageDraw
    W, H = 1280, 720
    img = Image.new("RGB", (W, H), "#0f172a")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 18, H], fill="#6366f1")
    d.text((70, 60), "\n".join(textwrap.wrap(slide["title"], 34)), font=_font(52), fill="#ffffff")
    y = 230
    for b in slide.get("bullets", [])[:5]:
        wrapped = textwrap.wrap(b, 55)
        d.text((90, y), "•  " + wrapped[0], font=_font(34), fill="#e2e8f0")
        for extra in wrapped[1:]:
            y += 44
            d.text((125, y), extra, font=_font(34), fill="#e2e8f0")
        y += 70
    d.text((W - 160, H - 50), f"{idx}/{total}", font=_font(26), fill="#94a3b8")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def render(st, client, src, out):
    slides = core.generate_once(st, out, "Video slides", generate, client=client, src=src)
    if not slides:
        return
    if st.button("🎞️ Render slides + narration"):
        with st.spinner("Rendering…"):
            out["vid"] = [(render_slide(s, i + 1, len(slides)), core.tts(s["narration"]))
                          for i, s in enumerate(slides)]
    if out.get("vid"):
        n = st.slider("Slide", 1, len(slides), 1)
        img, aud = out["vid"][n - 1]
        st.image(img)
        st.audio(aud, format="audio/mp3")
        st.caption(slides[n - 1]["narration"])
'''

for _name, _code in _MODULES.items():
    _mod = types.ModuleType(_name)
    sys.modules[_name] = _mod
    exec(compile(_code, _name + ".py", "exec"), _mod.__dict__)
# ----- end of embedded feature modules; the app starts below -----

import re

import streamlit as st

try:
    _STILL_MISSING
except NameError:
    _STILL_MISSING = []

import audio_overview, briefing, chat, core, faq, flashcards, mindmap, quiz, study_guide, video_overview

st.set_page_config(page_title="StudyLM", page_icon="📚", layout="wide")

@st.cache_data(show_spinner="Fetching page…", ttl=3600)
def fetch_cached(u):
    return core.fetch_url(u)


if _STILL_MISSING:
    st.error("Could not auto-install: " + ", ".join(_STILL_MISSING) +
             ". Add these names to requirements.txt in GitHub, then Reboot app.")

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
    st.session_state.errors = errors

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
st.caption("StudyLM v5")
for _e in st.session_state.get("errors", []):
    st.error(f"Could not read source: {_e}")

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
