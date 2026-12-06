# 앞·뒤 PDF 폴더를 점 단위로 비교한다(같은 이름끼리). 정리로 "보이는 선"이 사라졌는지 숫자로 확인하는 관문.
# 쓰는 법:  python pdfdiff.py <앞 폴더> <뒤 폴더> [--dpi 300] [--pic 그림 폴더]
#   잃은 잉크 = 앞에는 있고 뒤에는 없는 점(1점 어긋남은 허용), 새 잉크 = 그 반대.
#   --pic 을 주면 달라진 장마다 그림: 회색 = 그대로, 빨강 = 사라짐, 파랑 = 새로 생김.
# 함정: 화면(부드럽게 그리기)에선 같은 선 두 장이 더 진해 보여, 겹선을 지우면 "빠진 것처럼" 보인다.
#       그래서 부드럽게 그리기를 끄고(set_aa_level 0) 잉크 유무로만 판단한다.
import sys, os, glob, argparse
import numpy as np, pymupdf
from numpy.lib.stride_tricks import sliding_window_view as sw

def ink(path, dpi):
    pm = pymupdf.open(path)[0].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
    return np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.width) < 235

def grow(a): return sw(np.pad(a, 1), (3, 3)).any(axis=(2, 3))

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(); ap.add_argument('before'); ap.add_argument('after'); ap.add_argument('--dpi', type=int, default=300); ap.add_argument('--pic')
    a = ap.parse_args(); pymupdf.TOOLS.set_aa_level(0)
    names = sorted(os.path.basename(p) for p in glob.glob(os.path.join(a.before, '*.pdf')))
    if not names: raise SystemExit('앞 폴더에 PDF 가 없습니다')
    tot = [0, 0, 0]; changed = 0
    for n in names:
        q = os.path.join(a.after, n)
        if not os.path.exists(q): print(n, '뒤 폴더에 없음'); continue
        A = ink(os.path.join(a.before, n), a.dpi); B = ink(q, a.dpi)
        if A.shape != B.shape: print(n, '크기가 다름', A.shape, B.shape); continue
        if (A == B).all(): continue
        lost = A & ~grow(B); new = B & ~grow(A); changed += 1
        t, l, g = int(A.sum()), int(lost.sum()), int(new.sum()); tot[0] += t; tot[1] += l; tot[2] += g
        print(f'{n}: 잃은 잉크 {l} ({100 * l / max(t, 1):.3f}%) · 새 잉크 {g} · 다른 점 {int((A != B).sum())}')
        if a.pic:
            from PIL import Image
            os.makedirs(a.pic, exist_ok=True)
            rgb = np.full(A.shape + (3,), 255, np.uint8); rgb[A & B] = 170; rgb[grow(lost)] = [230, 0, 0]; rgb[grow(new)] = [0, 110, 255]
            Image.fromarray(rgb).save(os.path.join(a.pic, os.path.splitext(n)[0] + '_diff.png'))
    print(f'달라진 장 {changed} / {len(names)} · 잃은 잉크 합 {tot[1]} · 새 잉크 합 {tot[2]}')
