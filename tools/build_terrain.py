"""제주 3D 지형 자료 만들기 (한 번만 실행)
입력: NASA SRTM 1초 고도 타일 n33e126.hgt (공공 데이터), 통계청 제주 경계 GeoJSON
출력: static/terrain/height.bin (uint16 고도 격자), static/terrain/texture.png (음영 기복 색 지도), meta.json
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image
from matplotlib.path import Path as MPath

HGT, GEO, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
OUT.mkdir(parents=True, exist_ok=True)
LON0, LON1, LAT0, LAT1 = 126.14, 126.98, 33.18, 33.58

dem = np.fromfile(HGT, '>i2').reshape(3601, 3601).astype(np.float32)
c0, c1 = round((LON0 - 126) * 3600), round((LON1 - 126) * 3600)
r0, r1 = round((34 - LAT1) * 3600), round((34 - LAT0) * 3600)
dem = dem[r0:r1 + 1, c0:c1 + 1]
dem[dem < -100] = 0

# 바다 마스크 (제주 경계 폴리곤 안쪽만 육지)
prov = [f for f in json.load(open(GEO))['features'] if f['properties']['code'] == '39'][0]
g = prov['geometry']
rings = [p[0] for p in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']])]
rings = [r for r in rings if min(c[1] for c in r) < 33.62]          # 추자도 제외

def land_mask(h, w):
    lon = np.linspace(LON0, LON1, w); lat = np.linspace(LAT1, LAT0, h)
    X, Y = np.meshgrid(lon, lat); pts = np.c_[X.ravel(), Y.ravel()]
    m = np.zeros(len(pts), bool)
    for r in rings:
        m |= MPath(np.array(r)).contains_points(pts)
    return m.reshape(h, w)

# --- 텍스처 (2배 축소, 음영 기복 + 고도 색)
T = dem[::2, ::2]
h, w = T.shape
mask = land_mask(h, w)
gy, gx = np.gradient(T, 60.0)                      # 약 60m 간격
def hill(az_deg, alt_deg, z=3.0):
    az, alt = np.radians(az_deg), np.radians(alt_deg)
    slope = np.arctan(np.hypot(gx, gy) * z); aspect = np.arctan2(-gx, gy)
    return np.clip(np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect), 0, 1)
shade = 0.55 * hill(315, 35) + 0.25 * hill(15, 45) + 0.20 * hill(255, 45)   # 여러 방향 음영
stops = [(0, (214, 222, 186)), (100, (190, 206, 150)), (300, (150, 182, 112)), (600, (104, 148, 86)),
         (1000, (70, 112, 66)), (1350, (92, 104, 76)), (1650, (140, 128, 104)), (1950, (226, 220, 206))]
e = np.clip(T, 0, 1950)
rgb = np.zeros((h, w, 3), np.float32)
for i in range(3):
    rgb[..., i] = np.interp(e, [s[0] for s in stops], [s[1][i] for s in stops])
rgb *= (0.35 + 0.95 * shade)[..., None]
# 등고선: 50m 마다 가는 선, 250m 마다 굵은 선
def contour(step, width):
    f = np.mod(T, step); d = np.minimum(f, step - f)
    g = np.hypot(gx, gy) * 60 + 1e-3                   # 한 픽셀당 고도 변화
    return np.clip(1 - d / (g * width), 0, 1) * (T > 5)
c1, c2 = contour(50, 0.6), contour(250, 1.1)
rgb = rgb * (1 - 0.18 * c1[..., None]) * (1 - 0.35 * c2[..., None])
rgb = np.clip(rgb, 0, 255).astype(np.uint8)
alpha = (mask * 255).astype(np.uint8)
Image.fromarray(np.dstack([rgb, alpha]), 'RGBA').save(OUT / 'texture.png', optimize=True)

# --- 높이 격자 (4배 축소 ≈ 120m 간격)
Hh = dem[::4, ::4].copy()
mh = land_mask(*Hh.shape)
Hh[~mh] = 0
Hh = np.clip(Hh, 0, 65535).astype('<u2')
Hh.tofile(OUT / 'height.bin')
json.dump({"bbox": [LON0, LAT0, LON1, LAT1], "grid": [Hh.shape[1], Hh.shape[0]],
           "max": float(dem.max()), "texture": [w, h],
           "source": "NASA SRTM 1 arc-second (public domain), 경계: 통계청 SGIS (공공누리 제1유형)"},
          open(OUT / 'meta.json', 'w'), ensure_ascii=False)
print("texture", w, h, (OUT / 'texture.png').stat().st_size, "grid", Hh.shape, "max", dem.max())
