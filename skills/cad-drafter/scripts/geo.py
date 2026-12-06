# DXF 를 읽어 정리·검사에 쓰는 자료로 바꾼다(한 번 읽으면 <dxf>.geo.pkl 로 저장해 다시 씀).
#   from geo import load, cfg
#   G = load('work/cur.dxf')
#   G['ents']    = [dict(h=핸들, L=도면층, t=종류, g=선 모양, closed, sh=시트 이름, s=축척(모형 mm / 종이 mm), rank=그리기 순서)]
#   G['hatch']   = [dict(h, L, g=다각형, solid, rank, color)]
#   G['layers']  = {이름: (색, 선종류, 켜짐)}
#   G['sheets']  = [(배치 이름, 축척, x0, y0, x1, y1)]  배치 탭 순서
import ezdxf, sys, os, json, pickle, fnmatch
from ezdxf import path as ezp
from shapely.geometry import LineString, Polygon

HERE = os.path.dirname(os.path.abspath(__file__))

def cfg(path=None):
    """설정(도면층 규칙표). 기본 = config/default.json (사용자 CTB 도면층 규칙)."""
    p = path or os.path.join(HERE, '..', 'config', 'default.json')
    return json.load(open(p, encoding='utf-8'))

def match(name, patterns):
    return any(fnmatch.fnmatch(name, p) for p in patterns)

def _sheets(doc):
    out = []
    for name in doc.layouts.names_in_taborder():
        if name == 'Model': continue
        for v in doc.layouts.get(name).query('VIEWPORT'):
            if v.dxf.get('id', 0) == 1 or v.dxf.height <= 0: continue
            c = v.dxf.view_center_point; s = v.dxf.view_height / v.dxf.height
            if abs(c.x - v.dxf.center.x) < 1e-6 and abs(c.y - v.dxf.center.y) < 1e-6: continue   # 손대지 않은 기본 뷰포트
            W, H = v.dxf.width * s / 2, v.dxf.view_height / 2
            out.append((name, s, c.x - W, c.y - H, c.x + W, c.y + H))
    return out

def sheet_of(sheets, x, y):
    for n, s, x0, y0, x1, y1 in sheets:
        if x0 <= x <= x1 and y0 <= y <= y1: return n, s
    return None, None

def load(dxf, cache=True):
    pk = dxf + '.geo.pkl'
    if cache and os.path.exists(pk) and os.path.getmtime(pk) >= os.path.getmtime(dxf):
        return pickle.load(open(pk, 'rb'))
    doc = ezdxf.readfile(dxf); msp = doc.modelspace()
    layers = {l.dxf.name: (abs(l.dxf.color), l.dxf.linetype, l.is_on() and not l.is_frozen()) for l in doc.layers}
    sheets = _sheets(doc)
    rank = {}
    try: rank = {h: int(v, 16) for h, v in msp.get_redraw_order()}
    except Exception: pass
    def rk(e): return rank.get(e.dxf.handle, int(e.dxf.handle, 16))
    def col(e):
        c = e.dxf.get('color', 256)
        return layers.get(e.dxf.layer, (7,))[0] if c in (0, 256) else c
    ents = []
    for e in msp.query('LINE LWPOLYLINE ARC CIRCLE POLYLINE SPLINE ELLIPSE'):
        t = e.dxftype()
        try:
            if t == 'LINE': v = [(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]
            else: v = [(q.x, q.y) for q in ezp.make_path(e).flattening(2)]
        except Exception: continue
        if len(v) < 2: continue
        g = LineString(v)
        closed = t == 'CIRCLE' or (t in ('LWPOLYLINE', 'POLYLINE') and bool(e.closed)) or (len(v) > 2 and v[0] == v[-1])
        m = g.interpolate(0.5, normalized=True); sh, s = sheet_of(sheets, m.x, m.y)
        ents.append(dict(h=e.dxf.handle, L=e.dxf.layer, t=t, g=g, closed=closed, sh=sh, s=s, rank=rk(e), color=col(e),
                         lt=e.dxf.get('linetype', 'BYLAYER')))
    hatch = []
    for e in msp.query('HATCH'):
        try:
            g = None
            for p in ezp.from_hatch(e):
                v = [(q.x, q.y) for q in p.flattening(2)]
                if len(v) < 3: continue
                pg = Polygon(v).buffer(0)
                g = pg if g is None else g.symmetric_difference(pg)
            if g is None or g.is_empty: continue
            hatch.append(dict(h=e.dxf.handle, L=e.dxf.layer, g=g, solid=e.dxf.pattern_name == 'SOLID', rank=rk(e), color=col(e)))
        except Exception: pass
    frozen = set()
    for name in doc.layouts.names():
        if name == 'Model': continue
        for v in doc.layouts.get(name).query('VIEWPORT'):
            for fl in getattr(v, 'frozen_layers', []) or []: frozen.add(fl)
    G = dict(ents=ents, hatch=hatch, layers=layers, sheets=sheets, vp_frozen=sorted(str(x) for x in frozen),
             styles=[s.dxf.name for s in doc.styles], src=os.path.abspath(dxf))
    pickle.dump(G, open(pk, 'wb'))
    return G

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    G = load(sys.argv[1])
    print('선 개체', len(G['ents']), '| 해치', len(G['hatch']), '| 도면층', len(G['layers']))
    for n, s, x0, y0, x1, y1 in G['sheets']:
        k = sum(1 for e in G['ents'] if e['sh'] == n)
        print(f'  {n:30s} 1/{s:<7.0f} 선 {k}')
    print('  (어느 시트에도 안 걸린 선:', sum(1 for e in G['ents'] if e['sh'] is None), ')')
