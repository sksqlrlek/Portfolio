# 포트폴리오 PDF 문구 갱신 (2026-12-07, 2026-12-08 N°BLACK 트러블슈팅 추가)

## 현재 편집 원본

현재 배포 PDF는 **MyCrewSoft → N°BLACK → Cinema Talk 순서의 28쪽**입니다. `portfolio.dc.html`은 N°BLACK 추가 전의 예전 HTML 내보내기라서 현재 PDF의 완전한 원본이 아닙니다. 이 HTML을 다시 인쇄해서 현재 PDF를 덮어쓰면 프로젝트 순서와 N°BLACK 페이지가 사라집니다.

최신 PDF를 템플릿으로 삼아 **교체할 글자만 제거하고 새 글자를 넣고, 요청한 POINT 박스 두 개의 높이를 조정했습니다.** 페이지 전체를 이미지로 만들지 않았으므로 기존 글자 선택, 도표·스크린샷, 배경과 링크를 유지합니다. HTML에도 제목·슬로건·연락처·오탈자·API 정정을 적용했지만, 최신 PDF를 재현하는 경로는 아래 Python 스크립트입니다.

- 편집 스크립트: `scripts/update-portfolio-pdf.py`
- 기준 PDF: 커밋 `5fc6b032ba27c45895b4769a681b4907dc04a00b`의 `portfolio.pdf`
- 기준 PDF SHA-256: `563094b81cb58821bc7537c9af371a708c5ca73faf926cf586d526463c237d50`
- 좌표는 이 PDF에만 맞습니다. 스크립트는 다른 판형이나 이미 수정한 PDF를 입력하면 중단합니다.
- 다음 수정은 같은 기준 PDF에서 다시 생성하도록 스크립트의 문구를 수정합니다. 원본에 수정을 겹쳐 적용하지 않습니다.

## 변경 내용과 근거

| 위치 | 변경 |
| --- | --- |
| PDF 속성 제목 | `한재훈 포트폴리오` (로컬 주소 제거) |
| 3쪽 | 표지와 같은 슬로건, 4인 팀 AA 협업 사례, 경험 지표. 집계 날짜 문구는 사용자 요청으로 제거 |
| 7·8쪽 | `Readmine` → `Redmine`, `괸계` → `관계`. 7쪽은 `· Redmine`을 두 번째 줄로 이동하고, 8쪽 설계 포인트 구분선 제거 |
| 10쪽 | 위젯·검색·알림 구독 GET, 예약 DELETE 및 실제 경로 |
| 13·14쪽 | POINT 뒤 구분선을 제거하고 본문을 다음 줄로 배치. 두 박스의 하단을 왼쪽 코드 박스와 751.5pt에 맞춤 |
| 21쪽 | 설계 포인트 뒤 구분선만 제거하고 본문은 같은 줄 유지 |
| 22쪽 | POINT 아래로 본문을 줄바꿈하고 박스 아래쪽을 27pt 확장. 원래 코드 글꼴과 강조 배경 유지 |
| 24쪽 | 배운 점을 구체적인 구현 내용으로 정리하고 `(바뀐 내용은 예시)` 문구 제거 |
| 19·25쪽 | JUnit 162개 + Playwright 779개 = 941개, 검사 구성 및 2026-12-01 기준 표기 |
| 26쪽 | 웹의 N°BLACK 트러블슈팅과 맞춤. 사례 1 해결에 `배치 규칙 정리` 추가. 사례 3(관리자 화면)을 홈 첫 화면 전송량 사례로 교체: 5.8MB → 2.0MB(66% 감소), PageSpeed 모바일 92 → 95점 · 데스크톱 96 → 99점. 그림은 웹과 같은 전송 목록 비교, 결과는 사례 2와 같은 한 줄 막대 |
| 28쪽 | 같은 슬로건과 `010-4614-5056` 연락처 |

PR 136개는 MyCrewSoft 본인 작성 PR(백엔드 72 + 프론트엔드 64, 2026-11-11 기준)입니다. 941개는 N°BLACK의 자동화 검증 수로, 서로 다른 기능 개수나 커버리지 비율을 뜻하지 않습니다. Playwright에는 대체 API 환경, 화면 크기·입력 방식에 따른 반복 시나리오와 순수 함수 검사도 포함됩니다.

검증 수의 근거는 [PR CI](https://github.com/sksqlrlek/noblack/actions/runs/46582686173)와 [배포 CI](https://github.com/sksqlrlek/noblack/actions/runs/46583690634)입니다. MyCrewSoft API는 [백엔드 커밋 2445e939](https://github.com/myCrewSoft/mycrew-backend/tree/2445e93978771c677b2d6b32d5418cf304e7e803)의 MtngController, MtngMomController, DashboardWidgetController, SearchController, NotificationController, ReservationController를 대조했습니다. 표의 `/api`는 공통 접두사이고 위젯은 `attendance`를 실제 경로 예시로 썼습니다.

## 재생성 방법

Python 3.10 이상과 PyMuPDF가 필요합니다. 이번 확인 환경은 Python 3.13.2, PyMuPDF 2.2입니다. `npm ci`가 설치하는 Pretendard의 전체 한글 TTF와 `scripts/pdf-fonts`의 JetBrains Mono를 사용합니다.

```powershell
python -m pip install "pymupdf==2.2"
npm.cmd ci
python scripts/update-portfolio-pdf.py --output output/pdf/portfolio-review.pdf
```

스크립트는 Git 기록에서 기준 PDF를 읽습니다. 얕은 복제에 해당 커밋이 없다면 Git 기록을 가져오거나 `--input 원본.pdf`로 위 SHA-256과 일치하는 원본을 지정합니다. 결과는 검토용 파일에 먼저 저장하며 배포 PDF를 자동 교체하지 않습니다.

26쪽 그림은 `scripts/pdf-assets/noblack-payload-before-after.jpg`를 씁니다. 웹의 `public/assets/noblack-screens/payload-before-after.webp`(2056×797)를 브라우저 캔버스에서 JPEG 품질 0.9로 바꾼 사본입니다. PyMuPDF 2.2(MuPDF 1.28)는 WebP를 읽지 못하므로, 웹 그림을 바꾸면 이 사본도 다시 만듭니다. 다른 파일을 쓰려면 `--noblack-image`로 지정합니다.

## 교체 전 확인

1. PDF 제목, 28쪽 유지, 필요한 문구, 이전 오탈자와 잘못된 경로 제거는 스크립트가 확인합니다.
2. 생성 PDF 전체를 Poppler로 렌더링하고, 변경한 3·7·8·10·13·14·19·21·22·24·25·28쪽을 확대해 확인합니다. 한글 TTF의 각 굵기는 PyMuPDF에서도 렌더링해 글자 모양을 확인합니다.
3. 첫 갱신본은 기준 PDF에서 3·7·8·10·19·25·28쪽이 바뀌었고 나머지 21쪽은 렌더링 픽셀이 같았습니다. 후속 배치 수정은 직전 PDF에서 3·7·8·13·14·21쪽만 바뀌었으며 나머지 22쪽이 픽셀 단위로 동일함을 확인했습니다. 도표와 페이지 순서는 유지됩니다. 마지막 서식 수정에서는 직전 PDF의 7·14·22·24쪽만 바뀌었고 나머지 24쪽은 렌더링 픽셀이 같습니다. 2026-12-08 갱신은 직전 PDF에서 새 글자가 있는 3·8·10·13·14·19·24·25·26·28쪽만 바뀌었고 나머지 18쪽은 렌더링 픽셀이 같습니다. 26쪽 외의 쪽은 글자 내용이 같고, 아래 글꼴 항목의 그리기 방식만 바뀌었습니다. 일반 텍스트로 그린 판과 비교한 차이는 글자 가장자리의 안티앨리어싱 정도입니다.
4. 확인한 파일을 아래 두 위치에 같은 내용으로 복사하고 SHA-256이 같은지 확인합니다.

```powershell
Copy-Item output/pdf/portfolio-review.pdf portfolio.pdf
Copy-Item output/pdf/portfolio-review.pdf public/assets/portfolio.pdf
Get-FileHash portfolio.pdf, public/assets/portfolio.pdf
```

웹 빌드는 `npm.cmd run build`, 브라우저 확인은 기존 `scripts/smoke-portfolio-ui.mjs`를 사용합니다. 웹 첫 화면은 320·390·768·1440·1920px에서 지표, 가로 넘침, 상세 이동을 확인했습니다. 배포 흐름은 [DUAL-DEPLOYMENT.md](DUAL-DEPLOYMENT.md)를 참고하세요.

## 글꼴

새로 작성하는 한글 문구는 Pretendard 원본 TTF를 사용하고 저장할 때 사용한 글자만 PDF에 포함합니다. 기준 PDF의 글자는 글자 모양을 도형으로 그리는 Type3 글꼴이라, 새 글자를 일반 텍스트로 넣으면 Edge PDF 뷰어에서 옆의 원래 글자보다 가늘게 보였습니다(MuPDF와 Chrome 뷰어에서는 같은 굵기). 그래서 새 글자는 쪽마다 글자 윤곽을 도형으로 그리고, 같은 위치에 보이지 않는 텍스트(render mode 3)를 겹쳐 검색과 복사를 유지합니다. 7쪽 Redmine과 22쪽 POINT 본문은 PDF 안의 원래 Type3 글꼴을 재사용합니다. 특히 Redmine은 GitHub 줄과 같은 영문 글꼴·크기·색상을 쓰고 한글 부분도 기존 글꼴을 유지합니다. JetBrains Mono는 Google Fonts의 OFL 글꼴을 400 굵기로 고정한 TTF이며 원래 글꼴명과 라이선스를 유지합니다. 라이선스는 `scripts/pdf-fonts/OFL.txt`에 있습니다. 웹 서비스에는 새 글꼴 요청을 추가하지 않습니다.

## 최종 서식 조정

7쪽 Redmine은 GitHub 아래의 독립된 줄에 배치합니다. 처음 수정할 때 본문 글꼴로 바뀌었던 부분을 원본 PDF의 글꼴로 되돌렸습니다. 14쪽은 높이 105pt를 유지하면서 위로 24.75pt 이동해 왼쪽 코드 박스의 외곽 하단(테두리 포함 751.5pt)과 맞췄습니다. 22쪽은 POINT 제목을 독립된 줄에 두고 코드 글꼴과 강조 배경을 보존했습니다.

24쪽 배운 점의 마지막 두 줄은 “초안과 게시본을 분리하고, 동시 수정 충돌과 / 사용 중인 파일 삭제를 막았습니다.”로 바꿨습니다. 설명 이미지 아래의 괄호 문구는 제거하고 나머지 캡션은 원래 글꼴 그대로 유지했습니다.
