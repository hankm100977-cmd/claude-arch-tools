# survey.json 에서 고른 것만 "수정 계획"(plan.json)으로 만든다. 도면은 안 바꿈.
# 쓰는 법
#   지우기:  python mkplan.py <작업 폴더> --cat stub,zero [--sheet "*입면도*"] [--layer "14. FIN1*"] [-o plan.json]
#   합치기:  python mkplan.py <작업 폴더> --join --sheet "*9층 평면도" --layer "8. FUR-L_라운지 보임" [--fuzz 1]
#            (그 시트·도면층의 열린 선 전부를 PEDIT 다중 결합으로 잇는다. dash 종류에 쓴다)
# plan.json 형식(모든 적용 스크립트가 이 형식을 받는다)
#   dels  : [{h 핸들, t 종류, L 도면층}]   적용할 때 종류·도면층이 같을 때만 지운다
#   adds  : [{t: PL|CIRCLE|ARC|SOLID|TEXT, L, ...}]  PL=pts(+closed,w,bulge) CIRCLE=c,r ARC=c,r,a0,a1(도) SOLID=pts 3개(채운 삼각형) TEXT=p,h,s,rot  (furn.py · flow.py 가 만든다)
#   joins : [{name, handles[], fuzz}]       사본에서만 적용(apply_copy.py)
import sys, os, json, argparse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import load, match

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(); ap.add_argument('work'); ap.add_argument('--cat'); ap.add_argument('--sheet', default='*')
    ap.add_argument('--layer', default='*'); ap.add_argument('--join', action='store_true'); ap.add_argument('--fuzz', type=float, default=1.0)
    ap.add_argument('--dxf', default='cur.dxf'); ap.add_argument('-o', default='plan.json')
    a = ap.parse_args()
    plan = dict(note='', dels=[], adds=[], joins=[], layers=[])
    if a.join:
        G = load(os.path.join(a.work, a.dxf)); by = collections.defaultdict(list)
        for e in G['ents']:
            if e['sh'] and match(e['sh'], [a.sheet]) and match(e['L'], [a.layer]) and not e['closed'] and e['t'] in ('LINE', 'ARC', 'LWPOLYLINE'):
                by[(e['sh'], e['L'])].append(e['h'])
        for (sh, L), hs in by.items():
            plan['joins'].append(dict(name=f'{sh} | {L}', handles=hs, fuzz=a.fuzz)); print(f'합치기 {sh} | {L}: {len(hs)}개')
        plan['note'] = f'합치기 {a.sheet} {a.layer} 틈 {a.fuzz}'
    else:
        if not a.cat: raise SystemExit('--cat 종류(zero,stub,dup,hidden) 또는 --join 이 필요합니다')
        S = json.load(open(os.path.join(a.work, 'survey.json'), encoding='utf-8')); seen = set()
        for k in a.cat.split(','):
            if k == 'dash': raise SystemExit('dash(끊긴 조각)는 지우는 종류가 아닙니다. --join 으로 합치세요')
            n = 0
            for h, t, L, sh in S.get(k, []):
                if h in seen or not match(sh, [a.sheet]) or not match(L, [a.layer]): continue
                seen.add(h); plan['dels'].append(dict(h=h, t=t, L=L)); n += 1
            print(f'지우기 {k}: {n}개')
        plan['note'] = f'지우기 {a.cat} {a.sheet} {a.layer}'
    out = a.o if os.path.isabs(a.o) else os.path.join(a.work, a.o)
    json.dump(plan, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
    print('계획:', out, '| 지움', len(plan['dels']), '합치기 묶음', len(plan['joins']))
