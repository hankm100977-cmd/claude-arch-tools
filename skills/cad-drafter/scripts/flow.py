# 동선 화살표·UP/DN·출입 표시를 그려 "수정 계획"(plan.json)으로 만든다. 도면은 안 바꿈.
# 쓰는 법:  python flow.py <spec.json> -o <plan.json> [--config 설정.json]
# spec.json = {"scale": 300, "items": [
#   {"kind": "path", "pts": [[x,y], ...], "arrow": "end", "dot": true, "round": 600, "label": "UP", "label_at": "start"},
#   {"kind": "entry", "at": [x, y], "rot": 90, "label": "주출입구"} ]}
#   scale = 그 시트의 축척 분모(1/300 이면 300). 크기는 종이 위 mm 로 정해 두고 scale 을 곱한다
#   (도면에 이미 있는 화살표와 같은 크기: 촉 길이 2.3 · 폭 2.0, 시작 점 반지름 0.53, 글자 1.8, 출입 삼각형 4.0 × 4.3).
#   path: arrow = end | both | none, dot = 시작점에 동그라미, round = 꺾이는 곳을 둥글게(모형 mm), label_at = start | mid | end
#   entry: rot = 삼각형이 가리키는 방향(도, 반시계. 90 = 위쪽), label = 옆에 붙일 글자
import sys, os, json, math, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import cfg

PAPER = dict(head_len=2.3, head_w=2.0, dot_r=0.53, text_h=1.8, entry_w=4.0, entry_h=4.3)

def fillet(pts, r, n=8):
    if r <= 0 or len(pts) < 3: return [list(p) for p in pts]
    out = [list(pts[0])]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        ux, uy = a[0] - b[0], a[1] - b[1]; vx, vy = c[0] - b[0], c[1] - b[1]
        lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
        if lu < 1e-6 or lv < 1e-6: continue
        ux, uy, vx, vy = ux / lu, uy / lu, vx / lv, vy / lv
        ang = math.acos(max(-1, min(1, ux * vx + uy * vy)))
        if ang > math.pi - 0.02 or ang < 0.02: out.append(list(b)); continue
        t = min(r / math.tan(ang / 2), lu / 2, lv / 2); rr = t * math.tan(ang / 2)
        p1 = (b[0] + ux * t, b[1] + uy * t); p2 = (b[0] + vx * t, b[1] + vy * t)
        bx, by = ux + vx, uy + vy; bl = math.hypot(bx, by); cd = rr / math.sin(ang / 2)
        cx, cy = b[0] + bx / bl * cd, b[1] + by / bl * cd
        a1 = math.atan2(p1[1] - cy, p1[0] - cx); a2 = math.atan2(p2[1] - cy, p2[0] - cx); da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        for i in range(n + 1): out.append([cx + rr * math.cos(a1 + da * i / n), cy + rr * math.sin(a1 + da * i / n)])
    out.append(list(pts[-1]))
    return out

def head(tip, frm, L, W):
    dx, dy = tip[0] - frm[0], tip[1] - frm[1]; d = math.hypot(dx, dy) or 1; dx, dy = dx / d, dy / d
    bx, by = tip[0] - dx * L, tip[1] - dy * L
    return dict(t='SOLID', pts=[[tip[0], tip[1]], [bx - dy * W / 2, by + dx * W / 2], [bx + dy * W / 2, by - dx * W / 2]]), (bx, by)

def build(spec, C):
    s = float(spec.get('scale', 300)); Z = {k: v * s for k, v in PAPER.items()}; Z.update({k: v * s for k, v in spec.get('paper', {}).items()})
    LY = C['layers']; st = C.get('text_style', ''); adds = []; used = set()
    def put(a, L): a['L'] = L; used.add(L); adds.append(a)
    for it in spec['items']:
        k = it['kind']
        if k == 'path':
            L = it.get('layer') or LY['flow']; p = fillet(it['pts'], it.get('round', 0)); arrow = it.get('arrow', 'end')
            if len(p) < 2: raise SystemExit('path 는 점이 2개 이상이어야 합니다')
            if arrow in ('end', 'both'):
                h, base = head(p[-1], p[-2], Z['head_len'], Z['head_w']); put(h, L); p[-1] = list(base)
            if arrow == 'both':
                h, base = head(p[0], p[1], Z['head_len'], Z['head_w']); put(h, L); p[0] = list(base)
            put(dict(t='PL', pts=[[round(x, 2), round(y, 2)] for x, y in p]), L)
            if it.get('dot') and arrow != 'both': put(dict(t='CIRCLE', c=list(it['pts'][0]), r=Z['dot_r']), L)
            if it.get('label'):
                q = it['pts']; at = it.get('label_at', 'start')
                i = 0 if at == 'start' else (len(q) - 2 if at == 'end' else (len(q) - 1) // 2)
                a, b = (q[i], q[i + 1]); base = a if at == 'start' else (b if at == 'end' else ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
                dx, dy = b[0] - a[0], b[1] - a[1]; d = math.hypot(dx, dy) or 1; off = 1.6 * Z['text_h']
                put(dict(t='TEXT', p=[base[0] - dy / d * off, base[1] + dx / d * off], h=Z['text_h'], s=it['label'], rot=0, style=st), it.get('text_layer') or LY['small_text'])
        elif k == 'entry':
            L = it.get('layer') or LY['entry']; x, y = it['at']; r = math.radians(it.get('rot', 90)); dx, dy = math.cos(r), math.sin(r)
            bx, by = x - dx * Z['entry_h'], y - dy * Z['entry_h']; w = Z['entry_w'] / 2
            put(dict(t='SOLID', pts=[[x, y], [bx - dy * w, by + dx * w], [bx + dy * w, by - dx * w]]), L)
            if it.get('label'):
                put(dict(t='TEXT', p=[bx - dx * 1.5 * Z['text_h'], by - dy * 1.5 * Z['text_h']], h=Z['text_h'], s=it['label'], rot=0, style=st), L)
        else:
            raise SystemExit(f'모르는 종류: {k} (path, entry)')
    return dict(note='동선 표시 넣기', dels=[], adds=adds, joins=[], layers=[dict(name=n, color=C['new_layer_colors'].get(n, 43)) for n in sorted(used)], items=[])

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(); ap.add_argument('spec'); ap.add_argument('-o', default='plan_flow.json'); ap.add_argument('--config')
    a = ap.parse_args()
    plan = build(json.load(open(a.spec, encoding='utf-8')), cfg(a.config))
    json.dump(plan, open(a.o, 'w', encoding='utf-8'), ensure_ascii=False)
    print('계획:', a.o, '| 개체', len(plan['adds']), '개 · 도면층', [l['name'] for l in plan['layers']])
