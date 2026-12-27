#!/usr/bin/env python3
"""해볼락 업무 포털 라이브 검증 — https://work.haebollag.com
HTTP/인증서/헤더/파일 일치/manifest/SW + Playwright 모바일·데스크톱 스크린샷."""
import hashlib, json, os, socket, ssl, sys, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

ROOT = '/workspace/haebollag-work'
PREVIEW = os.path.join(ROOT, 'preview')
os.makedirs(PREVIEW, exist_ok=True)
URL = 'https://work.haebollag.com'
HOST = 'work.haebollag.com'
TOTAL_CARDS = 14
TOTAL_LINKS = 14
TOTAL_SOON = 0

class T:
    def __init__(self):
        self.p = 0; self.f = 0; self.fails = []
    def ok(self, cond, msg):
        if cond: self.p += 1
        else:
            self.f += 1; self.fails.append(msg); print('  FAIL:', msg)

t = T()

def get(path='', timeout=15, redirect=True):
    req = urllib.request.Request(URL + path, headers={'User-Agent': 'haebollag-work-verify/1.0'})
    opener = urllib.request.build_opener(urllib.request.HTTPRedirectHandler() if redirect else NoRedirect)
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None

# ── 1. HTTP 200 · 헤더
st, hdr, body = get('/')
hl = {k.lower(): v for k, v in hdr.items()}
t.ok(st == 200, f'GET / → 200 (실제 {st})')
csp = hl.get('content-security-policy', '')
t.ok("default-src 'self'" in csp and "connect-src 'self'" in csp and "frame-ancestors 'none'" in csp, f'CSP 적용 ({csp[:70]}…)')
t.ok(hl.get('x-content-type-options') == 'nosniff', 'X-Content-Type-Options nosniff')
t.ok(hl.get('x-frame-options') == 'DENY', 'X-Frame-Options DENY')
t.ok('strict-transport-security' in hl, 'HSTS')
t.ok('no-cache' in hl.get('cache-control', ''), f"index cache-control no-cache (실제 {hl.get('cache-control')})")

# ── 2. HTTP → HTTPS 301
try:
    req = urllib.request.Request('http://' + HOST + '/', headers={'User-Agent': 'haebollag-work-verify/1.0'})
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(req, timeout=15) as r:
            code, loc = r.status, r.headers.get('location', '')
    except urllib.error.HTTPError as e:
        code, loc = e.code, e.headers.get('location', '')
    t.ok(code in (301, 308) and loc.startswith('https://' + HOST), f'http → https {code} {loc}')
except Exception as e:
    t.ok(False, f'http→https 확인 실패: {e}')

# ── 3. TLS 인증서
try:
    ctxs = ssl.create_default_context()
    with socket.create_connection((HOST, 443), timeout=15) as raw:
        with ctxs.wrap_socket(raw, server_hostname=HOST) as s:
            cert = s.getpeercert()
            subj = dict(x[0] for x in cert['subject'])
            sans = [v for k, v in cert.get('subjectAltName', ()) if k == 'DNS']
            t.ok(HOST in sans or subj.get('commonName') == HOST, f"인증서 CN/SAN에 {HOST} (CN={subj.get('commonName')}, SAN={sans[:4]})")
            t.ok(s.version() in ('TLSv1.2', 'TLSv1.3'), f"TLS {s.version()}")
            issuer = dict(x[0] for x in cert['issuer'])
            print('  cert:', subj.get('commonName'), '| issuer:', issuer.get('organizationName'), '| ~', cert.get('notAfter'))
            print('  SAN:', sans)
except Exception as e:
    t.ok(False, f'TLS 확인 실패: {e}')

# ── 4. 파일 일치·헤더
for path, fn in [('/', 'index.html'), ('/index.html', 'index.html'), ('/apps.json', 'apps.json'), ('/manifest.json', 'manifest.json'), ('/sw.js', 'sw.js')]:
    st, h, b = get(path)
    local = open(os.path.join(ROOT, fn), 'rb').read()
    hl = {k.lower(): v for k, v in h.items()}
    t.ok(st == 200 and hashlib.sha256(b).hexdigest() == hashlib.sha256(local).hexdigest(), f'{path} 200 · 로컬 {fn} sha256 일치')
    if path == '/sw.js':
        t.ok('no-store' in hl.get('cache-control', ''), f"sw.js no-store (실제 {hl.get('cache-control')})")
    if path == '/apps.json':
        t.ok('no-cache' in hl.get('cache-control', ''), f"apps.json no-cache (실제 {hl.get('cache-control')})")
    if path == '/manifest.json':
        t.ok('application/manifest+json' in hl.get('content-type', '') or 'application/json' in hl.get('content-type', ''), f"manifest content-type ({hl.get('content-type')})")
for ic in ['/icon-192.png', '/icon-512.png', '/icon-maskable-512.png', '/apple-touch-icon.png', '/favicon-32.png', '/favicon-16.png']:
    st, h, b = get(ic)
    t.ok(st == 200 and b[:8] == b'\x89PNG\r\n\x1a\n', f'{ic} 200 PNG')
# favicon.ico 200 · ICO 매직 · 16/32/48 · 로컬 바이트 일치
st, h, bico = get('/favicon.ico')
t.ok(st == 200 and bico[:4] == b'\x00\x00\x01\x00' and int.from_bytes(bico[4:6], 'little') == 3, f'라이브 favicon.ico 200 ICO·3사이즈 ({len(bico)}B)')
t.ok(sorted((bico[6 + 16 * i] or 256) for i in range(3)) == [16, 32, 48], '라이브 favicon.ico 16/32/48 엔트리')
for fn in ['favicon.ico', 'favicon-16.png', 'favicon-32.png', 'apple-touch-icon.png']:
    t.ok(get('/' + fn)[2] == open(os.path.join(ROOT, fn), 'rb').read(), f'라이브 {fn} = 로컬 바이트 일치')
# head 아이콘 link ?v=2 · manifest icons ?v=2 · sw 캐시 v11 · 옛 무버전/SVG 참조 0
lh = get('/')[2].decode('utf-8')
t.ok(all(s in lh for s in ['href="/favicon.ico?v=2"', 'href="/favicon-32.png?v=2"', 'href="/favicon-16.png?v=2"', 'href="/apple-touch-icon.png?v=2"', 'href="/manifest.json?v=2"']), '라이브 head 아이콘·manifest link ?v=2')
t.ok(all(s not in lh for s in ['href="/favicon-32.png"', 'href="/apple-touch-icon.png"', 'href="/manifest.json"', '"/icon.svg"', '"favicon.svg"']), '라이브 head 옛 무버전 아이콘·SVG 참조 없음')
mfl = json.loads(get('/manifest.json')[2])
t.ok([i['src'] for i in mfl.get('icons', [])] == ['/icon-192.png?v=2', '/icon-512.png?v=2', '/icon-maskable-512.png?v=2'], f"라이브 manifest 아이콘 ?v=2 ({[i.get('src') for i in mfl.get('icons', [])]})")
swl = get('/sw.js')[2].decode('utf-8')
t.ok('haebollag-work-v15' in swl and 'haebollag-work-v14' not in swl and 'haebollag-work-v13' not in swl and all(s in swl for s in ['/favicon.ico?v=2', '/favicon-16.png?v=2', '/favicon-32.png?v=2', '/apple-touch-icon.png?v=2']), '라이브 sw.js 캐시 v15 · SHELL 파비콘 ?v=2')
# PWA 아이콘 실제 치수·maskable 12%+ 여백·원형 세이프 존 (새 사진 아이콘)
from io import BytesIO
from PIL import Image
import numpy as np
for fn, sz, opaque in [('icon-192.png', 192, False), ('icon-512.png', 512, False), ('icon-maskable-512.png', 512, True), ('apple-touch-icon.png', 180, True), ('favicon-32.png', 32, False), ('favicon-16.png', 16, False)]:
    st, h, b = get('/' + fn)
    ic = Image.open(BytesIO(b))
    t.ok(ic.size == (sz, sz) and ic.format == 'PNG', f'라이브 {fn} {sz}×{sz} PNG ({ic.size})')
    if opaque:
        t.ok(ic.convert('RGBA').getpixel((0, 0))[3] == 255, f'라이브 {fn} 불투명 풀블리드')
    else:
        t.ok(ic.convert('RGBA').getpixel((0, 0))[3] == 0, f'라이브 {fn} 라운드 모서리')
mk = Image.open(BytesIO(get('/icon-maskable-512.png')[2])).convert('RGB')
t.ok(all(max(abs(mk.getpixel(xy)[k] - c) for k, c in enumerate((246, 239, 226))) <= 2
         for xy in [(8, 256), (256, 8), (503, 256), (256, 503)]), '라이브 maskable 사방 12%+ 여백 #F6EFE2')
ma = np.asarray(mk).astype(int); yy, xx = np.mgrid[0:512, 0:512]
devm = np.abs(ma - np.array((246, 239, 226))).max(axis=2)
rrm = np.sqrt((xx - 255.5) ** 2 + (yy - 255.5) ** 2)
t.ok(float(rrm[devm > 40].max()) <= 512 * 0.40, f'라이브 maskable 원형 세이프 존 안 ({float(rrm[devm > 40].max()):.1f})')

# 종이 크래프트 8종 · 클레이 6종 · 로고 에셋: 무손실 일치 + webp MIME + 캐시 헤더
LIVE_IMGS = ['/assets/logo-work.webp', '/assets/paper-homepage.webp', '/assets/paper-approval.webp', '/assets/paper-stock.webp', '/assets/paper-monday-memo.webp',
             '/assets/paper-monday.webp', '/assets/paper-drive.webp', '/assets/paper-finance.webp', '/assets/paper-hr.webp',
             '/assets/clay-portal.webp', '/assets/clay-bus.webp', '/assets/clay-calendar.webp', '/assets/clay-apply.webp', '/assets/clay-issue.webp', '/assets/clay-pay.webp']
for p in LIVE_IMGS:
    st, h, b = get(p)
    hl = {k.lower(): v for k, v in h.items()}
    local = open(os.path.join(ROOT, p.lstrip('/')), 'rb').read()
    t.ok(st == 200 and b == local and b[:4] == b'RIFF', f'라이브 {p} 200 · 로컬과 바이트 일치 ({len(b)}B)')
    t.ok(hl.get('content-type', '').startswith('image/webp'), f'라이브 {p} content-type {hl.get("content-type")}')
    t.ok('max-age' in hl.get('cache-control', ''), f'라이브 {p} cache-control {hl.get("cache-control")}')

cp_im = Image.open(BytesIO(get('/assets/clay-portal.webp')[2])).convert('RGB')
cc_im = Image.open(BytesIO(get('/assets/clay-calendar.webp')[2])).convert('RGB')
cp_diff = float(np.abs(np.asarray(cp_im).astype(int) - np.asarray(cc_im).astype(int)).mean())
t.ok(cp_diff > 25, f'라이브 진안 포털 카드 ≠ 진안 달력 아이콘 (평균 차 {cp_diff:.1f})')
wmdev = int(np.abs(np.asarray(cp_im).astype(int)[226:256, 230:256] - np.array((246, 242, 230))).max())
t.ok(wmdev <= 5, f'라이브 진안 포털 카드 워터마크 자리 잔여 0 (최대 편차 {wmdev})')

st, h, b = get('/apps.json')
apps = json.loads(b)
t.ok([g['title'] for g in apps['groups']] == ['haebollag.com', 'jin-an.kr'], '라이브 apps.json 도메인 그룹 2개 (haebollag.com · jin-an.kr)')
t.ok([g['subtitle'] for g in apps['groups']] == ['해볼락 사내·홈페이지', '진안 주민용 로컬 앱'], '라이브 apps.json 그룹 부제')
t.ok([g['main']['name'] for g in apps['groups']] == ['해볼락 홈페이지', '진안 포털'], '라이브 apps.json 메인 카드')
t.ok([len(g['apps']) for g in apps['groups']] == [7, 5], '라이브 apps.json 하위 앱 수 7·5')
t.ok([a['name'] for a in apps['groups'][1]['apps']] == ['진안 버스', '진안 달력', '진안 구인·지원사업', '진안 현안 따라가기', '빠망아 도와줘!'], f"라이브 apps.json jin-an 그룹 순서: {[a['name'] for a in apps['groups'][1]['apps']]}")
t.ok([(a['name'], a.get('status'), a.get('url')) for a in apps['groups'][0]['apps'][-2:]] == [('재무', None, 'https://finance.haebollag.com'), ('인사', None, 'https://hr.haebollag.com')], '라이브 apps.json haebollag 끝에 재무(열린 링크 finance.haebollag.com)·인사(열린 링크 hr.haebollag.com)')
t.ok(sum(1 for g in apps['groups'] for a in [g['main']] + g['apps'] if a.get('status') == 'soon' or not a.get('url')) == 0, '라이브 apps.json 준비 중 카드 0개 (열린 링크 14개)')
t.ok([a['desc'] for a in apps['groups'][0]['apps'][-2:]] == ['매출·매입 · 자금 흐름 · 손익 결산', '직원 정보 · 4대 보험 · 급여 대장'], '라이브 apps.json 재무·인사 desc 일치')
t.ok([a['name'] for a in apps['groups'][0]['apps'][:5]] == ['내부결재', '재고 관리', '먼데이 메모장', 'monday.com', 'Google 공유 드라이브'], '라이브 apps.json haebollag 기존 5개 순서 불변')

# 연결 대상 재무 앱 finance.haebollag.com HTTP 200 · 해볼락 재무 페이지
try:
    freq = urllib.request.Request('https://finance.haebollag.com/', headers={'User-Agent': 'haebollag-work-verify/1.0'})
    with urllib.request.urlopen(freq, timeout=20) as r:
        fst, fbody = r.status, r.read(16384)
    t.ok(fst == 200 and b'<html' in fbody.lower() and '해볼락 재무'.encode('utf-8') in fbody, f'finance.haebollag.com 200 · 해볼락 재무 페이지 (실제 {fst})')
except Exception as e:
    t.ok(False, f'finance.haebollag.com 확인 실패: {e}')

# 연결 대상 인사 앱 hr.haebollag.com HTTP 200 · 해볼락 인사 페이지
try:
    hreq = urllib.request.Request('https://hr.haebollag.com/', headers={'User-Agent': 'haebollag-work-verify/1.0'})
    with urllib.request.urlopen(hreq, timeout=20) as r:
        hst, hbody = r.status, r.read(16384)
    t.ok(hst == 200 and b'<html' in hbody.lower() and '해볼락 인사'.encode('utf-8') in hbody, f'hr.haebollag.com 200 · 해볼락 인사 페이지 (실제 {hst})')
except Exception as e:
    t.ok(False, f'hr.haebollag.com 확인 실패: {e}')

# DOM 순서대로 카드 목록(메인 → 하위 앱)과 링크 href 기대값
ordered = []
for g in apps['groups']:
    ordered.append(g['main'])
    ordered.extend(g['apps'])
expected_links = [a['url'] for a in ordered if a.get('status') != 'soon' and a.get('url')]

console_errors = []; page_errors = []; failed_reqs = []

with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)

    # 모바일 390×844 라이트
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, color_scheme='light')
    page = ctx.new_page()
    page.on('console', lambda m: console_errors.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: page_errors.append(str(e)))
    page.on('requestfailed', lambda r: failed_reqs.append(r.url))
    page.goto(URL + '/', wait_until='domcontentloaded')
    page.wait_for_function("(n) => document.querySelectorAll('#app .card').length === n", arg=TOTAL_CARDS, timeout=15000)
    t.ok(page.inner_text('h1') == '해볼락 업무 포털', '라이브 h1')
    # 헤더 로고 타일 — logo-work.webp
    lg = page.locator('.logo img')
    t.ok(lg.count() == 1 and lg.get_attribute('src') == '/assets/logo-work.webp', '라이브 헤더 로고 img logo-work.webp')
    t.ok(page.locator('.logo svg').count() == 0, '라이브 헤더 기존 SVG 로고 제거')
    t.ok(lg.is_visible(), '라이브 헤더 로고 보임')
    lgst = lg.evaluate('e => [e.naturalWidth, e.naturalHeight, e.complete]')
    t.ok(lgst == [256, 256, True], f'라이브 헤더 로고 로드 256×256 ({lgst})')
    lgb = page.locator('.logo').bounding_box()
    t.ok(lgb and abs(lgb['width'] - 46) <= 0.5 and abs(lgb['height'] - 46) <= 0.5, f'라이브 390 헤더 로고 타일 46×46 ({lgb})')
    t.ok(page.locator('.logo').evaluate("e => getComputedStyle(e).borderRadius") == '15px' and page.locator('.logo').evaluate("e => getComputedStyle(e).overflow") == 'hidden', '라이브 390 헤더 로고 라운드 15px·overflow hidden')
    t.ok(lg.evaluate('e => getComputedStyle(e).objectFit') == 'cover', '라이브 헤더 로고 object-fit cover')
    t.ok(page.locator('#app .card').count() == TOTAL_CARDS and page.locator('#app a.card').count() == TOTAL_LINKS, f'라이브 카드 {TOTAL_CARDS}개(링크 {TOTAL_LINKS}·준비중 {TOTAL_CARDS - TOTAL_LINKS})')
    t.ok(page.locator('#app .card.soon').count() == TOTAL_SOON and page.locator('#app .badge').count() == TOTAL_SOON, f'라이브 준비 중 카드·배지 {TOTAL_SOON}개 (soon={page.locator("#app .card.soon").count()}, badge={page.locator("#app .badge").count()})')
    soon_names = page.evaluate("() => [...document.querySelectorAll('#app .card.soon h3')].map(h => h.textContent)")
    t.ok(soon_names == [], f'라이브 준비 중 카드 이름 {soon_names}')
    soon_badges = page.evaluate("() => [...document.querySelectorAll('#app .card.soon .badge')].map(b => b.textContent)")
    t.ok(soon_badges == [] and page.locator('#app .card.soon[aria-disabled="true"]').count() == 0 and page.locator('#app .badge').count() == 0, f'라이브 준비 중 배지·비활성 없음 {soon_badges}')
    t.ok(page.locator('#app .group[data-group="haebollag"] .card.soon').count() == 0 and page.locator('#app .group[data-group="jin-an"] .card.soon').count() == 0, '라이브 준비 중 카드 0개 (haebollag·jin-an 모두)')
    # 인사 카드: 준비 중 딱지·배지 없이 hr.haebollag.com 라이브 링크
    hcard = page.locator('#app .group[data-group="haebollag"] a.card[href="https://hr.haebollag.com"]')
    t.ok(hcard.count() == 1 and 'soon' not in (hcard.get_attribute('class') or '') and hcard.locator('.badge').count() == 0, f'라이브 인사 카드 → https://hr.haebollag.com 링크·준비 중 딱지 없음 (count={hcard.count()})')
    t.ok(hcard.locator('h3').inner_text() == '인사' and hcard.get_attribute('target') is None, '라이브 인사 카드 이름·같은 창 링크(target 없음)')
    t.ok(hcard.locator('.icon img').get_attribute('src') == '/assets/paper-hr.webp', '라이브 인사 카드 종이 크래프트 아이콘 paper-hr.webp')
    # 재무 카드: 준비 중 딱지·배지 없이 finance.haebollag.com 라이브 링크
    fcard = page.locator('#app .group[data-group="haebollag"] a.card[href="https://finance.haebollag.com"]')
    t.ok(fcard.count() == 1 and 'soon' not in (fcard.get_attribute('class') or '') and fcard.locator('.badge').count() == 0, f'라이브 재무 카드 → https://finance.haebollag.com 링크·준비 중 딱지 없음 (count={fcard.count()})')
    t.ok(fcard.locator('h3').inner_text() == '재무' and fcard.get_attribute('target') is None, '라이브 재무 카드 이름·같은 창 링크(target 없음)')
    t.ok(page.locator('#app .group[data-group="haebollag"] a.card[href="https://finance.haebollag.com"]').count() == 1 and page.locator('#app .group[data-group="haebollag"] .subs .card').last.locator('h3').inner_text() == '인사', '라이브 haebollag 끝 카드 순서 재무 → 인사')
    t.ok(page.locator('#app .group[data-group="haebollag"] .card').count() == 8, f'라이브 haebollag 그룹 카드 1+7=8개 (실제 {page.locator("#app .group[data-group=\"haebollag\"] .card").count()})')
    t.ok(page.locator('#app .card.main[href="https://jin-an.kr"]').count() == 1, '라이브 진안 포털 메인 카드 → https://jin-an.kr 링크')
    t.ok(page.locator('#app .card.main.soon').count() == 0, '라이브 진안 포털 메인 카드 준비 중 아님')
    t.ok(page.locator('#app .group').count() == 2, '라이브 도메인 그룹 2개')
    titles = page.evaluate("() => [...document.querySelectorAll('#app .group-head h2')].map(h => h.textContent)")
    subtitles = page.evaluate("() => [...document.querySelectorAll('#app .group-head .group-sub')].map(h => h.textContent)")
    t.ok(titles == ['haebollag.com', 'jin-an.kr'], f'라이브 그룹 제목 {titles}')
    t.ok(subtitles == ['해볼락 사내·홈페이지', '진안 주민용 로컬 앱'], f'라이브 그룹 부제 {subtitles}')
    mains = page.evaluate("() => [...document.querySelectorAll('#app .card.main h3')].map(h => h.textContent)")
    t.ok(mains == ['해볼락 홈페이지', '진안 포털'], f'라이브 메인 카드 {mains}')
    names = page.evaluate("() => [...document.querySelectorAll('#app .card h3')].map(h => h.textContent)")
    t.ok(names == [a['name'] for a in ordered], '라이브 카드 이름·순서(메인 → 하위 앱) 일치')
    jin_an_cards = page.evaluate("() => [...document.querySelectorAll('#app .group[data-group=\"jin-an\"] .subs .card h3')].map(h => h.textContent)")
    t.ok(jin_an_cards == ['진안 버스', '진안 달력', '진안 구인·지원사업', '진안 현안 따라가기', '빠망아 도와줘!'], f'라이브 jin-an 하위 앱 순서 {jin_an_cards}')
    issn = page.locator('#app .group[data-group="jin-an"] a.card[href="https://issue.jin-an.kr"] h3')
    t.ok(issn.inner_text() == '진안 현안 따라가기', f'라이브 390 카드 이름 진안 현안 따라가기 ({issn.inner_text()!r})')
    ib = issn.bounding_box()
    t.ok(ib and ib['height'] <= 22, f'라이브 390 진안 현안 따라가기 1줄 ({round(ib["height"], 1) if ib else None}px)')
    iov = issn.evaluate('e => e.scrollWidth - e.clientWidth')
    t.ok(iov <= 1, f'라이브 390 진안 현안 따라가기 말줄임 없음 (overflow {iov}px)')
    apn = page.locator('#app .group[data-group="jin-an"] a.card[href="https://apply.jin-an.kr"] h3')
    t.ok(apn.inner_text() == '진안 구인·지원사업', f'라이브 390 카드 이름 진안 구인·지원사업 ({apn.inner_text()!r})')
    ab = apn.bounding_box()
    t.ok(ab and ab['height'] <= 22, f'라이브 390 진안 구인·지원사업 1줄 ({round(ab["height"], 1) if ab else None}px)')
    aov = apn.evaluate('e => e.scrollWidth - e.clientWidth')
    t.ok(aov <= 1, f'라이브 390 진안 구인·지원사업 말줄임 없음 (overflow {aov}px)')
    t.ok(page.locator('#app .group[data-group="jin-an"] .subs .card').last.locator('h3').inner_text() == '빠망아 도와줘!', '라이브 jin-an 마지막 카드 빠망아 도와줘!')
    hrefs = page.evaluate("() => [...document.querySelectorAll('#app a.card')].map(a => a.getAttribute('href'))")
    t.ok(hrefs == expected_links, '라이브 링크 href 목록 일치')
    # 전 카드 target/rel 전수 검사: 외부/별도 서비스(newTab: true)만 새 창, 나머지(내부 앱)는 같은 창
    tl = page.evaluate("() => [...document.querySelectorAll('#app a.card')].map(a => ({name: a.querySelector('h3').textContent, href: a.getAttribute('href'), target: a.getAttribute('target'), rel: a.getAttribute('rel'), aria: a.getAttribute('aria-label')}))")
    want_new = sorted(a['name'] for a in ordered if a.get('newTab') is True)
    t.ok(want_new == sorted(['내부결재', 'monday.com', 'Google 공유 드라이브', '빠망아 도와줘!']), f'라이브 apps.json newTab true 4개 ({want_new})')
    t.ok(len(tl) == TOTAL_LINKS, f'라이브 링크 카드 {TOTAL_LINKS}개 전수 검사 ({len(tl)})')
    for c in tl:
        if c['name'] in want_new:
            t.ok(c['target'] == '_blank' and 'noopener' in (c['rel'] or '') and 'noreferrer' in (c['rel'] or '') and '새 창에서 열기' in (c['aria'] or ''),
                 f'라이브 새 창 카드 — {c["name"]} (target={c["target"]}, rel={c["rel"]})')
        else:
            t.ok(c['target'] is None and c['rel'] is None and '새 창' not in (c['aria'] or ''),
                 f'라이브 같은 창 카드 — {c["name"]} (target={c["target"]}, rel={c["rel"]})')
    ov = page.evaluate("() => Math.max(document.documentElement.scrollWidth - document.documentElement.clientWidth, document.body.scrollWidth - document.documentElement.clientWidth)")
    t.ok(ov <= 0, f'라이브 390 가로 넘침 0px (실제 {ov})')
    cols = page.evaluate("() => [...document.querySelectorAll('#app .subs .grid')].map(g => getComputedStyle(g).gridTemplateColumns.split(' ').length)")
    t.ok(cols == [2, 2], f'라이브 390 하위 앱 그리드 2열 (실제 {cols})')
    # 이미지 아이콘 14개(종이 크래프트 8 + 클레이 6) 로드·깨짐 0
    imgs = page.evaluate("() => [...document.querySelectorAll('#app .card')].map(c => { const m = c.querySelector('.icon img'); return { name: c.querySelector('h3').textContent, src: m ? m.getAttribute('src') : null, ok: !!(m && m.complete && m.naturalWidth === 256), hasImg: !!(c.querySelector('.icon') && c.querySelector('.icon').classList.contains('has-img')), text: c.querySelector('.icon').textContent, op: m ? parseFloat(getComputedStyle(m).opacity) : null }; })")
    t.ok(len(imgs) == TOTAL_CARDS and all(i['ok'] for i in imgs), f'라이브 이미지 아이콘 {TOTAL_CARDS}개 로드 256px (실패: {[(i["name"], i["src"]) for i in imgs if not i["ok"]]})')
    t.ok(all(i['hasImg'] and i['src'] and i['src'].startswith('/assets/') and i['text'] == '' for i in imgs), '라이브 카드 14개 모두 has-img 타일 + 이모지 텍스트 없음')
    soon_ops = [i['op'] for i in imgs if i['name'] == '인사']
    t.ok(len(soon_ops) == 1 and all(o == 1 for o in soon_ops), f'라이브 인사 카드(열린 링크) 이미지 opacity 1 {soon_ops}')
    t.ok(all(i['op'] == 1 for i in imgs), '라이브 링크 카드 14개 이미지 opacity 1')
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(PREVIEW, 'live_work_papercraft_mobile.png'))
    page.screenshot(path=os.path.join(PREVIEW, 'live_work_new_logo_mobile.png'))
    # SW
    page.evaluate("() => navigator.serviceWorker.ready")
    page.reload(wait_until='load')
    page.wait_for_function("(n) => document.querySelectorAll('#app .card').length === n", arg=TOTAL_CARDS, timeout=15000)
    page.wait_for_function("() => !!navigator.serviceWorker.controller", timeout=15000)
    t.ok(True, '라이브 SW 등록·제어')
    page.wait_for_timeout(400)
    page.screenshot(path=os.path.join(PREVIEW, 'live_work_grouped_mobile.png'))
    page.locator('#app .group[data-group="haebollag"] a.card[href="https://finance.haebollag.com"]').scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    page.screenshot(path=os.path.join(PREVIEW, 'live_work_finance_live.png'))
    page.locator('#app .group[data-group="haebollag"]').screenshot(path=os.path.join(PREVIEW, 'live_work_finance_live_mobile_full.png'))
    # 인사 카드 라이브 링크 스크린샷
    page.locator('#app .group[data-group="haebollag"] a.card[href="https://hr.haebollag.com"]').scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    page.screenshot(path=os.path.join(PREVIEW, 'live_work_hr_live.png'))
    print('  saved live_work_hr_live.png')
    page.locator('#app .group[data-group="jin-an"]').scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    page.screenshot(path=os.path.join(PREVIEW, 'live_work_jinan_reordered.png'))
    page.screenshot(path=os.path.join(PREVIEW, 'live_work_renamed_mobile.png'))
    ctx.close()

    # 데스크톱 1280×800
    ctx = browser.new_context(viewport={'width': 1280, 'height': 800}, color_scheme='light')
    page = ctx.new_page()
    page.on('console', lambda m: console_errors.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: page_errors.append(str(e)))
    page.on('requestfailed', lambda r: failed_reqs.append(r.url))
    page.goto(URL + '/', wait_until='domcontentloaded')
    page.wait_for_function("(n) => document.querySelectorAll('#app .card').length === n", arg=TOTAL_CARDS, timeout=15000)
    ov = page.evaluate("() => Math.max(document.documentElement.scrollWidth - document.documentElement.clientWidth, document.body.scrollWidth - document.documentElement.clientWidth)")
    t.ok(ov <= 0, f'라이브 1280 가로 넘침 0px (실제 {ov})')
    cols = page.evaluate("() => [...document.querySelectorAll('#app .subs .grid')].map(g => getComputedStyle(g).gridTemplateColumns.split(' ').length)")
    t.ok(cols == [5, 5], f'라이브 1280 하위 앱 그리드 5열 (실제 {cols})')
    page.wait_for_timeout(300)
    page.screenshot(path=os.path.join(PREVIEW, 'live_work_grouped_desktop.png'))
    dlgb = page.locator('.logo').bounding_box()
    t.ok(dlgb and abs(dlgb['width'] - 52) <= 0.5 and abs(dlgb['height'] - 52) <= 0.5, f'라이브 1280 헤더 로고 52×52 ({dlgb})')
    t.ok(page.locator('.logo').evaluate("e => getComputedStyle(e).borderRadius") == '17px', '라이브 1280 헤더 로고 라운드 17px')
    t.ok(page.locator('.logo img').evaluate('e => [e.naturalWidth, e.complete]') == [256, True], '라이브 1280 헤더 로고 로드')
    page.screenshot(path=os.path.join(PREVIEW, 'live_work_new_logo_desktop.png'))
    dimgs = page.evaluate("() => [...document.querySelectorAll('#app .icon img')].map(i => i.complete && i.naturalWidth === 256)")
    t.ok(len(dimgs) == TOTAL_CARDS and all(dimgs), f'라이브 1280 이미지 아이콘 {TOTAL_CARDS}개 로드')
    page.screenshot(path=os.path.join(PREVIEW, 'live_work_papercraft_desktop.png'), full_page=True)
    t.ok(page.locator('#app .card.soon').count() == TOTAL_SOON, f'라이브 1280 준비 중 카드 {TOTAL_SOON}개')
    t.ok(page.locator('#app .group[data-group="haebollag"] a.card[href="https://hr.haebollag.com"]').count() == 1, '라이브 1280 인사 카드 hr.haebollag.com 링크')
    page.locator('#app .group[data-group="haebollag"]').screenshot(path=os.path.join(PREVIEW, 'live_work_finance_live_desktop.png'))
    page.screenshot(path=os.path.join(PREVIEW, 'live_work_all_live.png'), full_page=True)
    ctx.close()
    # 라이브 클릭: 내부 앱은 같은 탭 이동 · 빠망아 도와줘!만 새 탭
    print('  클릭 검증: 내부 앱 같은 탭 · 빠망아 도와줘! 새 탭')
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, color_scheme='light', service_workers='block')
    cp = ctx.new_page()
    popups = []
    cp.on('popup', lambda p: popups.append(p))
    cp.goto(URL + '/', wait_until='domcontentloaded')
    cp.wait_for_function("(n) => document.querySelectorAll('#app .card').length === n", arg=TOTAL_CARDS, timeout=15000)
    cp.locator('#app .group[data-group="haebollag"] a.card[href="https://hr.haebollag.com"]').click(no_wait_after=True)
    cp.wait_for_url('https://hr.haebollag.com/**', timeout=15000)
    cp.wait_for_load_state('domcontentloaded')
    cp.wait_for_timeout(400)
    t.ok(cp.url.startswith('https://hr.haebollag.com/'), f'인사 카드 클릭 → 같은 탭 이동 {cp.url}')
    t.ok(len(popups) == 0 and len(ctx.pages) == 1, f'내부 앱(인사) 클릭 새 탭 0 (popups={len(popups)}, pages={len(ctx.pages)})')
    t.ok('해볼락 인사' in cp.title(), f'인사 카드 클릭 → 같은 탭 title: {cp.title()}')
    t.ok(cp.locator('h1').inner_text().strip() == '해볼락 인사', f'인사 카드 클릭 → 같은 탭 h1: {cp.locator("h1").inner_text().strip()}')
    cp.close()
    cp2 = ctx.new_page()
    cp2.goto(URL + '/', wait_until='domcontentloaded')
    cp2.wait_for_function("(n) => document.querySelectorAll('#app .card').length === n", arg=TOTAL_CARDS, timeout=15000)
    with cp2.expect_popup() as pi2:
        cp2.locator('#app a.card[href="https://pay.jin-an.kr"]').click()
    p2 = pi2.value
    p2.wait_for_load_state('domcontentloaded')
    p2.wait_for_timeout(1200)
    t.ok('pay.jin-an.kr' in p2.url or 'ppamang' in p2.url, f'빠망아 도와줘! 클릭 → 새 탭 ({p2.url})')
    t.ok(cp2.url.rstrip('/') == URL, f'빠망아 도와줘! 클릭 후 업무 포털 탭 유지 ({cp2.url})')
    t.ok(len(ctx.pages) == 2, f'빠망아 도와줘! 새 탭 열림 (pages={len(ctx.pages)})')
    ctx.close()

    browser.close()

t.ok(len(console_errors) == 0, f'라이브 콘솔 오류 0 (실제 {len(console_errors)}: {console_errors[:3]})')
t.ok(len(page_errors) == 0, f'라이브 페이지 오류 0 (실제 {len(page_errors)}: {page_errors[:3]})')
t.ok(len(failed_reqs) == 0, f'라이브 실패 요청 0 (실제 {len(failed_reqs)}: {failed_reqs[:3]})')

log = f'해볼락 업무 포털 라이브 검증 ({URL}): {t.p} PASS / {t.f} FAIL\n' + '\n'.join('  FAIL: ' + x for x in t.fails) + '\n'
open(os.path.join(ROOT, 'test', 'live.log'), 'w', encoding='utf-8').write(log)
print(log)
sys.exit(1 if t.f else 0)
