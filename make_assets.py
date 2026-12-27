#!/usr/bin/env python3
"""해볼락 업무 포털 카드 아이콘 에셋 생성.

1) 종이 크래프트 4:1 파노라마 2장(첨부 사진)에서 오브젝트별 정사각 크롭 8장 → assets/paper-*.webp (256×256, q=90)
   - 4번째(메모장)·8번째(사원증) 오른쪽 아래 제미나이 별 워터마크는 스트립/바닥 텍스처로 클린업 후 크롭.
2) jinan-portal 의 수제 클레이 아이콘 5종을 그대로 복사 → assets/clay-*.webp (원본 저장소는 건드리지 않음)
3) jinan-portal 히어로 클레이 파노라마에서 진안 포털 메인 카드용 정사각 썸네일 → assets/clay-portal.webp
4) 크롭 확인 시트 → preview/paper_crop_check.png

실행: python3 make_assets.py
"""
import os
import shutil
from PIL import Image, ImageDraw, ImageFont
import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(ROOT, 'assets')
PREVIEW = os.path.join(ROOT, 'preview')
ATT = '/workspace/attachments/2026-12-26'
JINAN = '/workspace/jinan-portal/assets'
SRC_A = os.path.join(ATT, 'photo-310ad307f3464d9dad2bf37b0c73083a.jpg')  # 종이 크래프트 1장 (홈페이지·결재·재고·메모장)
SRC_B = os.path.join(ATT, 'photo-7907ac6014204ce1ae851d28c5023959.jpg')  # 종이 크래프트 2장 (monday·드라이브·재무·인사)

# 종이 크래프트 워터마크(별) 위치 — 원본 좌표 (x0, y0, x1, y1), 지우고 채울 원본 패치 시작점 (sx, sy)
WATERMARKS = {
    'A': {'box': (1894, 355, 1980, 427), 'src': (1576, 355)},
    'B': {'box': (1891, 359, 1975, 429), 'src': (1891, 429)},  # 같은 x, 바닥 아래쪽 텍스처
}

# 정사각 크롭 박스 (원본 2048×512 좌표) — 오브젝트 바운딩 박스 중심에 맞춘 값
CROPS = [
    ('paper-homepage',    'A', (84,   78,  432,  426)),  # 해볼락 홈페이지 — 테라코타 지붕 집 + 잎
    ('paper-approval',    'A', (596,  91,  936,  431)),  # 내부결재 — 파란 클립 + 빨간 인장 결재 서류
    ('paper-stock',       'A', (1114, 91,  1462, 439)),  # 재고 관리 — 테이프 붙은 크래프트 상자
    ('paper-monday-memo', 'A', (1630, 89,  1970, 429)),  # 먼데이 메모장 — 노란 포스트잇 + 주황 연필
    ('paper-monday',      'B', (86,   100, 438,  452)),  # monday.com — 코랄·옐로·민트 보드
    ('paper-drive',       'B', (608,  128, 938,  458)),  # Google 공유 드라이브 — 꿀노랑 종이 폴더
    ('paper-finance',     'B', (1144, 123, 1454, 433)),  # 재무 — 세이지그린 막대차트 + 동전
    ('paper-hr',          'B', (1616, 60,  1966, 410)),  # 인사 — 스카이슬레이트 사원증
]

CLAY_COPY = {
    'icon-bus.webp': 'clay-bus.webp',
    'icon-calendar.webp': 'clay-calendar.webp',
    'icon-apply.webp': 'clay-apply.webp',
    'icon-issue.webp': 'clay-issue.webp',
    'icon-pay.webp': 'clay-pay.webp',
}
# 진안 포털 메인 카드 — 히어로 클레이 파노라마(2048×410)의 마이산·달력 구간을 정사각(410)으로 크롭
PORTAL_CROP = (817, 0, 1227, 410)

SIZE = 256
LABELS = {
    'paper-homepage': 'paper-homepage · 해볼락 홈페이지',
    'paper-approval': 'paper-approval · 내부결재',
    'paper-stock': 'paper-stock · 재고 관리',
    'paper-monday-memo': 'paper-monday-memo · 먼데이 메모장',
    'paper-monday': 'paper-monday · monday.com',
    'paper-drive': 'paper-drive · Google 공유 드라이브',
    'paper-finance': 'paper-finance · 재무(준비 중)',
    'paper-hr': 'paper-hr · 인사(준비 중)',
}


def feather_alpha(w, h, pad=7, feather=7):
    """가장자리 feather px 만큼 부드럽게 사라지는 사각 알파(안쪽 pad 이상은 1.0)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    d = np.minimum.reduce([xx, w - 1 - xx, yy, h - 1 - yy])
    a = np.clip((d - pad + feather) / feather, 0, 1)
    return a


def clean_watermark(arr, spec):
    """워터마크 박스를 주변 종이 텍스처(패치)로 페더 블렌드해 지운다."""
    x0, y0, x1, y1 = spec['box']
    sx, sy = spec['src']
    w, h = x1 - x0, y1 - y0
    patch = arr[sy:sy + h, sx:sx + w].astype(float).copy()
    target = arr[y0:y1, x0:x1].astype(float)
    # 주변 고리(박스 바깥 5px) 평균으로 패치 밝기 보정
    ring = arr[max(0, y0 - 6):y1 + 6, max(0, x0 - 6):x1 + 6].astype(float)
    ring_mask = np.ones(ring.shape[:2], bool)
    ring_mask[6:6 + h, 6:6 + w] = False
    delta = ring[ring_mask].mean(axis=0) - patch.reshape(-1, patch.shape[-1]).mean(axis=0)
    patch = np.clip(patch + delta * 0.55, 0, 255)
    a = feather_alpha(w, h)[..., None]
    arr[y0:y1, x0:x1] = (patch * a + target * (1 - a)).round().astype('uint8')
    return arr


def build_paper():
    a = np.asarray(Image.open(SRC_A).convert('RGB')).copy()
    b = np.asarray(Image.open(SRC_B).convert('RGB')).copy()
    a = clean_watermark(a, WATERMARKS['A'])
    b = clean_watermark(b, WATERMARKS['B'])
    imgs = {'A': Image.fromarray(a), 'B': Image.fromarray(b)}
    out = []
    for name, src, box in CROPS:
        im = imgs[src].crop(box)
        assert im.width == im.height, (name, im.size)
        im = im.resize((SIZE, SIZE), Image.LANCZOS)
        path = os.path.join(ASSETS, name + '.webp')
        im.save(path, 'WEBP', quality=90, method=6)
        out.append((name, path))
    return out


def build_clay():
    os.makedirs(ASSETS, exist_ok=True)
    for src, dst in CLAY_COPY.items():
        shutil.copyfile(os.path.join(JINAN, src), os.path.join(ASSETS, dst))
    hero = Image.open(os.path.join(JINAN, 'hero-jinan-clay.webp')).convert('RGB')
    x0, y0, x1, y1 = PORTAL_CROP
    assert (x1 - x0) == (y1 - y0)
    hero.crop(PORTAL_CROP).resize((SIZE, SIZE), Image.LANCZOS).save(
        os.path.join(ASSETS, 'clay-portal.webp'), 'WEBP', quality=90, method=6)


def build_sheet(paper):
    """종이 크래프트 8종 + 클레이 6종 크롭 확인 시트."""
    font = ImageFont.truetype('/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf', 15)
    small = ImageFont.truetype('/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf', 12)
    items = [(n, p, LABELS[n]) for n, p in paper]
    clay = ['(진안 포털)', '진안 버스', '진안 달력', '진안 구인·지원사업', '진안 현안 따라가기', '빠망아 도와줘!']
    clay_files = ['clay-portal', 'clay-bus', 'clay-calendar', 'clay-apply', 'clay-issue', 'clay-pay']
    items += [(f, os.path.join(ASSETS, f + '.webp'), f + ' · ' + c) for f, c in zip(clay_files, clay)]
    cols, tile, gap, lab = 7, 200, 14, 40
    rows = (len(items) + cols - 1) // cols
    W = cols * (tile + gap) + gap
    H = 44 + rows * (tile + lab + gap) + gap
    sheet = Image.new('RGB', (W, H), (246, 239, 226))
    d = ImageDraw.Draw(sheet)
    d.text((gap, 12), '해볼락 업무 포털 카드 아이콘 — 종이 크래프트 8종(위) · 클레이 6종(아래) / 256×256 WebP', fill=(58, 45, 32), font=font)
    for i, (name, path, text) in enumerate(items):
        r, c = divmod(i, cols)
        x = gap + c * (tile + gap)
        y = 44 + r * (tile + lab + gap)
        im = Image.open(path).convert('RGB').resize((tile, tile), Image.LANCZOS)
        # 라운드 마스크로 실제 타일 모습에 가깝게
        mask = Image.new('L', (tile, tile), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, tile - 1, tile - 1], radius=28, fill=255)
        sheet.paste(im, (x, y), mask)
        d.text((x + 2, y + tile + 4), text, fill=(58, 45, 32), font=small)
    os.makedirs(PREVIEW, exist_ok=True)
    sheet.save(os.path.join(PREVIEW, 'paper_crop_check.png'))


def main():
    os.makedirs(ASSETS, exist_ok=True)
    os.makedirs(PREVIEW, exist_ok=True)
    paper = build_paper()
    build_clay()
    build_sheet(paper)
    for n, p in paper:
        print('made', os.path.relpath(p, ROOT), os.path.getsize(p), 'bytes')
    for f in list(CLAY_COPY.values()) + ['clay-portal.webp']:
        p = os.path.join(ASSETS, f)
        print('made', os.path.relpath(p, ROOT), os.path.getsize(p), 'bytes')


if __name__ == '__main__':
    main()
