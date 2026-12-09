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
