# 해볼락 업무 포털 (work.haebollag.com)

해볼락(지역청년문화 사회적협동조합) 팀원용 **1페이지 업무 허브 PWA**.
북마크 하나(`https://work.haebollag.com`)로 사내 업무 도구와 외부·로컬 서비스에 한 번에 접근합니다.
포털 자체는 링크 모음이라 **민감 데이터 0바이트**, API 토큰·비밀번호·개인 정보 하드코딩 0입니다.

## 구조
- `index.html` — 포털 전체(HTML+CSS+JS 인라인). 앱 목록은 `apps.json`을 fetch해서 카드로 그리고, 실패 시 `다시 시도` 버튼을 보여줍니다.
- `apps.json` — **앱 목록 데이터(단일 원본)**. **메인 도메인 그룹 2개(`haebollag.com` · `jin-an.kr`)** 로 나뉘고, 각 그룹은 `title`(도메인)·`subtitle`(부제)·`main`(그룹 맨 위 1줄 강조 카드)·`apps`(그 아래 연결선으로 이어진 하위 앱 배열)로 이뤄집니다. 새 하위 앱은 해당 그룹 `apps` 배열에 **한 줄(객체 1개)만 추가**하면 코드 수정 없이 카드가 생깁니다.
  - 앱 객체: `{ "name": "...", "desc": "...", "url": "https://...", "icon": "📝", "tint": "amber" }` (`tint`: amber·green·blue·rose·yellow·sand·teal·violet)
  - 준비 중 앱은 앱(또는 `main`)에 `"status": "soon"`(또는 `"soon": true` / `url` 생략) → 점선 카드 + `준비 중` 배지, 클릭 비활성. 그룹 전체가 준비 중이면 그룹에 `"state": "soon"`.
  - `"newTab": true` 는 **새 창에서 열기**(`target="_blank" rel="noopener noreferrer"`) — 외부 서비스만 붙입니다: `monday.com`·`Google 공유 드라이브`·`빠망아 도와줘!`. 필드가 없으면 **같은 창에서 이동**(우리 내부 앱: 해볼락 홈페이지·내부결재·재고 관리·먼데이 메모장·재무·인사·진안 포털·진안 그룹 내부 앱 4개).
  - `main`이 없는 옛 형식 그룹(`apps`만 있는 그룹)도 그대로 렌더됩니다.
- `manifest.json`, `sw.js` — PWA(설치 가능). 서비스워커는 **네트워크 우선**, 오프라인일 때만 캐시 사용(같은 출처 GET만).
- `staticwebapp.config.json` — Azure Static Web Apps 설정(CSP `default-src 'self'`·`connect-src 'self'`, HSTS·nosniff·DENY, `index.html`·`apps.json`·`manifest.json` no-cache, `sw.js` no-store).
- `make_logo_icons.py` → `assets/logo-work.webp`(상단 로고 · 왼쪽 절반 종이 정리함), `assets/clay-portal.webp`(진안 포털 메인 카드 · 오른쪽 절반 마이산 마을집), `icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, `apple-touch-icon.png`, `favicon-32.png`, `favicon-16.png`, `favicon.ico`(16/32/48 ICO) (Pillow 직접 렌더링 · 제미나이 별 워터마크 클린업 · 배경 평탄화, 외부 이미지 API 미사용). 이전 `make_icons.py`(다크 사각 4타일)는 지금 미사용
  - 원본 `attachments/2026-12-26/photo-ff73d87b5ebc43838bbaf4dfa4ac5e62.jpg`(1408×704, 2:1) · 로고 크롭 왼쪽 절반 x=103 y=110 한 변 500, 배경 `#f6efe2` · 진안 포털 카드 크롭 오른쪽 절반 x=808 y=111 한 변 500, 배경 `#F6F2E6` · 워터마크(x 1264~1308 · y 561~608) 잔여 편차>7 픽셀 625 → 0 · maskable 여백 13.5%(원형 세이프존 안에 내용 반지름 203.1 < 204.8)
- `test/test_verify.py` — 로컬 HTTP 서버 + Playwright 검증 · `test/verify_live.py` — 라이브 검증 · `test/run.log`, `test/live.log`
- `preview/` — 로컬·라이브 스크린샷

## 앱 목록 (apps.json)
### haebollag.com — 해볼락 사내·홈페이지
| 카드 | 주소 | 설명 |
|---|---|---|
| 🏠 해볼락 홈페이지 **(메인)** | https://www.haebollag.com | 조합 소개 · 로컬 앱 |
| 📑 내부결재 | https://approval.haebollag.com | 전자결재 |
| 📦 재고 관리 | https://stock.haebollag.com | 완제품·원자재·위탁·월말정산 · PWA |
| 📝 먼데이 메모장 | https://monday.haebollag.com | 내 작업 메모장 · PWA |
| 📊 monday.com | https://haebollags-team.monday.com | 전체 보드·일정 |
| 📁 Google 공유 드라이브 | https://drive.google.com/drive/folders/0ADX3LjeiH5zqUk9PVA | Haebollag 공유 드라이브 (Drive API `drives`로 확인한 공유 드라이브 ID) |
| 💰 재무 | https://finance.haebollag.com | 매출·매입 · 자금 흐름 · 손익 결산 |
| 👥 인사 | https://hr.haebollag.com | 직원 정보 · 4대 보험 · 급여 대장 |

### jin-an.kr — 진안 주민용 로컬 앱
| 카드 | 주소 | 설명 |
|---|---|---|
| 🏘️ 진안 포털 **(메인)** | https://jin-an.kr | jin-an.kr · 진안 주민용 웹앱 통합 허브 |
| 🚌 진안 버스 | https://bus.jin-an.kr | 진안군 버스 시간표 |
| 📅 진안 달력 | https://calendar.jin-an.kr | 진안 행사·교육·주민참여 |
| 💼 진안 구인·지원사업 | https://apply.jin-an.kr | 구인공고 · 지원사업 마감 D-day |
| 🔎 진안 현안 따라가기 | https://issue.jin-an.kr | 공식 기록·보도 출처 타임라인 |
| 💳 빠망아 도와줘! | https://pay.jin-an.kr | 빠망카드 가맹점 찾기 · 466곳 |

## 앱 추가하는 법
1. `apps.json`에서 원하는 그룹의 `apps` 배열에 한 줄 추가:
   `{ "name": "진안 달력", "desc": "행사·축제 일정", "url": "https://calendar.jin-an.kr", "icon": "📅", "tint": "teal" },`
2. 커밋 후 `main`에 푸시 → GitHub Actions `Deploy to Cloudflare Pages`가 Cloudflare Pages로 자동 배포(1~2분).
3. 준비 중 앱이 열리면 그 앱의 `"status": "soon"`을 지우고 `url`을 넣으면 끝(`main`인 진안 포털도 같은 방식).
4. 새 도메인 그룹은 `groups` 배열에 `{ "id", "title"(도메인), "subtitle", "main": {…}, "apps": [ … ] }` 한 묶음을 추가.

## 로컬 검증
```bash
cd test && LD_LIBRARY_PATH=/workspace/.local/sysroot/usr/lib/x86_64-linux-gnu python3 test_verify.py
```
(검증 항목: 390×844 라이트/다크, 1280×800, 가로 넘침 0px, 콘솔/페이지 오류 0, 도메인 2그룹 메인 카드 → 하위 앱 위계·순서·링크 URL 정확성, 카드 14개(링크 14 · 준비 중 0) 전부 표시, manifest/아이콘, SW 등록·제어·오프라인, 설치 버튼, apps.json 1줄 추가 확장성, 오류→재시도)

## 배포
GitHub `haebollag/haebollag-work` → GitHub Actions `Deploy to Cloudflare Pages`(`.github/workflows/deploy-cloudflare-pages.yml`) → Cloudflare Pages `haebollag-work` → Cloudflare DNS `work` → Cloudflare Access → `https://work.haebollag.com`

## 배포 상태 (2026-12-25)
- 라이브: https://work.haebollag.com (HTTPS 200, 인증서 CN=work.haebollag.com, GeoTrust TLS RSA CA G1, 2026-12-25~2027-06-25; http→301 https)
- GitHub: https://github.com/haebollag/haebollag-work (public, main) · 워크플로 `.github/workflows/azure-static-web-apps-brave-coast-047756e10.yml` (push 시 자동 배포)
- Azure Static Web App: `haebollag-work` · 리소스 그룹 `haebollag-work_group` · Free · centralus · 기본 주소 https://brave-coast-047756e10.3.azurestaticapps.net
- Squarespace DNS: `CNAME work → brave-coast-047756e10.3.azurestaticapps.net` 1건만 추가(기존 www·monday·stock·approval·MX·SPF·DKIM·@ 불변, DoH 재조회로 확인)
- GitHub App(pickle) 접근 저장소에 `haebollag-work` 추가(195090187)
- 라이브 검증: `test/verify_live.py` → 33/33 PASS (헤더·CSP·sha256 일치·manifest·아이콘·SW 제어·390/1280 가로 넘침 0·콘솔 오류 0)
- 스크린샷: `preview/live_work_mobile.png` (390×844), `preview/live_work_desktop.png` (1280×800)
- 도메인별 재배치(2026-12-25 20:24): 커밋 `7543706` · Actions `51777415876` 성공 · 로컬 390 PASS / 0 FAIL · 라이브 42 PASS / 0 FAIL · 스크린샷 `preview/live_work_grouped_mobile.png` (390×844), `preview/live_work_grouped_desktop.png` (1280×800)
- 진안 달력 라이브 연결(2026-12-25 21:55): 커밋 `5cc9893` · Actions `51788233656` 성공 · `calendar.jin-an.kr` 200 확인 · 로컬 391 PASS / 0 FAIL · 라이브 42 PASS / 0 FAIL · 라이브 카드 `a.card[href="https://calendar.jin-an.kr"]`, 준비 중 배지 없음 · 스크린샷 `preview/live_work_calendar_live.png` (390×844), `preview/live_work_calendar_live_desktop.png` (1280×800)
- 진안 구인·지원(apply)·진안 현안 따라가기(issue) 라이브 연결(2026-12-26 04:38): 커밋 `1507bd2` · Actions `51837745112` 성공 · `apply.jin-an.kr`·`issue.jin-an.kr` 200 확인 · 로컬 393 PASS / 0 FAIL · 라이브 42 PASS / 0 FAIL · 라이브 카드 `a.card[href="https://apply.jin-an.kr"]`·`a.card[href="https://issue.jin-an.kr"]`, 준비 중 배지 없음(준비 중은 진안 포털 1개만) · 스크린샷 `preview/live_work_apply_issue_live.png` (390×844), `preview/live_work_apply_issue_live_desktop.png` (1280×800) · monday.com `해볼락 사무국` 보드 ID 2943672236·2943792407 완료 처리(할 일 13→11, 완료함 17) · `preview/monday-apply-issue-completed.png`
- 진안 포털(jin-an.kr) 라이브 연결(2026-12-26 05:12): 커밋 `6d5b1a0` · Actions `51841142734` 성공 · `jin-an.kr` 200 확인 · 로컬 394 PASS / 0 FAIL · 라이브 46 PASS / 0 FAIL · 진안 포털 메인 카드 `a.card.main[href="https://jin-an.kr"]`, 준비 중 배지 0개(전 앱 12개 라이브) · 스크린샷 `preview/live_work_all_live.png` (1280×882 full page), `preview/live_work_grouped_mobile.png` (390×844), `preview/live_work_grouped_desktop.png` (1280×800) · monday.com `해볼락 사무국` 보드 ID 2943684945 완료 처리(할 일 11→10, 완료함 17→18) · `preview/monday-portal-completed.png`
- 진안 그룹 순서 변경(2026-12-26 07:43): `빠망아 도와줘!`를 진안 그룹 맨 아래로 재배치(진안 버스 → 진안 달력 → 진안 구인·지원 → 진안 현안 따라가기 → 빠망아 도와줘!) · 커밋 `4b9c533` · Actions `51859258377` 성공 · 로컬 394 PASS / 0 FAIL · 라이브 49 PASS / 0 FAIL · 스크린샷 `preview/live_work_jinan_reordered.png` (390×844)
- 재무·인사 ‘준비 중’ 카드 2장 추가(2026-12-26 07:52): haebollag 그룹 하위 앱 끝에 `재무`(💰, 매출·매입 · 자금 흐름 · 손익 결산)·`인사`(👥, 직원 정보 · 4대 보험 · 급여 대장) `"status": "soon"` 카드 추가, 기존 5개·jin-an 그룹 순서 불변 · 커밋 `b3d2e76` · Actions `51860074572` 성공 · 로컬 433 PASS / 0 FAIL · 라이브 57 PASS / 0 FAIL (카드 14 = 링크 12 + 준비 중 2) · 스크린샷 `preview/live_work_finance_hr_soon.png` (390×844), `preview/live_work_finance_hr_soon_mobile_full.png`, `preview/live_work_finance_hr_soon_desktop.png` · monday.com `해볼락 사무국` 보드 할 일 10→12 (ID 2943955756 재무, 2943928260 인사) · `preview/monday-finance-hr-added.png`
- 이름 통일(2026-12-26): jin-an 그룹 `issue` 카드 이름을 **`진안 현안 따라가기`**로 바꿈(apps.json) · sw 캐시 **v10** · feat `6f7b8da` · Actions `51866968598` 성공 · 로컬 730 PASS / 라이브 134 PASS · 카드 이름 390에서 1줄·말줄임 없음 검사 추가 · 스크린샷 `preview/live_work_renamed_mobile.png` (390×844)
- 상단 로고·PWA 아이콘·진안 포털 카드 교체(2026-12-26 08:35): 상단 로고를 2×2 SVG에서 `assets/logo-work.webp` 라운드 쿠션 타일(모바일 46px · PC 52px, 다크 brightness .92)로, PWA 아이콘 5종도 종이 정리함으로 교체(maskable 여백 13.5% + 원형 세이프존) · 진안 포털 메인 카드 `assets/clay-portal.webp`를 마이산 마을집(오른쪽 절반 · 워터마크 클린업)으로 바꿔 진안 달력과 겹침 제거 · sw 캐시 **v9** · feat `cd97d77` · Actions `51864829035` 성공 · 로컬 730 PASS / 0 FAIL · 라이브 131 PASS / 0 FAIL · 스크린샷 `preview/live_work_new_logo_mobile.png` (390×844), `preview/live_work_new_logo_desktop.png` (1280×800)
- 파비콘 교체(2026-12-26 09:38): 모바일 브라우저에 옛 주황 4칸 파비콘이 남던 문제 — `favicon.ico`(16/32/48)·`favicon-16.png` 추가, head 아이콘 link(`shortcut icon` + 32·16 PNG + apple-touch 180) 4종과 `manifest.json` 아이콘 3종·manifest link에 `?v=2` 캐시버스터, sw 캐시 **v11** · feat `df15cc0` · Actions `51872035909` 성공 · 로컬 744 PASS / 0 FAIL · 라이브 147 PASS / 0 FAIL · 두 사이트 비교 시트 `preview/live_favicons_check.png`
- 재무(finance.haebollag.com) 라이브 연결(2026-12-27 07:57): `재무` 카드 `"status": "soon"` 제거 → `"url": "https://finance.haebollag.com"` (나머지 13개 카드·순서·아이콘·파비콘·설치 가이드 불변, 준비 중은 `인사` 1장만) · sw 캐시 **v12** · feat `43ed10e` · Actions `52021465286` 성공 · `finance.haebollag.com` HTTP 200 확인(해볼락 재무 페이지) · 로컬 744 PASS / 0 FAIL · 라이브 151 PASS / 0 FAIL · 라이브 카드 `a.card[href="https://finance.haebollag.com"]`(준비 중 배지 없음) · 스크린샷 `preview/live_work_finance_live.png` (390×844), `preview/live_work_finance_live_mobile_full.png`, `preview/live_work_finance_live_desktop.png` (1280×800) · monday.com `재무` 할 일(2943955756)은 Google 시트 실연동 전이라 미완료 유지
- 인사(hr.haebollag.com) 라이브 연결(2026-12-27 11:40): `인사` 카드 `"status": "soon"` 제거 → `"url": "https://hr.haebollag.com"` (**준비 중 카드 0개** — 전 카드 14개 라이브 링크, 나머지 13개 카드·순서·아이콘·파비콘·설치 가이드 불변) · sw 캐시 **v13** · feat `762089d` · Actions `52045563296` 성공 · `hr.haebollag.com` HTTP 200 확인(해볼락 인사 페이지) · 로컬 744 PASS / 0 FAIL · 라이브 159 PASS / 0 FAIL · 라이브 카드 `a.card[href="https://hr.haebollag.com"]` 클릭 → 새 창 hr.haebollag.com 정상 오픈 확인 · 스크린샷 `preview/live_work_hr_live.png` (390×844) · monday.com `인사` 할 일(2943928260)은 실데이터·근로계약서 연동 전이라 미완료 유지
- 같은 창 이동 전환(2026-12-27 12:25): 카드를 누르면 전부 새 창이 열리던 것을 **내부 앱은 같은 창 이동, 외부/별도 서비스만 새 창**으로 구분 — `apps.json`에 `내부결재`·`monday.com`·`Google 공유 드라이브`·`빠망아 도와줘!` 4개만 `"newTab": true`, 나머지 10개 카드(메인 2 포함)는 필드 없음=같은 창(재고 관리·먼데이 메모장·재무·인사·해볼락 홈페이지·진안 포털·진안 그룹 내부 앱 4개), `index.html`은 `newTab === true`일 때만 `target="_blank" rel="noopener noreferrer"`·aria에 `새 창에서 열기`, sw 캐시 **v13→v14** · feat `e99838a` · Actions `52050224039` 성공 · 로컬 **795 PASS / 0 FAIL** · 라이브 **179 PASS / 0 FAIL** · 라이브 카드 14개 target/rel 전수 검사 · 라이브 클릭: `인사` 같은 탭 이동(hr.haebollag.com·새 탭 0) · `빠망아 도와줘!` 새 탭(pay.jin-an.kr→ppamang.netlify.app·업무 포털 탭 유지) · 스크린샷 `preview/live_work_papercraft_mobile.png`, `preview/live_work_grouped_mobile.png`

- 이름 변경(2026-12-28 07:18): jin-an 그룹 `apply` 카드 이름을 **`진안 구인·지원사업`**으로 바꿈(apps.json) · sw 캐시 **v14→v15** · feat `714bd3e` · Actions `52179315520` 성공 · 로컬 **795 PASS / 0 FAIL** · 라이브는 Cloudflare Access 로그인(302) 뒤라 바깥에서 `verify_live.py` 불가 → Azure 기본 주소 `https://brave-coast-047756e10.3.azurestaticapps.net`에서 배포본 확인 **23 PASS / 0 FAIL**(apps.json 이름·sw v15·카드 이름 320/390/430/1280 1줄·말줄임 없음·가로 넘침 0) · `verify_live.py`에 390 카드 이름 1줄 검사 추가 · 스크린샷 `preview/live_work_apply_renamed_mobile.png`, `preview/live_work_apply_renamed_desktop.png`
- 내부결재 새 창 해제(2026-12-29): `apps.json`에서 `내부결재`(approval.haebollag.com) 카드의 `"newTab": true` 제거 → 같은 창 이동 · 새 창 유지 3개(`monday.com`·`Google 공유 드라이브`·`빠망아 도와줘!`) · sw 캐시 **v15→v16** · feat `7842ed4` · Actions `52408740919` 성공(`Deploy to Cloudflare Pages`) · Cloudflare Pages 배포 `948b5001`(production · deploy success · alias `work.haebollag.com`) · 로컬 **795 PASS / 0 FAIL** · 라이브(Access OTP 로그인 후) **30 PASS / 0 FAIL**: 라이브 `apps.json`·`sw.js` v16·`index.html` 로컬과 바이트 일치, 390에서 카드 14개 target/rel 전수 검사(`내부결재` target/rel 없음·aria `새 창` 없음, 새 창은 3개만), `내부결재` 클릭 → 같은 탭 이동(approval.haebollag.com·새 탭 0) · 스크린샷 `preview/live_work_approval_same_tab.png`

## 로컬 검증 결과
- `test/run.log` → 795 PASS / 0 FAIL
- `test/live.log` → 179 PASS / 0 FAIL

## 배포 절차 요약
1. GitHub `haebollag/haebollag-work`(public) 생성 → pickle GitHub App에 이 저장소 1개만 추가 → 초기 커밋 푸시
2. Azure Portal에서 정적 웹 앱 `haebollag-work`(Free, GitHub 소스 haebollag/haebollag-work·main·앱 위치 `/`·출력 위치 `.`) 생성 → Azure가 워크플로를 커밋하고 Actions가 자동 배포
3. Squarespace DNS에 `CNAME work → 기본 주소` 1건 추가 → Azure 사용자 지정 도메인 `work.haebollag.com` 추가 → 인증서 자동 발급
