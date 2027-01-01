"""Draw README figures as paired light and dark SVGs.

Text becomes outlines because GitHub shows SVGs through <img>, where web fonts never load.
Requires fontTools.
"""
from html import escape
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

FONTS = Path(__file__).resolve().parent / "fonts"
FACES = {"regular": "plex-sans-400", "bold": "plex-sans-600", "mono": "plex-mono-400", "monobold": "plex-mono-600"}

# Blue, orange and teal were checked for color-vision deficiency and contrast on both surfaces.
THEMES = {
    "light": dict(ink="#1f2328", muted="#59636e", faint="#d1d9e0", track="#e6eaef", panel="#f6f8fa", surface="#ffffff",
                  blue="#257de0", orange="#e8590c", teal="#12a594",
                  blue_soft="#dbeafe", orange_soft="#ffe8dc", teal_soft="#d5f3ee"),
    "dark": dict(ink="#f0f6fc", muted="#9198a1", faint="#3d444d", track="#262c36", panel="#151b23", surface="#0d1117",
                 blue="#388bfd", orange="#f0702e", teal="#18b09e",
                 blue_soft="#12305c", orange_soft="#4a2412", teal_soft="#0f3d38"),
}


class Face:
    def __init__(self, key):
        font = TTFont(FONTS / f"{FACES[key]}.woff")
        self.key, self.upem = key, font["head"].unitsPerEm
        self.cmap, self.glyphs, self.advance = font.getBestCmap(), font.getGlyphSet(), font["hmtx"]

    def name(self, char):
        if ord(char) not in self.cmap:
            raise ValueError(f"{FACES[self.key]} has no glyph for {char!r}. Draw it as a path instead.")
        return self.cmap[ord(char)]

    def width(self, text, size, track=0):
        return sum(self.advance[self.name(c)][0] for c in text) * size / self.upem + track * max(len(text) - 1, 0)

    def outline(self, char):
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:g}")
        self.glyphs[self.name(char)].draw(pen)
        return pen.getCommands()


_faces = {}


def face(key):
    if key not in _faces:
        _faces[key] = Face(key)
    return _faces[key]


def width(text, size, weight="regular", track=0):
    return face(weight).width(text, size, track)


class Figure:
    """Collects SVG parts for one theme. `self.c` holds that theme's colors."""

    def __init__(self, w, h, title, theme):
        self.w, self.h, self.title, self.theme, self.c = w, h, title, theme, THEMES[theme]
        self.parts, self.defs, self.styles, self.still, self.used = [], [], [], [], {}

    def add(self, markup):
        self.parts.append(markup)

    def css(self, motion, still=""):
        """`motion` runs only when the reader allows animation. `still` applies when they do not."""
        self.styles.append(motion)
        self.still.append(still)

    def glyphs(self, text, size, weight="regular", track=0):
        """Glyph references on a baseline at 0,0. Each letter shape is stored once per figure."""
        f, k, x, out = face(weight), size / face(weight).upem, 0, []
        for char in text:
            path = f.outline(char)
            if path:
                ref = f"{weight[0]}{weight[-1]}{ord(char):x}"
                self.used[ref] = path
                out.append(f'<use href="#{ref}"' + (f' x="{x:.0f}"' if x else "") + "/>")
            x += f.advance[f.name(char)][0] + track / k
        return f'<g transform="scale({k:.5g} {-k:.5g})">{"".join(out)}</g>'

    def text(self, x, y, text, size=15, fill="ink", weight="regular", anchor="start", track=0, attrs=""):
        """Draw text and return its width."""
        w = width(text, size, weight, track)
        x -= {"start": 0, "middle": w / 2, "end": w}[anchor]
        self.add(f'<g fill="{self.c.get(fill, fill)}" transform="translate({x:.1f} {y:.1f})" {attrs}>'
                 f"{self.glyphs(text, size, weight, track)}</g>")
        return w

    def rect(self, x, y, w, h, fill="track", r=0, attrs=""):
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}"' + (f' rx="{r:g}"' if r else "")
                 + f' fill="{self.c.get(fill, fill)}" {attrs}/>')

    def path(self, d, stroke="ink", w=1.5, fill="none", attrs=""):
        self.add(f'<path d="{d}" fill="{self.c.get(fill, fill)}" stroke="{self.c.get(stroke, stroke)}" '
                 f'stroke-width="{w:g}" stroke-linecap="round" stroke-linejoin="round" {attrs}/>')

    def circle(self, x, y, r, fill="ink", attrs=""):
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:g}" fill="{self.c.get(fill, fill)}" {attrs}/>')

    def svg(self):
        glyphs = "".join(f'<path id="{ref}" d="{d}"/>' for ref, d in sorted(self.used.items()))
        motion, still = "".join(self.styles), "".join(self.still)
        style = (f"<style>@media (prefers-reduced-motion:no-preference){{{motion}}}"
                 f"@media (prefers-reduced-motion:reduce){{{still}}}</style>") if motion else ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
                f'height="{self.h}" role="img" aria-label="{escape(self.title, quote=True)}">'
                f"<title>{escape(self.title)}</title>{style}<defs>{glyphs}{''.join(self.defs)}</defs>"
                f"{''.join(self.parts)}</svg>\n")


def render(folder, name, w, h, title, draw):
    """Call `draw(figure)` once per theme and write NAME-light.svg and NAME-dark.svg."""
    for theme in THEMES:
        fig = Figure(w, h, title, theme)
        draw(fig)
        (Path(folder) / f"{name}-{theme}.svg").write_text(fig.svg(), encoding="utf-8")
