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
