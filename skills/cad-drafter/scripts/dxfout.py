# 도면(DWG) 사본을 작업 폴더에 만들고 DXF 로 내보낸다. 원본과 열린 도면은 건드리지 않는다.
# 쓰는 법:  python dxfout.py <원본.dwg> <작업 폴더> [이름=cur]
#   -> <작업 폴더>/<이름>.dwg (사본), <작업 폴더>/<이름>.dxf
# 열린 도면에 저장 안 된 수정이 있으면 사본에는 없다(디스크에 저장된 판을 복사하므로). cadenv.py 로 먼저 확인.
import sys, os, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acc import run, write_scr, fs, HEAD, TAIL

def dxfout(src, work, name='cur'):
    os.makedirs(work, exist_ok=True)
    dwg = os.path.join(work, name + '.dwg'); dxf = os.path.join(work, name + '.dxf')
    if os.path.abspath(src) != os.path.abspath(dwg):
        shutil.copy2(src, dwg)
    scr = os.path.join(work, f'_dx_{name}.scr')
    write_scr(scr, HEAD + ['_.SAVEAS', '_DXF', '16', f'"{fs(dxf)}"'] + TAIL)
    ok, txt = run(dwg, scr, os.path.join(work, f'_dx_{name}.log'), done='ZT-END', outfile=dxf)
    if not (ok and os.path.exists(dxf)):
        raise SystemExit('DXF 내보내기 실패: 로그 ' + os.path.join(work, f'_dx_{name}.log'))
    return dwg, dxf

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) < 3:
        raise SystemExit(__doc__ or '쓰는 법: python dxfout.py <원본.dwg> <작업 폴더> [이름]')
    dwg, dxf = dxfout(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'cur')
    print('사본:', dwg); print('DXF :', dxf, f'({os.path.getsize(dxf) / 1e6:.1f} MB)')
