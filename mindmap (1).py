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
