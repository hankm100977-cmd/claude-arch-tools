# 창 없는 캐드(accoreconsole)로 .scr 돌리기. 열린 AutoCAD 창은 건드리지 않는다.
# 다른 스크립트가 불러 쓴다:  from acc import run, write_scr, fs
#   run(dwg, scr, log, done='ZT-END')  -> (성공 여부, 로그 글자)
# 함정(오늘까지 겪은 것)을 여기서 막는다:
#   - Git Bash에서 직접 부르면 /i /s 가 경로로 바뀜 -> 파이썬 subprocess 로 부른다
#   - QUIT 에서 멈춰 안 끝남 -> 끝 표시(done)가 로그에 나오면 끊는다
#   - .scr 에 한글이 있으면 cp949, 경로는 슬래시(/)
import subprocess, time, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cadenv import accore

def fs(p):
    """scr·LISP 안에 쓸 경로(절대 경로, 슬래시)."""
    return os.path.abspath(p).replace('\\', '/')

def write_scr(path, lines):
    with open(path, 'w', encoding='cp949', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')

def read_log(p):
    try:
        b = open(p, 'rb').read()
    except OSError:
        return ''
    if b[:2] == b'\xff\xfe' or b[1:2] == b'\x00':
        return b.decode('utf-16-le', errors='ignore')
    return b.decode('cp949', errors='ignore')

def run(dwg, scr, log, done=None, outfile=None, sec=900):
    """dwg 를 열어 scr 을 돌린다. done = 로그에 나오면 끝난 것으로 보는 정규식,
    outfile = 다 써지면 끝난 것으로 보는 결과 파일(먼저 지운다: SAVEAS 는 같은 이름을 덮어쓰지 않음)."""
    for p in (log, outfile):
        if p and os.path.exists(p):
            os.remove(p)
    with open(log, 'wb') as lf:
        p = subprocess.Popen([accore(), '/i', os.path.abspath(dwg), '/s', os.path.abspath(scr)],
                             stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        t0 = time.time(); ok = False; last = -1; stable = 0
        while time.time() - t0 < sec:
            time.sleep(2)
            if p.poll() is not None:
                ok = True; break
            txt = read_log(log)
            if done and re.search(done, txt):
                time.sleep(2); ok = True; break
            if outfile and os.path.exists(outfile) and 'QUIT' in txt:
                s = os.path.getsize(outfile)
                stable = stable + 1 if (s == last and s > 0) else 0
                last = s
                if stable >= 3:
                    ok = True; break
        if p.poll() is None:
            p.kill(); time.sleep(1)
    return ok, read_log(log)

# 레지스트리에 남는 변수는 바꾼 뒤 되돌린다
HEAD = ['(setq zfd (getvar "FILEDIA") zce (getvar "CMDECHO"))', '(setvar "FILEDIA" 0)', '(setvar "CMDECHO" 0)']
TAIL = ['(setvar "FILEDIA" zfd)', '(setvar "CMDECHO" zce)', '(princ "\\nZT-END")', '_.QUIT', '_Y', '']
