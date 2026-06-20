import os
import io
import time
import requests
import logging
from PIL import Image, ImageDraw, ImageFont
import textwrap

logger = logging.getLogger(__name__)

CHANNEL = "@AIOffersDaily"
IMG_W, IMG_H = 1024, 1024  # Square for Telegram

HEADERS_WEB = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
CF_WORKER_URL = "https://ai-image-generator.ai-shahrint.workers.dev/"

# ── Animal + Scene config per AI ─────────────────────────────────────────────
ANIMAL_SCENES = {
    # Chat
    "ChatGPT":        ("spider monkey",   "glowing neon jungle with holographic vines"),
    "Claude":         ("wise owl",        "ancient magical library with glowing books"),
    "Gemini":         ("peacock",         "crystal palace with rainbow light refractions"),
    "Grok":           ("lone wolf",       "cyberpunk city rooftop at night with neon signs"),
    "DeepSeek":       ("dragon",          "futuristic Shanghai skyline with golden mist"),
    "Qwen":           ("giant panda",     "bamboo forest with glowing tech screens"),
    "Copilot":        ("bald eagle",      "cloud data center above the clouds"),
    "Meta AI":        ("lion",            "digital savanna with holographic horizon"),
    "Mistral":        ("rooster",         "Parisian rooftop at sunrise with Eiffel Tower"),
    "Perplexity":     ("fox",             "infinite glowing library with floating books"),
    # Code
    "Cursor":         ("cheetah",         "futuristic racing circuit with neon code streams"),
    "GitHub Copilot": ("octopus",         "deep ocean server room with glowing cables"),
    "Replit AI":      ("chameleon",       "colorful cave covered in code and neon lights"),
    "Windsurf":       ("dolphin",         "neon ocean with data waves"),
    "Bolt.new":       ("electric eel",    "electric storm with lightning and circuits"),
    # Image
    "Midjourney":     ("butterfly",       "surreal art museum with floating canvases"),
    "DALL·E":         ("colorful parrot", "infinite blank canvas universe"),
    "Stable Diffusion": ("cat",           "steampunk lab with gears and glowing potions"),
    "Adobe Firefly":  ("red fox",         "creative studio filled with fire and sparks"),
    "Canva AI":       ("flamingo",        "tropical design paradise with pastel colors"),
    "Ideogram":       ("unicorn",         "typography forest with floating glowing letters"),
    "Leonardo AI":    ("white lion",      "Renaissance studio with golden light"),
    # Music
    "Suno":           ("nightingale",     "neon concert stage with glowing microphones"),
    "Udio":           ("frog",            "jazz club swamp with neon instruments"),
    "Mureka":         ("humpback whale",  "underwater symphony hall with bioluminescence"),
    # Video
    "Runway":         ("falcon",          "Hollywood sky with cinematic golden light"),
    "Pika":           ("rabbit",          "holographic film set with floating cameras"),
    "Kling AI":       ("tiger",           "Asian neon street at night with lanterns"),
    "HeyGen":         ("fox",             "virtual TV studio with screens and spotlights"),
    "Veo":            ("morpho butterfly","Google data garden with glowing flowers"),
    # Voice
    "ElevenLabs":     ("parrot",          "acoustic sound studio with golden sound waves"),
}

def build_prompt(brand: dict, offers: list) -> str:
    name = brand['name']
    animal, scene = ANIMAL_SCENES.get(name, ("fox", "futuristic city"))
    accent = brand['accent']
    bg = brand['bg_color']

    return (
        f"A vibrant 3D rendered fantasy NFT character, a cute anthropomorphic {animal} "        f"with expressive glowing eyes, wearing stylish futuristic streetwear outfit, "        f"standing confidently in {scene}, "        f"holding up a glowing holographic placard sign with the word OFFER written on it, "        f"the sign emits {accent} neon light, "        f"square 1:1 composition, character centered and large filling the frame, "        f"rich saturated colors, deep {bg} background tones with {accent} accent lighting, "        f"volumetric fog, rim lighting, subsurface scattering on skin, "        f"ultra detailed fur or scales texture, "        f"cinematic depth of field, bokeh background, "        f"NFT art style, Bored Ape inspired, 8K, trending on artstation, "        f"no watermark, no text anywhere on image except on the placard sign"
    )

# ── Pollinations.ai image generation (free, no token) ────────────────────────

def generate_ai_image(brand: dict, offers: list):
    """Generate image via Cloudflare Workers AI — free, fast, no token needed."""
    import base64
    prompt = build_prompt(brand, offers)
    logger.info(f"Cloudflare AI request for {brand['name']}...")

    for attempt in range(3):
        try:
            resp = requests.post(
                CF_WORKER_URL,
                json={"prompt": prompt},
                headers={"Content-Type": "application/json"},
                timeout=60
            )
            if resp.status_code == 200:
                data = resp.json()
                img_data = base64.b64decode(data["image"])
                img = Image.open(io.BytesIO(img_data)).convert("RGB")
                img = img.resize((IMG_W, IMG_H), Image.LANCZOS)
                dark = Image.new("RGB", (IMG_W, IMG_H), (0, 0, 0))
                img = Image.blend(img, dark, alpha=0.35)
                logger.info(f"✅ Cloudflare image generated for {brand['name']}")
                return img
            logger.warning(f"CF attempt {attempt+1}: {resp.status_code} — {resp.text[:100]}")
            time.sleep(5)
        except Exception as e:
            logger.error(f"CF attempt {attempt+1} failed: {e}")
            time.sleep(5)

    return None

# ── Helpers ──────────────────────────────────────────────────────────────────

def hex_to_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def luminance(rgb):
    r, g, b = [x/255 for x in rgb]
    return 0.2126*r + 0.7152*g + 0.0722*b

def get_font(size, bold=False):
    paths = [
        f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf",
        f"/usr/share/fonts/truetype/liberation/LiberationSans-{'Bold' if bold else 'Regular'}.ttf",
        f"/usr/share/fonts/truetype/freefont/FreeSans{'Bold' if bold else ''}.ttf",
    ]
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()

def fetch_logo(url, size=(80, 80)):
    try:
        r = requests.get(url, headers=HEADERS_WEB, timeout=8)
        r.raise_for_status()
        img = Image.open(io.BytesIO(r.content)).convert("RGBA")
        img.thumbnail(size, Image.LANCZOS)
        return img
    except Exception as e:
        logger.warning(f"Logo failed ({url}): {e}")
        return None

def make_fallback_bg(bg_rgb, accent_rgb):
    img = Image.new('RGB', (IMG_W, IMG_H), bg_rgb)
    draw = ImageDraw.Draw(img)
    cx, cy = IMG_W // 2, IMG_H // 2
    for r in range(600, 0, -20):
        ratio = (600 - r) / 600 * 0.15
        c = tuple(int(accent_rgb[i]*ratio + bg_rgb[i]*(1-ratio)) for i in range(3))
        draw.ellipse([cx-r, cy-r, cx+r, cy+r], fill=c)
    return img

# ── Overlay text + logo on image ─────────────────────────────────────────────

def compose_image(bg: Image.Image, brand: dict, offers: list) -> bytes:
    bg_rgb     = hex_to_rgb(brand['bg_color'])
    accent_rgb = hex_to_rgb(brand['accent'])
    on_accent  = (0,0,0) if luminance(accent_rgb) > 0.5 else (255,255,255)

    # Always work in RGB
    img  = bg.convert("RGB").copy()
    pad  = 40

    # ── Top bar ───────────────────────────────────────────────────
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, IMG_W, 135], fill=bg_rgb)

    # ── Logo ──────────────────────────────────────────────────────
    logo = fetch_logo(brand['logo_url'], size=(70, 70))
    lx, ly = pad, 28
    if logo:
        logo_rgb = logo.convert("RGBA")
        paste_x = lx + (35 - logo_rgb.width//2)
        paste_y = ly + (35 - logo_rgb.height//2)
        img.paste(logo_rgb, (paste_x, paste_y), logo_rgb)
        draw = ImageDraw.Draw(img)
    else:
        draw.ellipse([lx, ly, lx+70, ly+70], fill=accent_rgb)
        lf = get_font(36, bold=True)
        draw.text((lx+18, ly+14), brand['name'][0], font=lf, fill=on_accent)

    # ── AI name + category ────────────────────────────────────────
    name_font = get_font(52, bold=True)
    draw.text((lx + 90, 28), brand['name'], font=name_font, fill=(255,255,255))
    cat_font = get_font(24)
    draw.text((lx + 92, 88), f"{brand['icon']}  {brand['category']}", font=cat_font, fill=accent_rgb)

    # ── Divider ───────────────────────────────────────────────────
    draw.rectangle([pad, 140, IMG_W - pad, 143], fill=accent_rgb)

    # ── Bottom card ───────────────────────────────────────────────
    card_y = IMG_H - 310
    draw.rectangle([0, card_y, IMG_W, IMG_H - 65], fill=(*bg_rgb, ))

    # Semi-dark overlay for readability
    overlay = Image.new("RGB", (IMG_W, 310 - 65), tuple(max(0, c-30) for c in bg_rgb))
    img.paste(overlay, (0, card_y))
    draw = ImageDraw.Draw(img)

    # NEW OFFER badge
    badge_font = get_font(26, bold=True)
    draw.rounded_rectangle([pad, card_y + 18, pad + 220, card_y + 60], radius=10, fill=accent_rgb)
    draw.text((pad + 14, card_y + 26), "🔥  NEW OFFER", font=badge_font, fill=on_accent)

    # Offer lines
    offer_font = get_font(30, bold=True)
    y = card_y + 78
    for offer in offers[:3]:
        if y > IMG_H - 90:
            break
        draw.ellipse([pad, y+11, pad+16, y+27], fill=accent_rgb)
        for line in textwrap.wrap(offer['title'], width=40)[:2]:
            draw.text((pad + 28, y), line, font=offer_font, fill=(255,255,255))
            y += 38
        y += 8

    # ── Bottom bar ────────────────────────────────────────────────
    draw.rectangle([0, IMG_H - 65, IMG_W, IMG_H], fill=accent_rgb)
    ch_font = get_font(30, bold=True)
    tg_font = get_font(22)
    draw.text((pad, IMG_H - 48), f"📢  {CHANNEL}", font=ch_font, fill=on_accent)
    draw.text((IMG_W - 360, IMG_H - 44), "AI Deals & Offers — Daily", font=tg_font, fill=on_accent)

    # ── Glass tag: @AIOffersDaily bottom-right ───────────────────
    tag_font = get_font(28, bold=True)
    tag_text = "@AIOffersDaily"
    tag_padding = 18
    tag_margin = 28  # distance from edges

    # Measure text size
    dummy = ImageDraw.Draw(Image.new("RGB", (1,1)))
    bbox = dummy.textbbox((0,0), tag_text, font=tag_font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    tag_w = tw + tag_padding * 2
    tag_h = th + tag_padding * 2
    tag_x = IMG_W - tag_w - tag_margin
    tag_y = IMG_H - tag_h - tag_margin

    # Glass effect: semi-transparent white rounded rect
    glass = Image.new("RGBA", (IMG_W, IMG_H), (0, 0, 0, 0))
    glass_draw = ImageDraw.Draw(glass)
    glass_draw.rounded_rectangle(
        [tag_x, tag_y, tag_x + tag_w, tag_y + tag_h],
        radius=16,
        fill=(255, 255, 255, 45)   # glass white
    )
    glass_draw.rounded_rectangle(
        [tag_x, tag_y, tag_x + tag_w, tag_y + tag_h],
        radius=16,
        outline=(255, 255, 255, 100),
        width=2
    )
    img = img.convert("RGBA")
    img = Image.alpha_composite(img, glass)
    img = img.convert("RGB")

    # Write text centered in tag
    draw = ImageDraw.Draw(img)
    text_x = tag_x + tag_padding
    text_y = tag_y + tag_padding - 2
    draw.text((text_x + 1, text_y + 1), tag_text, font=tag_font, fill=(0, 0, 0, 120))  # shadow
    draw.text((text_x, text_y), tag_text, font=tag_font, fill=(255, 255, 255))

    # ── Export as bytes ───────────────────────────────────────────
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=93)
    buf.seek(0)
    return buf.read()

# ── Public entry point ────────────────────────────────────────────────────────

def create_offer_image(brand: dict, offers: list) -> bytes:
    bg = generate_ai_image(brand, offers)
    if bg is None:
        bg = make_fallback_bg(
            hex_to_rgb(brand['bg_color']),
            hex_to_rgb(brand['accent'])
        )
    return compose_image(bg, brand, offers)
