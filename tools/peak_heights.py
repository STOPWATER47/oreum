"""SRTM 고도 데이터로 오름 정상 높이 · 비고(주변보다 솟은 높이) 계산"""
import sys, math
import numpy as np
HGT, SRC = sys.argv[1], sys.argv[2]
dem = np.fromfile(HGT, '>i2').reshape(3601, 3601).astype(np.float32)
def rc(lat, lon): return (34 - lat) * 3600, (lon - 126) * 3600
out = []
for line in open(SRC, encoding='utf-8'):
    if line.startswith('#') or not line.strip(): continue
    kid, name, kind, lat, lon, *_ = line.rstrip('\n').split('|')
    lat, lon = float(lat), float(lon)
    r, c = rc(lat, lon)
    px_m = 30.8                                            # 1초 ≈ 30.8m (위도), 경도 ≈ 25.7m
    rad = 1500 if name == '한라산' else 330
    R = int(rad / 25.7) + 2
    rr, cc = np.mgrid[int(r) - R:int(r) + R + 1, int(c) - R:int(c) + R + 1]
    d = np.hypot((rr - r) * 30.8, (cc - c) * 25.7)
    win = dem[rr, cc]
    m = d <= rad
    k = np.argmax(np.where(m, win, -9999))
    top = float(win.flat[k]); tr, tc = rr.flat[k], cc.flat[k]
    # 기저: 정상에서 600~900m 고리의 15 백분위
    R2 = int(1000 / 25.7)
    rr2, cc2 = np.mgrid[tr - R2:tr + R2 + 1, tc - R2:tc + R2 + 1]
    d2 = np.hypot((rr2 - tr) * 30.8, (cc2 - tc) * 25.7)
    ring = dem[rr2, cc2][(d2 >= 600) & (d2 <= 900)]
    base = float(np.percentile(ring, 15))
    if name == '한라산': base = 0.0
    tlat, tlon = 34 - tr / 3600, 126 + tc / 3600
    out.append((kid, name, round(top), round(max(0, top - base)), round(tlat, 6), round(tlon, 6)))
for o in out: print('|'.join(map(str, o)))
