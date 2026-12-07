import os
import base64
import requests
import re
import hashlib
from datetime import datetime

from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont, ImageOps

load_dotenv()

# =========================================================
# CONFIGURATION
# =========================================================

ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID")
API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN")

MODEL = "@cf/black-forest-labs/flux-1-schnell"

BASE_URL = (
    f"https://api.cloudflare.com/client/v4/accounts/"
    f"{ACCOUNT_ID}/ai/run/{MODEL}"
)

PLATFORM_FORMATS = {
    "instagram": (1024, 1280),
    "facebook": (1024, 1280),
    "linkedin": (1024, 1280),
    "tiktok": (1024, 1792),
    "youtube": (1280, 720),
}

VISUAL_STYLES = {
    "photographic": (
        "premium realistic commercial photography, natural lighting, "
        "believable materials, authentic environment, cinematic depth "
        "and professional photographic quality"
    ),
    "graphic": (
        "premium 3D visual design using physical objects, sculptural forms, "
        "simple geometric shapes and controlled lighting; no graphic text"
    ),
    "illustration": (
        "sophisticated detailed digital illustration, refined forms, "
        "subtle texture, strong visual hierarchy and polished artwork"
    ),
    "infographic": (
        "purely visual educational illustration using a few clear unlabelled "
        "objects and visual relationships; no charts, labels, diagrams with "
        "writing or numerical elements"
    ),
}

DESIGN_LAYOUTS = [
    "editorial",
    "bold",
    "split",
    "minimal",
    "cinematic",
]

DEFAULT_ACCENT = "#7DFF46"
DARK = "#101827"
WHITE = "#FFFFFF"
LIGHT = "#E8EDF5"

FONT_PATHS = {
    "bold": [
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\calibrib.ttf",
    ],
    "regular": [
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\calibri.ttf",
    ],
}


# =========================================================
# FONT AND TEXT UTILITIES
# =========================================================

def load_font(size, bold=False):
    paths = FONT_PATHS["bold" if bold else "regular"]

    for path in paths:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass

    return ImageFont.load_default()


def _text_bbox(draw, text, font):
    return draw.textbbox((0, 0), str(text), font=font)


def _text_width(draw, text, font):
    box = _text_bbox(draw, text, font)
    return box[2] - box[0]


def wrap_text(draw, text, font, max_width):
    """Wrap text while accounting for actual glyph bounds."""
    text = str(text or "").strip()
    if not text:
        return []

    words = text.split()
    lines = []
    current = ""

    for word in words:
        candidate = word if not current else f"{current} {word}"

        if _text_width(draw, candidate, font) <= max_width:
            current = candidate
            continue

        if current:
            lines.append(current)
            current = ""

        # Break a single long word if it cannot fit on one line.
        if _text_width(draw, word, font) > max_width:
            part = ""
            for char in word:
                test = part + char
                if part and _text_width(draw, test, font) > max_width:
                    lines.append(part)
                    part = char
                else:
                    part = test
            current = part
        else:
            current = word

    if current:
        lines.append(current)

    return lines


def draw_wrapped_text(
    draw,
    text,
    font,
    x,
    y,
    max_width,
    fill,
    spacing=8,
    align="left",
):
    lines = wrap_text(draw, text, font, max_width)
    current_y = y

    for line in lines:
        bbox = _text_bbox(draw, line, font)
        line_width = bbox[2] - bbox[0]
        line_height = bbox[3] - bbox[1]

        if align == "center":
            draw_x = x + (max_width - line_width) / 2
        elif align == "right":
            draw_x = x + max_width - line_width
        else:
            draw_x = x

        draw_y = current_y
        draw.text(
            (draw_x - bbox[0], draw_y - bbox[1]),
            line,
            font=font,
            fill=fill,
        )
        current_y += line_height + spacing

    return current_y


def fit_headline(
    draw,
    headline,
    max_width,
    max_height,
    start_size=88,
    min_size=38,
    spacing=5,
):
    """Find a headline size whose lines fit both the width and height."""
    headline = str(headline or "").strip()
    if not headline:
        return load_font(start_size, bold=True), []

    for size in range(start_size, min_size - 1, -2):
        font = load_font(size, bold=True)
        lines = wrap_text(draw, headline, font, max_width)

        if not lines:
            continue

        widths_ok = all(
            _text_width(draw, line, font) <= max_width
            for line in lines
        )

        heights = []
        for line in lines:
            box = _text_bbox(draw, line, font)
            heights.append(box[3] - box[1])

        total_height = sum(heights) + spacing * max(0, len(lines) - 1)

        if widths_ok and total_height <= max_height:
            return font, lines

    # Continue shrinking below the preferred minimum for unusually long copy.
    for size in range(min_size - 2, 10, -2):
        font = load_font(size, bold=True)
        lines = wrap_text(draw, headline, font, max_width)

        widths_ok = all(
            _text_width(draw, line, font) <= max_width
            for line in lines
        )

        heights = []
        for line in lines:
            box = _text_bbox(draw, line, font)
            heights.append(box[3] - box[1])

        total_height = sum(heights) + spacing * max(0, len(lines) - 1)

        if lines and widths_ok and total_height <= max_height:
            return font, lines

    fallback = load_font(12, bold=True)
    return fallback, wrap_text(draw, headline, fallback, max_width)


def draw_headline(
    draw,
    headline,
    x,
    y,
    max_width,
    max_height,
    fill=WHITE,
    align="left",
):
    font, lines = fit_headline(
        draw,
        headline,
        max_width,
        max_height,
    )

    current_y = y
    spacing = max(3, int(font.size * 0.08))

    for line in lines:
        bbox = _text_bbox(draw, line, font)
        width = bbox[2] - bbox[0]
        height = bbox[3] - bbox[1]

        if align == "center":
            draw_x = x + (max_width - width) / 2
        elif align == "right":
            draw_x = x + max_width - width
        else:
            draw_x = x

        draw.text(
            (draw_x - bbox[0], current_y - bbox[1]),
            line,
            font=font,
            fill=fill,
        )
        current_y += height + spacing

    return current_y


def draw_brand(draw, brand_name, width, y, accent_color):
    brand_name = str(brand_name or "").strip()
    if not brand_name:
        return

    font = load_font(25, bold=True)
    bbox = _text_bbox(draw, brand_name.upper(), font)
    text_width = bbox[2] - bbox[0]
    x = (width - text_width) / 2

    draw.text(
        (x - bbox[0], y - bbox[1]),
        brand_name.upper(),
        font=font,
        fill=accent_color,
    )


# =========================================================
# DESIGN HELPERS
# =========================================================

def add_bottom_gradient(image, opacity=220, start_ratio=0.48):
    image = image.convert("RGBA")
    width, height = image.size
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    pixels = overlay.load()

    start_y = int(height * start_ratio)
    span = max(1, height - start_y)

    for y in range(start_y, height):
        alpha = int(opacity * ((y - start_y) / span))
        for x in range(width):
            pixels[x, y] = (5, 10, 18, alpha)

    return Image.alpha_composite(image, overlay)


def add_full_overlay(image, opacity=90):
    image = image.convert("RGBA")
    overlay = Image.new(
        "RGBA",
        image.size,
        (5, 10, 18, opacity),
    )
    return Image.alpha_composite(image, overlay)


def add_accent_line(draw, x, y, width, accent_color, thickness=7):
    draw.rounded_rectangle(
        (x, y, x + width, y + thickness),
        radius=max(1, thickness // 2),
        fill=accent_color,
    )


def _draw_subheadline(draw, subheadline, x, y, width, max_height=115):
    if not str(subheadline or "").strip():
        return y

    font = load_font(30, bold=False)
    return draw_wrapped_text(
        draw,
        subheadline,
        font,
        x,
        y,
        width,
        LIGHT,
        spacing=8,
        align="left",
    )


def _safe_accent(accent_color):
    try:
        if isinstance(accent_color, str) and re.fullmatch(
            r"#[0-9a-fA-F]{6}", accent_color
        ):
            return accent_color
    except Exception:
        pass
    return DEFAULT_ACCENT


# =========================================================
# DESIGN 1: EDITORIAL
# =========================================================

def editorial_design(
    image,
    headline,
    subheadline,
    brand_name,
    accent_color,
):
    image = add_bottom_gradient(image, opacity=225, start_ratio=0.43)
    draw = ImageDraw.Draw(image)

    width, height = image.size
    margin = int(width * 0.075)
    content_width = width - (margin * 2)

    y = int(height * 0.62)
    add_accent_line(draw, margin, y, int(width * 0.15), accent_color, 7)
    y += 30

    y = draw_headline(
        draw,
        headline,
        margin,
        y,
        content_width,
        int(height * 0.22),
        WHITE,
    )

    _draw_subheadline(
        draw,
        subheadline,
        margin,
        y + 14,
        content_width,
    )

    draw_brand(
        draw,
        brand_name,
        width,
        int(height * 0.945),
        accent_color,
    )
    return image


# =========================================================
# DESIGN 2: BOLD
# =========================================================

def bold_design(
    image,
    headline,
    subheadline,
    brand_name,
    accent_color,
):
    image = add_full_overlay(image, opacity=95)
    draw = ImageDraw.Draw(image)

    width, height = image.size
    margin = int(width * 0.075)

    panel_top = int(height * 0.47)
    draw.rounded_rectangle(
        (
            margin // 2,
            panel_top,
            width - margin // 2,
            int(height * 0.94),
        ),
        radius=28,
        fill=(9, 16, 29, 225),
        outline=(255, 255, 255, 35),
        width=2,
    )

    x = margin
    content_width = width - (margin * 2)
    y = panel_top + 48

    add_accent_line(draw, x, y, int(width * 0.18), accent_color, 8)
    y += 32

    y = draw_headline(
        draw,
        headline,
        x,
        y,
        content_width,
        int(height * 0.27),
        WHITE,
    )

    _draw_subheadline(
        draw,
        subheadline,
        x,
        y + 12,
        content_width,
    )

    draw_brand(
        draw,
        brand_name,
        width,
        int(height * 0.955),
        accent_color,
    )
    return image


# =========================================================
# DESIGN 3: SPLIT
# =========================================================

def split_design(
    image,
    headline,
    subheadline,
    brand_name,
    accent_color,
):
    image = image.convert("RGBA")
    draw = ImageDraw.Draw(image)

    width, height = image.size
    panel_top = int(height * 0.52)
    draw.rectangle(
        (0, panel_top, width, height),
        fill=(10, 17, 30, 242),
    )

    margin = int(width * 0.075)
    content_width = width - (margin * 2)
    y = panel_top + 45

    add_accent_line(draw, margin, y, int(width * 0.16), accent_color, 7)
    y += 28

    y = draw_headline(
        draw,
        headline,
        margin,
        y,
        content_width,
        int(height * 0.24),
        WHITE,
    )

    _draw_subheadline(
        draw,
        subheadline,
        margin,
        y + 10,
        content_width,
    )

    draw_brand(
        draw,
        brand_name,
        width,
        int(height * 0.95),
        accent_color,
    )
    return image


# =========================================================
# DESIGN 4: MINIMAL
# =========================================================

def minimal_design(
    image,
    headline,
    subheadline,
    brand_name,
    accent_color,
):
    image = add_bottom_gradient(image, opacity=205, start_ratio=0.53)
    draw = ImageDraw.Draw(image)

    width, height = image.size
    margin = int(width * 0.085)
    content_width = width - (margin * 2)

    y = int(height * 0.69)
    add_accent_line(draw, margin, y, int(width * 0.12), accent_color, 6)
    y += 25

    y = draw_headline(
        draw,
        headline,
        margin,
        y,
        content_width,
        int(height * 0.19),
        WHITE,
    )

    _draw_subheadline(
        draw,
        subheadline,
        margin,
        y + 10,
        content_width,
    )

    draw_brand(
        draw,
        brand_name,
        width,
        int(height * 0.95),
        accent_color,
    )
    return image


# =========================================================
# DESIGN 5: CINEMATIC
# =========================================================

def cinematic_design(
    image,
    headline,
    subheadline,
    brand_name,
    accent_color,
):
    image = add_full_overlay(image, opacity=70)
    draw = ImageDraw.Draw(image)

    width, height = image.size
    margin = int(width * 0.075)

    frame_margin = int(width * 0.035)
    draw.rectangle(
        (
            frame_margin,
            frame_margin,
            width - frame_margin,
            height - frame_margin,
        ),
        outline=(255, 255, 255, 110),
        width=2,
    )

    y = int(height * 0.58)
    add_accent_line(draw, margin, y, int(width * 0.16), accent_color, 7)
    y += 30

    content_width = width - (margin * 2)
    y = draw_headline(
        draw,
        headline,
        margin,
        y,
        content_width,
        int(height * 0.22),
        WHITE,
    )

    _draw_subheadline(
        draw,
        subheadline,
        margin,
        y + 12,
        content_width,
    )

    draw_brand(
        draw,
        brand_name,
        width,
        int(height * 0.945),
        accent_color,
    )
    return image


# =========================================================
# TOPIC-AWARE SCENE PLANNER
# =========================================================

SCENE_RULES = [
    (
        ("phone", "smartphone", "mobile", "battery", "charging", "charger"),
        "A single modern smartphone as the clear hero object on a clean dark "
        "desk, with a simple charging cable nearby and subtle green light "
        "reflections. Keep the phone screen completely dark or blank. "
        "No icons, interface, labels or visible writing."
    ),
    (
        ("study", "student", "education", "exam", "grade", "school", "learning"),
        "A focused study desk with a small stack of books, a notebook with "
        "completely blank pages, a pencil and a desk lamp. Arrange the objects "
        "naturally with a clear focal point. No handwriting or printed words."
    ),
    (
        ("business", "entrepreneur", "marketing", "sales", "growth", "brand"),
        "A refined modern workspace with a laptop showing a completely blank "
        "dark screen, a closed notebook, pen and a few tasteful desk objects. "
        "Premium professional atmosphere, no logos or writing."
    ),
    (
        ("fitness", "gym", "exercise", "workout", "muscle", "training"),
        "A clean modern gym scene with one clear athletic subject or a small "
        "selection of exercise equipment. Strong natural lighting and an "
        "energetic but uncluttered composition. No logos or signage."
    ),
    (
        ("medical", "doctor", "hospital", "anatomy", "healthcare", "clinical"),
        "A clean clinical learning environment with carefully arranged medical "
        "objects such as a stethoscope and anatomical teaching model. No patient "
        "identity, labels, writing, logos or readable monitor displays."
    ),
    (
        ("food", "recipe", "cooking", "kitchen", "meal", "nutrition"),
        "A visually appealing food preparation scene with fresh ingredients "
        "and a clean kitchen surface. Make the food the main subject, with "
        "natural textures and appetizing light. No packaging or labels."
    ),
    (
        ("travel", "tourism", "vacation", "holiday", "destination", "journey"),
        "A beautiful travel destination or landscape with a clear visual focal "
        "point, realistic atmosphere and uncluttered composition. Avoid signs, "
        "billboards, storefront lettering and maps."
    ),
]


def build_scene_direction(topic, style="photographic"):
    """Choose a visual scene from the topic without asking the image model to invent copy."""
    topic_text = str(topic or "").lower()
    for keywords, direction in SCENE_RULES:
        if any(keyword in topic_text for keyword in keywords):
            return direction

    if style in ("graphic", "infographic"):
        return (
            "A simple visual concept built from a few unlabelled physical "
            "objects or abstract forms. Use clear visual relationships and "
            "generous empty space. No charts, diagrams, symbols or lettering."
        )

    return (
        "One strong subject that clearly represents the topic, placed in a "
        "believable uncluttered environment. Use a small number of relevant "
        "supporting objects and leave generous clean negative space."
    )


# =========================================================
# IMAGE PROMPT
# =========================================================

def build_image_prompt(
    topic,
    caption="",
    audience="General audience",
    platform="instagram",
    style="graphic",
    brand_colors=None,
    extra_instructions="",
):
    if style not in VISUAL_STYLES:
        style = "graphic"

    if brand_colors is None:
        brand_colors = []

    platform = str(platform or "instagram").lower()
    colors = ", ".join(str(color) for color in brand_colors[:5])

    format_instruction = {
        "instagram": "Vertical portrait composition for an Instagram feed post.",
        "facebook": "Vertical portrait composition for a Facebook feed post.",
        "linkedin": "Vertical portrait composition for a professional LinkedIn post.",
        "tiktok": "Tall vertical composition for a TikTok post.",
        "youtube": "Wide landscape composition for a YouTube thumbnail.",
    }.get(platform, "Vertical social media composition.")

    scene_direction = build_scene_direction(topic, style)

    extra = str(extra_instructions or "").strip()
    forbidden_terms = (
        "headline", "subheadline", "caption", "text", "lettering",
        "typography", "words", "font", "write", "spell", "logo",
        "watermark", "poster", "advertisement", "flyer", "title",
    )
    if any(term in extra.lower() for term in forbidden_terms):
        extra = ""
    extra = extra[:180]

    palette_instruction = (
        f"Use this restrained color palette: {colors}."
        if colors
        else "Use a restrained premium palette with dark neutrals and one subtle accent."
    )

    prompt = f"""
Create a premium social media BACKGROUND IMAGE only.

TOPIC: {str(topic)[:180]}
TARGET AUDIENCE: {str(audience)[:100]}

SCENE TO DEPICT:
{scene_direction}

VISUAL STYLE:
{VISUAL_STYLES[style]}.

ART DIRECTION:
{palette_instruction}
{format_instruction}
Use one clear focal subject, realistic scale and believable materials.
Keep the composition clean, intentional and professionally art-directed.
Leave some uncluttered negative space for text to be added later.
Use balanced lighting, strong subject separation and refined contrast.
The scene must communicate the topic through objects and imagery alone.

ABSOLUTE IMAGE RESTRICTIONS:
Do not generate any text, letters, numbers, words, typography, symbols,
captions, labels, signs, logos, watermarks, signatures, badges or pseudo-writing.
No fake text, garbled lettering, random marks resembling writing or interface.
No posters, flyers, advertisements, magazine covers or presentation slides.
No readable screens, phone interfaces, menus, notifications or dashboards.
Any paper must be blank. Any screen must be blank, dark or visually neutral.
Any packaging, clothing or equipment must be completely unbranded.
Do not place writing anywhere in the scene.

This is a clean visual photograph or artwork, NOT a designed poster.
All headline, subheadline and branding will be added separately by software.
{("Additional visual direction: " + extra) if extra else ""}
""".strip()

    # Keep a hard safety margin below Cloudflare's 2048-character prompt limit.
    if len(prompt) > 1950:
        prompt = prompt[:1950].rsplit(" ", 1)[0]

    return prompt


# =========================================================
# TEXT OVERLAY
# =========================================================

def add_text_to_image(
    image_path,
    headline,
    subheadline="",
    platform="instagram",
    layout="auto",
    brand_name="",
    accent_color=DEFAULT_ACCENT,
):
    platform = str(platform or "instagram").lower()
    target_size = PLATFORM_FORMATS.get(platform, (1024, 1280))
    accent_color = _safe_accent(accent_color)

    image = Image.open(image_path).convert("RGB")
    image = ImageOps.fit(
        image,
        target_size,
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.5),
    ).convert("RGBA")

    if layout == "auto" or layout not in DESIGN_LAYOUTS:
        seed_text = f"{headline}|{platform}"
        digest = hashlib.md5(seed_text.encode("utf-8")).hexdigest()
        layout = DESIGN_LAYOUTS[int(digest[:8], 16) % len(DESIGN_LAYOUTS)]

    designs = {
        "editorial": editorial_design,
        "bold": bold_design,
        "split": split_design,
        "minimal": minimal_design,
        "cinematic": cinematic_design,
    }

    image = designs[layout](
        image,
        headline,
        subheadline,
        brand_name,
        accent_color,
    )

    output_path = os.path.splitext(image_path)[0] + ".jpg"
    image.convert("RGB").save(
        output_path,
        "JPEG",
        quality=95,
        optimize=True,
    )

    return output_path


# =========================================================
# MAIN IMAGE GENERATION FUNCTION
# =========================================================

def generate_image(
    topic,
    caption="",
    audience="General audience",
    platform="instagram",
    style="graphic",
    brand_colors=None,
    extra_instructions="",
    headline="",
    subheadline="",
    layout="auto",
    brand_name="",
    accent_color=DEFAULT_ACCENT,
):
    if not ACCOUNT_ID:
        raise ValueError("CLOUDFLARE_ACCOUNT_ID not found in .env")

    if not API_TOKEN:
        raise ValueError("CLOUDFLARE_API_TOKEN not found in .env")

    prompt = build_image_prompt(
        topic=topic,
        caption=caption,
        audience=audience,
        platform=platform,
        style=style,
        brand_colors=brand_colors,
        extra_instructions=extra_instructions,
    )

    print(f"Generating background image with Cloudflare FLUX...")
    print(f"Selected visual scene: {build_scene_direction(topic, style)}")
    print(f"Prompt length: {len(prompt)} characters")

    headers = {
        "Authorization": f"Bearer {API_TOKEN}",
        "Content-Type": "application/json",
    }

    payload = {
        "prompt": prompt,
        "steps": 4,
    }

    try:
        response = requests.post(
            BASE_URL,
            headers=headers,
            json=payload,
            timeout=180,
        )
        response.raise_for_status()
        result_data = response.json()

        image_base64 = (
            result_data.get("result", {}).get("image")
        )

        if not image_base64:
            raise RuntimeError(
                "Cloudflare returned no image data. "
                f"Response: {str(result_data)[:700]}"
            )

        image_bytes = base64.b64decode(image_base64)

    except requests.exceptions.RequestException as error:
        raise RuntimeError(
            f"Cloudflare image generation request failed: {error}"
        ) from error
    except (ValueError, KeyError) as error:
        raise RuntimeError(
            f"Could not decode Cloudflare image response: {error}"
        ) from error

    output_dir = "generated_images"
    os.makedirs(output_dir, exist_ok=True)

    safe_topic = re.sub(
        r"[^A-Za-z0-9]+",
        "_",
        str(topic),
    ).strip("_")[:30]

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{safe_topic}_{timestamp}.png"
    image_path = os.path.join(output_dir, filename)

    with open(image_path, "wb") as image_file:
        image_file.write(image_bytes)

    final_path = add_text_to_image(
        image_path=image_path,
        headline=headline or topic,
        subheadline=subheadline,
        platform=platform,
        layout=layout,
        brand_name=brand_name,
        accent_color=accent_color,
    )

    # Remove the unprocessed PNG after the final JPEG has been saved.
    try:
        if os.path.exists(image_path):
            os.remove(image_path)
    except OSError:
        pass

    print(f"Image generated successfully: {final_path}")
    return final_path
