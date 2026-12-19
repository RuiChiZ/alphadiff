"""Read bounded local brand hints. Never execute project code or load linked assets."""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

MAX_BYTES = 256 * 1024
HEX = r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?"
BRAND = re.compile(
    r"--(?:(?:color-)?(?:brand|primary|accent)(?:-color|-500)?|theme-color)"
    r"\s*:\s*([^;{}]+)", re.I
)
PAINT = re.compile(r"""(?:fill|stroke|stop-color)\s*(?:=\s*['"]|:)\s*(""" + HEX + r")(?![\w-])", re.I)


@dataclass(frozen=True)
class Brand:
    color: str
    source: str


def normalize(raw) -> str | None:
    if not isinstance(raw, str):
        return None
    value = raw.strip().lower()
    if re.fullmatch(HEX, value):
        if len(value) == 4:
            value = "#" + "".join(c * 2 for c in value[1:])
        rgb = bytes.fromhex(value[1:])
    else:
        match = re.fullmatch(r"rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)", value)
        if not match or max(map(int, match.groups())) > 255:
            return None
        rgb = bytes(map(int, match.groups()))
    # Neutral backgrounds and foregrounds are weak signals for a brand accent.
    if max(rgb) - min(rgb) < 45:
        return None
    return "#" + rgb.hex()


class ThemeMeta(HTMLParser):
    color = None

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "meta" and (fields.get("name") or "").lower() == "theme-color" and not self.color:
            self.color = normalize(fields.get("content"))


def _read(root, name):
    try:
        path = (root / name).resolve()
        if path.is_relative_to(root) and path.is_file():
            with path.open("rb") as f:
                data = f.read(MAX_BYTES + 1)
            if len(data) <= MAX_BYTES:
                return data.decode("utf-8-sig")
    except (OSError, RuntimeError, UnicodeError):
        pass
    return ""


def detect_brand(project: Path) -> Brand | None:
    root = project.resolve()
    for folder in ("", "public/", "static/"):
        for file in ("manifest.webmanifest", "site.webmanifest", "manifest.json", "index.html"):
            name = folder + file
            text = _read(root, name)
            if not text:
                continue
            try:
                if file.endswith(".html"):
                    parser = ThemeMeta()
                    parser.feed(text)
                    color = parser.color
                else:
                    obj = json.loads(text)
                    color = normalize(obj.get("theme_color")) if isinstance(obj, dict) else None
            except (ValueError, RecursionError, AssertionError):
                continue
            if color:
                return Brand(color, name)

    for folder in ("", "src/", "src/styles/", "styles/", "app/", "src/app/", "assets/css/"):
        for file in ("theme.css", "variables.css", "globals.css", "index.css", "style.css", "styles.css", "main.css"):
            name = folder + file
            css = re.sub(r"/\*.*?\*/", "", _read(root, name), flags=re.S)
            for match in BRAND.finditer(css):
                color = normalize(match.group(1))
                if color:
                    return Brand(color, name)

    for file in ("logo.svg", "favicon.svg", "icon.svg", "banner.svg"):
        for folder in ("", "public/", "assets/", "src/assets/", "static/", "docs/assets/"):
            name = folder + file
            svg = re.sub(r"<!--.*?-->", "", _read(root, name), flags=re.S)
            paints = Counter(c for raw in PAINT.findall(svg) if (c := normalize(raw)))
            if paints:
                return Brand(paints.most_common(1)[0][0], name)
    return None


def luminance(color):
    channels = (v / 255 for v in bytes.fromhex(color[1:]))
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return sum(c * w for c, w in zip(linear, (0.2126, 0.7152, 0.0722)))


def readable(color, background):
    """Keep the accent hue, lightening text to at least WCAG AA on dark surfaces."""
    rgb = bytes.fromhex(color[1:])
    while (luminance(color) + 0.05) / (luminance(background) + 0.05) < 4.5:
        rgb = bytes(min(255, c + (255 - c) // 8 + 1) for c in rgb)
        color = "#" + rgb.hex()
    return color
