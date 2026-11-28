"""카카오 목록 + SRTM 계산값을 합쳐 data/peaks.csv, data/peak_profiles.json 생성"""
import sys, csv, json
import numpy as np
HGT = sys.argv[1]
ROOT = str(__import__('pathlib').Path(__file__).resolve().parent.parent) + '/'
dem = np.fromfile(HGT, '>i2').reshape(3601, 3601).astype(np.float32)
kk = {}
for l in open(ROOT + 'data/peaks_kakao.txt', encoding='utf-8'):
    if l.startswith('#') or not l.strip(): continue
    kid, name, kind, lat, lon, city, dong, addr = l.rstrip('\n').split('|')
    kk[kid] = dict(name=name, kind=kind, city=city, region=dong.split(' ')[0], addr=addr)
rows, prof = [], {}
for l in open(ROOT + 'data/peaks_dem.txt', encoding='utf-8'):
    kid, name, top, prom, lat, lon = l.strip().split('|')
    k = kk[kid]; lat, lon = float(lat), float(lon)
    rows.append([kid, name, k['kind'], k['city'], k['region'], lat, lon, int(top), int(prom), k['addr']])
    span = 16000 if name == '한라산' else 2400
    xs = np.linspace(-span / 2, span / 2, 49)
    r = (34 - lat) * 3600
    cs = (lon - 126) * 3600 + xs / 25.7
    vals = [float(dem[int(round(r)), int(round(c))]) for c in cs]
    prof[kid] = {"span": span, "z": [max(0, round(v)) for v in vals]}
with open(ROOT + 'data/peaks.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['kakao_id', 'name', 'kind', 'city', 'region', 'lat', 'lon', 'elevation_m', 'prominence_m', 'address'])
    w.writerows(rows)
json.dump(prof, open(ROOT + 'data/peak_profiles.json', 'w'), separators=(',', ':'))
print(len(rows), 'peaks'); print(sorted({r[4] for r in rows}))
