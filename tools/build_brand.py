"""파비콘(16, 32, 180px)과 OG 이미지(1200x630): 검은 바탕 + 연두색 산 마크
OG 배경에는 실제 제주 지형(SRTM) 등고선을 옅게 깐다."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
S = ROOT / "static"
INK, LIME = (17, 19, 18), (201, 242, 61)
MOUNT = [(2, 19), (9, 8), (13, 14), (16, 10), (22, 19)]      # 24x24 기준 산 모양 (화면 로고와 같음)


def mark(size, pad=0.0, radius=0.3):
    """둥근 검은 네모 + 연두색 산. 크게 그린 뒤 줄여서 가장자리를 부드럽게"""
    k = 8
    big = size * k
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, big - 1, big - 1], radius=int(big * radius), fill=INK + (255,))
    inner = big * (1 - 2 * pad)
    off = big * pad
    d.polygon([(off + x / 24 * inner, off + y / 24 * inner) for x, y in MOUNT], fill=LIME + (255,))
    return im.resize((size, size), Image.LANCZOS)


def favicons():
    mark(16, pad=0.02, radius=0.22).save(S / "favicon-16.png")
    mark(32, pad=0.04, radius=0.25).save(S / "favicon-32.png")
    mark(180, pad=0.12, radius=0.22).convert("RGB").save(S / "apple-touch-icon.png")


def og():
    """실제 제주 등고선(높을수록 연두색)만 가운데에 크게"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    meta = json.loads((S / "terrain" / "meta.json").read_text())
    gw, gh = meta["grid"]
    h = np.fromfile(S / "terrain" / "height.bin", "<u2").reshape(gh, gw).astype(float)
    W, H = 1200, 630
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    fig.patch.set_facecolor("#111312")
    ax = fig.add_axes([0.04, 0.04, 0.92, 0.92])
    ax.set_facecolor("#111312")
    lon0, lat0, lon1, lat1 = meta["bbox"]
    k = np.cos(np.radians(33.4))                  # 경도 1도는 위도 1도보다 짧다 → 가로를 줄여 실제 모양으로
    xs = np.linspace(lon0, lon1, gw) * k
    ys = np.linspace(lat1, lat0, gh)
    cmap = LinearSegmentedColormap.from_list("oreum", ["#3B4A3F", "#6F8A55", "#C9F23D"])
    ax.contour(xs, ys, h, levels=np.arange(100, 2000, 100), cmap=cmap, vmin=100, vmax=1900, linewidths=1.1)
    ax.contour(xs, ys, h, levels=[2], colors="#7C8C7E", linewidths=1.6)       # 해안선
    ax.set_aspect("equal")
    ax.axis("off")
    tmp = ROOT / "og_tmp.png"
    fig.savefig(tmp, dpi=100, facecolor=fig.get_facecolor())
    plt.close(fig)
    out = Image.open(tmp).convert("RGBA").resize((W, H))
    tmp.unlink()
    out.convert("RGB").save(S / "og-image.png", optimize=True)


if __name__ == "__main__":
    favicons()
    og()
    print("ok")
