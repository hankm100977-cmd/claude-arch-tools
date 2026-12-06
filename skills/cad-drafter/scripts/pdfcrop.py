# PDF 한 장의 일부를 크게 잘라 그림으로 만든다(보고·확인용). 앞·뒤를 나란히 붙일 수도 있다.
# 쓰는 법:  python pdfcrop.py <a.pdf> <out.png> [--box 0.2,0.3,0.5,0.6] [--pair b.pdf] [--dpi 400]
#   --box = 왼쪽, 위, 오른쪽, 아래 (쪽 전체를 0~1 로 본 비율). 안 주면 쪽 전체.
#   --pair = 같은 자리의 다른 PDF 를 오른쪽에 붙인다(왼쪽 "전", 오른쪽 "후").
import sys, argparse
import pymupdf
from PIL import Image, ImageDraw, ImageFont

def crop(path, box, dpi):
    pg = pymupdf.open(path)[0]; r = pg.rect
    clip = pymupdf.Rect(r.x0 + r.width * box[0], r.y0 + r.height * box[1], r.x0 + r.width * box[2], r.y0 + r.height * box[3])
    pm = pg.get_pixmap(dpi=dpi, clip=clip)
    return Image.frombytes('RGB', (pm.width, pm.height), pm.samples)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('pdf'); ap.add_argument('out'); ap.add_argument('--box', default='0,0,1,1')
    ap.add_argument('--pair'); ap.add_argument('--dpi', type=int, default=400)
    a = ap.parse_args(); box = [float(x) for x in a.box.split(',')]
    A = crop(a.pdf, box, a.dpi)
    if a.pair:
        B = crop(a.pair, box, a.dpi); W = Image.new('RGB', (A.width + B.width + 30, max(A.height, B.height) + 60), 'white')
        W.paste(A, (0, 60)); W.paste(B, (A.width + 30, 60)); d = ImageDraw.Draw(W)
        try: f = ImageFont.truetype('malgun.ttf', 38)
        except Exception: f = None
        d.text((10, 8), '전', fill='black', font=f); d.text((A.width + 40, 8), '후', fill='black', font=f); A = W
    A.save(a.out); print(a.out, A.size)
