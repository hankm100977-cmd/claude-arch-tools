# 수정 계획(plan.json)을 "사본" 도면에 적용한다(창 없는 캐드). 열린 도면·원본은 안 바뀐다.
# 쓰는 법:  python apply_copy.py <plan.json> <입력 사본.dwg> <결과.dwg>
#   -> 결과.dwg 와 요약(지움 n · 못 지움 m · 넣음 k). "못 지움"은 핸들이 없거나 종류·도면층이 달라 건너뛴 것.
# 이 뒤에는 plot.py 로 앞뒤를 뽑아 pdfdiff.py 로 비교한다. 비교를 통과한 뒤에만 apply_live.py.
import sys, os, json, re, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acc import run, write_scr, fs, HEAD, TAIL

def q(s): return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"') + '"'
def f(x): return f'{float(x):.4f}'

DEFS = [
 '(setvar "CTAB" "Model")',     # entmake 는 현재 공간에 만든다 -> 반드시 모형 공간으로
 '(setq zpa (getvar "PEDITACCEPT")) (setvar "PEDITACCEPT" 1)',
 '(setq nd 0 nb 0 na 0 nab 0 nj 0 ss (ssadd))',
 '(defun zd (h tp l / e d) (if (and (setq e (handent h)) (setq d (entget e)) (= (cdr (assoc 0 d)) tp) (= (cdr (assoc 8 d)) l)) (progn (entdel e) (setq nd (1+ nd))) (setq nb (1+ nb))))',
 '(defun zok (r) (if r (progn (ssadd (entlast) ss) (setq na (1+ na))) (setq nab (1+ nab))))',
 '(defun zln (l a b) (zok (entmake (list (quote (0 . "LINE")) (cons 8 l) (cons 10 a) (cons 11 b)))))',
 '(defun zp (l fl pts) (zok (entmake (append (list (quote (0 . "LWPOLYLINE")) (quote (100 . "AcDbEntity")) (cons 8 l) (quote (100 . "AcDbPolyline")) (cons 90 (length pts)) (cons 70 fl)) (apply (quote append) (mapcar (quote (lambda (p) (list (cons 10 (list (car p) (cadr p))) (cons 40 (caddr p)) (cons 41 (cadddr p)) (cons 42 (nth 4 p))))) pts))))))',
 '(defun zc (l c r) (zok (entmake (list (quote (0 . "CIRCLE")) (cons 8 l) (cons 10 c) (cons 40 r)))))',
 '(defun za (l c r a0 a1) (zok (entmake (list (quote (0 . "ARC")) (cons 8 l) (cons 10 c) (cons 40 r) (cons 50 a0) (cons 51 a1)))))',
 '(defun zs (l a b c) (zok (entmake (list (quote (0 . "SOLID")) (cons 8 l) (cons 10 a) (cons 11 b) (cons 12 c) (cons 13 c)))))',
 '(defun zt (l p h s rot st) (zok (entmake (list (quote (0 . "TEXT")) (cons 8 l) (cons 10 p) (cons 40 h) (cons 1 s) (cons 50 rot) (cons 7 (if (tblsearch "STYLE" st) st (getvar "TEXTSTYLE"))) (quote (72 . 1)) (cons 11 p) (quote (73 . 2))))))',
]

def add_lines(a):
    t = a.get('t', 'PL'); L = q(a['L'])
    if t == 'PL':
        p = a['pts']; w = a.get('w'); b = a.get('bulge'); closed = bool(a.get('closed'))
        if len(p) == 2 and not w and not b and not closed:
            return [f'(zln {L} (list {f(p[0][0])} {f(p[0][1])} 0.0) (list {f(p[1][0])} {f(p[1][1])} 0.0))']
        vs = []
        for i, xy in enumerate(p):
            sw, ew = (w[i] if w else (0, 0)); bl = b[i] if b else 0
            vs.append(f'({f(xy[0])} {f(xy[1])} {f(sw)} {f(ew)} {f(bl)})')
        return [f'(zp {L} {1 if closed else 0} (quote ({" ".join(vs)})))']
    if t == 'CIRCLE': return [f'(zc {L} (list {f(a["c"][0])} {f(a["c"][1])} 0.0) {f(a["r"])})']
    if t == 'ARC':
        return [f'(za {L} (list {f(a["c"][0])} {f(a["c"][1])} 0.0) {f(a["r"])} {math.radians(a["a0"]):.8f} {math.radians(a["a1"]):.8f})']
    if t == 'SOLID':
        return [f'(zs {L} ' + ' '.join(f'(list {f(x)} {f(y)} 0.0)' for x, y in a['pts'][:3]) + ')']
    if t == 'TEXT':
        return [f'(zt {L} (list {f(a["p"][0])} {f(a["p"][1])} 0.0) {f(a["h"])} {q(a["s"])} {math.radians(a.get("rot", 0)):.8f} {q(a.get("style", ""))})']
    raise SystemExit('모르는 추가 종류: ' + t)

def build(plan, out_dwg):
    L = HEAD + DEFS
    for ly in plan.get('layers', []):
        L.append(f'(if (not (tblsearch "LAYER" {q(ly["name"])})) (command "_.-LAYER" "_N" {q(ly["name"])} "_C" "{int(ly.get("color", 7))}" {q(ly["name"])} ""))')
    for d in plan.get('dels', []): L.append(f'(zd {q(d["h"])} {q(d["t"])} {q(d["L"])})')
    L.append('(princ (strcat "\\nZT DEL " (itoa nd) " BAD " (itoa nb)))')
    for j in plan.get('joins', []):
        hs = j['handles']; L.append('(setq sj (ssadd))')
        for i in range(0, len(hs), 60):
            L.append('(foreach h (list ' + ' '.join(q(h) for h in hs[i:i + 60]) + ') (if (setq e (handent h)) (ssadd e sj)))')
        L.append(f'(if (> (sslength sj) 1) (progn (command "_.PEDIT" "_M" sj "" "_J" "{j.get("fuzz", 1)}" "") (setq nj (+ nj (sslength sj)))))')
    L.append('(princ (strcat "\\nZT JOIN " (itoa nj)))')
    for a in plan.get('adds', []): L += add_lines(a)
    L.append('(princ (strcat "\\nZT ADD " (itoa na) " BAD " (itoa nab)))')
    if plan.get('draworder') == 'back': L.append('(if (> (sslength ss) 0) (command "_.DRAWORDER" ss "" "_B"))')
    L += ['(setvar "PEDITACCEPT" zpa)', '_.SAVEAS', '2018', f'"{fs(out_dwg)}"'] + TAIL
    return L

def apply_copy(plan_path, in_dwg, out_dwg):
    plan = json.load(open(plan_path, encoding='utf-8'))
    if os.path.abspath(in_dwg) == os.path.abspath(out_dwg): raise SystemExit('입력과 결과 파일이 같으면 안 됩니다')
    base = os.path.splitext(out_dwg)[0]; scr = base + '_apply.scr'; log = base + '_apply.log'
    write_scr(scr, build(plan, out_dwg))
    ok, txt = run(in_dwg, scr, log, done='ZT-END', outfile=out_dwg, sec=1800)
    r = {}
    for k, pat in (('del', r'^ZT DEL (\d+) BAD (\d+)'), ('join', r'^ZT JOIN (\d+)'), ('add', r'^ZT ADD (\d+) BAD (\d+)')):
        m = re.search(pat, txt, re.M)          # 줄 맨 앞의 결과만(명령 메아리와 구별)
        r[k] = [int(x) for x in m.groups()] if m else None
    r['ok'] = bool(ok and os.path.exists(out_dwg) and r['del'] is not None and r['add'] is not None)
    r['want'] = dict(dels=len(plan.get('dels', [])), adds=len(plan.get('adds', [])), joins=sum(len(j['handles']) for j in plan.get('joins', [])))
    return r

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) != 4: raise SystemExit('쓰는 법: python apply_copy.py <plan.json> <입력 사본.dwg> <결과.dwg>')
    r = apply_copy(*sys.argv[1:])
    w = r['want']
    if not r['ok']: print('실패: 로그를 볼 것 ->', os.path.splitext(sys.argv[3])[0] + '_apply.log'); sys.exit(1)
    print(f'지움 {r["del"][0]} / 계획 {w["dels"]} (못 지움 {r["del"][1]})')
    print(f'넣음 {r["add"][0]} / 계획 {w["adds"]} (실패 {r["add"][1]})')
    if w['joins']: print(f'합치기 대상 {r["join"][0] if r["join"] else 0} / 계획 {w["joins"]}')
    print('결과:', sys.argv[3])
