
import os
import base64
import requests
import re
import hashlib
from datetime import datetime
from io import BytesIO
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont, ImageOps

load_dotenv()

# ==========================================
# CLOUDFLARE CONFIGURATION
# ==========================================

ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID")
API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN")

MODEL = "@cf/black-forest-labs/flux-1-schnell"

BASE_URL = (
    f"https://api.cloudflare.com/client/v4/accounts/"
    f"{ACCOUNT_ID}/ai/run/{MODEL}"
)

OUTPUT_DIR = "generated_images"


# ==========================================
# PLATFORM DIMENSIONS
# ==========================================

PLATFORM_FORMATS = {
    "instagram": (1024, 1280),
    "facebook": (1024, 1280),
    "linkedin": (1024, 1280),
    "tiktok": (1024, 1792),
    "youtube": (1280, 720)
}


# ==========================================
# VISUAL STYLES
# ==========================================

VISUAL_STYLES = {

    "photographic": """
    Create a premium realistic commercial photograph.
    Natural lighting, realistic textures, cinematic depth,
    professional photography and authentic environments.
    """,

    "graphic": """
    Create a premium modern commercial design background.
    Use layered geometric elements, sophisticated shapes,
    subtle gradients, depth and visual balance.
    """,

    "illustration": """
    Create a sophisticated digital illustration.
    Use detailed artistic elements, expressive composition,
    rich textures and professional art direction.
    """,

    "infographic": """
    Create an educational visual background.
    Use simple visual concepts, organized illustrations,
    clean shapes and clear visual hierarchy.
    """
}


# ==========================================
# DESIGN LAYOUTS
# ==========================================

DESIGN_LAYOUTS = [
    "editorial",
    "bold",
    "split",
    "minimal",
    "cinematic"
]


# ==========================================
# BRAND COLOURS
# ==========================================

DEFAULT_ACCENT = "#7DFF46"

DARK = "#101827"
WHITE = "#FFFFFF"
LIGHT = "#E8EDF5"


# ==========================================
# FONT MANAGEMENT
# ==========================================

# ==========================================
# FONT MANAGEMENT
# ==========================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def find_font(bold=False):

    if bold:
        possible_fonts = [
            os.path.join(BASE_DIR, "fonts", "Roboto-Bold.ttf"),   # bundled
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",  # Linux
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\calibrib.ttf",
            r"C:\Windows\Fonts\bahnschrift.ttf",
        ]
    else:
        possible_fonts = [
            os.path.join(BASE_DIR, "fonts", "Roboto-Regular.ttf"),   # bundled
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",       # Linux
            r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\calibri.ttf",
        ]

    for path in possible_fonts:
        if os.path.exists(path):
            return path

    return None


def get_font(size, bold=False):

    path = find_font(bold)

    if path:
        return ImageFont.truetype(path, size)

    # Last resort: Pillow 10.1+ can at least honour the size
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


# ==========================================
# COLOUR UTILITIES
# ==========================================

def hex_to_rgb(value):

    value = value.lstrip("#")

    return tuple(
        int(value[i:i + 2], 16)
        for i in (0, 2, 4)
    )


# ==========================================
# TEXT UTILITIES
# ==========================================

def wrap_text(text, font, max_width, draw):

    words = str(text).split()

    lines = []
    current = ""

    for word in words:

        candidate = f"{current} {word}".strip()

        width = draw.textbbox(
            (0, 0),
            candidate,
            font=font
        )[2]

        if width <= max_width:
            current = candidate

        else:

            if current:
                lines.append(current)

            # Break unusually long words instead of
            # allowing them to overflow the design.
            if draw.textbbox(
                (0, 0),
                word,
                font=font
            )[2] > max_width:

                partial = ""

                for character in word:

                    test = partial + character

                    if draw.textbbox(
                        (0, 0),
                        test,
                        font=font
                    )[2] <= max_width:
                        partial = test
                    else:
                        if partial:
                            lines.append(partial)
                        partial = character

                current = partial

            else:
                current = word

    if current:
        lines.append(current)

    return lines


def draw_wrapped_text(
    draw,
    text,
    x,
    y,
    font,
    max_width,
    fill,
    spacing=12,
    max_lines=5
):

    lines = wrap_text(
        text,
        font,
        max_width,
        draw
    )

    for line in lines[:max_lines]:

        bbox = draw.textbbox(
            (0, 0),
            line,
            font=font
        )

        height = bbox[3] - bbox[1]

        draw.text(
            (x, y),
            line,
            font=font,
            fill=fill
        )

        y += height + spacing

    return y


def fit_headline(
    draw,
    headline,
    max_width,
    max_height,
    starting_size=92,
    minimum_size=38,
    max_lines=4
):

    for size in range(starting_size, minimum_size - 1, -2):

        font = get_font(size, bold=True)

        lines = wrap_text(
            headline.upper(),
            font,
            max_width,
            draw
        )

        if len(lines) > max_lines:
            continue

        total_height = sum(
            draw.textbbox(
                (0, 0),
                line,
                font=font
            )[3]
            -
            draw.textbbox(
                (0, 0),
                line,
                font=font
            )[1]
            for line in lines
        )

        total_height += max(0, len(lines) - 1) * 12

        if total_height <= max_height:
            return font, lines

    font = get_font(minimum_size, bold=True)

    return font, wrap_text(
        headline.upper(),
        font,
        max_width,
        draw
    )[:max_lines]


# ==========================================
# BACKGROUND EFFECTS
# ==========================================

def add_bottom_gradient(image):

    image = image.convert("RGBA")

    width, height = image.size

    gradient = Image.new(
        "RGBA",
        (width, height),
        (0, 0, 0, 0)
    )

    draw = ImageDraw.Draw(gradient)

    start = int(height * 0.35)

    for y in range(start, height):

        progress = (y - start) / max(1, height - start)

        alpha = int(220 * (progress ** 1.7))

        draw.line(
            (0, y, width, y),
            fill=(5, 10, 20, alpha)
        )

    return Image.alpha_composite(
        image,
        gradient
    )


def add_full_overlay(image, opacity=120):

    overlay = Image.new(
        "RGBA",
        image.size,
        (5, 10, 20, opacity)
    )

    return Image.alpha_composite(
        image.convert("RGBA"),
        overlay
    )


def add_accent_line(draw, x, y, width, accent):

    draw.rounded_rectangle(
        (x, y, x + width, y + 8),
        radius=4,
        fill=accent
    )


# ==========================================
# DRAW HEADLINE
# ==========================================

def draw_headline(
    draw,
    headline,
    x,
    y,
    max_width,
    max_height,
    color=WHITE,
    size=92
):

    font, lines = fit_headline(
        draw,
        headline,
        max_width,
        max_height,
        starting_size=size
    )

    for line in lines:

        bbox = draw.textbbox(
            (0, 0),
            line,
            font=font
        )

        height = bbox[3] - bbox[1]

        draw.text(
            (x, y),
            line,
            font=font,
            fill=color
        )

        y += height + 12

    return y


# ==========================================
# DESIGN 1: EDITORIAL
# ==========================================

def editorial_design(
    image,
    headline,
    subheadline,
    accent,
    brand_name
):

    image = add_bottom_gradient(image)

    draw = ImageDraw.Draw(image)

    width, height = image.size

    x = int(width * 0.075)

    y = int(height * 0.62)

    add_accent_line(
        draw,
        x,
        y,
        int(width * 0.13),
        accent
    )

    y += int(height * 0.055)

    if headline:

        y = draw_headline(
            draw,
            headline,
            x,
            y,
            int(width * 0.82),
            int(height * 0.24),
            size=int(width * 0.085)
        )

    if subheadline:

        y += 15

        font = get_font(
            max(22, int(width * 0.027))
        )

        draw_wrapped_text(
            draw,
            subheadline,
            x,
            y,
            font,
            int(width * 0.82),
            LIGHT,
            spacing=10,
            max_lines=3
        )

    if brand_name:

        draw.text(
            (x, int(height * 0.94)),
            brand_name.upper(),
            font=get_font(19, True),
            fill=accent
        )

    return image


# ==========================================
# DESIGN 2: BOLD
# ==========================================

def bold_design(
    image,
    headline,
    subheadline,
    accent,
    brand_name
):

    image = add_full_overlay(
        image,
        opacity=105
    )

    draw = ImageDraw.Draw(image)

    width, height = image.size

    x = int(width * 0.075)

    panel_top = int(height * 0.46)

    draw.rounded_rectangle(
        (
            int(width * 0.04),
            panel_top,
            int(width * 0.96),
            int(height * 0.95)
        ),
        radius=30,
        fill=(9, 16, 29, 225)
    )

    add_accent_line(
        draw,
        x,
        panel_top + 45,
        int(width * 0.20),
        accent
    )

    y = panel_top + 95

    if headline:

        y = draw_headline(
            draw,
            headline,
            x,
            y,
            int(width * 0.82),
            int(height * 0.31),
            size=int(width * 0.105)
        )

    if subheadline:

        y += 18

        draw_wrapped_text(
            draw,
            subheadline,
            x,
            y,
            get_font(max(22, int(width * 0.027))),
            int(width * 0.82),
            LIGHT,
            max_lines=3
        )

    if brand_name:

        draw.text(
            (
                x,
                int(height * 0.91)
            ),
            brand_name.upper(),
            font=get_font(18, True),
            fill=accent
        )

    return image


# ==========================================
# DESIGN 3: SPLIT
# ==========================================

def split_design(
    image,
    headline,
    subheadline,
    accent,
    brand_name
):

    image = image.convert("RGBA")

    draw = ImageDraw.Draw(image)

    width, height = image.size

    panel_top = int(height * 0.53)

    draw.rectangle(
        (0, panel_top, width, height),
        fill=(10, 18, 32, 245)
    )

    # Accent edge.

    draw.rectangle(
        (
            0,
            panel_top,
            int(width * 0.025),
            height
        ),
        fill=accent
    )

    x = int(width * 0.085)

    y = panel_top + int(height * 0.055)

    if headline:

        y = draw_headline(
            draw,
            headline,
            x,
            y,
            int(width * 0.82),
            int(height * 0.27),
            size=int(width * 0.085)
        )

    if subheadline:

        y += 12

        draw_wrapped_text(
            draw,
            subheadline,
            x,
            y,
            get_font(max(21, int(width * 0.026))),
            int(width * 0.80),
            LIGHT,
            max_lines=3
        )

    if brand_name:

        draw.text(
            (
                x,
                int(height * 0.94)
            ),
            brand_name.upper(),
            font=get_font(18, True),
            fill=accent
        )

    return image


# ==========================================
# DESIGN 4: MINIMAL
# ==========================================

def minimal_design(
    image,
    headline,
    subheadline,
    accent,
    brand_name
):

    image = add_bottom_gradient(image)

    draw = ImageDraw.Draw(image)

    width, height = image.size

    x = int(width * 0.09)

    y = int(height * 0.69)

    add_accent_line(
        draw,
        x,
        y,
        int(width * 0.09),
        accent
    )

    y += 40

    if headline:

        y = draw_headline(
            draw,
            headline,
            x,
            y,
            int(width * 0.80),
            int(height * 0.19),
            size=int(width * 0.075)
        )

    if subheadline:

        y += 12

        draw_wrapped_text(
            draw,
            subheadline,
            x,
            y,
            get_font(max(21, int(width * 0.024))),
            int(width * 0.80),
            LIGHT,
            max_lines=2
        )

    if brand_name:

        draw.text(
            (
                x,
                int(height * 0.94)
            ),
            brand_name.upper(),
            font=get_font(17, True),
            fill=accent
        )

    return image


# ==========================================
# DESIGN 5: CINEMATIC
# ==========================================

def cinematic_design(
    image,
    headline,
    subheadline,
    accent,
    brand_name
):

    image = add_full_overlay(
        image,
        opacity=95
    )

    draw = ImageDraw.Draw(image)

    width, height = image.size

    # Framed accent element.

    margin = int(width * 0.055)

    draw.rounded_rectangle(
        (
            margin,
            margin,
            width - margin,
            height - margin
        ),
        radius=22,
        outline=(255, 255, 255, 115),
        width=2
    )

    x = int(width * 0.10)

    y = int(height * 0.58)

    add_accent_line(
        draw,
        x,
        y,
        int(width * 0.16),
        accent
    )

    y += 55

    if headline:

        y = draw_headline(
            draw,
            headline,
            x,
            y,
            int(width * 0.77),
            int(height * 0.27),
            size=int(width * 0.09)
        )

    if subheadline:

        y += 15

        draw_wrapped_text(
            draw,
            subheadline,
            x,
            y,
            get_font(max(21, int(width * 0.025))),
            int(width * 0.75),
            LIGHT,
            max_lines=3
        )

    if brand_name:

        draw.text(
            (
                x,
                int(height * 0.93)
            ),
            brand_name.upper(),
            font=get_font(18, True),
            fill=accent
        )

    return image


# ==========================================
# MAIN DESIGN ENGINE
# ==========================================

def add_text_to_image(
    image_path,
    headline=None,
    subheadline=None,
    layout="auto",
    brand_name=None,
    accent_color=DEFAULT_ACCENT,
    platform="instagram"
):

    image = Image.open(image_path).convert("RGB")

    dimensions = PLATFORM_FORMATS.get(
        platform.lower(),
        PLATFORM_FORMATS["instagram"]
    )

    image = ImageOps.fit(
        image,
        dimensions,
        method=Image.Resampling.LANCZOS
    )

    if not headline and not subheadline:

        image.save(
            image_path,
            quality=95,
            optimize=True
        )

        return image_path

    # Deterministic layout selection.
    if layout == "auto":

        seed = hashlib.md5(
            str(headline or subheadline).encode("utf-8")
        ).hexdigest()

        index = int(seed[:8], 16) % len(DESIGN_LAYOUTS)

        layout = DESIGN_LAYOUTS[index]

    if layout not in DESIGN_LAYOUTS:
        layout = "editorial"

    accent = hex_to_rgb(accent_color)

    designs = {
        "editorial": editorial_design,
        "bold": bold_design,
        "split": split_design,
        "minimal": minimal_design,
        "cinematic": cinematic_design
    }

    print(f"Selected design: {layout}")

    final_image = designs[layout](
        image,
        headline,
        subheadline,
        accent,
        brand_name
    )

    final_image.convert("RGB").save(
        image_path,
        quality=95,
        optimize=True
    )

    return image_path


# ==========================================
# IMAGE PROMPT GENERATOR
# ==========================================



def build_image_prompt(
    topic,
    caption="",
    audience="General audience",
    platform="instagram",
    style="graphic",
    brand_colors=None,
    extra_instructions=""
):

    if style not in VISUAL_STYLES:
        style = "graphic"

    if brand_colors is None:
        brand_colors = []

    platform = platform.lower()
    colors = ", ".join(brand_colors)

    format_instruction = {
        "instagram": "4:5 vertical portrait.",
        "facebook": "4:5 vertical portrait.",
        "linkedin": "4:5 professional portrait.",
        "tiktok": "9:16 vertical portrait.",
        "youtube": "16:9 landscape."
    }.get(platform, "Vertical social media composition.")

    prompt = f"""
Create a premium commercial social media BACKGROUND IMAGE.

VISUAL SUBJECT:
{topic}

Represent this subject through visual storytelling, objects,
people and environment. Target audience: {audience}.

IMPORTANT: The topic is visual guidance only. Do not write
or reproduce any part of it in the image.

ART DIRECTION:
{VISUAL_STYLES[style]}

BRAND COLOURS:
{colors if colors else "Use a sophisticated appropriate palette."}

COMPOSITION:
- One strong visual focal point.
- Premium commercial photography or artwork.
- Realistic lighting, depth and polished colour grading.
- Creative, professional and balanced composition.
- Leave generous clean negative space for typography
  to be added separately by OT Pilot.

ABSOLUTELY NO TEXT:
No words, letters, numbers, headlines, captions, logos,
watermarks, signs, posters, documents, written labels,
screens with text or text-like symbols.

Do not create a finished poster or advertisement.
Generate visual artwork only.

ADDITIONAL INSTRUCTIONS:
{extra_instructions}

PLATFORM: {platform}
FORMAT: {format_instruction}

High detail, professional advertising quality.

All typography will be added separately using Pillow.
"""

    return prompt.strip()



# ==========================================
# MAIN IMAGE GENERATOR
# ==========================================

def generate_image(
    topic,
    caption="",
    audience="General audience",
    platform="instagram",
    style="graphic",
    brand_colors=None,
    extra_instructions="",
    headline=None,
    subheadline=None,
    layout="auto",
    brand_name=None,
    accent_color=DEFAULT_ACCENT
):

    if not ACCOUNT_ID or not API_TOKEN:

        raise ValueError(
            "Cloudflare credentials are missing."
        )

    os.makedirs(
        OUTPUT_DIR,
        exist_ok=True
    )

    prompt = build_image_prompt(
        topic=topic,
        caption=caption,
        audience=audience,
        platform=platform,
        style=style,
        brand_colors=brand_colors,
        extra_instructions=extra_instructions
    )

    headers = {
        "Authorization": f"Bearer {API_TOKEN}",
        "Content-Type": "application/json"
    }

    payload = {
        "prompt": prompt,
        "steps": 4
    }

    print("\n========== OT PILOT IMAGE ENGINE ==========")
    print("Generating clean visual background...")
    print(f"Topic: {topic}")
    print(f"Style: {style}")
    print(f"Platform: {platform}")
    print("Text rendering: Pillow")
    print("============================================")

    response = requests.post(
        BASE_URL,
        headers=headers,
        json=payload,
        timeout=180
    )

    if not response.ok:

        print("\nCloudflare API error:")
        print(response.text)

        response.raise_for_status()

    data = response.json()

    if not data.get("success"):

        raise RuntimeError(
            f"Image generation failed: {data.get('errors')}"
        )

    image_data = data["result"]["image"]

    image_bytes = base64.b64decode(
        image_data
    )

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    safe_topic = re.sub(
        r"[^a-zA-Z0-9_-]",
        "_",
        str(topic)[:30]
    ).strip("_") or "post"

    filename = f"{safe_topic}_{timestamp}.jpg"

    image_path = os.path.join(
        OUTPUT_DIR,
        filename
    )

    # ======================================
    # SAVE ORIGINAL BACKGROUND
    # ======================================

    with open(image_path, "wb") as image_file:

        image_file.write(image_bytes)

    # ======================================
    # APPLY PROFESSIONAL DESIGN
    # ======================================

    print("\nApplying professional typography...")

    add_text_to_image(
        image_path=image_path,
        headline=headline,
        subheadline=subheadline,
        layout=layout,
        brand_name=brand_name,
        accent_color=accent_color,
        platform=platform
    )

    print("\n============================================")
    print("IMAGE GENERATED SUCCESSFULLY!")
    print(f"Design: {layout}")
    print(f"Saved to: {image_path}")
    print("============================================")

    return image_path
