"""봉우리별 3D 입체 이미지(세로 2.5배 강조, 지도와 동일)(투명 PNG) 렌더링: SRTM 고도 패치와 three.js(헤드리스) 사용
출력: static/peaks/<kakao_id>.png, data/peak_renders.json (정상 픽셀 위치, 평균 경사)"""
import sys, json, base64, io, asyncio, csv, math
import numpy as np
from PIL import Image, ImageFilter
from playwright.async_api import async_playwright

HGT, THREE = sys.argv[1], sys.argv[2]
OUT = str(__import__('pathlib').Path(__file__).resolve().parent.parent) + '/'
ONLY = sys.argv[3].split(',') if len(sys.argv) > 3 else None
dem = np.fromfile(HGT, '>i2').reshape(3601, 3601).astype(np.float32)
dem[dem < -50] = 0
N = 121                                   # 격자 크기
W, H = 520, 330                           # 이미지 크기

def patch(lat, lon, span):
    r0, c0 = (34 - lat) * 3600, (lon - 126) * 3600
    half_r, half_c = span / 2 / 30.8, span / 2 / 25.7
    rs = np.linspace(r0 - half_r, r0 + half_r, N); cs = np.linspace(c0 - half_c, c0 + half_c, N)
    R, C = np.meshgrid(rs, cs, indexing='ij')
    r1, c1 = np.floor(R).astype(int), np.floor(C).astype(int); fr, fc = R - r1, C - c1
    v = lambda a, b: dem[np.clip(a, 0, 3600), np.clip(b, 0, 3600)]
    return (v(r1, c1) * (1 - fr) * (1 - fc) + v(r1 + 1, c1) * fr * (1 - fc) + v(r1, c1 + 1) * (1 - fr) * fc + v(r1 + 1, c1 + 1) * fr * fc)

def texture(z, span):
    big = np.array(Image.fromarray(z).resize((384, 384), Image.BICUBIC))
    px = span / 384
    gy, gx = np.gradient(big, px)
    def hill(az, alt, k=1.0):
        az, alt = math.radians(az), math.radians(alt)
        sl = np.arctan(np.hypot(gx, gy) * k); asp = np.arctan2(-gx, gy)
        return np.clip(np.sin(alt) * np.cos(sl) + np.cos(alt) * np.sin(sl) * np.cos(az - asp), 0, 1)
    sh = .6 * hill(315, 38) + .25 * hill(30, 50) + .15 * hill(220, 50)
    rel = (big - big.min()) / max(1, big.max() - big.min())
    low, mid, high = np.array([168, 188, 118]), np.array([74, 112, 60]), np.array([44, 66, 40])
    col = np.where(rel[..., None] < .5, low + (mid - low) * (rel[..., None] / .5), mid + (high - mid) * ((rel[..., None] - .5) / .5))
    if big.max() > 1400:                   # 한라산 꼭대기 바위
        rock = np.clip((big - 1450) / 400, 0, 1)[..., None]
        col = col * (1 - rock) + np.array([150, 140, 120]) * rock
    noise = np.random.default_rng(7).normal(0, 9, big.shape)[..., None]
    rgb = np.clip(col * (.45 + .85 * sh[..., None]) + noise, 0, 255).astype(np.uint8)
    yy, xx = np.mgrid[-1:1:384j, -1:1:384j]; d = np.hypot(xx, yy)
    alpha = (np.clip((1 - d) / .22, 0, 1) * np.clip((big - 1) / 4, 0, 1) * 255).astype(np.uint8)   # 둥근 가장자리 + 바다 투명
    im = Image.fromarray(np.dstack([rgb, alpha]), 'RGBA')
    buf = io.BytesIO(); im.save(buf, 'PNG'); return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()

PAGE = """<html><body style="margin:0;background:transparent"><canvas id="c" width="%d" height="%d"></canvas>
<script>%s</script><script>
const cv=document.getElementById('c');
const R=new THREE.WebGLRenderer({canvas:cv,antialias:true,alpha:true,preserveDrawingBuffer:true});
R.setClearColor(0x000000,0); R.outputEncoding=THREE.sRGBEncoding;
window.draw=async (h,n,tex,vz)=>{
  const S=new THREE.Scene(); const g=new THREE.PlaneGeometry(10,10,n-1,n-1); g.rotateX(-Math.PI/2);
  const p=g.attributes.position; for(let i=0;i<p.count;i++){ const x=p.getX(i), z=p.getZ(i), d=Math.hypot(x,z)/5;
    const fall=d<.78?1:Math.max(0,1-(d-.78)/.22); p.setY(i,(h[i])*vz*fall);} g.computeVertexNormals();
  const t=await new Promise(r=>new THREE.TextureLoader().load(tex,r)); t.encoding=THREE.sRGBEncoding;
  const m=new THREE.Mesh(g,new THREE.MeshStandardMaterial({map:t,transparent:true,roughness:1,metalness:0}));
  S.add(m); S.add(new THREE.HemisphereLight(0xffffff,0x6b6f66,.95));
  const L=new THREE.DirectionalLight(0xffffff,.65); L.position.set(-4,6,3); S.add(L);
  const C=new THREE.PerspectiveCamera(26,cv.width/cv.height,.1,100);
  let top=0; for(let i=0;i<p.count;i++){ if(p.getY(i)>top){top=p.getY(i);} }
  const ti=Math.floor(n/2)*n+Math.floor(n/2);   // 가운데 = 이 봉우리 정상
  C.fov=22; C.updateProjectionMatrix(); C.position.set(0,top*.42+1.25,13.8); C.lookAt(0,top*.46,0); R.render(S,C);
  const v=new THREE.Vector3(p.getX(ti),p.getY(ti),p.getZ(ti)).project(C);
  const out={png:cv.toDataURL('image/png'),sx:(v.x+1)/2*cv.width,sy:(1-v.y)/2*cv.height};
  g.dispose(); t.dispose(); return out; };
</script></body></html>"""

async def main():
    rows = list(csv.DictReader(open(OUT + 'data/peaks.csv', encoding='utf-8')))
    if ONLY: rows = [r for r in rows if r['name'] in ONLY]
    meta = json.load(open(OUT + 'data/peak_renders.json')) if ONLY else {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
        pg = await b.new_page(viewport={'width': W, 'height': H})
        await pg.set_content(PAGE % (W, H, open(THREE).read()))
        for i, r in enumerate(rows):
            lat, lon, prom = float(r['lat']), float(r['lon']), int(r['prominence_m'])
            span = 14000 if r['name'] == '한라산' else (4200 if int(r['elevation_m']) > 1200 else max(700, min(2800, prom * 8)))
            z = patch(lat, lon, span)
            base = float(np.percentile(z, 8))
            rel = np.clip(z - base, 0, None)
            relmax = max(1.0, float(rel.max()))
            vz = 2.5 * 10 / span                                 # 지도와 같은 2.5배 높이 강조
            res = await pg.evaluate("([h,n,t,v])=>window.draw(h,n,t,v)", [rel.flatten().round(1).tolist(), N, texture(z.astype(np.float32), span), vz])
            Image.open(io.BytesIO(base64.b64decode(res['png'].split(',')[1]))).save(OUT + f"static/peaks/{r['kakao_id']}.png", optimize=True)
            # 평균 경사: 정상에서 동서 단면으로 base 까지
            c = N // 2; top = float(z[c - 2:c + 3, c - 2:c + 3].max())
            dist = span / 2
            slope = round((top - base) / dist * 100)
            meta[r['kakao_id']] = {"sx": round(res['sx']), "sy": round(res['sy']), "slope": int(slope), "span": span}
            if i % 25 == 0: print(i, r['name'], meta[r['kakao_id']], flush=True)
        await b.close()
    json.dump(meta, open(OUT + 'data/peak_renders.json', 'w'), ensure_ascii=False)
asyncio.run(main())
