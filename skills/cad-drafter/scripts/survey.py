# 털선 찾기(찾기만, 도면은 안 바꿈). 시트마다 종류별 개수를 세고 그림으로 보여 준다.
# 쓰는 법:  python survey.py <작업 폴더>/cur.dxf [--config 설정.json] [--only 종류,종류] [--sheet "*7층*"]
#   -> <작업 폴더>/survey.json (종류별 [핸들, 종류, 도면층, 시트]), survey.png (종류별 가장 몰린 곳, 빨강 = 후보)
# 종류
#   zero   길이 0 근처 : 종이 0.05 mm 미만(출력하면 점)
#   stub   외톨이 토막 : 종이 0.6 mm 미만이고 양 끝이 다른 선에 안 닿음
#   dash   끊긴 조각   : 종이 2 mm 미만 조각이 같은 도면층·같은 방향으로 3개 이상 늘어섬(합치기 후보, 지우기 아님)
#   dup    겹선        : 길이 90% 이상이 6 mm 안의 다른 선에 덮임(같은 자리를 다시 그린 것)
#   hidden 해치 밑     : 불투명 해치 안쪽에 통째로 들어가 출력에 안 나오는 선
import sys, os, json, math, collections, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import load, cfg, match
from shapely.geometry import Point, box
from shapely.strtree import STRtree

NAMES = dict(zero='길이 0 근처', stub='외톨이 토막', dash='끊긴 조각', dup='겹선', hidden='해치 밑')
OPEN = ('LINE', 'LWPOLYLINE', 'ARC', 'POLYLINE', 'SPLINE')

def find_pairs(S, OFF, ANG):
    """가까이 나란한 선분 쌍 찾기: {(i, j): 겹친 길이}. (12-03 secpairs.py)"""
    n = len(S); d = S[:, 2:4] - S[:, 0:2]; ln = np.hypot(d[:, 0], d[:, 1]); u = d / ln[:, None]
    ang = np.degrees(np.arctan2(u[:, 1], u[:, 0])) % 180
    C = 300; G = collections.defaultdict(list)
    for i in range(n):
        x0, x1 = sorted((S[i, 0], S[i, 2])); y0, y1 = sorted((S[i, 1], S[i, 3]))
        nx, ny = int(x1 // C) - int(x0 // C) + 1, int(y1 // C) - int(y0 // C) + 1
        if nx * ny > 400:      # 긴 사선: 선을 따라가며 지나는 칸만
            k = int(ln[i] // (C / 2)) + 2; seen = set()
            for t in np.linspace(0, 1, k):
                px, py = S[i, 0] + d[i, 0] * t, S[i, 1] + d[i, 1] * t
                for ox in (-1, 0, 1):
                    for oy in (-1, 0, 1): seen.add((int(px // C) + ox, int(py // C) + oy))
            for c in seen: G[c].append(i)
        else:
            for gx in range(int(x0 // C), int(x1 // C) + 1):
                for gy in range(int(y0 // C), int(y1 // C) + 1): G[(gx, gy)].append(i)
    out = {}
    for ids in G.values():
        if len(ids) < 2: continue
        ids = np.array(ids)
        for ii in range(len(ids) - 1):
            i = ids[ii]; js = ids[ii + 1:]
            da = np.abs(ang[js] - ang[i]); da = np.minimum(da, 180 - da); js = js[da <= ANG]
            if not len(js): continue
            p = S[js, 0:2] - S[i, 0:2]; q = S[js, 2:4] - S[i, 0:2]
            o = (np.abs(-u[i, 1] * p[:, 0] + u[i, 0] * p[:, 1]) + np.abs(-u[i, 1] * q[:, 0] + u[i, 0] * q[:, 1])) / 2
            k = o <= OFF; js = js[k]; p = p[k]; q = q[k]
            if not len(js): continue
            t1 = p @ u[i]; t2 = q @ u[i]
            ov = np.minimum(ln[i], np.maximum(t1, t2)) - np.maximum(0, np.minimum(t1, t2))
            for j, v in zip(js[ov > 0], ov[ov > 0]): out[(min(i, j), max(i, j))] = float(v)
    return ln, u, out

def run(dxf, C, only=None, sheet_pat=None):
    G = load(dxf); E = G['ents']; LAY = G['layers']
    W = {int(k): v for k, v in C['color_weight'].items()}; GREY = set(C['grey_colors'])
    def lay_on(L): return LAY.get(L, (7, '', True))[2]
    def cls(e): return ('grey' if e['color'] in GREY else 'black', LAY.get(e['L'], (7, 'Continuous'))[1].upper())
    def wt(e): return W.get(e['color'], 0.05)
    idx = [i for i, e in enumerate(E) if e['sh'] and lay_on(e['L']) and not match(e['L'], C['skip_layers'])
           and (not sheet_pat or match(e['sh'], [sheet_pat]))]
    want = lambda k: (not only) or k in only
    res = collections.defaultdict(list)
    T = STRtree([E[i]['g'] for i in idx])
    # zero / stub / dash  (12-03 survey.py)
    for a, i in enumerate(idx):
        e = E[i]
        if e['t'] not in OPEN or e['closed']: continue
        g, s = e['g'], e['s']; lp = g.length / s
        if lp < C['zero_paper']:
            if want('zero'): res['zero'].append(i)
            continue
        if want('stub') and lp < C['stub_paper']:
            tol = C['stub_touch_paper'] * s; free = True
            for p in (Point(g.coords[0]), Point(g.coords[-1])):
                if any(b != a and E[idx[b]]['g'].distance(p) < tol for b in T.query(p.buffer(tol))): free = False; break
            if free: res['stub'].append(i)
        if want('dash') and lp < C['dash_paper'] and len(g.coords) == 2:
            (ax, ay), (bx, by) = g.coords; u = ((bx - ax) / g.length, (by - ay) / g.length); nb = 0
            for b in T.query(g.buffer(C['dash_gap_paper'] * s)):
                h = E[idx[b]]
                if b == a or h['L'] != e['L']: continue
                hg = h['g']
                if len(hg.coords) != 2 or hg.length / s >= C['dash_paper'] or hg.length == 0 or hg.distance(g) < 1e-6: continue
                (cx, cy), (dx, dy) = hg.coords; w = ((dx - cx) / hg.length, (dy - cy) / hg.length)
                if abs(u[0] * w[1] - u[1] * w[0]) > 0.035: continue
                if abs((cx - ax) * u[1] - (cy - ay) * u[0]) > 0.1 * s: continue
                nb += 1
            if nb >= 2: res['dash'].append(i)
    # dup  (12-03 sweep2.py)
    if want('dup'):
        by = collections.defaultdict(list)
        for i in idx:
            if not match(E[i]['sh'], C['dup_skip_sheets']): by[E[i]['sh']].append(i)
        for sh, ids in by.items():
            rows = []
            for i in ids:
                c = list(E[i]['g'].coords)
                for a, b in zip(c, c[1:]):
                    if math.hypot(b[0] - a[0], b[1] - a[1]) >= 1: rows.append((i, a[0], a[1], b[0], b[1]))
            if len(rows) < 2: continue
            S = np.array([r[1:] for r in rows]); ln, u, P = find_pairs(S, C['dup_off'], C['dup_angle'])
            nb = collections.defaultdict(list)
            for (a, b) in P: nb[a].append(b); nb[b].append(a)
            segs = collections.defaultdict(list); elen = collections.Counter()
            for a, r in enumerate(rows): segs[r[0]].append(a); elen[r[0]] += ln[a]
            dropped = set()
            for i in sorted(segs, key=lambda i: elen[i]):          # 짧은 것부터
                e = E[i]
                if e['closed'] or e['t'] not in OPEN: continue       # 닫힌 선은 지우지 않음(덮는 쪽은 될 수 있음)
                cov = 0
                for a in segs[i]:
                    iv = []
                    for b in nb[a]:
                        j = rows[b][0]
                        if j == i or j in dropped: continue
                        f = E[j]
                        if not (f['L'] == e['L'] or (wt(f) >= wt(e) and cls(f) == cls(e))): continue
                        t1 = (S[b, 0:2] - S[a, 0:2]) @ u[a]; t2 = (S[b, 2:4] - S[a, 0:2]) @ u[a]
                        iv.append((max(0, min(t1, t2)), min(ln[a], max(t1, t2))))
                    cur = -1e9
                    for s0, e0 in sorted(x for x in iv if x[1] > x[0]):
                        if s0 > cur: cov += e0 - s0; cur = e0
                        elif e0 > cur: cov += e0 - cur; cur = e0
                if elen[i] > 0 and cov >= C['dup_cover'] * elen[i]: dropped.add(i)
            res['dup'] += sorted(dropped)
    # hidden  (12-03 hidden.py)
    if want('hidden'):
        frozen = set(G.get('vp_frozen', [])); seen = set(); iset = set(idx)
        allT = STRtree([e['g'] for e in E])
        for h in G['hatch']:
            if not h['solid'] or not match(h['L'], C['cover_hatch_layers']) or not lay_on(h['L']) or h['L'] in frozen: continue
            inner = h['g'].buffer(-C['hidden_inset'])
            if inner.is_empty: continue
            black = match(h['L'], C['blackfill_layers']) and h['color'] not in GREY
            for i in allT.query(inner, predicate='contains'):
                i = int(i); e = E[i]
                if i in seen or i not in iset: continue
                if e['rank'] < h['rank'] or (black and e['color'] not in GREY): seen.add(i)
        res['hidden'] += sorted(seen)
    return G, {k: v for k, v in res.items()}

def report(G, res):
    E = G['ents']
    for k in NAMES:
        ids = res.get(k, [])
        print(f'\n[{k} · {NAMES[k]}] {len(ids)}개')
        c = collections.Counter(E[i]['sh'] for i in ids)
        for sh, n in c.most_common():
            lc = collections.Counter(E[i]['L'] for i in ids if E[i]['sh'] == sh).most_common(3)
            print(f'   {sh:28s} {n:6d}  ' + ' · '.join(f'{l} {m}' for l, m in lc))

def picture(G, res, out, per=2):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    plt.rcParams['font.family'] = 'Malgun Gothic'
    E = G['ents']; T = STRtree([e['g'] for e in E])
    jobs = []
    for k in NAMES:
        ids = res.get(k, [])
        for sh, n in collections.Counter(E[i]['sh'] for i in ids).most_common(per): jobs.append((k, sh))
    if not jobs: return None
    cols = 2; rows = (len(jobs) + 1) // 2
    fig, axs = plt.subplots(rows, cols, figsize=(16, 6 * rows), dpi=80, squeeze=False)
    for ax in axs.flat: ax.axis('off')
    for ax, (k, sh) in zip(axs.flat, jobs):
        ids = [i for i in res[k] if E[i]['sh'] == sh]; s = E[ids[0]]['s']
        P = np.array([E[i]['g'].centroid.coords[0] for i in ids]); Wd = 25 * s      # 종이 50 mm 폭 창
        samp = P[:: max(1, len(P) // 400)]
        cnt = [int(np.sum((abs(P[:, 0] - x) < Wd) & (abs(P[:, 1] - y) < Wd * 0.7))) for x, y in samp]
        cx, cy = samp[int(np.argmax(cnt))]; B = box(cx - Wd, cy - Wd * 0.7, cx + Wd, cy + Wd * 0.7); S = set(ids)
        for j in T.query(B):
            j = int(j)
            if E[j]['sh'] != sh: continue
            ax.plot(*E[j]['g'].xy, color='red' if j in S else '0.4', lw=1.8 if j in S else 0.5, zorder=3 if j in S else 1)
        ax.set_xlim(cx - Wd, cx + Wd); ax.set_ylim(cy - Wd * 0.7, cy + Wd * 0.7); ax.set_aspect('equal'); ax.axis('on')
        ax.set_xticks([]); ax.set_yticks([])
        ax.set_title(f'{sh} · {NAMES[k]} (빨강: 이 창 {max(cnt)}개 / 시트 {len(ids)}개) · 종이 50 mm 폭', fontsize=10)
    fig.savefig(out, bbox_inches='tight'); plt.close(fig)
    return out

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(); ap.add_argument('dxf'); ap.add_argument('--config'); ap.add_argument('--only')
    ap.add_argument('--sheet'); ap.add_argument('--no-pic', action='store_true')
    a = ap.parse_args()
    C = cfg(a.config); work = os.path.dirname(os.path.abspath(a.dxf))
    G, res = run(a.dxf, C, set(a.only.split(',')) if a.only else None, a.sheet)
    E = G['ents']
    json.dump({k: [[E[i]['h'], E[i]['t'], E[i]['L'], E[i]['sh']] for i in v] for k, v in res.items()},
              open(os.path.join(work, 'survey.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    report(G, res)
    if not a.no_pic:
        p = picture(G, res, os.path.join(work, 'survey.png'))
        if p: print('\n그림:', p)
    print('목록:', os.path.join(work, 'survey.json'), '— 도면은 바꾸지 않았음')
