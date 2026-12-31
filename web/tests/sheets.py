"""Screenshots side by side, as rows of phones."""
from PIL import Image, ImageDraw, ImageFont

def sheet(files, heads, out, cols):
    W, H, G, T = 585, 1266, 70, 90; rows = len(files) // cols
    im = Image.new("RGB", (G + cols * (W + G), 30 + rows * (H + T + 30)), "#c9d2de"); d = ImageDraw.Draw(im); f = ImageFont.truetype("seguisb.ttf", 40)
    for i, p in enumerate(files):
        x, y = G + i % cols * (W + G), 30 + i // cols * (H + T + 30); d.text((x + W / 2, y + 40), heads[i], font=f, fill="#0f172a", anchor="mm")
        a = Image.open(p).convert("RGB").resize((W, H), Image.LANCZOS); m = Image.new("L", (W * 2, H * 2), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, W * 2 - 1, H * 2 - 1), 90, fill=255); im.paste(a, (x, y + T), m.resize((W, H), Image.LANCZOS))
    im.save(out)
