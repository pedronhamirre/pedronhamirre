# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools[woff]", "pillow"]
# ///
"""Build the profile README's SVGs from the portfolio's fonts, images and copy.

    uv run scripts/build_assets.py [path/to/portfolio]

Writes a light and a dark version of the banner and of each contact card to
assets/, mirroring the portfolio's theme toggle.
"""

import base64
import io
import math
import sys
from pathlib import Path

from fontTools import subset
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PORTFOLIO = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT.parent / "portfolio").resolve()
OUT = ROOT / "assets"

# Same tokens as the portfolio's app/globals.css.
THEMES = {
    "light": {"paper": "#f8f8f6", "ink": "#191919", "muted": "#666660", "line": "#d5d5cd", "accent": "#39745a"},
    "dark": {"paper": "#181818", "ink": "#f1f1ea", "muted": "#b1b1b1", "line": "#424242", "accent": "#8bc5a7"},
}

FONTS = {
    "serif": ("Newsreader", "normal", "newsreader-500.woff2"),
    "serif-italic": ("Newsreader", "italic", "newsreader-500-italic.woff2"),
    "sans": ("Inter", "normal", "inter-400.woff2"),
    "hand": ("Patrick Hand", "normal", "patrick-hand.woff2"),
}
# Every string drawn below is plain ASCII, so that is all each font needs.
GLYPHS = "".join(chr(code) for code in range(32, 127))


def font_face(key: str) -> str:
    family, style, file = FONTS[key]
    options = subset.Options()
    options.flavor = "woff2"
    options.layout_features = ["kern", "liga"]
    font = subset.load_font(str(PORTFOLIO / "public/fonts" / file), options)
    subsetter = subset.Subsetter(options)
    subsetter.populate(text=GLYPHS)
    subsetter.subset(font)
    data = io.BytesIO()
    subset.save_font(font, data, options)
    encoded = base64.b64encode(data.getvalue()).decode()
    return f'@font-face {{ font-family: "{family}"; font-style: {style}; src: url(data:font/woff2;base64,{encoded}) format("woff2"); }}'


def image_href(file: str, width: int, crop_bottom: float = 1.0) -> tuple[str, int, int]:
    """Return a downscaled WebP data URI and its size; crop_bottom keeps the top part of the image."""
    image = Image.open(PORTFOLIO / "public/images" / file)
    image = image.crop((0, 0, image.width, round(image.height * crop_bottom)))
    image = image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
    data = io.BytesIO()
    image.save(data, "WEBP", quality=82, method=6)
    return "data:image/webp;base64," + base64.b64encode(data.getvalue()).decode(), image.width, image.height


def smooth_path(points: list[tuple[float, float]], curviness: float = 0.35) -> str:
    """Catmull-Rom spline through the points, written as cubic Beziers."""
    d = [f"M {points[0][0]:.1f} {points[0][1]:.1f}"]
    for i in range(len(points) - 1):
        p0, p1, p2 = points[max(i - 1, 0)], points[i], points[i + 1]
        p3 = points[min(i + 2, len(points) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) * curviness / 2, p1[1] + (p2[1] - p0[1]) * curviness / 2)
        c2 = (p2[0] - (p3[0] - p1[0]) * curviness / 2, p2[1] - (p3[1] - p1[1]) * curviness / 2)
        d.append(f"C {c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}")
    return " ".join(d)


def thought_thread() -> str:
    """The site's tangled 'thought knot' (components/thought-thread.tsx), sized for the banner."""
    scale, cx, cy = 0.27, 330, 168

    def place(x: float, y: float) -> tuple[float, float]:
        return cx + (x - 500) * scale, cy + (y - 420) * scale

    knot = [place(535, 400)]
    for index in range(1, 165):
        angle = index * 2.399963 + math.sin(index * 7.13) * 1.5
        noise = math.sin(index * 12.9898) * 43758.5453
        radius = 70 + 205 * (noise - math.floor(noise))
        knot.append(place(500 + math.cos(angle) * radius * 0.95, 420 + math.sin(angle) * radius * 1.05))
    knot.append(place(620, 440))
    # In from the left edge, through the knot, then off towards the computer.
    route = [(-20, 120), (90, 92), (170, 190), (250, 166), knot[0], *knot[1:], (460, 228), (560, 250), (660, 180), (760, 200), (820, 226)]
    return smooth_path(route)


ARROW_UP_RIGHT = '<path d="M7 7h10v10"/><path d="M7 17 17 7"/>'  # lucide ArrowUpRight, as on the site


def banner(theme: dict[str, str], faces: str, figure: tuple[str, int, int], computer: tuple[str, int, int]) -> str:
    figure_href, figure_w, figure_h = figure
    computer_href, computer_w, computer_h = computer
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 440" width="1280" height="440" role="img" aria-label="Pedro Nhamirre, software developer. The anatomy of a curious developer.">
  <style>
    {faces}
    .brand {{ font: 500 36px "Newsreader", Georgia, serif; }}
    .role {{ font: 400 17px "Inter", Arial, sans-serif; }}
    .title {{ font: 500 62px "Newsreader", Georgia, serif; }}
    .title-em {{ font-style: italic; }}
    .lede {{ font: 400 16px "Inter", Arial, sans-serif; }}
    .note {{ font: 400 21px "Patrick Hand", cursive; }}
    .screen {{ font: 400 12px "Inter", Arial, sans-serif; letter-spacing: .5px; }}

    /* The thread draws itself in, like the site's opening; the rest follows it.
       Everything is visible by default and only animates *from* hidden, so a renderer
       without CSS animations still shows the finished picture. */
    .thread {{ stroke-dasharray: 1 2; animation: draw 4.2s cubic-bezier(.45, .05, .25, 1) .3s backwards; }}
    .reveal {{ animation: reveal .8s ease-out backwards; }}
    .cursor {{ animation: blink 1.1s steps(1, end) infinite; }}
    @keyframes draw {{ from {{ stroke-dashoffset: 1.5; }} }}
    @keyframes reveal {{ from {{ opacity: 0; filter: blur(8px); }} }}
    @keyframes blink {{ 50% {{ opacity: 0; }} }}
    @media (prefers-reduced-motion: reduce) {{ .thread, .reveal, .cursor {{ animation: none; }} }}
  </style>

  <rect width="1280" height="440" fill="{theme['paper']}"/>

  <text x="48" y="66" fill="{theme['ink']}" class="brand">Pedro</text>
  <text x="1232" y="62" fill="{theme['ink']}" class="role" text-anchor="end">software developer</text>

  <path class="thread" pathLength="1" d="{thought_thread()}" fill="none" stroke="{theme['ink']}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>

  <g class="reveal" style="animation-delay: 2.6s">
    <g transform="rotate(-3 540 112)">
      <text x="540" y="104" fill="{theme['muted']}" class="note">an almost accurate map</text>
      <text x="540" y="128" fill="{theme['muted']}" class="note">of everything on my mind.</text>
    </g>
    <path d="M532 96 512 118M512 106v12h12" fill="none" stroke="{theme['muted']}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
  </g>

  <g class="reveal" style="animation-delay: 3.4s">
    <image x="740" y="128" width="{computer_w}" height="{computer_h}" href="{computer_href}"/>
    <text x="816" y="204" fill="#8bc5a7" class="screen">hello, world<tspan class="cursor">_</tspan></text>
  </g>

  <image class="reveal" style="animation-delay: .6s" x="990" y="86" width="{figure_w}" height="{figure_h}" href="{figure_href}"/>

  <g class="reveal" style="animation-delay: .4s">
    <text x="46" y="334" fill="{theme['ink']}" class="title">the anatomy of a</text>
    <text x="46" y="394" fill="{theme['ink']}" class="title"><tspan class="title-em">curious developer</tspan><tspan fill="{theme['accent']}">.</tspan></text>
    <text x="620" y="392" fill="{theme['muted']}" class="lede">still curious. still building. still opening tabs.</text>
  </g>
</svg>
"""


CARDS = [
    # name, eyebrow, title, italic part of the title, note (the site's hover comments), detail
    ("portfolio", "01 / portfolio", "the whole ", "story.", "one more trip through my head.", "pedronhamirre.vercel.app"),
    ("linkedin", "02 / linkedin", "let's ", "connect.", "the professional version.", "in/pedronhamirre"),
    ("projects", "03 / projects", "selected ", "work.", "from curious to useful.", "pedronhamirre.vercel.app/projects"),
]


def card(theme: dict[str, str], faces: str, eyebrow: str, title: str, title_em: str, note: str, detail: str, solid: bool) -> str:
    # The first card is filled like the site's email button; the others are outlined like its social links.
    background, foreground, muted = (theme["ink"], theme["paper"], theme["line"]) if solid else (theme["paper"], theme["ink"], theme["muted"])
    border = theme["ink"] if solid else theme["muted"]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 168" width="400" height="168" role="img" aria-label="{eyebrow.split(' / ')[1]}: {detail}">
  <style>
    {faces}
    .eyebrow {{ font: 400 12px "Inter", Arial, sans-serif; text-transform: uppercase; letter-spacing: .5px; }}
    .title {{ font: 500 34px "Newsreader", Georgia, serif; }}
    .title-em {{ font-style: italic; }}
    .note {{ font: 400 17px "Patrick Hand", cursive; }}
    .detail {{ font: 400 13px "Inter", Arial, sans-serif; }}
    .thread {{ stroke-dasharray: 1 2; animation: draw 1.6s ease-out .4s backwards; }}
    @keyframes draw {{ from {{ stroke-dashoffset: 1.5; }} }}
    @media (prefers-reduced-motion: reduce) {{ .thread {{ animation: none; }} }}
  </style>
  <rect x=".75" y=".75" width="398.5" height="166.5" rx="6" fill="{background}" stroke="{border}" stroke-width="1.5"/>

  <text x="26" y="40" fill="{muted}" class="eyebrow">{eyebrow}</text>
  <g transform="translate(350 22)" fill="none" stroke="{foreground}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ARROW_UP_RIGHT}</g>

  <text x="25" y="90" fill="{foreground}" class="title">{title}<tspan class="title-em">{title_em}</tspan></text>
  <path class="thread" pathLength="1" d="M26 110 C 90 104 150 118 210 108 S 300 102 330 112" fill="none" stroke="{theme['accent'] if not solid else foreground}" stroke-width="1.6" stroke-linecap="round"/>

  <text x="26" y="136" fill="{muted}" class="note" transform="rotate(-1.5 26 136)">{note}</text>
  <text x="26" y="156" fill="{foreground}" class="detail">{detail}</text>
</svg>
"""


def main() -> None:
    if not (PORTFOLIO / "public/fonts").is_dir():
        sys.exit(f"Portfolio not found at {PORTFOLIO}; pass its path as the first argument.")
    OUT.mkdir(exist_ok=True)
    faces = {key: font_face(key) for key in FONTS}
    banner_faces = "\n    ".join(faces.values())
    card_faces = "\n    ".join(faces[key] for key in ("serif", "serif-italic", "sans", "hand"))
    figure = image_href("pedro-mask-cutout.webp", 260, crop_bottom=0.78)
    computer = image_href("retro-computer.webp", 240)

    for name, theme in THEMES.items():
        (OUT / f"banner-{name}.svg").write_text(banner(theme, banner_faces, figure, computer))
        for index, (card_name, *copy) in enumerate(CARDS):
            (OUT / f"card-{card_name}-{name}.svg").write_text(card(theme, card_faces, *copy, solid=index == 0))
    for file in sorted(OUT.glob("*.svg")):
        print(f"{file.relative_to(ROOT)}  {file.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
