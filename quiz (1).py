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
