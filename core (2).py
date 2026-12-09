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
        return "\n".join((p.extract_text() or "") for p in r.pages)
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
