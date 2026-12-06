# 가구·객석·문 기호를 치수 기준대로 그려 "수정 계획"(plan.json)으로 만든다. 도면은 안 바꿈.
# 쓰는 법:  python furn.py <spec.json> -o <plan.json> [--config 설정.json]      /   python furn.py --list
# spec.json = {"items": [ {"kind": "table_round", "at": [x, y], "rot": 0, "d": 1200, "seats": 4}, ... ]}
#   at = 모형 공간 좌표(mm), rot = 반시계 각도(도). 의자는 +y 쪽을 보고 앉는다(rot 0 기준).
#   "layer" 를 주면 그 도면층, 안 주면 설정의 기본 가구 도면층. 치수를 안 주면 아래 기본값(references/drafting.md 표).
# 그린 뒤: preview.py 로 그림 확인 -> clearance.py 로 통로 폭 확인 -> apply_copy.py -> plot.py
import sys, os, json, math, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import cfg

def R(w, d, cx=0.0, cy=0.0):
    return dict(t='PL', closed=True, pts=[[cx - w / 2, cy - d / 2], [cx + w / 2, cy - d / 2], [cx + w / 2, cy + d / 2], [cx - w / 2, cy + d / 2]])
def LN(a, b): return dict(t='PL', pts=[list(a), list(b)])
def EL(rx, ry, cx=0.0, cy=0.0, n=24, a0=0, a1=360, closed=True):
    k = n if closed else n + 1
    return dict(t='PL', closed=closed, pts=[[cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))] for i in range(k)])

def xf(a, at, rot):
    """추가 개체 하나를 rot 만큼 돌리고 at 으로 옮긴다."""
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    P = lambda p: [round(at[0] + p[0] * c - p[1] * s, 3), round(at[1] + p[0] * s + p[1] * c, 3)]
    b = dict(a)
    if 'pts' in b: b['pts'] = [P(p) for p in b['pts']]
    if 'c' in b: b['c'] = P(b['c'])
    if 'p' in b: b['p'] = P(b['p']); b['rot'] = b.get('rot', 0) + rot
    if b.get('t') == 'ARC': b['a0'] += rot; b['a1'] += rot
    return b
def place(parts, at, rot): return [xf(a, at, rot) for a in parts]

# ---- 기호 (자기 좌표: 중심이 원점, 정면 = +y) ----
def chair(w=450, d=450, **k):
    return [R(w, d), LN((-w / 2, -d / 2 + 60), (w / 2, -d / 2 + 60))]
def table_round(d=1200, seats=4, gap=50, chair_w=450, **k):
    out = [dict(t='CIRCLE', c=[0, 0], r=d / 2)]; rr = d / 2 + gap + chair_w / 2
    for i in range(seats):
        th = 90 + 360 * i / seats
        out += place(chair(chair_w, chair_w), (rr * math.cos(math.radians(th)), rr * math.sin(math.radians(th))), th + 90)
    return out
def table_rect(w=1200, d=750, side=2, ends=False, gap=50, chair_w=450, **k):
    out = [R(w, d)]; yy = d / 2 + gap + chair_w / 2
    for i in range(side):
        x = -w / 2 + w * (i + 0.5) / side
        out += place(chair(chair_w, chair_w), (x, -yy), 0) + place(chair(chair_w, chair_w), (x, yy), 180)
    if ends:
        xx = w / 2 + gap + chair_w / 2
        out += place(chair(chair_w, chair_w), (-xx, 0), -90) + place(chair(chair_w, chair_w), (xx, 0), 90)
    return out
def sofa(seats=3, seat_w=600, d=850, arm=150, back=200, **k):
    W = seats * seat_w + 2 * arm; y0 = -d / 2 + back
    out = [R(W, d), LN((-W / 2, y0), (W / 2, y0)), LN((-W / 2 + arm, y0), (-W / 2 + arm, d / 2)), LN((W / 2 - arm, y0), (W / 2 - arm, d / 2))]
    for i in range(1, seats): out.append(LN((-W / 2 + arm + i * seat_w, y0), (-W / 2 + arm + i * seat_w, d / 2)))
    return out
def armchair(w=800, d=800, **k): return sofa(1, w - 250, d, 125, 180)
def bench(w=1500, d=450, **k): return [R(w, d)]
def bed(w=1500, l=2000, **k):
    n = 2 if w >= 1350 else 1; pw = min(600, w / n - 100)
    out = [R(w, l), LN((-w / 2, -l / 2 + 650), (w / 2, -l / 2 + 650))]
    for i in range(n): out.append(R(pw, 350, -w / 2 + w * (i + 0.5) / n, -l / 2 + 300))
    return out
def desk(w=1400, d=700, with_chair=True, gap=50, **k):
    return [R(w, d)] + (place(chair(), (0, -(d / 2 + gap + 225)), 0) if with_chair else [])
def counter(w=2400, d=600, **k): return [R(w, d)]
def shelf(w=900, d=400, **k): return [R(w, d), LN((-w / 2, -d / 2), (w / 2, d / 2))]
def toilet(**k):
    return [R(450, 200, 0, -250), EL(190, 250, 0, 100)]
def basin(w=500, d=450, **k):
    return [R(w, d), EL(w / 2 - 70, d / 2 - 90, 0, 20), dict(t='CIRCLE', c=[0, -d / 2 + 60], r=20)]
def urinal(w=400, d=350, **k):
    return [R(w, 100, 0, -d / 2 + 50), EL(w / 2 - 40, d - 100, 0, -d / 2 + 100, n=12, a0=0, a1=180, closed=False)]
def plant(d=500, **k): return [dict(t='CIRCLE', c=[0, 0], r=d / 2), dict(t='CIRCLE', c=[0, 0], r=d / 6)]
def wheelchair(w=900, d=1300, **k):
    return [R(w, d), LN((-w / 2, -d / 2), (w / 2, d / 2)), LN((-w / 2, d / 2), (w / 2, -d / 2))]
def seat_row(n=10, pitch=550, d=500, **k):
    out = []
    for i in range(n): out += place(chair(pitch - 50, d), (-(n - 1) * pitch / 2 + i * pitch, 0), 0)
    return out
def seat_arc(n=10, r=10000, a0=60.0, pitch=550, d=500, **k):
    """원호 객석: 원점(at) = 호의 중심(무대 쪽), r = 좌석 중심 반지름, a0 = 첫 좌석 각도, 좌석은 중심을 본다."""
    out = []; da = math.degrees(pitch / r)
    for i in range(n):
        th = a0 + i * da
        out += place(chair(pitch - 50, d), (r * math.cos(math.radians(th)), r * math.sin(math.radians(th))), th + 90)
    return out
def door(w=900, hinge='L', **k):
    """원점 = 경첩, 벽은 x 축, 문은 +y 쪽으로 열린다. hinge L = 문틀이 +x 쪽, R = -x 쪽."""
    s = 1 if hinge == 'L' else -1
    return [dict(LN((0, 0), (0, w)), role='door'),
            dict(t='ARC', c=[0, 0], r=w, a0=0 if s > 0 else 90, a1=90 if s > 0 else 180, role='door_swing')]

KINDS = dict(chair=chair, table_round=table_round, table_rect=table_rect, sofa=sofa, armchair=armchair, bench=bench, bed=bed, desk=desk,
             counter=counter, shelf=shelf, toilet=toilet, basin=basin, urinal=urinal, plant=plant, wheelchair=wheelchair,
             seat_row=seat_row, seat_arc=seat_arc, door=door)
ROLE = dict(seat_row='seat', seat_arc='seat', wheelchair='seat')

def hull(parts):
    from shapely.geometry import MultiPoint, Point
    pts = []
    for a in parts:
        if 'pts' in a: pts += a['pts']
        elif a.get('t') in ('CIRCLE', 'ARC'): pts += list(Point(a['c']).buffer(a['r'], 8).exterior.coords)
    h = MultiPoint(pts).convex_hull
    return [[round(x, 1), round(y, 1)] for x, y in (h.exterior.coords if h.geom_type == 'Polygon' else h.coords)]

def build(spec, C):
    items = spec['items'] if isinstance(spec, dict) else spec
    LY = C['layers']; plan = dict(note='가구 넣기', dels=[], adds=[], joins=[], layers=[], items=[]); used = set()
    for it in items:
        k = it['kind']
        if k not in KINDS: raise SystemExit(f'모르는 가구: {k} (python furn.py --list)')
        parts = place(KINDS[k](**{a: b for a, b in it.items() if a not in ('kind', 'at', 'rot', 'layer')}), it.get('at', (0, 0)), it.get('rot', 0))
        for a in parts:
            role = a.pop('role', None) or ROLE.get(k, 'furniture')
            a['L'] = it.get('layer') or LY[role]; used.add(a['L']); plan['adds'].append(a)
        plan['items'].append(dict(kind=k, at=it.get('at', (0, 0)), foot=hull(parts)))
    plan['layers'] = [dict(name=n, color=C['new_layer_colors'].get(n, 7)) for n in sorted(used)]
    return plan

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(); ap.add_argument('spec', nargs='?'); ap.add_argument('-o', default='plan_furn.json'); ap.add_argument('--config'); ap.add_argument('--list', action='store_true')
    a = ap.parse_args()
    if a.list or not a.spec:
        import inspect
        for k, fn in KINDS.items(): print(f'  {k:12s} {inspect.signature(fn)}  {(fn.__doc__ or "").strip()}')
        sys.exit(0)
    plan = build(json.load(open(a.spec, encoding='utf-8')), cfg(a.config))
    json.dump(plan, open(a.o, 'w', encoding='utf-8'), ensure_ascii=False)
    print('계획:', a.o, '| 가구', len(plan['items']), '개 · 선', len(plan['adds']), '개 · 도면층', [l['name'] for l in plan['layers']])
