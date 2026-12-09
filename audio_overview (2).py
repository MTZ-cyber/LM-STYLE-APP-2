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
