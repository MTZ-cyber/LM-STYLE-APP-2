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
