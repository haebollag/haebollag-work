#!/usr/bin/env python3
"""해볼락 업무 포털 로컬 검증 — 로컬 HTTP 서버 + Playwright.
검증: 390×844 라이트/다크, 1280×800, 가로 넘침 0px, 콘솔/페이지 오류 0,
도메인 2그룹(haebollag.com · jin-an.kr) 메인 카드 → 하위 앱 위계·순서·링크 URL 정확성,
카드 14개(링크 14 · 준비 중 0) 전부 표시(숨김 0), manifest/SW(네트워크 우선·오프라인), PWA 설치 버튼,
apps.json 1줄 추가 확장성, 오류/재시도 상태."""
import json, os, sys, threading, functools, time, urllib.request, re, hashlib
import numpy as np
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright

ROOT = '/workspace/haebollag-work'
PREVIEW = os.path.join(ROOT, 'preview')
os.makedirs(PREVIEW, exist_ok=True)
PORT = 8198
BASE = f'http://127.0.0.1:{PORT}'

# 도메인 2그룹: (id, 도메인 제목, 부제, 메인 카드, 하위 앱 순서)
EXPECTED_GROUPS = [
    ('haebollag', 'haebollag.com', '해볼락 사내·홈페이지', '해볼락 홈페이지',
     ['내부결재', '재고 관리', '먼데이 메모장', 'monday.com', 'Google 공유 드라이브', '재무', '인사']),
    ('jin-an', 'jin-an.kr', '진안 주민용 로컬 앱', '진안 포털',
     ['진안 버스', '진안 달력', '진안 구인·지원사업', '진안 현안 따라가기', '빠망아 도와줘!']),
]
EXPECTED_URLS = {
    '해볼락 홈페이지': 'https://www.haebollag.com',
    '내부결재': 'https://approval.haebollag.com',
    '재고 관리': 'https://stock.haebollag.com',
    '먼데이 메모장': 'https://monday.haebollag.com',
    'monday.com': 'https://haebollags-team.monday.com',
    'Google 공유 드라이브': 'https://drive.google.com/drive/folders/0ADX3LjeiH5zqUk9PVA',
    '재무': 'https://finance.haebollag.com',
    '인사': 'https://hr.haebollag.com',
    '진안 포털': 'https://jin-an.kr',
    '진안 버스': 'https://bus.jin-an.kr',
    '빠망아 도와줘!': 'https://pay.jin-an.kr',
    '진안 달력': 'https://calendar.jin-an.kr',
    '진안 구인·지원사업': 'https://apply.jin-an.kr',
    '진안 현안 따라가기': 'https://issue.jin-an.kr',
}
EXPECTED_DESCS = {
    '해볼락 홈페이지': '조합 소개 · 로컬 앱',
    '내부결재': '전자결재',
    '재고 관리': '완제품·원자재·위탁·월말정산 · PWA',
    '먼데이 메모장': '내 작업 메모장 · PWA',
    'monday.com': '전체 보드·일정',
    'Google 공유 드라이브': 'Haebollag 공유 드라이브',
    '재무': '매출·매입 · 자금 흐름 · 손익 결산',
    '인사': '직원 정보 · 4대 보험 · 급여 대장',
    '진안 포털': 'jin-an.kr · 진안 주민용 웹앱 통합 허브',
    '진안 버스': '진안군 버스 시간표',
    '빠망아 도와줘!': '빠망카드 가맹점 찾기 · 466곳',
    '진안 달력': '진안 행사·교육·주민참여',
    '진안 구인·지원사업': '구인공고 · 지원사업 마감 D-day',
    '진안 현안 따라가기': '공식 기록·보도 출처 타임라인',
}
EXPECTED_SOON = set()
# 카드별 이미지 아이콘 (종이 크래프트 8종 + 클레이 6종) — 이모지 대신 표시
EXPECTED_IMGS = {
    '해볼락 홈페이지': '/assets/paper-homepage.webp',
    '내부결재': '/assets/paper-approval.webp',
    '재고 관리': '/assets/paper-stock.webp',
    '먼데이 메모장': '/assets/paper-monday-memo.webp',
    'monday.com': '/assets/paper-monday.webp',
    'Google 공유 드라이브': '/assets/paper-drive.webp',
    '재무': '/assets/paper-finance.webp',
    '인사': '/assets/paper-hr.webp',
    '진안 포털': '/assets/clay-portal.webp',
    '진안 버스': '/assets/clay-bus.webp',
    '진안 달력': '/assets/clay-calendar.webp',
    '진안 구인·지원사업': '/assets/clay-apply.webp',
    '진안 현안 따라가기': '/assets/clay-issue.webp',
    '빠망아 도와줘!': '/assets/clay-pay.webp',
}
PAPER_IMGS = [v for k, v in EXPECTED_IMGS.items() if '/paper-' in v]
CLAY_IMGS = [v for k, v in EXPECTED_IMGS.items() if '/clay-' in v]
EXPECTED_LINKS = {'해볼락 홈페이지', '내부결재', '재고 관리', '먼데이 메모장', 'monday.com',
                  'Google 공유 드라이브', '재무', '인사', '진안 포털', '진안 버스', '빠망아 도와줘!', '진안 달력',
                  '진안 구인·지원사업', '진안 현안 따라가기'}
# 같은 창(기본, target 없음) vs 새 창(newTab: true) — 외부/별도 서비스만 새 창
# 내부결재는 approval.haebollag.com → 302 → script.google.com(Google Apps Script·구글 로그인)라 별도 서비스로 분류
NEW_TAB_NAMES = {'내부결재', 'monday.com', 'Google 공유 드라이브', '빠망아 도와줘!'}
SAME_TAB_NAMES = EXPECTED_LINKS - NEW_TAB_NAMES
TOTAL_CARDS = 14   # (메인 2 + 하위 7+5, 준비 중 0)
TOTAL_LINKS = 14
TOTAL_SOON = 0
LOGO_IMG = '/assets/logo-work.webp'
WORK_CREAM_RGB = (246, 239, 226)   # #f6efe2
BUTTER_RGB = (246, 242, 230)       # #F6F2E6 (진안 포털 카드) 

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

def wait_cards(page, n=TOTAL_CARDS):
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
    return page.evaluate("""() => {
        return Array.prototype.slice.call(document.querySelectorAll('#app .group')).map(function(g) {
            var subs = g.querySelector('.subs');
            var mainEl = g.querySelector('.card.main');
            var cards = Array.prototype.slice.call(g.querySelectorAll('.card')).map(function(c) {
                var r = c.getBoundingClientRect();
                var cs = getComputedStyle(c);
                return {
                    tag: c.tagName,
                    main: c.classList.contains('main'),
                    name: c.querySelector('h3').textContent,
                    desc: c.querySelector('p') ? c.querySelector('p').textContent.replace(/\\u00a0/g, ' ') : '',
                    href: c.getAttribute('href'),
                    target: c.getAttribute('target'),
                    rel: c.getAttribute('rel'),
                    aria: c.getAttribute('aria-label'),
                    soon: c.classList.contains('soon'),
                    badge: c.querySelector('.badge') ? c.querySelector('.badge').textContent : null,
                    disabled: c.getAttribute('aria-disabled'),
                    arrow: !!c.querySelector('.arrow'),
                    icon: c.querySelector('.icon') ? c.querySelector('.icon').textContent : '',
                    tint: c.querySelector('.icon') ? c.querySelector('.icon').className : '',
                    hasImg: !!(c.querySelector('.icon') && c.querySelector('.icon').classList.contains('has-img')),
                    img: c.querySelector('.icon img') ? c.querySelector('.icon img').getAttribute('src') : null,
                    imgLoaded: (function(){ var m = c.querySelector('.icon img'); return !!(m && m.complete && m.naturalWidth > 0); })(),
                    imgW: (function(){ var m = c.querySelector('.icon img'); return m ? m.naturalWidth : 0; })(),
                    imgOpacity: (function(){ var m = c.querySelector('.icon img'); return m ? parseFloat(getComputedStyle(m).opacity) : null; })(),
                    iconBox: (function(){ var i = c.querySelector('.icon'); if (!i) return null; var cs = getComputedStyle(i); return { w: i.getBoundingClientRect().width, h: i.getBoundingClientRect().height, radius: parseFloat(cs.borderTopLeftRadius), overflow: cs.overflow }; })(),
                    imgFit: (function(){ var m = c.querySelector('.icon img'); return m ? getComputedStyle(m).objectFit : null; })(),
                    visible: r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0.1,
                    width: r.width, height: r.height, top: r.top, left: r.left,
                    h3Size: parseFloat(getComputedStyle(c.querySelector('h3')).fontSize),
                };
            });
            return {
                id: g.getAttribute('data-group'),
                title: g.querySelector('.group-head h2').textContent,
                subtitle: g.querySelector('.group-head .group-sub') ? g.querySelector('.group-head .group-sub').textContent : '',
                hasRule: !!g.querySelector('.group-head .rule'),
                isSoonGroup: g.classList.contains('is-soon'),
                mainBeforeSubs: mainEl && subs ? !!(mainEl.compareDocumentPosition(subs) & Node.DOCUMENT_POSITION_FOLLOWING) : null,
                subs: subs ? {
                    label: subs.querySelector('.subs-head .subs-title') ? subs.querySelector('.subs-head .subs-title').textContent : '',
                    count: subs.querySelector('.subs-head .count') ? subs.querySelector('.subs-head .count').textContent : '',
                    borderLeftWidth: parseFloat(getComputedStyle(subs).borderLeftWidth),
                    paddingLeft: parseFloat(getComputedStyle(subs).paddingLeft),
                    gridCols: getComputedStyle(subs.querySelector('.grid')).gridTemplateColumns.split(' ').length,
                } : null,
                cards: cards,
            };
        });
    }""")

def check_group_data(data, label, light=True):
    """2그룹·메인 카드·하위 앱 순서/링크/설명/위계 공통 검증."""
    t.ok(len(data) == 2, f'{label}: 그룹 2개 렌더 (실제 {len(data)})')
    for gi, (gid, title, subtitle, main_name, sub_names) in enumerate(EXPECTED_GROUPS):
        g = data[gi]
        t.ok(g['id'] == gid, f'{label}: 그룹{gi+1} data-group={gid}')
        t.ok(g['title'] == title, f'{label}: 그룹{gi+1} 제목 {title} (실제 {g["title"]})')
        t.ok(g['subtitle'] == subtitle, f'{label}: 그룹{gi+1} 부제 {subtitle} (실제 {g["subtitle"]})')
        t.ok(g['hasRule'], f'{label}: 그룹{gi+1} 헤더 구분선')
        t.ok(g['mainBeforeSubs'] is True, f'{label}: 그룹{gi+1} 메인 카드가 하위 앱 앞(위)에 있음')
        s = g['subs']
        t.ok(s is not None, f'{label}: 그룹{gi+1} 하위 앱 컨테이너(.subs) 존재')
        t.ok(s and s['label'] == '하위 앱' and s['count'] == str(len(sub_names)), f'{label}: 그룹{gi+1} 하위 앱 라벨·개수 {len(sub_names)}')
        t.ok(s and s['borderLeftWidth'] >= 2 and s['paddingLeft'] >= 10, f'{label}: 그룹{gi+1} 연결선(2px)+들여쓰기 (b={s and s["borderLeftWidth"]}, p={s and s["paddingLeft"]})')

        cards = g['cards']
        t.ok(len(cards) == 1 + len(sub_names), f'{label}: 그룹{gi+1} 카드 {1 + len(sub_names)}개 (메인 1 + 하위 {len(sub_names)})')
        t.ok([c['main'] for c in cards] == [True] + [False] * len(sub_names), f'{label}: 그룹{gi+1} 첫 카드만 메인(.main)')
        t.ok([c['name'] for c in cards] == [main_name] + sub_names, f'{label}: 그룹{gi+1} 카드 이름/순서 일치')
        main = cards[0]
        subs = cards[1:]
        # 위계: 메인 카드가 하위 카드보다 위·큼(폭·제목 크기)이고, 하위 카드는 더 오른쪽에 들여쓰여 있음
        t.ok(all(main['top'] < c['top'] for c in subs), f'{label}: 그룹{gi+1} 메인 카드 top < 하위 카드 top')
        t.ok(main['width'] > max(c['width'] for c in subs) + 20, f'{label}: 그룹{gi+1} 메인 카드가 하위 카드보다 넓음 ({main["width"]:.0f} > {max(c["width"] for c in subs):.0f})')
        t.ok(main['h3Size'] > max(c['h3Size'] for c in subs), f'{label}: 그룹{gi+1} 메인 제목 폰트 > 하위 ({main["h3Size"]} > {max(c["h3Size"] for c in subs)})')
        t.ok(all(c['left'] >= main['left'] + 10 for c in subs), f'{label}: 그룹{gi+1} 하위 카드가 들여쓰기 안쪽')
        for c in [main] + subs:
            t.ok(c['visible'], f'{label}: 숨김 없음 — {c["name"]}')
            t.ok('tint-' in c['tint'], f'{label}: 틴트 클래스 — {c["name"]}')
            # 이미지 아이콘 타일(종이 크래프트·클레이) — 이모지 텍스트 대신
            t.ok(c['hasImg'] and c['img'] == EXPECTED_IMGS[c['name']], f'{label}: 이미지 아이콘 src — {c["name"]} = {EXPECTED_IMGS[c["name"]]} (실제 {c["img"]})')
            t.ok(c['imgLoaded'] and c['imgW'] == 256, f'{label}: 이미지 로드됨 256px — {c["name"]} (w={c["imgW"]})')
            t.ok(c['icon'] == '', f'{label}: 이모지 텍스트 숨김 — {c["name"]}')
            t.ok(c['imgFit'] == 'cover' and c['iconBox'] and c['iconBox']['overflow'] == 'hidden' and c['iconBox']['radius'] >= 13, f'{label}: 라운드 타일(object-fit cover) — {c["name"]}')
            if c['name'] in EXPECTED_SOON:
                exp_op = 0.72 if light else 0.66
                t.ok(abs((c['imgOpacity'] or 0) - exp_op) <= 0.02, f'{label}: 준비 중 이미지 톤다운 opacity≈{exp_op} — {c["name"]} (실제 {c["imgOpacity"]})')
            else:
                t.ok(c['imgOpacity'] == 1, f'{label}: 링크 카드 이미지 opacity 1 — {c["name"]} (실제 {c["imgOpacity"]})')
            if c['name'] in EXPECTED_URLS:
                t.ok(c['tag'] == 'A' and c['href'] == EXPECTED_URLS[c['name']], f'{label}: href {c["name"]} → {EXPECTED_URLS[c["name"]]}')
                if c['name'] in NEW_TAB_NAMES:
                    t.ok(c['target'] == '_blank' and 'noopener' in (c['rel'] or '') and 'noreferrer' in (c['rel'] or ''), f'{label}: 새 창 target/rel — {c["name"]}')
                    t.ok('새 창에서 열기' in (c['aria'] or ''), f'{label}: 새 창 aria 안내 — {c["name"]}')
                else:
                    t.ok(c['target'] is None and c['rel'] is None, f'{label}: 같은 창 target 없음 — {c["name"]} (target={c["target"]!r}, rel={c["rel"]!r})')
                    t.ok('새 창' not in (c['aria'] or ''), f'{label}: 같은 창 카드에 새 창 문구 없음 — {c["name"]}')
                t.ok(c['desc'] == EXPECTED_DESCS[c['name']], f'{label}: desc — {c["name"]} = {EXPECTED_DESCS[c["name"]]}')
                t.ok(c['arrow'] and c['badge'] is None and c['soon'] is False and c['disabled'] is None, f'{label}: 링크 카드(화살표·배지 없음) — {c["name"]}')
            else:
                t.ok(c['tag'] == 'DIV' and c['href'] is None, f'{label}: 준비 중 카드는 링크 아님 — {c["name"]}')
                t.ok(c['soon'] is True and c['badge'] == '준비 중' and c['disabled'] == 'true', f'{label}: 준비 중 배지/aria-disabled — {c["name"]}')
                t.ok(c['desc'] == EXPECTED_DESCS[c['name']], f'{label}: desc(도메인) — {c["name"]}')
                t.ok(not c['arrow'], f'{label}: 준비 중 카드 화살표 없음 — {c["name"]}')

srv = serve()
print('== 로컬 서버', BASE)

# ── 정적 파일·보안 검사 (브라우저 밖)
st, hdr, raw = fetch('/apps.json')
t.ok(st == 200, 'apps.json HTTP 200')
apps_json = json.loads(raw)
t.ok(len(apps_json['groups']) == 2, 'apps.json: 도메인 그룹 2개')
t.ok([g['title'] for g in apps_json['groups']] == [g[1] for g in EXPECTED_GROUPS], 'apps.json: 그룹 제목 haebollag.com · jin-an.kr')
t.ok([g['subtitle'] for g in apps_json['groups']] == [g[2] for g in EXPECTED_GROUPS], 'apps.json: 그룹 부제 일치')
t.ok([g['main']['name'] for g in apps_json['groups']] == [g[3] for g in EXPECTED_GROUPS], 'apps.json: 메인 카드 해볼락 홈페이지 · 진안 포털')
t.ok(apps_json['groups'][0]['main']['url'] == 'https://www.haebollag.com', 'apps.json: 메인 해볼락 홈페이지 url')
t.ok(apps_json['groups'][1]['main'].get('status') is None and apps_json['groups'][1]['main'].get('url') == 'https://jin-an.kr', 'apps.json: 진안 포털은 열린 링크(jin-an.kr)')
t.ok(sum(1 for g in apps_json['groups'] for a in [g['main']] + g['apps'] if a.get('status') == 'soon' or not a.get('url')) == 0, 'apps.json: status soon 0개 (열린 링크 14개)')
t.ok([len(g['apps']) for g in apps_json['groups']] == [7, 5], 'apps.json: 하위 앱 7·5')
t.ok([a['name'] for a in apps_json['groups'][0]['apps']] == EXPECTED_GROUPS[0][4], 'apps.json: haebollag 하위 앱 순서')
t.ok([(a['name'], a.get('status'), a.get('url')) for a in apps_json['groups'][0]['apps'][-2:]] == [('재무', None, 'https://finance.haebollag.com'), ('인사', None, 'https://hr.haebollag.com')], 'apps.json: haebollag 끝에 재무(열린 링크 finance.haebollag.com)·인사(열린 링크 hr.haebollag.com)')
t.ok([a['desc'] for a in apps_json['groups'][0]['apps'][-2:]] == [EXPECTED_DESCS['재무'], EXPECTED_DESCS['인사']], 'apps.json: 재무·인사 desc 문구 일치')
t.ok([a['name'] for a in apps_json['groups'][0]['apps'][-2:]] == ['재무', '인사'] and apps_json['groups'][1]['apps'][-1]['name'] == '빠망아 도와줘!', 'apps.json: jin-an 그룹 순서는 그대로 (마지막 빠망아 도와줘!)')
t.ok([a['name'] for a in apps_json['groups'][1]['apps']] == EXPECTED_GROUPS[1][4], 'apps.json: jin-an 하위 앱 순서')
t.ok([a['name'] for a in apps_json['groups'][1]['apps'] if a.get('status') == 'soon'] == [], 'apps.json: jin-an 하위 앱 status soon 0개')
t.ok(apps_json['groups'][1]['apps'][2].get('status') is None and apps_json['groups'][1]['apps'][2].get('url') == 'https://apply.jin-an.kr', 'apps.json: 진안 구인·지원사업은 열린 링크(apply.jin-an.kr)')
t.ok(apps_json['groups'][1]['apps'][3].get('status') is None and apps_json['groups'][1]['apps'][3].get('url') == 'https://issue.jin-an.kr', 'apps.json: 진안 현안 따라가기는 열린 링크(issue.jin-an.kr)')
t.ok(apps_json['groups'][1]['apps'][1].get('status') is None and apps_json['groups'][1]['apps'][1].get('url') == 'https://calendar.jin-an.kr', 'apps.json: 진안 달력은 열린 링크(calendar.jin-an.kr)')
t.ok(apps_json['groups'][1]['apps'][0].get('status') is None and apps_json['groups'][1]['apps'][0].get('url') == 'https://bus.jin-an.kr', 'apps.json: 진안 버스는 열린 링크')
t.ok(apps_json['groups'][1]['apps'][4].get('url') == 'https://pay.jin-an.kr' and apps_json['groups'][1]['apps'][-1]['name'] == '빠망아 도와줘!', 'apps.json: 빠망아 도와줘! pay.jin-an.kr (맨 마지막)')
_all_apps = [a for g in apps_json['groups'] for a in [g['main']] + g['apps']]
t.ok(sorted(a['name'] for a in _all_apps if a.get('newTab') is True) == sorted(NEW_TAB_NAMES),
     f'apps.json: newTab true는 외부/별도 4개뿐 ({sorted(a["name"] for a in _all_apps if a.get("newTab") is True)})')
t.ok(all(a.get('newTab') in (None, False) for a in _all_apps if a['name'] in SAME_TAB_NAMES),
     f'apps.json: 내부 앱 10개는 newTab 없음 ({[a["name"] for a in _all_apps if a["name"] in SAME_TAB_NAMES and a.get("newTab") not in (None, False)]})')

app_lines = [l for l in open(os.path.join(ROOT, 'apps.json'), encoding='utf-8').read().splitlines() if '"name"' in l]
t.ok(len(app_lines) == 14, f'apps.json: 앱 1개 = 1줄 (메인 2 + 하위 12 = 14줄, 실제 {len(app_lines)})')
one_line_ok = True
for l in app_lines:
    s = l.strip()
    if s.startswith('"main":'):
        s = s[len('"main":'):].strip()
    if not (s.startswith('{') and s.endswith(('},', '}')) and s.count('{') == 1):
        one_line_ok = False
t.ok(one_line_ok, 'apps.json: 앱 객체가 각각 한 줄로 닫힘')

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
t.ok([i['src'] for i in mf['icons']] == ['/icon-192.png?v=2', '/icon-512.png?v=2', '/icon-maskable-512.png?v=2'], f"manifest: 아이콘 src ?v=2 ({[i['src'] for i in mf['icons']]})")
for ic in ['/icon-192.png', '/icon-512.png', '/icon-maskable-512.png', '/apple-touch-icon.png', '/favicon-32.png', '/favicon-16.png']:
    st, hdr, raw = fetch(ic)
    t.ok(st == 200 and hdr.get('Content-Type', '').startswith('image/png') and raw[:8] == b'\x89PNG\r\n\x1a\n' and len(raw) > 500, f'아이콘 200 PNG: {ic}')
st, hdr, raw = fetch('/favicon.ico')
t.ok(st == 200 and raw[:4] == b'\x00\x00\x01\x00' and int.from_bytes(raw[4:6], 'little') == 3, f'favicon.ico 200 ICO·3사이즈 ({len(raw)}B)')
t.ok(sorted((raw[6 + 16 * i] or 256) for i in range(3)) == [16, 32, 48], 'favicon.ico 16/32/48 엔트리')
st, hdr, raw = fetch('/sw.js')
t.ok(st == 200 and b'haebollag-work-v15' in raw and b'haebollag-work-v14' not in raw and b'haebollag-work-v13' not in raw, 'sw.js 200 · 캐시 v15')
t.ok(all(s in raw.decode('utf-8') for s in ['/favicon.ico?v=2', '/favicon-16.png?v=2', '/favicon-32.png?v=2', '/apple-touch-icon.png?v=2', '/manifest.json?v=2']), 'sw.js SHELL에 파비콘·manifest ?v=2')
for p in PAPER_IMGS + CLAY_IMGS + [LOGO_IMG]:
    t.ok(p in raw.decode('utf-8'), f'sw.js SHELL 캐시 목록에 {p}')

# 종이 크래프트 8종 · 클레이 6종 에셋 파일 검사 (256×256 WebP, 깨짐 0)
from io import BytesIO
from PIL import Image
t.ok(len(PAPER_IMGS) == 8 and len(CLAY_IMGS) == 6, '에셋 기대 수: 종이 크래프트 8 + 클레이 6')
for p in PAPER_IMGS + CLAY_IMGS:
    st, hdr, raw = fetch(p)
    ok = st == 200 and raw[:4] == b'RIFF' and raw[8:12] == b'WEBP'
    dim = None
    try:
        im = Image.open(BytesIO(raw)); dim = im.size; im.verify()
    except Exception as e:
        ok = False
    t.ok(ok and dim == (256, 256) and len(raw) > 2000, f'에셋 200 WebP 256×256: {p} (dim={dim}, {len(raw)}B)')
t.ok("\"/assets/*\"" in open(os.path.join(ROOT, 'staticwebapp.config.json'), encoding='utf-8').read(), 'config: /assets/* 라우트 존재')
t.ok('webp' in ' '.join(sw_cfg['navigationFallback']['exclude']), 'config: navigationFallback exclude에 webp')
t.ok(any(r['route'] == '/assets/*' and 'max-age' in r.get('headers', {}).get('cache-control', '') for r in sw_cfg['routes']), 'config: /assets/* 캐시 헤더')

# ── 상단 로고(왼쪽 절반 종이 정리함) · 진안 포털 카드(오른쪽 절반 마이산 마을집) · PWA 아이콘 5종
html_src = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
t.ok('/assets/logo-work.webp' in html_src and 'class="logo"' in html_src, 'index.html: 헤더 로고 logo-work.webp')
t.ok('<div class="logo" aria-hidden="true">\n      <img src="/assets/logo-work.webp"' in html_src, 'index.html: 헤더 로고 타일 img')
t.ok('.logo svg' not in html_src and '<rect x="3" y="3" width="8" height="8"' not in html_src, 'index.html: 기존 2×2 SVG 로고 제거')
t.ok('.logo img{display:block; width:100%; height:100%; object-fit:cover}' in html_src, 'index.html: 로고 img cover 스타일')
t.ok('.logo img{filter:brightness(.92)}' in html_src, 'index.html: 다크 로고 brightness(.92)')

st, hdr, raw = fetch(LOGO_IMG)
lim = Image.open(BytesIO(raw)); la = np.asarray(lim.convert('RGB')).astype(int)
t.ok(st == 200 and raw[:4] == b'RIFF' and raw[8:12] == b'WEBP' and lim.size == (256, 256) and len(raw) > 2000, f'로고 logo-work.webp 200 WebP 256×256 ({lim.size}, {len(raw)}B)')
terra = float(((la[..., 0] > la[..., 1] + 30) & (la[..., 1] > la[..., 2] + 10)).mean())
t.ok(terra > 0.10, f'로고 = 왼쪽 절반 종이 정리함(테라코타 {terra:.2f})')
for xy in [(3, 3), (252, 3), (3, 252)]:
    c = la[xy[1], xy[0]]
    t.ok(max(abs(int(c[k]) - WORK_CREAM_RGB[k]) for k in range(3)) <= 5, f'로고 여백 = #F6EFE2 ({xy}, {c.tolist()})')
t.ok(max(abs(int(la[128, 128][k]) - WORK_CREAM_RGB[k]) for k in range(3)) <= 20 and terra > 0.10, '로고 가운데 오브젝트(종이 크래프트 박스)')

st, hdr, raw = fetch('/assets/clay-portal.webp')
ca = np.asarray(Image.open(BytesIO(raw)).convert('RGB')).astype(int)
cd = np.asarray(Image.open(BytesIO(fetch('/assets/clay-calendar.webp')[2])).convert('RGB')).astype(int)
t.ok(st == 200 and raw[:4] == b'RIFF' and ca.shape[:2] == (256, 256), '진안 포털 카드 clay-portal.webp 200 WebP 256×256')
t.ok(float(np.abs(ca - cd).mean()) > 25, f'진안 포털 카드 ≠ 진안 달력 아이콘 (평균 차 {float(np.abs(ca - cd).mean()):.1f})')
cterra = float(((ca[..., 0] > ca[..., 1] + 30) & (ca[..., 1] > ca[..., 2] + 10)).mean())
t.ok(int(ca[128, 128].sum()) < 350 and cterra < 0.06, f'진안 포털 카드 = 마이산 숲(중앙 진함·테라코타 {cterra:.3f})')
wmdev = int(np.abs(ca[226:256, 230:256] - np.array(BUTTER_RGB)).max())
t.ok(wmdev <= 5, f'진안 포털 카드 오른쪽 아래 워터마크 자리 잔여 0 (최대 편차 {wmdev})')

for fn, sz, opaque in [('icon-192.png', 192, False), ('icon-512.png', 512, False), ('icon-maskable-512.png', 512, True), ('apple-touch-icon.png', 180, True), ('favicon-32.png', 32, False), ('favicon-16.png', 16, False)]:
    st, hdr, raw = fetch('/' + fn)
    ic = Image.open(BytesIO(raw))
    t.ok(st == 200 and ic.size == (sz, sz) and ic.format == 'PNG', f'PWA 아이콘 {fn} {sz}×{sz} PNG ({ic.size})')
    ia = ic.convert('RGBA')
    if opaque:
        t.ok(ia.getpixel((0, 0))[3] == 255 and ia.getpixel((sz - 1, sz - 1))[3] == 255, f'{fn} 불투명 풀블리드')
    else:
        t.ok(ia.getpixel((0, 0))[3] == 0 and ia.getpixel((sz // 2, sz // 2))[3] == 255, f'{fn} 라운드(모서리 투명·가운데 불투명)')
    top = ic.convert('RGB').getpixel((sz // 2, max(1, sz // 40)))
    t.ok(max(abs(top[k] - WORK_CREAM_RGB[k]) for k in range(3)) <= 8, f'{fn} 위 여백 #F6EFE2 ({top})')
ico_im = Image.open(BytesIO(fetch('/favicon.ico')[2]))
t.ok(ico_im.format == 'ICO' and ico_im.info.get('sizes') == {(16, 16), (32, 32), (48, 48)}, f"favicon.ico 16/32/48 멀티사이즈 ICO ({ico_im.format}, {ico_im.info.get('sizes')})")
ico_im.size = (32, 32); ico_im.load()
t.ok(ico_im.convert('RGBA').getpixel((0, 0))[3] == 0 and ico_im.convert('RGBA').getpixel((16, 16))[3] == 255, 'favicon.ico 32px 라운드(모서리 투명)')
# index.html: 아이콘·manifest link 모두 ?v=2 캐시버스터 + 옛 주황 4칸/무버전 참조 0
t.ok(all(s in html_src for s in ['href="/favicon.ico?v=2"', 'href="/favicon-32.png?v=2"', 'href="/favicon-16.png?v=2"', 'href="/apple-touch-icon.png?v=2"', 'href="/manifest.json?v=2"']), 'index.html: 아이콘·manifest link ?v=2')
t.ok(all(s not in html_src for s in ['href="/favicon-32.png"', 'href="/apple-touch-icon.png"', 'href="/manifest.json"', '"/icon.svg"', '"favicon.svg"']), 'index.html: 옛 무버전 아이콘·SVG 참조 없음')
mk = Image.open(BytesIO(fetch('/icon-maskable-512.png')[2])).convert('RGB')
t.ok(all(max(abs(mk.getpixel(xy)[k] - WORK_CREAM_RGB[k]) for k in range(3)) <= 2
         for xy in [(8, 256), (256, 8), (503, 256), (256, 503), (60, 256), (256, 60)]), 'maskable 사방 12%+ 여백 = #F6EFE2')
ma = np.asarray(mk).astype(int); yy, xx = np.mgrid[0:512, 0:512]
devm = np.abs(ma - np.array(WORK_CREAM_RGB)).max(axis=2)
rrm = np.sqrt((xx - 255.5) ** 2 + (yy - 255.5) ** 2)
t.ok(float(rrm[devm > 40].max()) <= 512 * 0.40, f'maskable 내용 원형 세이프 존 안 ({float(rrm[devm > 40].max()):.1f} of 512, safe 204.8)')

# apps.json의 img 값 14개가 모두 EXPECTED_IMGS와 일치
_app_objs = [g['main'] for g in apps_json['groups']] + [a for g in apps_json['groups'] for a in g['apps']]
t.ok(all(a.get('img') == EXPECTED_IMGS[a['name']] for a in _app_objs), 'apps.json: 카드 14개 img 필드 일치')
t.ok(all(a.get('icon') for a in _app_objs), 'apps.json: 기존 icon(이모지) 필드 유지 — img 없을 때 폴백')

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

    # 헤더 로고 타일 — logo-work.webp 라운드 쿠션 타일
    lg = page.locator('.logo img')
    t.ok(lg.count() == 1 and lg.get_attribute('src') == '/assets/logo-work.webp', '헤더 로고 img logo-work.webp')
    t.ok(page.locator('.logo svg').count() == 0, '헤더 기존 2×2 SVG 로고 제거')
    t.ok(lg.is_visible() and page.locator('.logo').is_visible(), '헤더 로고 보임')
    lgst = lg.evaluate('e => [e.naturalWidth, e.naturalHeight, e.complete]')
    t.ok(lgst == [256, 256, True], f'헤더 로고 로드 256×256 ({lgst})')
    lgb = page.locator('.logo').bounding_box()
    t.ok(lgb and abs(lgb['width'] - 46) <= 0.5 and abs(lgb['height'] - 46) <= 0.5, f'헤더 로고 타일 46×46 ({lgb})')
    lcs = page.locator('.logo').evaluate("e => { const s = getComputedStyle(e); return [s.borderRadius, s.overflow, s.backgroundImage]; }")
    t.ok(lcs[0] == '15px' and lcs[1] == 'hidden' and lcs[2] == 'none', f'헤더 로고 타일 라운드 15px·overflow hidden·그라데이션 없음 ({lcs})')
    t.ok(lg.evaluate('e => getComputedStyle(e).objectFit') == 'cover', '헤더 로고 object-fit cover')
    t.ok(lg.evaluate('e => Math.round(e.getBoundingClientRect().width)') == 46, '헤더 로고 이미지가 타일 꽉 채움(46px)')
    t.ok(lg.evaluate('e => getComputedStyle(e).filter') == 'none', '라이트 모드 로고 필터 없음')
    t.ok(lgb and lgb['y'] >= 0 and lgb['y'] + lgb['height'] <= 844, '헤더 로고가 화면 안에 위치')
    t.ok(page.locator('input, select, [type=search]').count() == 0, '검색/필터 입력 없음')
    t.ok(page.inner_text('.foot .hint') == '새 앱 추가·수정은 사무국장님께 요청', '하단 안내 문구 일치')
    t.ok(page.get_attribute('link[rel=manifest]', 'href') == '/manifest.json?v=2', 'manifest link ?v=2')
    t.ok(page.get_attribute('link[rel=apple-touch-icon]', 'href') == '/apple-touch-icon.png?v=2', 'apple-touch-icon link ?v=2')
    t.ok(page.get_attribute('link[rel=icon]', 'href') == '/favicon-32.png?v=2', 'favicon 32 link ?v=2')
    t.ok(page.get_attribute('link[href="/favicon-16.png?v=2"]', 'sizes') == '16x16', 'favicon 16 link ?v=2')
    t.ok(page.get_attribute('link[rel="shortcut icon"]', 'href') == '/favicon.ico?v=2', 'shortcut favicon.ico link ?v=2')

    data = cards_data(page)
    check_group_data(data, '390 라이트')
    all_cards = [c for g in data for c in g['cards']]
    t.ok(len(all_cards) == TOTAL_CARDS, f'카드 총 {TOTAL_CARDS}개')
    t.ok(sum(1 for c in all_cards if c['tag'] == 'A') == TOTAL_LINKS, f'링크 카드 {TOTAL_LINKS}개 (a.card)')
    t.ok(sum(1 for c in all_cards if c['soon']) == TOTAL_SOON, f'준비 중 카드 {TOTAL_SOON}개')
    t.ok({c['name'] for c in all_cards if c['soon']} == EXPECTED_SOON, '준비 중 카드 이름 집합 일치')
    t.ok({c['name'] for c in all_cards if c['tag'] == 'A'} == EXPECTED_LINKS, '링크 카드 이름 집합 일치')
    t.ok(all(g['subs']['gridCols'] == 2 for g in data), f'390 하위 앱 그리드 2열 (실제 {[g["subs"]["gridCols"] for g in data]})')

    ov = overflow(page)
    t.ok(ov['docOver'] <= 0 and not ov['bad'], f"390 라이트 가로 넘침 0px (docOver={ov['docOver']}, bad={ov['bad'][:3]})")
    bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
    t.ok(bg == 'rgb(246, 239, 226)', f'라이트 배경색 (실제 {bg})')
    t.ok(page.locator('#installBtn').is_visible(), 'beforeinstallprompt 전에도: 설치 버튼 노출(안내 폴백)')
    # 그룹 2개가 세로로 분리돼 보임 (그룹2 헤더가 그룹1 마지막 카드 아래)
    g_tops = page.evaluate("() => [...document.querySelectorAll('#app .group')].map(g => g.getBoundingClientRect().top)")
    t.ok(g_tops[0] < g_tops[1], '두 도메인 그룹이 세로 순서로 표시')
    page.screenshot(path=os.path.join(PREVIEW, 'local_grouped_mobile_light_390x844.png'))
    page.screenshot(path=os.path.join(PREVIEW, 'local_grouped_mobile_light_full.png'), full_page=True)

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
    t.ok(all(p in cinfo['ks'] for p in PAPER_IMGS + CLAY_IMGS), 'SW 캐시에 종이 크래프트 8 + 클레이 6 에셋')
    t.ok(LOGO_IMG in cinfo['ks'], 'SW 캐시에 헤더 로고 logo-work.webp')
    t.ok(not any(k.startswith('http') for k in cinfo['ks']), 'SW 캐시는 same-origin만')

    # ── S1c. 오프라인 재방문: 캐시로 렌더
    print('== S1c 오프라인 재방문')
    ctx.set_offline(True)
    page.reload(wait_until='domcontentloaded')
    wait_cards(page)
    t.ok(page.locator('#app .card').count() == TOTAL_CARDS, f'오프라인에서도 카드 {TOTAL_CARDS}개 렌더(캐시)')
    off_imgs = page.evaluate("() => [...document.querySelectorAll('#app .icon img')].map(i => i.complete && i.naturalWidth > 0)")
    t.ok(len(off_imgs) == TOTAL_CARDS and all(off_imgs), f'오프라인에서도 이미지 아이콘 {TOTAL_CARDS}개 로드(캐시)')
    t.ok(page.locator('.logo img').evaluate('e => e.complete && e.naturalWidth === 256'), '오프라인에서도 헤더 로고 로드(캐시)')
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
    page.screenshot(path=os.path.join(PREVIEW, 'local_grouped_install_390x844.png'))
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
    t.ok('brightness(0.92)' in page.locator('.logo img').evaluate('e => getComputedStyle(e).filter'), f"다크 로고 brightness(.92) ({page.locator('.logo img').evaluate('e => getComputedStyle(e).filter')})")
    t.ok(page.locator('#app .card').count() == TOTAL_CARDS, f'다크: 카드 {TOTAL_CARDS}개')
    dark_data = cards_data(page)
    check_group_data(dark_data, '390 다크', light=False)
    page.screenshot(path=os.path.join(PREVIEW, 'local_grouped_mobile_dark_390x844.png'))
    ctx.close()

    # ── S3. 데스크톱 1280×800
    print('== S3 데스크톱 1280×800')
    ctx = browser.new_context(viewport={'width': 1280, 'height': 800}, color_scheme='light')
    page = ctx.new_page(); attach(page)
    page.goto(BASE + '/', wait_until='domcontentloaded')
    wait_cards(page)
    ov = overflow(page)
    t.ok(ov['docOver'] <= 0 and not ov['bad'], f"1280 가로 넘침 0px (docOver={ov['docOver']}, bad={ov['bad'][:3]})")
    desk_data = cards_data(page)
    check_group_data(desk_data, '1280')
    dlb = page.locator('.logo').bounding_box()
    t.ok(dlb and abs(dlb['width'] - 52) <= 0.5 and abs(dlb['height'] - 52) <= 0.5, f'1280 헤더 로고 52×52 ({dlb})')
    t.ok(page.locator('.logo').evaluate('e => getComputedStyle(e).borderRadius') == '17px', '1280 헤더 로고 라운드 17px')
    t.ok(page.locator('.logo img').evaluate('e => [e.naturalWidth, e.complete]') == [256, True], '1280 헤더 로고 로드 256px')
    t.ok(page.locator('.logo img').evaluate('e => Math.round(e.getBoundingClientRect().width)') == 52, '1280 헤더 로고 이미지 52px')
    t.ok(all(g['subs']['gridCols'] == 5 for g in desk_data), f'1280 하위 앱 그리드 5열 (실제 {[g["subs"]["gridCols"] for g in desk_data]})')
    wrap_w = page.evaluate("document.querySelector('.wrap').getBoundingClientRect().width")
    t.ok(wrap_w <= 980, f'1280 본문 최대 폭 980px (실제 {wrap_w})')
    # 데스크톱: 하위 앱 5개가 한 줄
    first_row = page.evaluate("""() => {
        const cards = [...document.querySelectorAll('#app .group:first-child .subs .card')];
        if (!cards.length) return 0;
        const top = cards[0].getBoundingClientRect().top;
        return cards.filter(c => Math.abs(c.getBoundingClientRect().top - top) < 1).length;
    }""")
    t.ok(first_row == 5, f'1280 첫 그룹 하위 앱 5개가 한 줄 (실제 {first_row})')
    page.screenshot(path=os.path.join(PREVIEW, 'local_grouped_desktop_1280x800.png'))
    ctx.close()

    # ── S4. 확장성: apps.json에 1줄만 추가 → 자동 카드 (SW 없는 새 컨텍스트)
    print('== S4 apps.json 1줄 추가 확장성')
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, color_scheme='light', service_workers='block')
    page = ctx.new_page(); attach(page)
    mod = json.loads(json.dumps(apps_json))
    mod['groups'][0]['apps'].append({"name": "새 앱 1줄", "desc": "새 앱 1줄 추가", "url": "https://new.example.kr", "icon": "🗓️", "tint": "teal"})
    mod['groups'].append({"id": "extra", "title": "새 도메인.kr", "subtitle": "메인 카드 1줄 + 하위 1줄", "main": {"name": "새 메인 앱", "desc": "메인 카드 1줄", "url": "https://main.example.kr", "icon": "✨", "tint": "violet", "newTab": True}, "apps": [
        {"name": "데이터만으로 생긴 앱", "desc": "코드 수정 0", "url": "https://job.example.kr", "icon": "🧩", "tint": "teal"}
    ]})
    mod['groups'].append({"id": "legacy", "title": "메인 없는 그룹", "apps": [
        {"name": "옛 형식 1줄", "desc": "메인 없는 그룹", "url": "https://legacy.example.kr", "icon": "🪵", "tint": "sand"}
    ]})
    page.route('**/apps.json', lambda route: route.fulfill(status=200, content_type='application/json; charset=utf-8', body=json.dumps(mod, ensure_ascii=False)))
    page.goto(BASE + '/', wait_until='domcontentloaded')
    wait_cards(page, TOTAL_CARDS + 4)
    t.ok(page.locator('#app .group').count() == 4, '1줄 추가 후: 그룹 4개 자동 생성')
    t.ok(page.locator('#app a.card[href="https://new.example.kr"]').count() == 1, '하위 앱 1줄 추가 → 카드 자동 생성')
    t.ok(page.locator('#app .group[data-group="extra"] .card.main').count() == 1, '새 그룹 메인 카드 1줄 → 강조 카드 자동 생성')
    t.ok(page.locator('#app a.card[href="https://job.example.kr"]').count() == 1, '새 그룹 하위 앱 1줄 → 카드 자동 생성')
    t.ok(page.locator('#app a.card[href="https://new.example.kr"]').get_attribute('target') is None, 'newTab 없는 추가 앱 → 같은 창(target 없음)')
    t.ok(page.locator('#app a.card[href="https://job.example.kr"]').get_attribute('target') is None, 'newTab 없는 새 그룹 하위 앱 → 같은 창')
    t.ok(page.locator('#app a.card[href="https://main.example.kr"]').get_attribute('target') == '_blank' and 'noreferrer' in (page.locator('#app a.card[href="https://main.example.kr"]').get_attribute('rel') or ''), 'newTab: true 추가 앱 → 새 창')
    t.ok(page.locator('#app .group[data-group="legacy"] .card').count() == 1, '메인 없는 옛 형식 그룹도 렌더')
    new_icon = page.locator('#app a.card[href="https://new.example.kr"] .icon')
    t.ok(new_icon.inner_text().strip() == '🗓️' and new_icon.locator('img').count() == 0 and new_icon.get_attribute('class').find('has-img') < 0, 'img 없는 앱은 기존 이모지로 폴백')
    ov = overflow(page)
    t.ok(ov['docOver'] <= 0, f'1줄 추가 후 가로 넘침 0px (docOver={ov["docOver"]})')
    ctx.close()

    # ── S4b. 클릭: 내부 앱은 같은 탭 이동 · 외부/별도 서비스만 새 탭 ──
    print('== S4b 클릭: 내부 앱 같은 탭 · 외부만 새 탭')
    stub = '<!doctype html><html><head><meta charset=utf-8><title>STUB</title></head><body><h1>stub</h1></body></html>'
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, color_scheme='light', service_workers='block')
    def stub_route(nm):
        return lambda r: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=stub.replace('stub', nm))
    for host, nm in [('stock.haebollag.com', 'stock'), ('pay.jin-an.kr', 'pay')]:
        ctx.route(f'https://{host}/**', stub_route(nm))
        ctx.route(f'https://{host}/', stub_route(nm))
    p2 = ctx.new_page()
    popups = []
    p2.on('popup', lambda p: popups.append(p))
    p2.goto(BASE + '/', wait_until='domcontentloaded'); wait_cards(p2)
    p2.locator('#app a.card[href="https://stock.haebollag.com"]').click(no_wait_after=True)
    try:
        p2.wait_for_url('https://stock.haebollag.com/**', timeout=8000)
        moved = p2.url.startswith('https://stock.haebollag.com/')
    except Exception:
        moved = False
    p2.wait_for_timeout(150)
    t.ok(moved, f'재고 관리 클릭 → 같은 탭 이동 ({p2.url})')
    t.ok(len(popups) == 0 and len(ctx.pages) == 1, f'내부 앱 클릭 새 탭 0 (popups={len(popups)}, pages={len(ctx.pages)})')
    p3 = ctx.new_page()
    p3.goto(BASE + '/', wait_until='domcontentloaded'); wait_cards(p3)
    with p3.expect_popup() as pi:
        p3.locator('#app a.card[href="https://pay.jin-an.kr"]').click()
    pop = pi.value
    pop.wait_for_load_state('domcontentloaded')
    t.ok(pop.url.startswith('https://pay.jin-an.kr/'), f'빠망아 도와줘! 클릭 → 새 탭 ({pop.url})')
    t.ok(p3.url.rstrip('/') == BASE, f'빠망아 도와줘! 클릭 후 업무 포털 탭 유지 ({p3.url})')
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
    t.ok(page.locator('#app .card').count() == TOTAL_CARDS, f'다시 시도 → 카드 {TOTAL_CARDS}개 복구')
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
