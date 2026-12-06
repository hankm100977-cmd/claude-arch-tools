# 사용자의 가구 캐드 소스(번호 붙은 목록)에서 고른 가구를 "수정 계획"(plan.json)으로 만든다. 도면은 안 바꿈.
# 쓰는 법:  python srcfurn.py <spec.json> -o <plan.json> [--src 가구소스.json] [--config 설정.json]
#           python srcfurn.py --list [--cat 소파]            번호 · 크기 보기
# spec.json = {"items": [ {"no": 37, "at": [x, y], "rot": 0}, {"no": 102, "at": [x, y], "rot": 90, "scale": 1.0, "mirror": false}, ... ]}
#   no = 가구목록.md · sheet_*.png 의 빨간 번호. at = 가구 중심이 놓일 모형 좌표(mm). rot = 반시계 각도(도).
#   소스 도면은 단위 표시가 인치(INSUNITS 1)지만 그려진 값은 mm 다 -> 블록으로 넣지 않고 선으로 풀어 1:1 로 넣는다(25.4배 사고 방지).
#   선은 모두 설정의 가구 도면층(`6. FUR1_가구`)·도면층 따름으로 들어간다. 소스의 도면층·선종류는 가져오지 않는다.
# 그린 뒤: preview.py 로 그림 확인 -> clearance.py 로 통로 폭 확인 -> apply_copy.py -> plot.py   (furn.py 와 같다)
import sys, os, json, math, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import cfg
from furn import place, hull

DEFAULT_SRC = [os.path.join(os.path.expanduser('~'), 'Desktop', '코워크', '템플릿', '가구소스', '가구소스.json'),
               r'C:\cadwork_1201\furnsrc_1204\가구소스.json']

def find_src(p=None):
    for c in ([p] if p else DEFAULT_SRC):
        if c and os.path.exists(c): return c
    raise SystemExit('가구소스.json 을 못 찾음. --src 로 경로를 준다: ' + ' / '.join(DEFAULT_SRC))

def split_long(parts, n=40):
    """점이 많은 꺾은선을 n 점 이하 토막으로 나눈다(끝 점은 다음 토막과 같이 씀).
    apply_copy 가 꺾은선 하나를 명령 한 줄로 쓰는데, 창 없는 캐드는 한 줄이 약 3,000자를 넘으면 잘린다."""
    out = []
    for a in parts:
        p = a.get('pts')
        if not p or len(p) <= n: out.append(a); continue
        if a.get('closed'): p = p + [p[0]]
        for i in range(0, len(p) - 1, n - 1):
            b = {k: v for k, v in a.items() if k not in ('pts', 'closed')}; b['pts'] = p[i:i + n]; out.append(b)
    return out

def build(spec, C, src):
    items = spec['items'] if isinstance(spec, dict) else spec
    layer0 = C['layers']['furniture']
    plan = dict(note='가구 소스 넣기', dels=[], adds=[], joins=[], layers=[], items=[]); used = set()
    for it in items:
        s = src.get(str(it['no']))
        if not s: raise SystemExit(f"없는 번호: {it['no']} (python srcfurn.py --list)")
        k = float(it.get('scale', 1.0)); mir = bool(it.get('mirror'))
        parts = []
        for a in s['parts']:
            b = dict(a)
            if 'pts' in b: b['pts'] = [[(-p[0] if mir else p[0]) * k, p[1] * k] for p in b['pts']]
            else:
                b['c'] = [(-b['c'][0] if mir else b['c'][0]) * k, b['c'][1] * k]; b['r'] = b['r'] * k
                if b['t'] == 'ARC' and mir: b['a0'], b['a1'] = 180 - a['a1'], 180 - a['a0']
            parts.append(b)
        parts = split_long(place(parts, it.get('at', (0, 0)), it.get('rot', 0)))
        L = it.get('layer') or layer0
        for a in parts: a['L'] = L
        used.add(L); plan['adds'] += parts
        plan['items'].append(dict(kind=f"소스 {s['no']}번", at=it.get('at', (0, 0)), size=[round(s['w'] * k), round(s['h'] * k)], foot=hull(parts)))
    plan['layers'] = [dict(name=n, color=C['new_layer_colors'].get(n, 181)) for n in sorted(used)]
    return plan

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(); ap.add_argument('spec', nargs='?'); ap.add_argument('-o', default='plan_srcfurn.json')
    ap.add_argument('--src'); ap.add_argument('--config'); ap.add_argument('--list', action='store_true'); ap.add_argument('--cat')
    a = ap.parse_args()
    sp = find_src(a.src); src = json.load(open(sp, encoding='utf-8'))
    if a.list or not a.spec:
        print('가구 소스:', sp, '|', len(src), '개')
        for s in sorted(src.values(), key=lambda s: s['no']):
            if a.cat and a.cat not in s['cat']: continue
            print(f"  {s['no']:4d}  {s['cat']:10s} {s['w']:5d} × {s['h']:5d}  선 {s['n']}")
        sys.exit(0)
    plan = build(json.load(open(a.spec, encoding='utf-8')), cfg(a.config), src)
    json.dump(plan, open(a.o, 'w', encoding='utf-8'), ensure_ascii=False)
    print('계획:', a.o, '| 가구', len(plan['items']), '개 · 선', len(plan['adds']), '개 · 도면층', [l['name'] for l in plan['layers']])
    for i in plan['items']: print('  ', i['kind'], '크기', i['size'], '자리', i['at'])
