"""Heroicons (MIT, Tailwind Labs) 인라인 SVG 헬퍼 + 로고
static/icons/*.svg 파일을 읽어서 HTML 안에 바로 넣을 수 있는 문자열로 돌려준다."""
from functools import lru_cache
from pathlib import Path

ICON_DIR = Path(__file__).parent / "static" / "icons"

# 서비스 브랜드 마크 (검은 바탕 위 연두색 산 모양)
LOGO_SVG = """<svg width="{s}" height="{s}" viewBox="0 0 32 32" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
<rect width="32" height="32" rx="10" fill="#111312"/>
<path d="M5 24 L13 11 L18 18 L21 14 L27 24 Z" fill="#C9F23D"/>
</svg>"""


def logo(size=40):
    return LOGO_SVG.replace("{s}", str(size))


@lru_cache(maxsize=None)
def _raw(name):
    path = ICON_DIR / f"{name}.svg"
    if not path.exists():
        path = ICON_DIR / "map-pin.svg"
    return " ".join(path.read_text(encoding="utf-8").split())


def icon(name, size=18, color="currentColor", stroke=None, style=""):
    """Heroicon 하나를 인라인 SVG 문자열로"""
    svg = _raw(name)
    attrs = (f'width="{size}" height="{size}" '
             f'style="color:{color};vertical-align:-0.18em;flex-shrink:0;{style}" ')
    svg = svg.replace("<svg ", "<svg " + attrs, 1)
    if stroke:
        svg = svg.replace('stroke-width="1.5"', f'stroke-width="{stroke}"', 1)
    return svg
