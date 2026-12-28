"""Builds assets/header-dark.svg and assets/header-light.svg.

The header "decrypts": every letter cycles through random glyphs and settles.
The background is real AES-256-GCM ciphertext of the role lines, with a key and
nonce that are thrown away on each run.

    pip install fonttools brotli cryptography
    npm pack @fontsource/martian-mono && tar xzf fontsource-martian-mono-*.tgz
    python scripts/build_header.py package/files

Glyphs are embedded as outlines because GitHub does not load web fonts inside
images. Font: Martian Mono, SIL Open Font License 1.1.
"""
import os
import random
import sys
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

NAME = "Nezir Erdoğan"
ROLES = [
    "Computer Engineering student",
    "Full-stack, backend first",
    "Cybersecurity and secure code",
]
NOISE = "0123456789abcdef#%&$?+=/"
THEMES = {
    "dark": {"panel": "#0F2A33", "name": "#F1F6F3", "role": "#F5A06B", "cipher": "#2A505C"},
    "light": {"panel": "#DCE9E5", "name": "#0F2A33", "role": "#A33F14", "cipher": "#A9C4BE"},
}
W, H, LEFT = 1200, 380, 64
NAME_W = W - 2 * LEFT       # the name spans the full measure
ROLE_SIZE, CIPHER_SIZE = 40, 22
TICK = 0.075                # seconds one noise glyph stays up
CYCLE = 15.0                # seconds for all role lines


class Font:
    def __init__(self, folder, weight):
        self.parts = [
            TTFont(Path(folder) / f"martian-mono-{subset}-{weight}-normal.woff2")
            for subset in ("latin", "latin-ext")
        ]
        self.weight = weight
        self.em = self.parts[0]["head"].unitsPerEm
        self.advance = self.parts[0]["hmtx"][self.parts[0].getBestCmap()[ord("n")]][0]
        self.used = {}

    def ref(self, char):
        """Return the id of the outline for char, adding it on first use."""
        if char not in self.used:
            font = next(f for f in self.parts if ord(char) in f.getBestCmap())
            glyphs = font.getGlyphSet()
            pen = SVGPathPen(glyphs, ntos=lambda v: str(round(v)))
            glyphs[font.getBestCmap()[ord(char)]].draw(pen)
            self.used[char] = (f"g{self.weight}-{ord(char):x}", pen.getCommands())
        return self.used[char][0]

    def defs(self):
        return "".join(f'<path id="{i}" d="{d}"/>' for i, d in self.used.values())


def use(font, char, x, cls="", style=""):
    attrs = (f' class="{cls}"' if cls else "") + (f' style="{style}"' if style else "")
    return f'<use href="#{font.ref(char)}" x="{round(x)}"{attrs}/>'


def line(y, size, font, fill, body, extra=""):
    s = size / font.em
    return (f'<g fill="{fill}" transform="translate({LEFT} {y}) '
            f'scale({s:.5f} {-s:.5f})"{extra}>{body}</g>')


def name_body(font, rng):
    out = []
    for i, char in enumerate(NAME):
        if char == " ":
            continue
        ticks = 6 + i * 2
        x = i * font.advance
        out.append(use(font, char, x, "n", f"animation-duration:{ticks * TICK:.3f}s"))
        for t in range(ticks):
            out.append(use(font, rng.choice(NOISE), x, "s", f"animation-delay:{t * TICK:.3f}s"))
    return "".join(out)


def role_body(font, rng, index, text):
    out = []
    start = 1.2 + index * CYCLE / len(ROLES)
    for i, char in enumerate(text):
        if char == " ":
            continue
        x, begin = i * font.advance, start + i * 0.03
        out.append(use(font, char, x, f"r r{index}", f"animation-delay:{begin:.3f}s"))
        for t in range(3):
            out.append(use(font, rng.choice(NOISE), x, "z",
                           f"animation-delay:{begin + t * TICK:.3f}s"))
    return "".join(out)


def cipher_rows(font, data):
    cols = int((W - 2 * LEFT) / (font.advance * CIPHER_SIZE / font.em))
    pairs = (cols + 1) // 3
    step = (NAME_W - font.advance * CIPHER_SIZE / font.em * (pairs * 3 - 1)) / (pairs - 1)
    unit = step * font.em / CIPHER_SIZE
    rows = []
    for row in range(2):
        body = ""
        for p in range(pairs):
            byte = f"{data[(row * pairs + p) % len(data)]:02x}"
            x = p * (3 * font.advance + unit)
            body += use(font, byte[0], x) + use(font, byte[1], x + font.advance)
        rows.append(body)
    return rows


def build(theme, folder, data):
    c, rng = THEMES[theme], random.Random(7)
    bold, regular = Font(folder, 800), Font(folder, 500)
    name_size = NAME_W * bold.em / (len(NAME) * bold.advance)
    rows = cipher_rows(regular, data)
    body = [line(y, CIPHER_SIZE, regular, c["cipher"], r)
            for y, r in zip((54, 348), rows)]
    body.append(line(192, name_size, bold, c["name"], name_body(bold, rng)))
    for i, text in enumerate(ROLES):
        body.append(line(276, ROLE_SIZE, regular, c["role"], role_body(regular, rng, i, text)))
    on = 100 * 3 * TICK / CYCLE
    off = 100 / len(ROLES) - 6  # gone before the next line starts
    css = (
        ".s,.z,.r{opacity:0}.r0{opacity:1}"
        "@keyframes hide{from,to{opacity:0}}"
        "@keyframes show{from,to{opacity:1}}"
        f"@keyframes role{{0%{{opacity:0}}{on:.2f}%{{opacity:1}}{off:.2f}%,to{{opacity:0}}}}"
        f"@keyframes noise{{0%{{opacity:1}}{on / 3:.2f}%,to{{opacity:0}}}}"
        "@media (prefers-reduced-motion:no-preference){"
        ".n{animation:hide 1s}"
        f".s{{animation:show {TICK}s}}"
        f".r{{animation:role {CYCLE:g}s step-end infinite backwards}}"
        f".z{{animation:noise {CYCLE:g}s step-end infinite}}}}"
    )
    label = f"{NAME}. {'. '.join(ROLES)}."
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
            f'width="{W}" height="{H}" role="img" aria-label="{label}">'
            f"<title>{label}</title><style>{css}</style>"
            f"<defs>{bold.defs()}{regular.defs()}</defs>"
            f'<rect width="{W}" height="{H}" rx="20" fill="{c["panel"]}"/>'
            f'{"".join(body)}</svg>\n')


def main():
    folder = sys.argv[1]
    plain = " ".join([NAME, *ROLES]).encode()
    data = AESGCM(AESGCM.generate_key(256)).encrypt(os.urandom(12), plain, None)
    assets = Path(__file__).resolve().parent.parent / "assets"
    assets.mkdir(exist_ok=True)
    for theme in THEMES:
        path = assets / f"header-{theme}.svg"
        path.write_text(build(theme, folder, data), encoding="utf-8")
        print(path.name, path.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
