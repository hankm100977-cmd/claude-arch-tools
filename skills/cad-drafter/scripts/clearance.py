# 가구를 넣기 전에 통로 폭을 잰다: 가구끼리, 가구와 벽·난간 사이. 도면은 안 바꿈.
# 쓰는 법:  python clearance.py <plan.json(furn.py 결과)> <작업 폴더>/cur.dxf [--min 900] [--config 설정.json]
#   - 겹침: 가구끼리 겹치거나 벽 선이 가구를 가로지름  -> 반드시 고칠 것
#   - 좁음: 틈이 50 mm 보다 크고 --min 보다 작음        -> 지나다닐 수 없는 어중간한 틈(붙이거나 벌릴 것)
#   50 mm 이하는 "벽에 붙인 것"으로 본다. 기준 폭은 references/drafting.md 표(주 통로 1,200 · 보조 900 · 휠체어 회전 1,500).
import sys, os, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import load, cfg, match
from shapely.geometry import Polygon
from shapely.strtree import STRtree

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(); ap.add_argument('plan'); ap.add_argument('dxf'); ap.add_argument('--min', type=float, default=900); ap.add_argument('--config')
    a = ap.parse_args(); C = cfg(a.config)
    items = json.load(open(a.plan, encoding='utf-8')).get('items', [])
    if not items: raise SystemExit('계획에 가구 목록(items)이 없습니다 (furn.py 로 만든 계획이어야 함)')
    P = [Polygon(it['foot']).buffer(0) for it in items]
    G = load(a.dxf); W = [e for e in G['ents'] if match(e['L'], C['wall_layers'])]; T = STRtree([e['g'] for e in W])
    bad = narrow = 0
    for i, p in enumerate(P):
        name = f'{i + 1}. {items[i]["kind"]} ({items[i]["at"][0]:.0f}, {items[i]["at"][1]:.0f})'
        for j in range(i + 1, len(P)):
            d = p.distance(P[j])
            if d == 0 and p.intersection(P[j]).area > 100: print(f'겹침  {name}  ×  {j + 1}. {items[j]["kind"]}'); bad += 1
            elif 50 < d < a.min: print(f'좁음  {name}  ↔  {j + 1}. {items[j]["kind"]}: 틈 {d:.0f}'); narrow += 1
        seen = {}
        for k in T.query(p.buffer(a.min)):
            e = W[int(k)]; d = p.distance(e['g'])
            if d == 0 and e['g'].intersection(p.buffer(-30)).length > 50: seen[e['L']] = min(seen.get(e['L'], 0), -1)
            elif 50 < d < a.min: seen[e['L']] = min(seen.get(e['L'], 1e9), d) if seen.get(e['L'], 1) > 0 else seen[e['L']]
        for L, d in seen.items():
            if d < 0: print(f'겹침  {name}  ×  벽 [{L}]'); bad += 1
            else: print(f'좁음  {name}  ↔  [{L}]: 틈 {d:.0f}'); narrow += 1
    print(f'가구 {len(P)}개 · 겹침 {bad} · 좁은 틈 {narrow} (기준 {a.min:.0f} mm)')
