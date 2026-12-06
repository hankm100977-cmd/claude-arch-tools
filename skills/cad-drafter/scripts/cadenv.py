# 캐드 환경 찾기: accoreconsole 경로, 열린 AutoCAD, 열린 도면의 저장 안 된 변경(DBMOD)과 저장 시각.
# 쓰는 법:  python cadenv.py            -> 지금 상태를 보여 준다(아무것도 바꾸지 않음)
# PC마다 AutoCAD 버전이 다르므로(설계실 2025, 집 2024) 경로와 COM 이름을 실행할 때 찾는다.
import glob, os, sys, time

def accore():
    """가장 최신 AutoCAD의 accoreconsole.exe 경로."""
    c = sorted(glob.glob(r'C:\Program Files\Autodesk\AutoCAD 20*\accoreconsole.exe'))
    if not c:
        raise SystemExit('accoreconsole.exe를 못 찾았습니다 (AutoCAD가 설치돼 있나요?)')
    return c[-1]

def app():
    """열려 있는 AutoCAD(없으면 None). 버전 번호 없는 이름으로 찾는다."""
    import win32com.client
    try:
        return win32com.client.GetActiveObject('AutoCAD.Application')
    except Exception:
        return None

def docs(a):
    d = a.Documents
    return [d.Item(i) for i in range(d.Count)]   # for-in 은 멈출 수 있어 Item(i)로

def find_doc(a, name):
    """파일 이름(또는 전체 경로)으로 열린 도면 찾기."""
    base = os.path.basename(name).lower()
    for d in docs(a):
        if d.Name.lower() == base:
            return d
    return None

def dbmod_text(v):
    v = int(v); bits = []
    if v & 1: bits.append('개체 수정(저장 안 됨)')
    if v & 4: bits.append('변수 변경')
    if v & 8: bits.append('창 변경')
    if v & 16: bits.append('화면 보기 변경')
    if v & 32: bits.append('필드 변경')
    return f'{v} = ' + (', '.join(bits) if bits else '변경 없음')

def quiescent(a):
    try:
        return bool(a.GetAcadState().IsQuiescent)
    except Exception:
        return True

def status():
    sys.stdout.reconfigure(encoding='utf-8')
    print('accoreconsole:', accore())
    a = app()
    if a is None:
        print('열린 AutoCAD: 없음'); return
    print('열린 AutoCAD:', a.Version, '| 명령 대기 중' if quiescent(a) else '| 명령 실행 중(끼어들지 말 것)')
    act = a.ActiveDocument.Name if a.Documents.Count else ''
    for d in docs(a):
        p = d.FullName; t = ''
        if os.path.exists(p):
            t = time.strftime('%m-%d %H:%M:%S', time.localtime(os.path.getmtime(p)))
        print(('* ' if d.Name == act else '  ') + d.Name)
        print('     경로:', p)
        print('     저장 시각:', t, '| DBMOD', dbmod_text(d.GetVariable('DBMOD')))
        try: print('     모형 개체 수:', d.ModelSpace.Count)
        except Exception: pass

if __name__ == '__main__':
    status()
