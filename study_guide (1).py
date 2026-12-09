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
