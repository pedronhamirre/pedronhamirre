# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools[woff]", "pillow"]
# ///
"""Build the profile README's SVGs from the portfolio's fonts, images and copy.

    uv run scripts/build_assets.py [path/to/portfolio]

Writes a light and a dark version of the banner and of each contact card to
assets/, mirroring the portfolio's theme toggle, plus a LinkedIn cover. When
Chrome is installed, it also exports every one of them as PNG to assets/png/.
"""

import base64
import io
import math
import shutil
import subprocess
import sys
from pathlib import Path

from fontTools import subset
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PORTFOLIO = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT.parent / "portfolio").resolve()
OUT = ROOT / "assets"
PNG_OUT = OUT / "png"
PNG_SCALE = 2  # PNGs are exported at twice the SVG size, and images are embedded at that resolution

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
    """Return a downscaled WebP data URI and its display size; crop_bottom keeps the top part of the image."""
    image = Image.open(PORTFOLIO / "public/images" / file)
    image = image.crop((0, 0, image.width, round(image.height * crop_bottom)))
    height = round(image.height * width / image.width)
    image = image.resize((width * PNG_SCALE, height * PNG_SCALE), Image.LANCZOS)
    data = io.BytesIO()
    image.save(data, "WEBP", quality=82, method=6)
    return "data:image/webp;base64," + base64.b64encode(data.getvalue()).decode(), width, height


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


def thought_thread(scale: float, cx: float, cy: float, lead_in: list[tuple[float, float]], lead_out: list[tuple[float, float]]) -> str:
    """The site's tangled 'thought knot' (components/thought-thread.tsx), centred on (cx, cy) and threaded between two routes."""

    def place(x: float, y: float) -> tuple[float, float]:
        return cx + (x - 500) * scale, cy + (y - 420) * scale

    knot = [place(535, 400)]
    for index in range(1, 165):
        angle = index * 2.399963 + math.sin(index * 7.13) * 1.5
        noise = math.sin(index * 12.9898) * 43758.5453
        radius = 70 + 205 * (noise - math.floor(noise))
        knot.append(place(500 + math.cos(angle) * radius * 0.95, 420 + math.sin(angle) * radius * 1.05))
    knot.append(place(620, 440))
    return smooth_path([*lead_in, *knot, *lead_out])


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

  <path class="thread" pathLength="1" d="{thought_thread(0.27, 330, 168, [(-20, 120), (90, 92), (170, 190), (250, 166)], [(460, 228), (560, 250), (660, 180), (760, 200), (820, 226)])}" fill="none" stroke="{theme['ink']}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>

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


def linkedin_cover(theme: dict[str, str], faces: str, figure: tuple[str, int, int], computer: tuple[str, int, int]) -> str:
    """The banner recomposed at LinkedIn's 1584x396 cover size. LinkedIn puts the profile photo over the
    bottom-left corner, so the text sits in the middle and that corner only has the thread running through it."""
    figure_href, figure_w, figure_h = figure
    computer_href, computer_w, computer_h = computer
    thread = thought_thread(0.24, 470, 150, [(-20, 150), (110, 128), (210, 210), (330, 180)], [(560, 175), (700, 140), (850, 175), (980, 120), (1100, 140), (1160, 150)])
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1584 396" width="1584" height="396" role="img" aria-label="Pedro Nhamirre, software developer. The anatomy of a curious developer.">
  <style>
    {faces}
    .brand {{ font: 500 36px "Newsreader", Georgia, serif; }}
    .role {{ font: 400 17px "Inter", Arial, sans-serif; }}
    .title {{ font: 500 64px "Newsreader", Georgia, serif; }}
    .title-em {{ font-style: italic; }}
    .lede {{ font: 400 16px "Inter", Arial, sans-serif; }}
    .note {{ font: 400 21px "Patrick Hand", cursive; }}
    .screen {{ font: 400 11px "Inter", Arial, sans-serif; letter-spacing: .5px; }}
  </style>

  <rect width="1584" height="396" fill="{theme['paper']}"/>

  <text x="48" y="66" fill="{theme['ink']}" class="brand">Pedro</text>
  <text x="50" y="96" fill="{theme['muted']}" class="role">software developer</text>

  <path d="{thread}" fill="none" stroke="{theme['ink']}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>

  <g transform="rotate(-3 640 70)">
    <text x="640" y="62" fill="{theme['muted']}" class="note">an almost accurate map</text>
    <text x="640" y="86" fill="{theme['muted']}" class="note">of everything on my mind.</text>
  </g>
  <path d="M632 56 612 78M612 66v12h12" fill="none" stroke="{theme['muted']}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>

  <image x="1080" y="50" width="{computer_w}" height="{computer_h}" href="{computer_href}"/>
  <text x="1146" y="116" fill="#8bc5a7" class="screen">hello, world_</text>

  <image x="1310" y="42" width="{figure_w}" height="{figure_h}" href="{figure_href}"/>

  <text x="598" y="262" fill="{theme['ink']}" class="title">the anatomy of a</text>
  <text x="598" y="326" fill="{theme['ink']}" class="title"><tspan class="title-em">curious developer</tspan><tspan fill="{theme['accent']}">.</tspan></text>
  <text x="602" y="368" fill="{theme['muted']}" class="lede">still curious. still building. still opening tabs.</text>
</svg>
"""


CARDS = [
    # name, eyebrow, title, italic part of the title, note (the site's hover comments), detail
    ("portfolio", "01 / portfolio", "the whole ", "story.", "one more trip through my head.", "pedronhamirre.vercel.app"),
    ("linkedin", "02 / linkedin", "let's ", "connect.", "the professional version.", "in/pedronhamirre"),
    ("projects", "03 / projects", "selected ", "work.", "from curious to useful.", "pedronhamirre.vercel.app/projects"),
]


def card(theme: dict[str, str], faces: str, eyebrow: str, title: str, title_em: str, note: str, detail: str) -> str:
    # Outlined like the site's social links.
    background, foreground, muted, border = theme["paper"], theme["ink"], theme["muted"], theme["muted"]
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
  <path class="thread" pathLength="1" d="M26 110 C 90 104 150 118 210 108 S 300 102 330 112" fill="none" stroke="{theme['accent']}" stroke-width="1.6" stroke-linecap="round"/>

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

    cover_computer = image_href("retro-computer.webp", 210)

    for name, theme in THEMES.items():
        (OUT / f"banner-{name}.svg").write_text(banner(theme, banner_faces, figure, computer))
        (OUT / f"linkedin-cover-{name}.svg").write_text(linkedin_cover(theme, banner_faces, figure, cover_computer))
        for card_name, *copy in CARDS:
            (OUT / f"card-{card_name}-{name}.svg").write_text(card(theme, card_faces, *copy))
    for file in sorted(OUT.glob("*.svg")):
        print(f"{file.relative_to(ROOT)}  {file.stat().st_size / 1024:.0f} KB")
    export_pngs()


def export_pngs() -> None:
    """Screenshot each SVG in headless Chrome, with reduced motion so the animations show their final frame."""
    chrome = next(filter(None, map(shutil.which, ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser"))), None)
    if not chrome:
        print("Chrome not found; skipping the PNG export.")
        return
    PNG_OUT.mkdir(exist_ok=True)
    for svg in sorted(OUT.glob("*.svg")):
        width, height = (int(value) for value in svg.read_text().split('viewBox="0 0 ', 1)[1].split('"', 1)[0].split())
        png = PNG_OUT / f"{svg.stem}.png"
        subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-prefers-reduced-motion",
             f"--force-device-scale-factor={PNG_SCALE}", f"--window-size={width},{height}", f"--screenshot={png}", svg.as_uri()],
            check=True, capture_output=True,
        )
        print(f"{png.relative_to(ROOT)}  {width * PNG_SCALE}x{height * PNG_SCALE}")


if __name__ == "__main__":
    main()
