"""봉우리 주변 고해상도 지형 조각 만들기 (NASA SRTM 1초 ≈ 30m 격자)
섬 전체 지형은 약 100m 격자라 오름 모양이 뭉개지므로, 봉우리를 고르면 이 조각으로 바꿔 그린다.
출력: static/terrain/patches.bin (봉우리마다 N×N 바이트), static/terrain/patches.json (순서, 최저, 간격)
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
HGT = sys.argv[1]
N = 81            # 81 × 81 격자
SPAN = 2400       # 한 변 2.4km → 격자 간격 30m

dem = np.fromfile(HGT, '>i2').reshape(3601, 3601).astype(np.float32)
dem[dem < -50] = 0


def sample(lat, lon):
    """북→남, 서→동 순서의 N×N 고도"""
    r0, c0 = (34 - lat) * 3600, (lon - 126) * 3600
    hr, hc = SPAN / 2 / 30.87, SPAN / 2 / (30.87 * np.cos(np.radians(lat)))
    R, C = np.meshgrid(np.linspace(r0 - hr, r0 + hr, N), np.linspace(c0 - hc, c0 + hc, N), indexing='ij')
    r1, c1 = np.floor(R).astype(int), np.floor(C).astype(int)
    fr, fc = R - r1, C - c1
    v = lambda a, b: dem[np.clip(a, 0, 3600), np.clip(b, 0, 3600)]
    return (v(r1, c1) * (1 - fr) * (1 - fc) + v(r1 + 1, c1) * fr * (1 - fc)
            + v(r1, c1 + 1) * (1 - fr) * fc + v(r1 + 1, c1 + 1) * fr * fc)


rows = list(csv.DictReader(open(ROOT / 'data' / 'peaks.csv', encoding='utf-8')))
index, blob = {}, bytearray()
for r in rows:
    if r['name'] == '한라산':          # 산 전체가 20km 라 섬 지형(100m 격자)으로 충분
        continue
    lat, lon = float(r['lat']), float(r['lon'])
    z = sample(lat, lon)
    lo, hi = float(z.min()), float(z.max())
    step = max(0.25, (hi - lo) / 255)
    q = np.clip(np.round((z - lo) / step), 0, 255).astype(np.uint8)
    index[r['kakao_id']] = [len(blob) // (N * N), round(lo, 2), round(step, 4), lat, lon]
    blob += q.tobytes()
out = ROOT / 'static' / 'terrain'
(out / 'patches.bin').write_bytes(bytes(blob))
(out / 'patches.json').write_text(json.dumps({'n': N, 'span': SPAN, 'peaks': index}), encoding='utf-8')
print(len(index), 'patches', len(blob), 'bytes')
