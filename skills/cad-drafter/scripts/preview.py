# 수정 계획(plan.json)을 도면 위에 겹쳐 그림으로 보여 준다(적용 전 확인용). 도면은 안 바꿈.
# 쓰는 법:  python preview.py <plan.json> <작업 폴더>/cur.dxf [-o preview.png] [--max 6]
#   회색 = 지금 도면, 빨강 = 지울 것, 파랑 = 새로 넣을 것. 바뀌는 곳이 몰린 창을 시트마다 골라 그린다.
import sys, os, json, math, argparse, collections
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import load, sheet_of
from shapely.geometry import box
from shapely.strtree import STRtree

def add_xy(a):
    t = a.get('t', 'PL')
    if t in ('PL', 'SOLID'):
        p = a['pts'] + ([a['pts'][0]] if (a.get('closed') or t == 'SOLID') else [])
        return [q[0] for q in p], [q[1] for q in p]
    if t in ('CIRCLE', 'ARC'):
        a0, a1 = (0, 360) if t == 'CIRCLE' else (a['a0'], a['a1'] if a['a1'] > a['a0'] else a['a1'] + 360)
        th = np.radians(np.linspace(a0, a1, 40)); return list(a['c'][0] + a['r'] * np.cos(th)), list(a['c'][1] + a['r'] * np.sin(th))
    if t == 'TEXT': return [a['p'][0]], [a['p'][1]]
    return [], []

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(); ap.add_argument('plan'); ap.add_argument('dxf'); ap.add_argument('-o'); ap.add_argument('--max', type=int, default=6)
    a = ap.parse_args()
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    plt.rcParams['font.family'] = 'Malgun Gothic'
    plan = json.load(open(a.plan, encoding='utf-8')); G = load(a.dxf); E = G['ents']; byh = {e['h']: i for i, e in enumerate(E)}
    dels = [byh[d['h']] for d in plan.get('dels', []) if d['h'] in byh]
    for j in plan.get('joins', []): dels += [byh[h] for h in j['handles'] if h in byh]
    pts = collections.defaultdict(list)       # 시트 -> 바뀌는 점
    for i in dels:
        c = E[i]['g'].centroid; pts[(E[i]['sh'], E[i]['s'])].append((c.x, c.y))
    for ad in plan.get('adds', []):
        x, y = add_xy(ad)
        if x:
            sh, s = sheet_of(G['sheets'], x[0], y[0]); pts[(sh, s or 100)].append((float(np.mean(x)), float(np.mean(y))))
    if not pts: raise SystemExit('계획에 그릴 것이 없습니다')
    jobs = sorted(pts.items(), key=lambda kv: -len(kv[1]))[:a.max]
    T = STRtree([e['g'] for e in E]); S = set(dels)
    cols = 2 if len(jobs) > 1 else 1; rows = (len(jobs) + cols - 1) // cols
    fig, axs = plt.subplots(rows, cols, figsize=(9 * cols, 7 * rows), dpi=90, squeeze=False)
    for ax in axs.flat: ax.axis('off')
    for ax, ((sh, s), P) in zip(axs.flat, jobs):
        P = np.array(P); x0, y0 = P.min(axis=0); x1, y1 = P.max(axis=0); W = max(x1 - x0, 40 * s) ; H = max(y1 - y0, 28 * s)
        if W > 60 * s or H > 42 * s:        # 넓게 퍼져 있으면 가장 몰린 종이 50 mm 창
            Wd = 25 * s; samp = P[:: max(1, len(P) // 300)]
            cnt = [int(np.sum((abs(P[:, 0] - x) < Wd) & (abs(P[:, 1] - y) < Wd * 0.7))) for x, y in samp]
            cx, cy = samp[int(np.argmax(cnt))]; W, H = 2 * Wd, 1.4 * Wd
        else:
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; W *= 1.25; H *= 1.25
        B = box(cx - W / 2, cy - H / 2, cx + W / 2, cy + H / 2)
        for j in T.query(B):
            j = int(j); ax.plot(*E[j]['g'].xy, color='red' if j in S else '0.45', lw=1.8 if j in S else 0.5, zorder=3 if j in S else 1)
        for ad in plan.get('adds', []):
            x, y = add_xy(ad)
            if not x or not B.intersects(box(min(x), min(y), max(x) + 1, max(y) + 1)): continue
            if ad.get('t') == 'TEXT': ax.text(x[0], y[0], ad['s'], color='#0050d0', ha='center', va='center', fontsize=9, zorder=5)
            elif ad.get('t') == 'SOLID': ax.fill(x, y, color='#0050d0', zorder=4)
            else: ax.plot(x, y, color='#0050d0', lw=1.3, zorder=4)
        ax.set_xlim(cx - W / 2, cx + W / 2); ax.set_ylim(cy - H / 2, cy + H / 2); ax.set_aspect('equal'); ax.axis('on'); ax.set_xticks([]); ax.set_yticks([])
        ax.set_title(f'{sh} · 바뀌는 곳 {len(P)}개 · 창 폭 {W / 1000:.1f} m (빨강 지움 / 파랑 넣음)', fontsize=10)
    out = a.o or os.path.splitext(a.plan)[0] + '_preview.png'
    fig.savefig(out, bbox_inches='tight'); print('그림:', out)
