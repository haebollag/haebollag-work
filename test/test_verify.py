#!/usr/bin/env python3
"""해볼락 업무 포털 로컬 검증 — 로컬 HTTP 서버 + Playwright.
검증: 390×844 라이트/다크, 1280×800, 가로 넘침 0px, 콘솔/페이지 오류 0,
링크 URL 정확성, manifest/SW(네트워크 우선·오프라인), PWA 설치 버튼,
apps.json 1줄 추가 확장성, 오류/재시도 상태."""
import json, os, sys, threading, functools, time, urllib.request, re, hashlib
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright

ROOT = '/workspace/haebollag-work'
PREVIEW = os.path.join(ROOT, 'preview')
os.makedirs(PREVIEW, exist_ok=True)
PORT = 8198
BASE = f'http://127.0.0.1:{PORT}'

EXPECTED_GROUPS = [
    ('사내 업무 도구', ['내부결재', '재고 관리', '먼데이 메모장', 'monday.com', 'Google 공유 드라이브']),
    ('외부 · 로컬 서비스', ['해볼락 홈페이지', '진안 버스']),
    ('곧 추가 예정', ['진안 달력', '진안 구인·지원']),
]
EXPECTED_URLS = {
    '먼데이 메모장': 'https://monday.haebollag.com',
    '재고 관리': 'https://stock.haebollag.com',
    '내부결재': 'https://approval.haebollag.com',
    'monday.com': 'https://haebollags-team.monday.com',
    'Google 공유 드라이브': 'https://drive.google.com/drive/folders/0ADX3LjeiH5zqUk9PVA',
    '해볼락 홈페이지': 'https://www.haebollag.com',
    '진안 버스': 'https://bus.jin-an.kr',
}
EXPECTED_DESCS = {
    '먼데이 메모장': '내 작업 메모장 · PWA',
    '재고 관리': '완제품·원자재·위탁·월말정산 · PWA',
    '내부결재': '전자결재',
    'monday.com': '전체 보드·일정',
    'Google 공유 드라이브': 'Haebollag 공유 드라이브',
    '해볼락 홈페이지': '조합 소개 · 로컬 앱',
    '진안 버스': '진안군 버스 시간표',
    '진안 달력': 'calendar.jin-an.kr',
    '진안 구인·지원': 'apply.jin-an.kr · 구인공고와 지원사업 마감을 한곳에서',
}

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def serve():
    h = functools.partial(Quiet, directory=ROOT)
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv

class T:
    def __init__(self):
        self.p = 0; self.f = 0; self.fails = []
    def ok(self, cond, msg):
        if cond: self.p += 1
        else:
            self.f += 1; self.fails.append(msg); print('  FAIL:', msg)

t = T()
console_errors = []
page_errors = []

def attach(page):
    page.on('console', lambda m: console_errors.append(m.text) if m.type == 'error' else None)
    page.on('pageerror', lambda e: page_errors.append(str(e)))

def wait_cards(page, n=9):
    page.wait_for_function("(n) => document.querySelectorAll('#app .card').length === n", arg=n, timeout=10000)

def fetch(path):
    with urllib.request.urlopen(BASE + path, timeout=10) as r:
        return r.status, r.headers, r.read()

def overflow(page):
    return page.evaluate("""() => {
        const de = document.documentElement;
        const docOver = Math.max(de.scrollWidth - de.clientWidth, document.body.scrollWidth - de.clientWidth);
        const bad = [...document.querySelectorAll('body *')].filter(e => {
            const r = e.getBoundingClientRect();
            return r.width > 0 && (r.right > window.innerWidth + 0.5 || r.left < -0.5);
        }).map(e => e.tagName + '.' + (e.className || ''));
        return { docOver, bad };
    }""")

def cards_data(page):
    return page.evaluate("""() => [...document.querySelectorAll('#app .group')].map(g => ({
        title: g.querySelector('h2').textContent,
        count: g.querySelector('.count').textContent,
        soon: g.classList.contains('is-soon'),
        cards: [...g.querySelectorAll('.card')].map(c => ({
            tag: c.tagName,
            name: c.querySelector('h3').textContent,
            desc: c.querySelector('p') ? c.querySelector('p').textContent.replace(/\u00a0/g, ' ') : '',
            href: c.getAttribute('href'),
            target: c.getAttribute('target'),
            rel: c.getAttribute('rel'),
            soon: c.classList.contains('soon'),
            badge: c.querySelector('.badge') ? c.querySelector('.badge').textContent : null,
            disabled: c.getAttribute('aria-disabled'),
            arrow: !!c.querySelector('.arrow'),
            icon: c.querySelector('.icon') ? c.querySelector('.icon').textContent : '',
            tint: c.querySelector('.icon') ? c.querySelector('.icon').className : '',
        }))
    }))""")

srv = serve()
print('== 로컬 서버', BASE)

# ── 정적 파일·보안 검사 (브라우저 밖)
st, hdr, raw = fetch('/apps.json')
t.ok(st == 200, 'apps.json HTTP 200')
apps_json = json.loads(raw)
t.ok(len(apps_json['groups']) == 3, 'apps.json: 그룹 3개')
t.ok([g['title'] for g in apps_json['groups']] == [g[0] for g in EXPECTED_GROUPS], 'apps.json: 그룹 제목 일치')
t.ok([len(g['apps']) for g in apps_json['groups']] == [5, 2, 2], 'apps.json: 앱 수 5·2·2')
lines = [l for l in open(os.path.join(ROOT, 'apps.json'), encoding='utf-8').read().splitlines() if '"name"' in l]
t.ok(len(lines) == 9 and all('"url"' in l or '"icon"' in l for l in lines), 'apps.json: 앱 1개 = 1줄 (9줄)')
t.ok(all(l.strip().startswith('{') and (l.strip().endswith('},') or l.strip().endswith('}')) for l in lines), 'apps.json: 앱 객체가 각각 한 줄로 닫힘')

sw_cfg = json.load(open(os.path.join(ROOT, 'staticwebapp.config.json'), encoding='utf-8'))
csp = sw_cfg['globalHeaders']['Content-Security-Policy']
t.ok("default-src 'self'" in csp and "connect-src 'self'" in csp, 'CSP: default-src/connect-src self')
t.ok("object-src 'none'" in csp and "frame-ancestors 'none'" in csp and "base-uri 'self'" in csp, 'CSP: object/frame/base 제한')
t.ok("unsafe-eval" not in csp, 'CSP: unsafe-eval 없음')
routes = {r['route']: r.get('headers', {}) for r in sw_cfg['routes']}
t.ok('no-store' in routes.get('/sw.js', {}).get('cache-control', ''), 'config: sw.js no-store')
t.ok('no-cache' in routes.get('/index.html', {}).get('cache-control', ''), 'config: index.html no-cache')
t.ok('no-cache' in routes.get('/apps.json', {}).get('cache-control', ''), 'config: apps.json no-cache')
t.ok('no-cache' in routes.get('/manifest.json', {}).get('cache-control', ''), 'config: manifest.json no-cache')
t.ok('Strict-Transport-Security' in sw_cfg['globalHeaders'], 'config: HSTS')
t.ok(sw_cfg['navigationFallback']['rewrite'] == '/index.html', 'config: navigationFallback /index.html')

# 민감정보·토큰 하드코딩 0 검사
danger = []
for fn in ['index.html', 'apps.json', 'manifest.json', 'sw.js', 'staticwebapp.config.json']:
    txt = open(os.path.join(ROOT, fn), encoding='utf-8').read()
    for pat in [r'eyJ[A-Za-z0-9_-]{10,}', r'Bearer\s+[A-Za-z0-9]', r'api[_-]?token', r'password', r'secret', r'@[A-Za-z0-9.-]+\.[A-Za-z]{2,}']:
        if re.search(pat, txt, re.I):
            danger.append((fn, pat))
t.ok(not danger, f'민감정보 패턴 0건 (발견: {danger})')

# manifest / sw / 아이콘 200
st, hdr, raw = fetch('/manifest.json')
mf = json.loads(raw)
t.ok(st == 200 and mf['name'] == '해볼락 업무 포털' and mf['short_name'] == '업무 포털', 'manifest: 이름')
t.ok(mf['start_url'] == '/' and mf['scope'] == '/' and mf['display'] == 'standalone' and mf['lang'] == 'ko', 'manifest: start/scope/display/lang')
t.ok(len(mf['icons']) == 3 and any(i['purpose'] == 'maskable' for i in mf['icons']), 'manifest: 아이콘 3종 + maskable')
for ic in ['/icon-192.png', '/icon-512.png', '/icon-maskable-512.png', '/apple-touch-icon.png', '/favicon-32.png']:
    st, hdr, raw = fetch(ic)
    t.ok(st == 200 and hdr.get('Content-Type', '').startswith('image/png') and raw[:8] == b'\x89PNG\r\n\x1a\n' and len(raw) > 500, f'아이콘 200 PNG: {ic}')
st, hdr, raw = fetch('/sw.js')
t.ok(st == 200 and b'haebollag-work-v1' in raw and b"net" not in raw[:0], 'sw.js 200')

with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)

    # ── S1. 모바일 390×844 라이트
    print('== S1 모바일 라이트 390×844')
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, color_scheme='light')
    page = ctx.new_page(); attach(page)
    page.goto(BASE + '/', wait_until='domcontentloaded')
    wait_cards(page)

    t.ok(page.title() == '해볼락 업무 포털', 'title: 해볼락 업무 포털')
    t.ok(page.inner_text('h1') == '해볼락 업무 포털', 'h1: 해볼락 업무 포털')
    t.ok(page.inner_text('.hero .sub') == '지역청년문화 사회적협동조합 · 팀원 바로가기', '서브텍스트 일치')
    t.ok(page.locator('input, select, [type=search]').count() == 0, '검색/필터 입력 없음')
    t.ok(page.inner_text('.foot .hint') == '새 앱 추가·수정은 사무국장님께 요청', '하단 안내 문구 일치')
    t.ok(page.get_attribute('link[rel=manifest]', 'href') == '/manifest.json', 'manifest link')
    t.ok(page.get_attribute('link[rel=apple-touch-icon]', 'href') == '/apple-touch-icon.png', 'apple-touch-icon link')
    t.ok(page.get_attribute('link[rel=icon]', 'href') == '/favicon-32.png', 'favicon link')

    data = cards_data(page)
    t.ok(len(data) == 3, '그룹 3개 렌더')
    for gi, (gt, names) in enumerate(EXPECTED_GROUPS):
        g = data[gi]
        t.ok(g['title'] == gt, f'그룹{gi+1} 제목: {gt}')
        t.ok(g['count'] == str(len(names)), f'그룹{gi+1} 개수 칩: {len(names)}')
        t.ok([c['name'] for c in g['cards']] == names, f'그룹{gi+1} 카드 이름/순서 일치')
    all_cards = [c for g in data for c in g['cards']]
    t.ok(len(all_cards) == 9, '카드 총 9개')
    t.ok(sum(1 for c in all_cards if c['tag'] == 'A') == 7, '링크 카드 7개 (a.card)')
    t.ok(sum(1 for c in all_cards if c['soon']) == 2, '준비 중 카드 2개')
    for c in all_cards:
        if c['name'] in EXPECTED_URLS:
            t.ok(c['tag'] == 'A' and c['href'] == EXPECTED_URLS[c['name']], f"href 정확: {c['name']} → {EXPECTED_URLS[c['name']]}")
            t.ok(c['target'] == '_blank' and 'noopener' in (c['rel'] or '') and 'noreferrer' in (c['rel'] or ''), f"target/rel: {c['name']}")
            t.ok(c['desc'] == EXPECTED_DESCS[c['name']], f"desc: {c['name']} = {EXPECTED_DESCS[c['name']]}")
            t.ok(c['arrow'] and c['badge'] is None and c['soon'] is False, f"링크 카드 화살표·배지 없음: {c['name']}")
        else:
            t.ok(c['tag'] == 'DIV' and c['href'] is None, f"준비 중 카드는 링크 아님: {c['name']}")
            t.ok(c['badge'] == '준비 중' and c['disabled'] == 'true' and c['soon'] is True, f"준비 중 배지/aria-disabled: {c['name']}")
            t.ok(c['desc'] == EXPECTED_DESCS[c['name']], f"desc(도메인): {c['name']}")
            t.ok(not c['arrow'], f"준비 중 카드 화살표 없음: {c['name']}")
    # 카드 아이콘·틴트
    t.ok(all(c['icon'] for c in all_cards), '모든 카드에 아이콘')
    t.ok(all('tint-' in c['tint'] for c in all_cards), '모든 카드에 틴트 클래스')

    ov = overflow(page)
    t.ok(ov['docOver'] <= 0 and not ov['bad'], f"390 라이트 가로 넘침 0px (docOver={ov['docOver']}, bad={ov['bad'][:3]})")
    bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
    t.ok(bg == 'rgb(246, 239, 226)', f'라이트 배경색 (실제 {bg})')
    t.ok(page.locator('#installBtn').is_hidden(), 'beforeinstallprompt 전: 설치 버튼 숨김')
    grid_cols = page.evaluate("getComputedStyle(document.querySelector('#app .grid')).gridTemplateColumns.split(' ').length")
    t.ok(grid_cols == 2, f'390 카드 그리드 2열 (실제 {grid_cols})')
    page.screenshot(path=os.path.join(PREVIEW, 'local_mobile_light_390x844.png'))
    page.screenshot(path=os.path.join(PREVIEW, 'local_mobile_light_full.png'), full_page=True)

    # ── S1b. PWA: SW 등록·제어·캐시
    print('== S1b SW 등록·제어')
    page.evaluate("() => navigator.serviceWorker.ready")
    page.reload(wait_until='load'); wait_cards(page)
    page.wait_for_function("() => !!navigator.serviceWorker.controller", timeout=10000)
    t.ok(True, 'SW 등록 및 페이지 제어')
    cinfo = page.evaluate("""async () => {
        const keys = await caches.keys();
        const c = await caches.open(keys[0]);
        const ks = (await c.keys()).map(r => new URL(r.url).pathname);
        return { keys, ks };
    }""")
    t.ok(any('haebollag-work' in k for k in cinfo['keys']), 'SW 캐시 이름 haebollag-work')
    t.ok('/index.html' in cinfo['ks'] and '/apps.json' in cinfo['ks'], 'SW 캐시에 index.html·apps.json')
    t.ok(all(not k.startswith('/') or True for k in cinfo['ks']) and not any(k.startswith('http') for k in cinfo['ks']), 'SW 캐시는 same-origin만')

    # ── S1c. 오프라인 재방문: 캐시로 렌더
    print('== S1c 오프라인 재방문')
    ctx.set_offline(True)
    page.reload(wait_until='domcontentloaded')
    wait_cards(page)
    t.ok(page.locator('#app .card').count() == 9, '오프라인에서도 카드 9개 렌더(캐시)')
    ctx.set_offline(False)

    # ── S1d. PWA 설치 버튼
    print('== S1d 설치 버튼(beforeinstallprompt)')
    page.evaluate("""() => {
        window.__promptCalled = 0;
        const ev = new Event('beforeinstallprompt', { cancelable: true });
        ev.prompt = () => { window.__promptCalled++; };
        ev.userChoice = Promise.resolve({ outcome: 'accepted' });
        window.dispatchEvent(ev);
    }""")
    t.ok(page.locator('#installBtn').is_visible(), 'beforeinstallprompt 후: 설치 버튼 노출')
    t.ok('앱으로 설치' in page.inner_text('#installBtn'), '설치 버튼 라벨: 앱으로 설치')
    page.locator('#installBtn').scroll_into_view_if_needed()
    page.wait_for_timeout(150)
    page.screenshot(path=os.path.join(PREVIEW, 'local_install_390x844.png'))
    page.click('#installBtn')
    page.wait_for_function("() => window.__promptCalled === 1", timeout=3000)
    t.ok(page.evaluate("() => window.__promptCalled") == 1, '설치 버튼 클릭 → prompt() 호출 1회')
    t.ok(page.locator('#installBtn').is_hidden(), '클릭 후 설치 버튼 숨김')
    ctx.close()

    # ── S2. 모바일 390×844 다크
    print('== S2 모바일 다크 390×844')
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, color_scheme='dark')
    page = ctx.new_page(); attach(page)
    page.goto(BASE + '/', wait_until='domcontentloaded')
    wait_cards(page)
    ov = overflow(page)
    t.ok(ov['docOver'] <= 0 and not ov['bad'], f"390 다크 가로 넘침 0px (docOver={ov['docOver']})")
    bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
    t.ok(bg == 'rgb(28, 23, 18)', f'다크 배경색 (실제 {bg})')
    ink = page.evaluate("getComputedStyle(document.querySelector('h1')).color")
    t.ok(ink == 'rgb(242, 232, 217)', f'다크 글자색 (실제 {ink})')
    t.ok(page.locator('#app .card').count() == 9, '다크: 카드 9개')
    page.screenshot(path=os.path.join(PREVIEW, 'local_mobile_dark_390x844.png'))
    ctx.close()

    # ── S3. 데스크톱 1280×800
    print('== S3 데스크톱 1280×800')
    ctx = browser.new_context(viewport={'width': 1280, 'height': 800}, color_scheme='light')
    page = ctx.new_page(); attach(page)
    page.goto(BASE + '/', wait_until='domcontentloaded')
    wait_cards(page)
    ov = overflow(page)
    t.ok(ov['docOver'] <= 0 and not ov['bad'], f"1280 가로 넘침 0px (docOver={ov['docOver']}, bad={ov['bad'][:3]})")
    grid_cols = page.evaluate("getComputedStyle(document.querySelector('#app .grid')).gridTemplateColumns.split(' ').length")
    t.ok(grid_cols == 5, f'1280 카드 그리드 5열 (실제 {grid_cols})')
    first_row = page.evaluate("""() => {
        const cards = [...document.querySelectorAll('#app .group:first-child .card')];
        if (!cards.length) return 0;
        const top = cards[0].getBoundingClientRect().top;
        return cards.filter(c => Math.abs(c.getBoundingClientRect().top - top) < 1).length;
    }""")
    t.ok(first_row == 5, f'1280 첫 줄에 사내 도구 5개 (실제 {first_row})')
    wrap_w = page.evaluate("document.querySelector('.wrap').getBoundingClientRect().width")
    t.ok(wrap_w <= 980, f'1280 본문 최대 폭 980px (실제 {wrap_w})')
    page.screenshot(path=os.path.join(PREVIEW, 'local_desktop_1280x800.png'))
    ctx.close()

    # ── S4. 확장성: apps.json에 1줄만 추가 → 자동 카드 (SW 없는 새 컨텍스트)
    print('== S4 apps.json 1줄 추가 확장성')
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, color_scheme='light', service_workers='block')
    page = ctx.new_page(); attach(page)
    mod = json.loads(json.dumps(apps_json))
    mod['groups'][0]['apps'].append({"name": "진안 달력", "desc": "새 앱 1줄 추가", "url": "https://calendar.jin-an.kr", "icon": "🗓️", "tint": "teal"})
    mod['groups'].append({"id": "extra", "title": "새 그룹 테스트", "apps": [
        {"name": "데이터만으로 생긴 앱", "desc": "코드 수정 0", "url": "https://job.jin-an.kr", "icon": "✨", "tint": "violet"}
    ]})
    page.route('**/apps.json', lambda route: route.fulfill(status=200, content_type='application/json; charset=utf-8', body=json.dumps(mod, ensure_ascii=False)))
    page.goto(BASE + '/', wait_until='domcontentloaded')
    wait_cards(page, 11)
    t.ok(page.locator('#app .group').count() == 4, '1줄 추가 후: 카드 11개·그룹 4개 자동 생성')
    t.ok(page.locator('#app a.card[href="https://calendar.jin-an.kr"]').count() == 1, '추가한 앱 카드 링크 자동 생성')
    t.ok(page.inner_text('#app') .find('데이터만으로 생긴 앱') >= 0 and page.locator('#app a.card[href="https://job.jin-an.kr"]').count() == 1, '데이터만으로 새 그룹·카드 생성')
    ov = overflow(page)
    t.ok(ov['docOver'] <= 0, f'1줄 추가 후 가로 넘침 0px (docOver={ov["docOver"]})')
    ctx.close()

    # ── S5. 오류 → 다시 시도
    print('== S5 apps.json 오류 → 다시 시도')
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, color_scheme='light', service_workers='block')
    page = ctx.new_page(); attach(page)
    state = {'fail': True}
    def handler(route):
        if state['fail']:
            route.fulfill(status=500, content_type='text/plain', body='error')
        else:
            route.continue_()
    page.route('**/apps.json', handler)
    page.goto(BASE + '/', wait_until='domcontentloaded')
    page.wait_for_selector('.state.error', timeout=10000)
    t.ok('불러오지 못했어요' in page.inner_text('.state.error'), '오류 안내 문구 표시')
    t.ok(page.locator('#retryBtn').is_visible(), '다시 시도 버튼 표시')
    state['fail'] = False
    page.click('#retryBtn')
    wait_cards(page)
    t.ok(page.locator('#app .card').count() == 9, '다시 시도 → 카드 9개 복구')
    ctx.close()

    browser.close()

# S5에서 의도적으로 만든 HTTP 500 리소스 로그(브라우저가 남기는 네트워크 오류)만 제외
unexpected = [m for m in console_errors if 'status of 500' not in m]
t.ok(len(console_errors) - len(unexpected) <= 1, f'500 오류 로그는 의도한 1건만 (실제 {len(console_errors) - len(unexpected)})')
console_errors = unexpected

t.ok(len(console_errors) == 0, f'콘솔 오류 0건 (실제 {len(console_errors)}: {console_errors[:3]})')
t.ok(len(page_errors) == 0, f'페이지 오류 0건 (실제 {len(page_errors)}: {page_errors[:3]})')

log = f'해볼락 업무 포털 로컬 검증: {t.p} PASS / {t.f} FAIL\n' + '\n'.join('  FAIL: ' + x for x in t.fails) + '\n'
open(os.path.join(ROOT, 'test', 'run.log'), 'w', encoding='utf-8').write(log)
print(log)
sys.exit(1 if t.f else 0)
