"""3D 탐색 화면(components/explore.html)에 DB 데이터를 넣어 완성된 HTML 을 만든다.
- inline=True : 폰트와 지형을 파일 안에 넣음 (미리보기/단독 실행용)
- inline=False: /app/static/ 경로로 불러옴 (Streamlit 앱 안에서 사용)
"""
import base64
import json
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
sys.path.insert(0, str(ROOT))

ICONS = ["magnifying-glass", "chevron-down", "plus", "minus", "arrow-path", "x-mark", "clock", "star",
         "exclamation-triangle", "arrow-top-right-on-square", "pencil-square", "arrow-left", "arrow-right",
         "arrow-down", "arrows-right-left", "flag", "map", "chart-bar", "map-pin"]


def _b64(path):
    return base64.b64encode(Path(path).read_bytes()).decode()


@lru_cache(maxsize=1)
def _profiles():
    path = ROOT / "data" / "peak_profiles.json"
    return json.loads(path.read_text()) if path.exists() else {}


def payload(db):
    """DB → 화면용 데이터"""
    import queries as q
    peaks = q.search_peaks(db)
    courses = q.courses(db)
    rules = q.rules(db)
    by_peak = {}
    for c in courses:
        by_peak.setdefault(c["peak_id"], []).append({
            "id": c["course_id"], "name": c["name"], "start": c["start_point"] or "", "end": c["end_point"] or "",
            "km": c["distance_km"], "min": c["duration_min"], "diff": c["difficulty"], "est": c["is_estimated"],
            "path": json.loads(c["path"]) if c.get("path") else None,
            "rules": [{"season": r["season"], "sm": r["start_month"], "em": r["end_month"], "open": r["entry_open_min"],
                       "close": r["entry_close_min"], "descent": r["descent_by_min"]} for r in rules.get(c["course_id"], [])]})
    prof = _profiles()
    out = []
    for p in peaks:
        out.append({"id": p["peak_id"], "name": p["name"], "kind": p["kind"], "region": p["region"], "area": p["area"],
                    "lat": p["latitude"], "lon": p["longitude"], "elev": p["elevation_m"], "prom": p["prominence_m"],
                    "shape": p.get("shape"), "hsrc": p.get("height_source"),
                    "addr": p["address"], "kakao": p["kakao_place_id"], "memo": p["memo"],
                    "hikes": p["hike_count"], "rating": p["avg_rating"],
                    "courses": by_peak.get(p["peak_id"], []), "profile": prof.get(str(p["kakao_place_id"]))})
    return out


def build(db, sel=None, links=None, inline=True, base="/app/static/"):
    from icons import _raw
    meta = json.loads((STATIC / "terrain" / "meta.json").read_text(encoding="utf-8"))
    peaks = payload(db)
    # 처음에는 아무 봉우리도 고르지 않은 섬 전체 화면으로 시작 (sel 을 주면 그 봉우리를 열어 둠)
    if inline:
        font = "data:font/woff2;base64," + _b64(STATIC / "fonts" / "PretendardVariable.woff2")
        display = "data:font/ttf;base64," + _b64(STATIC / "fonts" / "Archivo.ttf")
        texture = "data:image/png;base64," + _b64(STATIC / "terrain" / "texture.png")
        height_js = f"Uint8Array.from(atob('{_b64(STATIC / 'terrain' / 'height.bin')}'), c => c.charCodeAt(0)).buffer"
        patch_js = f"Uint8Array.from(atob('{_b64(STATIC / 'terrain' / 'patches.bin')}'), c => c.charCodeAt(0))"
    else:
        font = base + "fonts/PretendardVariable.woff2"
        display = base + "fonts/Archivo.ttf"
        texture = base + "terrain/texture.png"
        height_js = ("(function(){var x=new XMLHttpRequest();x.open('GET','" + base + "terrain/height.bin',false);"
                     "x.overrideMimeType('text/plain; charset=x-user-defined');x.send();var s=x.responseText,"
                     "b=new Uint8Array(s.length);for(var i=0;i<s.length;i++)b[i]=s.charCodeAt(i)&255;return b.buffer;})()")
        patch_js = height_js.replace("height.bin", "patches.bin").replace("return b.buffer;", "return b;")
    rmeta = json.loads((ROOT / "data" / "peak_renders.json").read_text()) if (ROOT / "data" / "peak_renders.json").exists() else {}
    renders = {}
    for k, v in rmeta.items():
        f = STATIC / "peaks" / f"{k}.webp"
        if f.exists():
            url = ("data:image/webp;base64," + _b64(f)) if inline else f"{base}peaks/{k}.webp"
            renders[k] = {"url": url, "sx": v["sx"], "sy": v["sy"], "slope": v["slope"]}
    boot = {"renders": renders, "peaks": peaks, "icons": {n: _raw(n) for n in ICONS}, "start": {"sel": sel}, "links": links,
            "terrain": {"bbox": meta["bbox"], "grid": meta["grid"], "texture": texture,
                        "patches": json.loads((STATIC / "terrain" / "patches.json").read_text())}}
    js = (f"window.OREUM = {json.dumps(boot, ensure_ascii=False)};\nwindow.OREUM.terrain.height = {height_js};"
          f"\nwindow.OREUM.terrain.patchData = {patch_js};")
    html = (ROOT / "components" / "explore.html").read_text(encoding="utf-8")
    return (html.replace("__FONT_SRC__", font).replace("__DISPLAY_SRC__", display)
                .replace("/*__BOOT__*/", js))


# ---------------------------------------------------------------- Streamlit 양방향 컴포넌트
COMPONENT_DIR = ROOT / "components" / "_explore"

_PROTOCOL = """
window.OREUM_WAIT = true;
(function () {
  // Streamlit 컴포넌트 규약(postMessage): 준비 알림 → 데이터(render) 받기 → 값 돌려보내기 / 높이 맞추기
  var post = function (type, extra) { var m = { isStreamlitMessage: true, type: type }; for (var k in extra || {}) m[k] = extra[k]; window.parent.postMessage(m, '*'); };
  var started = false;
  window.OREUM.send = function (v) { v.nonce = Date.now() + '-' + Math.random().toString(36).slice(2, 7); post('streamlit:setComponentValue', { value: v, dataType: 'json' }); };
  var fit = function () {
    var h = 820;
    try { var top = window.frameElement ? window.frameElement.getBoundingClientRect().top : 0; h = Math.max(620, window.parent.innerHeight - Math.max(0, top)); } catch (e) {}
    post('streamlit:setFrameHeight', { height: h });
  };
  window.addEventListener('message', function (e) {
    var d = e.data;
    if (!d || d.type !== 'streamlit:render' || started) return;
    started = true;
    var a = d.args || {};
    window.OREUM.peaks = a.peaks || [];
    window.OREUM.start = { sel: a.sel == null ? null : a.sel };
    window.OREUM.navFrom = a.nav_from || 0;
    fit();
    setTimeout(function () { window.__oreumMain(); }, 60);
  });
  try { window.parent.addEventListener('resize', fit); } catch (e) {}
  post('streamlit:componentReady', { apiVersion: 1 });
})();
"""


def build_component():
    """components/_explore/index.html 생성: 화면 틀과 지형, 아이콘(고정 자료)만 넣고,
    봉우리 데이터는 실행 중에 파이썬이 args 로 보낸다 (DB 를 고치면 다음 화면에 바로 반영)."""
    from icons import _raw
    meta = json.loads((STATIC / "terrain" / "meta.json").read_text(encoding="utf-8"))
    # 컴포넌트 화면(.../component/<이름>/index.html) 기준 상대 경로: 로컬과 배포(앞에 /~/+/ 가 붙음) 모두 동작
    base = "../../app/static/"
    height_js = ("(function(){var x=new XMLHttpRequest();x.open('GET','" + base + "terrain/height.bin',false);"
                 "x.overrideMimeType('text/plain; charset=x-user-defined');x.send();var s=x.responseText,"
                 "b=new Uint8Array(s.length);for(var i=0;i<s.length;i++)b[i]=s.charCodeAt(i)&255;return b.buffer;})()")
    patch_js = height_js.replace("height.bin", "patches.bin").replace("return b.buffer;", "return b;")
    rmeta = json.loads((ROOT / "data" / "peak_renders.json").read_text()) if (ROOT / "data" / "peak_renders.json").exists() else {}
    renders = {k: {"url": f"{base}peaks/{k}.webp", "sx": v["sx"], "sy": v["sy"], "slope": v["slope"]}
               for k, v in rmeta.items() if (STATIC / "peaks" / f"{k}.webp").exists()}
    boot = {"renders": renders, "peaks": [], "icons": {n: _raw(n) for n in ICONS}, "start": {"sel": None}, "links": None,
            "terrain": {"bbox": meta["bbox"], "grid": meta["grid"], "texture": base + "terrain/texture.png",
                        "patches": json.loads((STATIC / "terrain" / "patches.json").read_text())}}
    js = (f"window.OREUM = {json.dumps(boot, ensure_ascii=False)};\nwindow.OREUM.terrain.height = {height_js};"
          f"\nwindow.OREUM.terrain.patchData = {patch_js};\n" + _PROTOCOL)
    html = (ROOT / "components" / "explore.html").read_text(encoding="utf-8")
    html = (html.replace("__FONT_SRC__", base + "fonts/PretendardVariable.woff2")
                .replace("__DISPLAY_SRC__", base + "fonts/Archivo.ttf").replace("/*__BOOT__*/", js))
    if not html.lstrip().lower().startswith("<!doctype"):
        html = '<!DOCTYPE html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n' \
               '<meta name="viewport" content="width=device-width, initial-scale=1">\n' + html + "\n</html>\n"
    COMPONENT_DIR.mkdir(parents=True, exist_ok=True)
    out = COMPONENT_DIR / "index.html"
    if not out.exists() or out.read_text(encoding="utf-8") != html:
        out.write_text(html, encoding="utf-8")
    return COMPONENT_DIR

if __name__ == "__main__":
    import db as dbm
    d = dbm.connect()
    dbm.ensure_schema(d)
    if len(sys.argv) > 2 and sys.argv[2] == "files":     # 아티팩트용: 큰 데이터는 static/ 아래 별도 파일
        Path(sys.argv[1]).write_text(build(d, inline=False, base="static/"), encoding="utf-8")
    else:
        Path(sys.argv[1]).write_text(build(d, inline=True), encoding="utf-8")
    print("written", Path(sys.argv[1]).stat().st_size)
