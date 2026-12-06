# 도면의 배치 탭을 탭 순서대로 PDF 로 뽑는다(각 배치에 저장된 출력 설정 그대로: 플로터·용지·CTB).
# 쓰는 법:  python plot.py <도면.dwg> <PDF 폴더> [--only 12,13,14]     (번호 = 배치 탭 순서, 1부터)
#   -> <PDF 폴더>/01.pdf, 02.pdf … 와 sheets.json(번호 -> 배치 이름)
# 열린 도면이 아니라 넘겨준 파일을 창 없는 캐드로 연다. 앞·뒤 비교는 같은 --only 로 두 번 뽑아 pdfdiff.py.
import sys, os, re, json, glob, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acc import run, write_scr, fs, HEAD, TAIL

def plot(dwg, outdir, only=None):
    os.makedirs(outdir, exist_ok=True)
    for p in glob.glob(os.path.join(outdir, '*.pdf')): os.remove(p)      # 같은 이름이 있으면 덮어쓸지 물어 멈춤
    d = fs(outdir); sel = ('(member zi (quote (' + ' '.join(str(i) for i in only) + ')))') if only else 'T'
    L = HEAD + [
     # 배치 이름·탭 순서: layoutlist 가 창 없는 캐드에 없어 사전에서 직접 읽는다
     '(setq zl nil) (foreach x (dictsearch (namedobjdict) "ACAD_LAYOUT") (if (= (car x) 350) (setq zl (cons (member (quote (100 . "AcDbLayout")) (entget (cdr x))) zl))))',
     '(setq zn (length zl) zi 1)',
     '(while (< zi zn) (foreach e zl (if (and (= (cdr (assoc 71 e)) zi) ' + sel + ') (progn (setq nm (cdr (assoc 1 e))) (setvar "CTAB" nm) (princ (strcat "\\nZT-SHEET " (itoa zi) " " nm "\\n")) '
     f'(command "_.-PLOT" "_N" "" "" "" (strcat "{d}/" (if (< zi 10) "0" "") (itoa zi) ".pdf") "_N" "_Y")))) (setq zi (1+ zi)))',
     '(princ "\\nZT-PLOT-END")'] + TAIL
    scr = os.path.join(outdir, '_plot.scr'); log = os.path.join(outdir, '_plot.log')
    write_scr(scr, L)
    ok, txt = run(dwg, scr, log, done='ZT-END', sec=1800)
    sheets = {int(a): b.strip() for a, b in re.findall(r'^ZT-SHEET (\d+) (.+)$', txt, re.M)}
    json.dump(sheets, open(os.path.join(outdir, 'sheets.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    return ok, sheets, sorted(glob.glob(os.path.join(outdir, '*.pdf')))

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(); ap.add_argument('dwg'); ap.add_argument('outdir'); ap.add_argument('--only')
    a = ap.parse_args()
    ok, sheets, pdfs = plot(a.dwg, a.outdir, [int(x) for x in a.only.split(',')] if a.only else None)
    for i, n in sorted(sheets.items()): print(f'  {i:02d}  {n}')
    print('PDF', len(pdfs), '장 /', len(sheets), '시트', '' if (ok and len(pdfs) == len(sheets)) else ' <- 빠진 장이 있음: _plot.log 확인')
