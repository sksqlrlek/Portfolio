# 포트폴리오 자료 구성

| 자료 | 사이트에서 보는 위치 |
| --- | --- |
| 이력서 | 홈 첫 화면 소개, 경력·교육, 개발 관련 자격증 3개 (`src/site-data.js`) |
| 포트폴리오 PDF 3–5쪽 | 첫 화면의 성향 문구와 '분석부터 배포까지' 근거 목록 |
| 포트폴리오 PDF 6–13쪽 | Cinema Talk 상세 — 01 분석 ~ 04 테스트 (`src/project-details.js`) |
| 포트폴리오 PDF 14–26쪽 | MyCrewSoft 상세 — 01 분석 ~ 04 테스트, 트러블슈팅, 회고 |
| MyCrewSoft 대시보드·회의 목록·일정 캘린더·관리자 화면 2종 | MyCrewSoft 상세 상단의 브라우저 틀 — 드래그·터치·방향키·버튼으로 다섯 화면 전환 |
| 사용자 제공 메신저 화면 정의서 | MyCrewSoft 상세 — 02 설계의 '설계 산출물 더 보기' 두 번째 이미지 |
| 사용자 제공 로그인·로그아웃 요구사항 정의서 | MyCrewSoft 상세 — 02 설계의 '설계 산출물 더 보기' 세 번째 이미지 |
| 사용자 제공 용어 사전 | MyCrewSoft 상세 — 02 설계의 '설계 산출물 더 보기' 네 번째 이미지 |
| N°BLACK 저장소 `README.md` | N°BLACK 상세 — 01 분석 ~ 05 배포, 트러블슈팅 |

위 표의 쪽 번호는 웹 사이트를 만들 때 쓴 예전 PDF 기준입니다. 2026-11-17에 `portfolio.pdf`(GitHub Pages)와 `public/assets/portfolio.pdf`를 N°BLACK을 넣은 새 PDF(28쪽: MyCrewSoft 6–18쪽, N°BLACK 19–26쪽, Cinema Talk 요약 27쪽)로 바꿨습니다.

상세 페이지는 PDF 쪽 순서가 아니라 개발 단계 순서로 다시 묶었습니다. ERD, 유스케이스, 시퀀스, 화면설계서, 아키텍처 그림은 `public/assets/`의 원본을 쓰고, 누르면 크게 열립니다.

MyCrewSoft의 구현 화면 네 장은 설계 산출물 목록에서 상세 상단으로 옮겼습니다. `src/project-details.js`의 `shot`과 `screens`가 화면 목록을 정의하고, `src/project-screens.jsx`가 전환·드래그·확대 버튼을 담당합니다. 설계 산출물에는 시퀀스 다이어그램·화면 정의서·요구사항 정의서·용어 사전과 API 명세를 표시합니다.

## 화면 문구 기준

- 2026-12-18 자격증 갱신: 본인의 최종 합격 소식을 반영해 정보처리기사를 '필기합격(2025.09)'에서 '취득(2026.12)'으로 변경했습니다. 홈과 이력서 HTML의 자격증은 최근 취득 순으로 표시합니다.
- 개발 단계는 **분석 → 설계 → 개발 → 테스트 → 배포**로 통일하고, 첫 화면·프로젝트 목록·상세 목차에서 `src/site-data.js`의 `stages[key].label`을 공통으로 사용합니다.
- 화면 제목, 기술 분류, 단계·사례·결과 표시는 한글로 작성합니다. 기술명·프로젝트명·코드·주소는 원래 표기를 사용합니다.
- 2026-12-08 웹 문구 수정: 자기소개는 서비스 전반 설계·구현, 4인 팀 AA 및 브랜드 의뢰 프로젝트 경험, 테스트·측정에 의한 검증의 세 문단으로 표시합니다. 오른쪽 경험 목록은 요구사항·데이터 구조 설계, 팀 공통 구조 설계, 테스트 검증, 배포·운영으로 표현합니다. MyCrewSoft 디바운싱은 '입력이 250ms 동안 발생하지 않았을 때 호출'로 설명하고, SQLD·정보처리기능사 상태는 '취득'으로 표시합니다.
- N°BLACK 전송량 지표는 KiB 기준으로 계산합니다. 전체는 `5,837 → 3,356`으로 `(5,837 - 3,356) / 5,837 × 100 ≈ 42.5%` 감소했고, 개선 후 MY ROOM 지연 프리로드 `1,368.7KiB`를 제외한 `1,987.3KiB`와 비교하면 `(5,837 - 1,987.3) / 5,837 × 100 ≈ 66.0%` 감소입니다. 홈 지표는 '초기 전송량', 문제 해결 카드는 '지연 프리로드 제외 기준', 상세 결과와 증빙 설명은 두 범위를 함께 표시합니다. 근거는 아래 PageSpeed 보고서이며, 동일한 초기 로딩 완료 시점을 기준으로 비교한 Chrome Network 실측으로 표기하지 않습니다.
- 전송량 단위: PageSpeed는 KiB(1KiB = 1,024바이트)로 표시합니다. 제목·본문은 익숙한 KB·MB(1,000 단위)로 바꿔 씁니다. 5,837KiB = 5,977,088바이트이므로 `약 6MB`이고, Galmuri 전체 493.3KiB는 `약 500KB`, 로고 PNG 224.0KiB는 `약 230KB`, 자주 쓰는 글자 48.3KiB는 `약 50KB`입니다. PageSpeed 숫자를 그대로 인용하는 결과 설명과 그림 설명에만 KiB를 쓰고, 결과 설명에 `1KiB = 1,024바이트`를 한 번 적습니다. 방 이미지 1.9MB, 개선 후 3.4MB·1.4MB·2.0MB, 로고 WebP 12KB(12,464바이트)는 1,000 단위로 이미 맞습니다. 비율(42.5%, 66%)은 단위와 상관없습니다.
- MY ROOM 이미지를 초기 전송량에서 빼는 근거: N°BLACK `RoomGame.tsx`는 홈 장면이 준비된 뒤(`preload={ready}`) `requestIdleCallback`(최대 3초 대기, 미지원 브라우저는 500ms 뒤)으로 이 이미지를 받고, MY ROOM에 들어가면 즉시 받습니다.

## 확인할 사항

- 메신저 화면 정의서는 사용자가 제공한 팀 산출물입니다. `imagegen` 내장 편집 도구에 '작성자 이름만 지우고 나머지 화면·문구·표를 유지'하도록 요청한 결과를 `public/assets/portfolio-files/crew-screen-definition.webp`에 저장했습니다.
- 요구사항 정의서는 `imagegen` 내장 편집 도구에 '기존 여섯 요구사항과 ID·날짜·빈 권한 셀을 유지하고 표를 가로로 넓혀 머리글·요구사항 ID·중분류를 한 줄로 표시'하도록 요청한 결과입니다. 편집본은 `public/assets/portfolio-files/crew-requirements-definition.webp`에 저장했습니다.
- 용어 사전은 `imagegen` 내장 편집 도구에 '기존 아홉 용어와 물리명·자료형·설명을 유지하고 제목·머리글·물리명·자료형을 한 줄로 표시하며 색상을 차분한 청회색으로 통일'하도록 요청한 결과입니다. `NO`와 `TYPE`은 '번호'와 '자료형'으로 표시하고, 편집본은 `public/assets/portfolio-files/crew-glossary.webp`에 저장했습니다.
- MyCrewSoft 대시보드·회의 목록·일정 캘린더와 테스트 시나리오 2~4단계 화면은 공개 저장소(`myCrewSoft/mycrew-frontend`, `mycrew-backend`)의 최종 코드를 모의 API와 가상 인물·회의 데이터로 띄워 2026-11-13에 다시 캡처했습니다. 예전 캡처에 남아 있던 테스트 데이터(`null`, `dddd`, Whisper 무음 환각 자막 등)를 없애기 위해서입니다. 회의록은 백엔드 `MtngMomAiService`의 HTML 양식을 그대로 쓰고 LLM이 채우는 다섯 블록만 예시로 넣었습니다. 화상회의 화면은 LiveKit 서버 대신 캡처용 가짜 모듈로 띄웠고, 결재 화면의 상태 코드(`01`·`02`)는 실제 화면 표시 그대로 두었습니다. 회의 예약 화면(1단계)과 관리자 화면 2종은 개발 당시 캡처입니다.
- MyCrewSoft의 `MessengerEventListener` 코드는 실제 코드(2026-11-11 확인)에서 들여쓰기만 정리해 실었고, 참여자 추가·제외 핸들러 두 개는 생략 표시로 줄였습니다. PDF 22쪽에 있던 `@Async`는 실제 메신저 리스너에 없어 뺐고, `@Async`는 실제로 쓰는 알림·AI 회의록 처리에만 표기합니다.
- '내 PR' 링크의 개수(백엔드 72 · 프론트엔드 64 · Cinema Talk 19)는 2026-11-11 GitHub 기준입니다.
- N°BLACK 저장소는 비공개라 상세에 '비공개' 안내만 둡니다.
- N°BLACK 관리자 화면(`admin-edit.webp`, `admin-before-after.webp`의 오른쪽)은 2026-11-16 운영 사이트에 로그인해 '슬릭 알러지케어 블랙 베개커버'로 캡처했습니다. 저장·공개 버튼은 누르지 않았습니다. 캡처 시점에 숨김·임시저장 제품은 없었습니다.
- `admin-publish.webp`는 N°BLACK PR #116(공개 전 변경 목록) 배포 뒤 2026-11-16 운영 관리자에서 같은 제품으로 찍었습니다. 확인 창을 띄우려면 수정 내용이 임시저장돼서, 예시 수정 2가지(제품 소개 문구, 사이즈 안내)를 임시저장해 캡처한 뒤 공개하지 않고 공개 중인 10번째 버전으로 되돌렸습니다. 제품에는 임시저장 버리기 기능이 없어 공개본과 같은 내용의 임시저장본과 변경 기록이 남았고, 고객 화면은 바뀌지 않았습니다.
- `admin-before-after.webp`는 2026-12-08 N°BLACK 사례 03(관리자 화면 정리)을 성능 사례로 바꾸면서 사이트에서 쓰지 않습니다. 파일은 지우지 않고 남겨 두었습니다. 아래는 만들 때의 기록입니다.
- `admin-before-after.webp`의 왼쪽(개선 전 '제품 추가' 첫 화면)은 개선 전 코드(N°BLACK `3bfa741`)의 프론트엔드를 로컬에서 띄워 2026-11-16에 캡처했습니다. 새 제품 화면이라 입력값은 비어 있고, 카테고리 목록만 운영 공개 API 값을 넣었습니다. 운영 서버에는 공개 조회 요청만 보냈습니다. 오른쪽과 같은 '제품 추가' 첫 화면끼리 비교합니다. 콘텐츠 탭은 개선 전후 입력 칸 수가 같아 비교 이미지로 쓰지 않았습니다. 두 화면 모두 입력 영역만 잘라 키우고, 차이를 번호 상자로 표시했습니다(오른쪽은 아래 저장 막대가 겹치지 않게 그 위까지만 자름).
- N°BLACK ERD(`public/assets/noblack-diagrams/erd.png`)는 N°BLACK 저장소의 DB 마이그레이션(V3~V7) 최종 스키마로 컬럼·키·타입을 옮겨 그렸습니다. 콘텐츠·버전·파일 주요 테이블 10개만 담았고, 안내 글과 제품을 잇는 `guide_revision_product`, 관리자·감사 기록·판매 링크·QR 설명서 테이블은 뺐습니다.
- N°BLACK 자동화 검증 수는 2026-12-01 CI 기준 Playwright 779개와 JUnit 162개, 합계 941개입니다. 근거: https://github.com/sksqlrlek/noblack/actions/runs/46582686173 및 https://github.com/sksqlrlek/noblack/actions/runs/46583690634. Playwright는 주로 대체 API를 사용하며 화면 크기·입력 방식에 따른 반복 사례와 순수 함수 검사를 포함합니다. 서로 다른 기능 수나 테스트 커버리지 비율을 의미하지 않습니다.
- 메모리 한도는 `docker-compose.prod.yml`, 운영 제품 9개의 MY ROOM 자리(침대 5 · 소파 4)는 2026-11-16 공개 제품 API 기준입니다.
- N°BLACK 사례 01의 '배치 규칙 정리'는 N°BLACK 저장소 기준입니다. 예전 규칙은 `frontend/src/noblack-content/core/room.ts`의 `PRODUCT_TAGS`에 고정돼 있었고(분류가 세트·이불·패드·커버면 침대, 베개는 시리즈 `SLICK`이면 침대·아니면 소파), 2026-11-15 'MY ROOM 자리' 값을 거쳐 2026-11-18 PR #123에서 관리자가 관리하는 MY ROOM 태그로 바뀌었습니다. 기존 자리를 태그로 옮기는 규칙은 `BackendIntegrationTest.v13MovesRoomSpotsIntoTheTwoExistingTags`가 확인합니다.
- N°BLACK 사례 03의 `pagespeed-before-after.webp`와 `payload-before-after.webp`는 PageSpeed Insights 모바일 보고서 두 개(개선 전 2026-12-07 21:48, https://pagespeed.web.dev/analysis/https-oooooo-kr/9noi7ebet16m60ct2gzq7l · 개선 후 23:48, https://pagespeed.web.dev/analysis/https-oooooo-kr/9ask09y2wdtyfgrzyku3mx)를 2026-12-08에 캡처해 나란히 붙였습니다. 쿠키 안내창과 상단 고정 탭은 가리고 찍었고, 파일 목록의 상자와 라벨은 설명용입니다. 데스크톱 점수(96 → 99점, LCP 1.4초 → 0.7초)는 같은 보고서의 데스크톱 탭 값입니다. 본문의 5.8MB·3.4MB는 보고서의 5,837KiB·3,356KiB이고, 2.0MB는 3,356KiB에서 홈이 뜬 뒤 미리 받는 방 그림 1,368.7KiB를 뺀 값입니다. 파일 크기(방 PNG 1.9MB, Galmuri 전체 493KB·핵심 48KB, 로고 PNG 224KB·WebP 12KB)는 N°BLACK 저장소의 성능 개선 커밋(`9209b48`, `737c855`) 전후 파일로 확인했습니다.
- 첫 화면의 PR 136개는 MyCrewSoft 본인 작성 PR(백엔드 72 · 프론트엔드 64, 2026-11-11 기준)이며, 전체 프로젝트 합계가 아닙니다. 협업 가이드는 MyCrewSoft의 19장 기준입니다.
- API 표는 myCrewSoft/mycrew-backend의 커밋 2445e93978771c677b2d6b32d5418cf304e7e803에 있는 MtngController, MtngMomController, NotificationController, DashboardWidgetController, SearchController, ReservationController의 매핑을 기준으로 정정했습니다. 위젯은 실제 예시인 /dashboard/widgets/attendance를 쓰며, 예약 경로는 단수 /reservation입니다.
- 연락처 이메일은 PDF와 같은 `sksqlrlek@gmail.com`으로 통일했습니다.
- 예전 화면에서 쓰던 `public/resume.html`은 지금 사이트에서 링크하지 않지만 지우지 않고 남겨 두었습니다. PDF 쪽 이미지(`public/assets/portfolio-pages/`)는 쓰지 않아 지웠습니다(git 기록에 남아 있음).
- `public/assets/noblack-readme.md`는 링크하지 않는 비공개 저장소 README 사본인데 주소로 열려서 지웠습니다.

- 공유 이미지 `public/og-image.png`도 현재 첫 화면 슬로건으로 맞췄습니다. `scripts/generate-og-image.mjs`는 `src/site-data.js`의 소개 문구와 로컬 글꼴·사진으로 1200×630 이미지를 생성하므로 문구를 다시 바꿀 때 같은 소스에서 갱신할 수 있습니다. Playwright가 설치된 환경에서 `node scripts/generate-og-image.mjs`로 실행합니다.
