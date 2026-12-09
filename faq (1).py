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
