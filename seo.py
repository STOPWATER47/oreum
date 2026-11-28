"""OG 메타태그 · 파비콘 · 페이지 제목을 Streamlit 기본 index.html 에 넣는다.

Streamlit 은 <head> 를 직접 바꾸는 기능이 없어서, 카카오톡·슬랙 같은 링크 미리보기 봇이
읽을 수 있도록 설치된 streamlit 패키지의 static/index.html 에 메타태그를 한 번 삽입한다.
(이미 들어가 있으면 다시 넣지 않음, 실패해도 앱 동작에는 영향 없음)
"""
import html
import os
import re
from pathlib import Path

MARK = "<!-- oreum-seo -->"
TITLE = "OREUM: 제주 오름 3D 지도"
DESC = "제주 오름 150곳을 실제 지형 3D 지도로. 공식 해발·비고, 탐방로 경로, 한라산 코스별 입산 마감 시간을 한눈에 확인해요."


def _app_url(secrets):
    url = (secrets or {}).get("APP_URL") or os.environ.get("APP_URL") or ""
    return url.rstrip("/")


def inject(secrets=None):
    try:
        import streamlit
        index = Path(streamlit.__file__).parent / "static" / "index.html"
        text = index.read_text(encoding="utf-8")
        base = _app_url(secrets)
        og_image = f"{base}/app/static/og-image.png"
        tags = f"""{MARK}
    <meta name="description" content="{html.escape(DESC)}" />
    <meta property="og:type" content="website" />
    <meta property="og:site_name" content="OREUM" />
    <meta property="og:title" content="{html.escape(TITLE)}" />
    <meta property="og:description" content="{html.escape(DESC)}" />
    <meta property="og:image" content="{og_image}" />
    <meta property="og:image:width" content="1200" />
    <meta property="og:image:height" content="630" />
    {f'<meta property="og:url" content="{base}/" />' if base else ''}
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="{html.escape(TITLE)}" />
    <meta name="twitter:description" content="{html.escape(DESC)}" />
    <meta name="twitter:image" content="{og_image}" />
    <link rel="icon" type="image/png" sizes="16x16" href="/app/static/favicon-16.png" />
    <link rel="icon" type="image/png" sizes="32x32" href="/app/static/favicon-32.png" />
    <link rel="apple-touch-icon" sizes="180x180" href="/app/static/apple-touch-icon.png" />
    {MARK}"""
        if MARK in text:
            # 이전에 넣은 태그를 새 내용으로 교체 (APP_URL 이 바뀐 경우 대비)
            text = re.sub(re.escape(MARK) + r".*?" + re.escape(MARK), tags, text, flags=re.S)
        else:
            text = text.replace("</head>", tags + "\n  </head>", 1)
        text = re.sub(r"<title>.*?</title>", f"<title>{html.escape(TITLE)}</title>", text, count=1, flags=re.S)
        if text != index.read_text(encoding="utf-8"):
            index.write_text(text, encoding="utf-8")
        return True
    except Exception:
        return False
