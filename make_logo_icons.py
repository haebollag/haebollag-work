#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""해볼락 업무 포털(work.haebollag.com) — 상단 로고·PWA 아이콘·진안 포털 카드 아이콘 생성
(Python Pillow, 외부 API 없음).

입력: attachments/2026-12-26/photo-ff73d87b5ebc43838bbaf4dfa4ac5e62.jpg (1408×704, 2:1)
  · 왼쪽 절반  = 해볼락 업무포털 (테라코타+크림 종이 정리함) → 로고·PWA 아이콘
  · 오른쪽 절반 = 진안군 생활 포털 (마이산 쌍봉 + 마을집 + 오솔길) → 진안 포털 메인 카드

출력:
  assets/logo-work.webp          256×256 WebP q90 — 상단 헤더 로고 (왼쪽 절반)
  assets/clay-portal.webp        256×256 WebP q90 — '진안 포털' 메인 카드 (오른쪽 절반, jin-an.kr 로고와 같은 그림)
  icon-192.png / icon-512.png    라운드(RGBA, 반지름 22.5%) PWA 'any' 아이콘
  icon-maskable-512.png          배경 #F6EFE2 + 내용 76% (사방 12% 세이프 존)
  apple-touch-icon.png           180×180 불투명 풀블리드
  favicon-32.png                 32×32 라운드
  favicon-16.png                 16×16 라운드 (탭 파비콘)
  favicon.ico                    16/32/48 멀티사이즈 ICO (루트 기본 파비콘)

워터마크: 오른쪽 절반 오른쪽 아래의 제미나이 별(원본 x 1264~1308 · y 561~608)을
같은 y 줄 왼쪽의 깨끗한 종이 텍스처(110px 왼쪽)로 페더 블렌드해 지우고, 크롭 전
잔여 픽셀(주변 고리 중앙값 대비 편차 > 7)이 0인지 확인한다.
"""
import os

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(ROOT)
SRC = os.path.join(WS, "attachments", "2026-12-26", "photo-ff73d87b5ebc43838bbaf4dfa4ac5e62.jpg")
ASSETS = os.path.join(ROOT, "assets")

WORK_CREAM = (246, 239, 226)   # #f6efe2 — 업무 포털 배경
BUTTER = (246, 242, 230)       # #F6F2E6 — 진안 포털 버터 크림

# 정사각 크롭 (원본 1408×704 좌표) — 오브젝트 무게중심에 맞춘 500×500
WORK_CROP = (103, 110, 603, 610)      # 왼쪽 절반: 종이 정리함
PORTAL_CROP = (808, 111, 1308, 611)   # 오른쪽 절반: 마이산 쌍봉 + 마을집

# 제미나이 별 워터마크 (원본 좌표)
WM_CORE = (1264, 561, 1308, 608)      # 별 본체 (편차 > 7 이 625픽셀)
WM_BOX = (1252, 551, 1322, 619)       # 지울 영역 (본체 + 12px 여유), 페더 10px
WM_DX = -110                          # 같은 y 줄 왼쪽 깨끗한 종이 텍스처에서 복제
WM_FEATHER = 10

SIZE = 256


def ring_median(a, box, pad=12):
    x0, y0, x1, y1 = box
    ring = a[y0 - pad:y1 + pad, x0 - pad:x1 + pad]
    m = np.ones(ring.shape[:2], bool)
    m[pad:pad + (y1 - y0), pad:pad + (x1 - x0)] = False
    return np.median(ring[m], axis=0)


def residual(a, box=WM_CORE, thr=7):
    med = ring_median(a, box)
    sub = a[box[1]:box[3], box[0]:box[2]]
    dev = np.abs(sub - med).max(axis=2)
    return int((dev > thr).sum()), float(dev.max())


def clean_watermark(arr):
    x0, y0, x1, y1 = WM_BOX
    w, h = x1 - x0, y1 - y0
    sx = x0 + WM_DX
    patch = arr[y0:y1, sx:sx + w].copy()
    target = arr[y0:y1, x0:x1].copy()
    patch += ring_median(arr, WM_BOX, 10) - np.median(patch.reshape(-1, 3), axis=0)
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    dist = np.minimum.reduce([xx, w - 1 - xx, yy, h - 1 - yy])
    alpha = np.clip(dist / WM_FEATHER, 0, 1)[..., None]
    arr[y0:y1, x0:x1] = np.clip(patch * alpha + target * (1 - alpha), 0, 255)
    return arr


def flatten_bg(sub, target):
    H, W, _ = sub.shape
    cs = 24
    corners = np.concatenate([
        sub[:cs, :cs].reshape(-1, 3), sub[:cs, -cs:].reshape(-1, 3),
        sub[-cs:, :cs].reshape(-1, 3), sub[-cs:, -cs:].reshape(-1, 3)])
    B = np.median(corners, axis=0)
    yy, xx = np.mgrid[0:H, 0:W]
    xn = (xx - W / 2) / (W / 2)
    yn = (yy - H / 2) / (H / 2)
    F = np.stack([np.ones_like(xn), xn, yn, xn * xn, xn * yn, yn * yn], axis=-1).reshape(-1, 6)
    P = sub.reshape(-1, 3)
    mask = np.abs(P - B).max(axis=1) < 14
    for _ in range(5):
        coef, *_ = np.linalg.lstsq(F[mask], P[mask], rcond=None)
        surf = F @ coef
        mask = np.abs(P - surf).max(axis=1) < 5
    S = surf.reshape(H, W, 3)
    out = np.clip(sub + (np.asarray(target, float) - S), 0, 255)
    return out.round().astype("uint8")


def make_master(arr, box, target):
    sub = arr[box[1]:box[3], box[0]:box[2]].astype(float).copy()
    flat = flatten_bg(sub, target)
    return Image.fromarray(flat).resize((512, 512), Image.LANCZOS)


def rounded_rgba(master, size, radius_ratio=0.225):
    im = master.resize((size, size), Image.LANCZOS).convert("RGBA")
    S = size * 4
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * radius_ratio), fill=255)
    im.putalpha(mask.resize((size, size), Image.LANCZOS))
    return im


def maskable(master, size, target, margin=0.12):
    canvas = Image.new("RGB", (size, size), target)
    side = int(round(size * (1 - 2 * margin)))
    off = (size - side) // 2
    canvas.paste(master.resize((side, side), Image.LANCZOS), (off, off))
    return canvas


def solid_radius(im, target, thr=40):
    """배경(target)과 뚜렷이 다른 내용 픽셀이 중심에서 떨어진 최대 반지름(px)."""
    m = np.asarray(im.convert("RGB")).astype(int)
    n = m.shape[0]
    yy, xx = np.mgrid[0:n, 0:n]
    dev = np.abs(m - np.array(target)).max(axis=2)
    rr = np.sqrt((xx - (n - 1) / 2) ** 2 + (yy - (n - 1) / 2) ** 2)
    return float(rr[dev > thr].max())


def make_maskable(master, target):
    """여변 12%부터 시작 — 원형 세이프 존(반지름 40%) 안에 내용이 다 들어올 때까지 0.5%씩 넓힌다."""
    safe = 512 * 0.40
    margin = 0.12
    while True:
        im = maskable(master, 512, target, margin)
        if solid_radius(im, target) <= safe or margin >= 0.20:
            return im, margin
        margin += 0.005


def make_icons(master, target):
    rounded_rgba(master, 512).save(os.path.join(ROOT, "icon-512.png"))
    rounded_rgba(master, 192).save(os.path.join(ROOT, "icon-192.png"))
    m_im, m_margin = make_maskable(master, target)
    m_im.save(os.path.join(ROOT, "icon-maskable-512.png"))
    master.resize((180, 180), Image.LANCZOS).convert("RGB").save(os.path.join(ROOT, "apple-touch-icon.png"))
    rounded_rgba(master, 32).save(os.path.join(ROOT, "favicon-32.png"))
    rounded_rgba(master, 16).save(os.path.join(ROOT, "favicon-16.png"))
    rounded_rgba(master, 48).save(os.path.join(ROOT, "favicon.ico"), format="ICO",
                                  sizes=[(16, 16), (32, 32), (48, 48)])
    return m_margin


def main():
    os.makedirs(ASSETS, exist_ok=True)
    src = Image.open(SRC).convert("RGB")
    assert src.size == (1408, 704), src.size
    arr = np.asarray(src).astype(float).copy()

    before_n, before_max = residual(arr)
    clean_watermark(arr)
    after_n, after_max = residual(arr)
    print(f"watermark residual: before {before_n} px (max dev {before_max:.1f}) → after {after_n} px (max dev {after_max:.1f})")
    assert after_n == 0, f"워터마크 잔여 픽셀 {after_n}"

    work = make_master(arr, WORK_CROP, WORK_CREAM)
    portal = make_master(arr, PORTAL_CROP, BUTTER)

    lw = os.path.join(ASSETS, "logo-work.webp")
    work.resize((SIZE, SIZE), Image.LANCZOS).save(lw, "WEBP", quality=90, method=6)
    cp = os.path.join(ASSETS, "clay-portal.webp")
    portal.resize((SIZE, SIZE), Image.LANCZOS).save(cp, "WEBP", quality=90, method=6)
    margin = make_icons(work, WORK_CREAM)

    # maskable 세이프 존 확인
    m_im = Image.open(os.path.join(ROOT, "icon-maskable-512.png"))
    print(f"maskable: margin {margin * 100:.1f}% · solid content radius {solid_radius(m_im, WORK_CREAM):.1f}px of 512 (safe 204.8)")
    print("made", os.path.relpath(lw, ROOT), os.path.getsize(lw), "B ·", work.size, "master")
    print("made", os.path.relpath(cp, ROOT), os.path.getsize(cp), "B ·", portal.size, "master")
    print("made icons: icon-192.png, icon-512.png, icon-maskable-512.png, apple-touch-icon.png, favicon-32.png, favicon-16.png, favicon.ico")


if __name__ == "__main__":
    main()
