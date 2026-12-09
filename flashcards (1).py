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
