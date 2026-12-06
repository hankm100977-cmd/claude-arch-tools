# 수정 계획(plan.json)을 "열려 있는" AutoCAD 도면에 바로 적용한다(COM). 사본 검증(pdfdiff)을 통과한 계획에만 쓴다.
# 쓰는 법:  python apply_live.py <plan.json> --doc "도면 이름.dwg" [--backup "정리전"] [--save] [--allow-dirty]
#   1) 도면을 찾고 저장 안 된 수정(DBMOD)과 저장 시각을 보여 준다.
#      저장 안 된 개체 수정이 있으면 멈춘다 -> 사용자에게 알리고, 같이 저장해도 된다고 하면 --allow-dirty.
#   2) --backup 이름을 주면 디스크의 지금 파일을 "<도면>_<이름>.dwg" 로 복사해 둔다(model.save 식 백업 금지, 파일 복사만).
#   3) 지우기: 핸들·종류·도면층이 모두 맞을 때만 지운다. 이미 없는 것은 "사용자가 지운 것"으로 보고 그대로 둔다(복구 안 함).
#   4) 넣기: 모형 공간에 넣고 새 핸들을 <plan>_applied.json 에 적는다(되돌릴 때 이 핸들을 지우면 됨).
#   5) --save 를 줬을 때만 저장한다.
# 합치기(joins)는 여기서 하지 않는다: 사본에서 apply_copy.py 로 만든 뒤 파일을 바꿔 연다.
import sys, os, json, math, shutil, time, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cadenv

OBJ = dict(AcDbLine='LINE', AcDbPolyline='LWPOLYLINE', AcDbArc='ARC', AcDbCircle='CIRCLE', AcDb2dPolyline='POLYLINE', AcDb3dPolyline='POLYLINE',
           AcDbSpline='SPLINE', AcDbEllipse='ELLIPSE', AcDbText='TEXT', AcDbMText='MTEXT', AcDbHatch='HATCH', AcDbSolid='SOLID',
           AcDbTrace='SOLID', AcDbBlockReference='INSERT')

def apply_plan(doc, plan):
    """열린 도면(doc)에 계획을 적용한다. 저장은 하지 않는다. -> dict(deleted, gone, bad, new, n0, n1)"""
    import pythoncom
    from win32com.client import VARIANT
    V = lambda xs: VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [float(x) for x in xs])
    ms = doc.ModelSpace; n0 = ms.Count; nd = gone = bad = 0; t0 = time.time()
    for i, d in enumerate(plan.get('dels', [])):
        try: o = doc.HandleToObject(d['h'])
        except Exception: gone += 1; continue
        try:
            if OBJ.get(o.ObjectName, o.ObjectName) != d['t'] or o.Layer != d['L']: bad += 1; continue
            o.Delete(); nd += 1
        except Exception: bad += 1
        if i and i % 20000 == 0: print('  지움', i, round(time.time() - t0), '초', flush=True)
    have = set(); new = []
    lays = doc.Layers
    for i in range(lays.Count): have.add(lays.Item(i).Name)
    for ly in plan.get('layers', []):
        if ly['name'] not in have:
            lays.Add(ly['name']).color = int(ly.get('color', 7)); print('새 도면층:', ly['name'], ly.get('color', 7))
    styles = set(); st = doc.TextStyles
    for i in range(st.Count): styles.add(st.Item(i).Name)
    for ad in plan.get('adds', []):
        t = ad.get('t', 'PL')
        if t == 'PL':
            p = ad['pts']; w = ad.get('w'); bl = ad.get('bulge'); closed = bool(ad.get('closed'))
            if len(p) == 2 and not w and not bl and not closed: e = ms.AddLine(V([p[0][0], p[0][1], 0]), V([p[1][0], p[1][1], 0]))
            else:
                e = ms.AddLightWeightPolyline(V([c for q in p for c in q[:2]]))
                if closed: e.Closed = True
                for k in range(len(p)):
                    if w: e.SetWidth(k, float(w[k][0]), float(w[k][1]))
                    if bl and bl[k]: e.SetBulge(k, float(bl[k]))
        elif t == 'CIRCLE': e = ms.AddCircle(V([ad['c'][0], ad['c'][1], 0]), float(ad['r']))
        elif t == 'ARC': e = ms.AddArc(V([ad['c'][0], ad['c'][1], 0]), float(ad['r']), math.radians(ad['a0']), math.radians(ad['a1']))
        elif t == 'SOLID':
            q = [V([x, y, 0]) for x, y in ad['pts'][:3]]; e = ms.AddSolid(q[0], q[1], q[2], q[2])
        elif t == 'TEXT':
            pt = V([ad['p'][0], ad['p'][1], 0]); e = ms.AddText(ad['s'], pt, float(ad['h']))
            if ad.get('style') in styles: e.StyleName = ad['style']
            e.Alignment = 10; e.TextAlignmentPoint = pt; e.Rotation = math.radians(ad.get('rot', 0))     # 10 = 가운데 맞춤
        else: raise SystemExit('모르는 추가 종류: ' + t)
        e.Layer = ad['L']; new.append(e.Handle)
    return dict(deleted=nd, gone=gone, bad=bad, new=new, n0=n0, n1=ms.Count)

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(); ap.add_argument('plan'); ap.add_argument('--doc', required=True); ap.add_argument('--backup')
    ap.add_argument('--save', action='store_true'); ap.add_argument('--allow-dirty', action='store_true')
    a = ap.parse_args()
    plan = json.load(open(a.plan, encoding='utf-8'))
    if plan.get('joins'): raise SystemExit('합치기가 든 계획은 열린 도면에 바로 적용하지 않습니다(apply_copy.py 로 사본에서).')
    app = cadenv.app()
    if app is None: raise SystemExit('열린 AutoCAD 가 없습니다')
    doc = cadenv.find_doc(app, a.doc)
    if doc is None: raise SystemExit('열린 도면 중에 없음: ' + a.doc + ' (python cadenv.py 로 이름 확인)')
    if not cadenv.quiescent(app): raise SystemExit('캐드가 명령 실행 중입니다. 끝난 뒤 다시.')
    dbmod = int(doc.GetVariable('DBMOD')); path = doc.FullName
    print('도면:', path); print('저장 시각:', time.strftime('%m-%d %H:%M:%S', time.localtime(os.path.getmtime(path))), '| DBMOD', cadenv.dbmod_text(dbmod))
    if dbmod & 1 and not a.allow_dirty:
        raise SystemExit('저장 안 된 개체 수정이 있습니다(사용자가 고치는 중일 수 있음). 사용자에게 알리고 --allow-dirty 로 다시.')
    if a.backup:
        b = os.path.splitext(path)[0] + '_' + a.backup + '.dwg'
        if os.path.exists(b): raise SystemExit('백업 이름이 이미 있습니다: ' + b)
        shutil.copy2(path, b); print('백업:', b)
    r = apply_plan(doc, plan); nd, gone, bad, new, n0 = r['deleted'], r['gone'], r['bad'], r['new'], r['n0']
    ms = doc.ModelSpace
    out = os.path.splitext(a.plan)[0] + '_applied.json'
    json.dump(dict(doc=path, deleted=nd, already_gone=gone, skipped=bad, new_handles=new), open(out, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'지움 {nd} / 계획 {len(plan.get("dels", []))} · 이미 없음 {gone}(그대로 둠) · 종류·도면층 달라 건너뜀 {bad}')
    print(f'넣음 {len(new)} / 계획 {len(plan.get("adds", []))} · 모형 개체 수 {n0} -> {ms.Count} (예상 {n0 - nd + len(new)})')
    try: doc.Regen(1)
    except Exception: pass
    if a.save:
        doc.Save(); print('저장함 | DBMOD', cadenv.dbmod_text(doc.GetVariable('DBMOD')))
    else:
        print('저장 안 함(--save 없음) | DBMOD', cadenv.dbmod_text(doc.GetVariable('DBMOD')))
    print('기록:', out)
