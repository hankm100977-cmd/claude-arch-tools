# 캐드 자동화 함정 모음 (겪은 것만)

스크립트(`scripts/`)가 대부분 막아 두었다. 스크립트를 고치거나 새로 쓸 때 읽는다.

## 창 없는 캐드 (accoreconsole)

- Git Bash 에서 직접 부르면 `/i` `/s`가 경로로 바뀌어 멈춘다 → 파이썬 `subprocess`(acc.py) 또는 PowerShell `Start-Process`.
- `QUIT`에서 안 끝날 때가 있다 → 끝 표시(`ZT-END`)가 로그에 나오면 끊는다.
- `.scr`에 한글이 있으면 **cp949**, 경로는 **슬래시(/)**. 로그는 UTF-16.
- `vlax-` · `vla-` · `layoutlist`가 없다. `(load …)`는 보안 설정으로 취소된다 → LISP 를 .scr 안에 그대로 쓴다. 배치 이름은 `(dictsearch (namedobjdict) "ACAD_LAYOUT")`.
- 배치 개체의 이름은 `AcDbLayout` 표시 뒤의 그룹 1 이다(앞의 그룹 1 은 페이지 설정 이름).
- `entmake`는 **현재 공간**에 만든다. 배치 탭이 열린 채면 종이 공간에 들어간다 → 맨 앞에 `(setvar "CTAB" "Model")`.
- `MOVE` · `ZOOM` 점에 객체 스냅이 걸려 엉뚱한 곳으로 간다 → 점마다 `"_non"`.
- 뷰포트는 `entmod`(그룹 12)로 안 바뀐다 → 잠금 풀기 → MSPACE → ZOOM C → 다시 잠금.
- `SAVEAS`는 같은 이름 파일이 있으면 덮어쓰지 않고 넘어간다 → 결과 파일을 먼저 지운다.
- `-PLOT`은 각 배치에 저장된 출력 설정을 Enter 로 그대로 받는다(공백 있는 CTB 이름을 치지 않는다). 같은 이름 PDF 가 있으면 덮어쓸지 물어 멈춘다 → 폴더를 먼저 비운다.
- `FILEDIA` · `BACKGROUNDPLOT` · `PEDITACCEPT`는 레지스트리에 남는다 → 바꿨으면 끝에 되돌린다.
- LISP `wcmatch`에서 쉼표는 "또는"이다. 숫자 "5,040"은 "*5`,040*".
- 로그에서 결과 줄을 찾을 때 명령 메아리와 구별한다(줄 맨 앞에서 시작하는 것만).
- PEDIT 다중 결합은 개체 1만 개가 넘으면 10분 넘게 걸린다 → 나눠서.

## 열린 캐드 (COM)

- 버전 없는 이름으로 찾는다: `GetActiveObject('AutoCAD.Application')`. 집 PC 는 2024, 설계실은 2025.
- 고치기 전 `DBMOD`(1 = 저장 안 된 개체 수정)와 디스크 저장 시각을 본다. 명령 실행 중(`IsQuiescent` 아님)이면 기다린다.
- `ModelSpace` 전체를 도는 것은 너무 느리다 → `HandleToObject(핸들)`로 바로 찾는다. 컬렉션은 for-in 대신 `.Item(i)`.
- pywin32 `SelectionSets.Select(5, None, None, …)`는 "반대 구석 지정" 입력 대기로 멈춘다 → 쓰지 않는다.
- 개체 배열·좌표는 `VARIANT(VT_ARRAY | VT_R8, …)`. PowerShell COM 으로는 "잘못된 객체 배열"이 난다 → 파이썬으로.
- `SendCommand`로 LISP 를 불러도 실행 안 될 때가 있다 → COM 속성·메서드로 직접.
- 배치 탭(`PaperSpace`)에 글자 넣기는 PowerShell 에서 안 됐다 → 전체 다시 만들기 쪽이 확실.
- 시험할 때는 `DispatchEx('AutoCAD.Application')`로 숨은 두 번째 캐드를 띄워 사본에 해 본다(끝나면 그 PID 만 끈다). 사용자의 캐드 창에 시험 도면을 열지 않는다.

## 자료 넣기

- `ezdxf.new()`의 `$INSUNITS` 기본값은 6(미터)다. mm 도면에 INSERT 하면 **1,000배** → `header['$INSUNITS'] = 4`. 넣은 뒤 범위(EXTMIN/EXTMAX)를 본다.
- 이 스킬의 적용 스크립트는 INSERT 를 쓰지 않고 선을 직접 만든다(entmake / COM Add…).
- 새 도면층은 색을 정해 만든다(`plan.layers`). 안 그러면 7번(0.18)으로 생겨 굵게 찍힌다.
- 색 1·3·5·6·8 은 이 CTB 에서 객체 색 그대로 찍힌다(1번은 빨강). 흑백 선에는 쓰지 않는다.

## PowerShell 5.1

- `.ps1` 안에 한글 경로를 쓰면 깨진다 → 복사는 bash 나 파이썬으로.
- 변수는 대소문자를 구별하지 않는다(`$D`가 `$d`를 덮어씀). 함수 이름 `R`은 내장 별칭에 가린다.
- COM 묶음을 스크립트블록에서 `return`하면 풀려서 null 이 된다 → 직접 대입.

## 숫자 계산

- skimage `skeletonize`는 이 PC 에서 큰 배열에 충돌했다. `thin`은 1500² 칸에 45초.
- shapely 로 자른 선 끝점은 3 mm 안에서 붙여야 `polygonize`가 된다.
