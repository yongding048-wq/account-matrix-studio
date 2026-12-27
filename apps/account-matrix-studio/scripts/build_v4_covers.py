#!/usr/bin/env python3
"""
V4 过审终片高点击真鞋商业封面生成器 (scripts/build_v4_covers.py)
严格输出 3 张高对比、零遮挡主鞋、零违规词、零旧鞋串色的商业封面：
1. v4a_douyin_cover_3x4_1200x1600.jpg（抖音 3:4 竖封面）
2. v4a_douyin_cover_4x3_1600x1200.jpg（抖音 4:3 横封面）
3. v4b_xhs_cover_3x4_1200x1600.jpg（小红书 3:4 竖封面，彻底替换原片第 0 帧黑绿旧鞋）
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageStat

HUB_ROOT = Path(r"<WORKSPACE>/video-commerce-hub")
FFMPEG = str(HUB_ROOT / "bin" / "ffmpeg.exe")
sys.path.insert(0, str(HUB_ROOT))
from hub.core import qa_check_copy  # noqa: E402

CLIPS_DIR = HUB_ROOT / "assets" / "replicas_v3" / "flow_clips"
SHOE_ORIG_DIR = HUB_ROOT / "assets" / "replicas_v3" / "shoe_851SHP817M_cangyu"
SHOE_V2_DIR = HUB_ROOT / "assets" / "replicas_v3" / "shoe_851SHP817M_v2_whitebg"
OUT_DIR = HUB_ROOT / "assets" / "covers"
DESKTOP_DIR = Path(r"<USER_HOME>/Desktop\AI发文\2026-12-27")

CLIP_VA_ORBIT = CLIPS_DIR / "vA_clip1b_fisheye_orbit_cangyu.mp4"
CLIP_VA_STATION = CLIPS_DIR / "vA_clip2_station_steady_cangyu.mp4"
CLIP_VB_KOC = CLIPS_DIR / "vB_clip1_koc_push_suede_cangyu.mp4"
CLIP_VB_FLOOR = CLIPS_DIR / "vB_clip2_floor_stomp_cangyu.mp4"
IMG_PAIR_45 = SHOE_ORIG_DIR / "img2_angle45_pair.jpg"
IMG_TONGUE_MACRO = SHOE_V2_DIR / "ref4_tongue_red_dc.jpg"

FONT_BOLD_LIST = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\msyh.ttc",
]
FONT_REG_LIST = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    for p in (FONT_BOLD_LIST if bold else FONT_REG_LIST):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def fit_font(text: str, max_w: int, start_size: int, min_size: int = 24, bold: bool = True) -> ImageFont.FreeTypeFont:
    dummy = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    sz = start_size
    while sz >= min_size:
        f = load_font(sz, bold=bold)
        bbox = dummy.textbbox((0, 0), text, font=f)
        if (bbox[2] - bbox[0]) <= max_w:
            return f
        sz -= 2
    return load_font(min_size, bold=bold)


def probe_video_size(path: Path) -> tuple[int, int]:
    ffprobe = str(Path(FFMPEG).with_name("ffprobe.exe"))
    if os.path.exists(ffprobe):
        r = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(path)],
            capture_output=True, text=True, check=True,
        )
        w, h = r.stdout.strip().split("x")
        return int(w), int(h)
    return 720, 1280


def extract_frame_at(video_path: Path, sec: float) -> Image.Image:
    w, h = probe_video_size(video_path)
    cmd = [
        FFMPEG, "-v", "error",
        "-ss", f"{sec:.3f}",
        "-i", str(video_path),
        "-frames:v", "1",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, check=True)
    if len(proc.stdout) < w * h * 3:
        raise RuntimeError(f"抽帧失败: {video_path} @ {sec}s")
    return Image.frombytes("RGB", (w, h), proc.stdout[: w * h * 3])


def sharpness_score(img: Image.Image) -> float:
    w, h = img.size
    roi = img.convert("L").crop((int(w * 0.10), int(h * 0.15), int(w * 0.90), int(h * 0.85)))
    edges = roi.filter(ImageFilter.FIND_EDGES)
    return float(ImageStat.Stat(edges).var[0])


def extract_sharpest_frame(video_path: Path, t_start: float, t_end: float, step: float = 0.12) -> tuple[Image.Image, float, float]:
    best_img = None
    best_score = -1.0
    best_t = t_start
    t = t_start
    while t <= t_end + 1e-6:
        try:
            im = extract_frame_at(video_path, t)
            sc = sharpness_score(im)
            if sc > best_score:
                best_score = sc
                best_img = im
                best_t = t
        except Exception:
            pass
        t += step
    if best_img is None:
        raise RuntimeError(f"未能从 {video_path} [{t_start}, {t_end}] 提取有效帧")
    # 轻度商业清晰度与对比微提（保持原色不偏色）
    best_img = ImageEnhance.Sharpness(best_img).enhance(1.18)
    best_img = ImageEnhance.Contrast(best_img).enhance(1.05)
    return best_img, best_t, best_score


def cover_crop(img: Image.Image, target_w: int, target_h: int, anchor_x: float = 0.5, anchor_y: float = 0.5) -> Image.Image:
    iw, ih = img.size
    scale = max(target_w / iw, target_h / ih)
    nw, nh = int(round(iw * scale)), int(round(ih * scale))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = int(round((nw - target_w) * anchor_x))
    y0 = int(round((nh - target_h) * anchor_y))
    x0 = max(0, min(nw - target_w, x0))
    y0 = max(0, min(nh - target_h, y0))
    return resized.crop((x0, y0, x0 + target_w, y0 + target_h))


def apply_vertical_gradient(canvas: Image.Image, y_start: int, y_end: int, top_alpha: int, bottom_alpha: int, color: tuple[int, int, int] = (10, 12, 18)) -> Image.Image:
    w, h = canvas.size
    y0 = max(0, min(h, y_start))
    y1 = max(y0 + 1, min(h, y_end))
    alpha_col = Image.new("L", (1, h), 0)
    span = max(1, y1 - y0 - 1)
    for y in range(y0, y1):
        a = int(round(top_alpha + (bottom_alpha - top_alpha) * ((y - y0) / span)))
        alpha_col.putpixel((0, y), max(0, min(255, a)))
    alpha = alpha_col.resize((w, h), Image.Resampling.NEAREST)
    overlay = Image.new("RGBA", (w, h), (*color, 255))
    overlay.putalpha(alpha)
    return Image.alpha_composite(canvas.convert("RGBA"), overlay)


def apply_horizontal_gradient(canvas: Image.Image, x_start: int, x_end: int, left_alpha: int, right_alpha: int, color: tuple[int, int, int] = (10, 12, 18)) -> Image.Image:
    w, h = canvas.size
    x0 = max(0, min(w, x_start))
    x1 = max(x0 + 1, min(w, x_end))
    alpha_row = Image.new("L", (w, 1), 0)
    span = max(1, x1 - x0 - 1)
    for x in range(x0, x1):
        a = int(round(left_alpha + (right_alpha - left_alpha) * ((x - x0) / span)))
        alpha_row.putpixel((x, 0), max(0, min(255, a)))
    alpha = alpha_row.resize((w, h), Image.Resampling.NEAREST)
    overlay = Image.new("RGBA", (w, h), (*color, 255))
    overlay.putalpha(alpha)
    return Image.alpha_composite(canvas.convert("RGBA"), overlay)


def draw_shadow_text(
    draw: ImageDraw.ImageDraw,
    pos: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    stroke_w: int = 0,
    stroke_fill: tuple[int, int, int, int] = (8, 10, 16, 255),
    shadow_offset: tuple[int, int] = (0, 5),
):
    x, y = pos
    sx, sy = shadow_offset
    draw.text((x + sx, y + sy), text, font=font, fill=(0, 0, 0, 185), stroke_width=stroke_w, stroke_fill=(0, 0, 0, 185))
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)


def draw_pill(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    bg: tuple[int, int, int, int],
    fg: tuple[int, int, int, int],
    border: tuple[int, int, int, int] | None = None,
    pad_x: int = 24,
    pad_y: int = 12,
    border_w: int = 2,
    fixed_w: int | None = None,
) -> tuple[int, int, int, int]:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    w = fixed_w if fixed_w else (tw + pad_x * 2)
    h = th + pad_y * 2
    r = h // 2
    draw.rounded_rectangle([x, y, x + w, y + h], radius=r, fill=bg, outline=border, width=border_w if border else 0)
    tx = x + (w - tw) // 2 - bbox[0]
    ty = y + (h - th) // 2 - bbox[1]
    draw.text((tx, ty), text, font=font, fill=fg)
    return (x, y, x + w, y + h)


def paste_circle_inset(
    base: Image.Image,
    inset_img: Image.Image,
    cx: int,
    cy: int,
    radius: int,
    ring_color: tuple[int, int, int, int],
    label: str,
    anchor_x: float = 0.5,
    anchor_y: float = 0.5,
) -> Image.Image:
    base = base.convert("RGBA")
    d = radius * 2
    cropped = cover_crop(inset_img, d, d, anchor_x=anchor_x, anchor_y=anchor_y).convert("RGBA")
    mask = Image.new("L", (d, d), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, d - 1, d - 1], fill=255)

    # 柔和投影
    shadow = Image.new("RGBA", (d + 24, d + 24), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse([12, 16, d + 12, d + 16], fill=(0, 0, 0, 155))
    shadow = shadow.filter(ImageFilter.GaussianBlur(8))
    base.alpha_composite(shadow, (cx - radius - 12, cy - radius - 10))

    circle_layer = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    circle_layer.paste(cropped, (0, 0), mask)
    base.alpha_composite(circle_layer, (cx - radius, cy - radius))

    draw = ImageDraw.Draw(base)
    draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], outline=ring_color, width=5)

    # 下方小胶囊标签
    f_lbl = load_font(26, bold=True)
    bbox = draw.textbbox((0, 0), label, font=f_lbl)
    lw = (bbox[2] - bbox[0]) + 34
    lx = max(24, min(base.width - lw - 24, cx - lw // 2))
    ly = cy + radius - 16
    draw_pill(
        draw, lx, ly, label, f_lbl,
        bg=(14, 18, 28, 235), fg=(255, 255, 255, 255), border=ring_color, pad_x=17, pad_y=8, border_w=2,
    )
    return base


def paste_rounded_card(
    base: Image.Image,
    card_img: Image.Image,
    x: int,
    y: int,
    w: int,
    h: int,
    label: str,
    border_color: tuple[int, int, int, int],
    anchor_x: float = 0.5,
    anchor_y: float = 0.5,
) -> Image.Image:
    base = base.convert("RGBA")
    cropped = cover_crop(card_img, w, h, anchor_x=anchor_x, anchor_y=anchor_y).convert("RGBA")
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=22, fill=255)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.paste(cropped, (0, 0), mask)
    base.alpha_composite(layer, (x, y))

    draw = ImageDraw.Draw(base)
    # 底部半透明条承载角标
    bar_h = 50
    draw.rounded_rectangle([x + 2, y + h - bar_h - 2, x + w - 2, y + h - 2], radius=16, fill=(10, 13, 22, 220))
    draw.rounded_rectangle([x, y, x + w, y + h], radius=22, outline=border_color, width=3)
    f = fit_font(label, w - 24, 24, 18, bold=True)
    bbox = draw.textbbox((0, 0), label, font=f)
    tx = x + (w - (bbox[2] - bbox[0])) // 2 - bbox[0]
    ty = y + h - bar_h + (bar_h - (bbox[3] - bbox[1])) // 2 - bbox[1] - 2
    draw.text((tx, ty), label, font=f, fill=(255, 255, 255, 255))
    return base


def build_v4a_douyin_3x4(frame_orbit: Image.Image, frame_station: Image.Image) -> tuple[Image.Image, list[str]]:
    W, H = 1200, 1600
    # 将暗夜光轨沧屿赤纹真鞋居中偏中下呈现，确保鞋身处于 y=520..1260，绝不被顶部标题与底部胶囊遮挡
    bg_fit = cover_crop(frame_orbit, W, H, anchor_x=0.5, anchor_y=0.42).convert("RGBA")
    canvas = Image.new("RGBA", (W, H), (10, 12, 18, 255))
    canvas.alpha_composite(bg_fit, (0, 70))

    # 顶部与底部深炭黑柔和渐变托底
    canvas = apply_vertical_gradient(canvas, 0, 480, 248, 0, (9, 11, 17))
    canvas = apply_vertical_gradient(canvas, 1270, H, 0, 248, (9, 11, 17))

    draw = ImageDraw.Draw(canvas)
    texts: list[str] = []

    # 顶部双胶囊
    t_badge_l = "春节测款 · 异星鱼眼换款"
    t_badge_r = "AI辅助视觉演示"
    texts.extend([t_badge_l, t_badge_r])
    draw_pill(
        draw, 68, 52, t_badge_l, load_font(30, bold=True),
        bg=(28, 24, 14, 235), fg=(250, 204, 21, 255), border=(250, 204, 21, 235), pad_x=26, pad_y=12, border_w=2,
    )
    f_r = load_font(26, bold=False)
    br = draw.textbbox((0, 0), t_badge_r, font=f_r)
    rw = (br[2] - br[0]) + 44
    draw_pill(
        draw, W - 68 - rw, 56, t_badge_r, f_r,
        bg=(18, 22, 32, 200), fg=(215, 222, 235, 255), border=(148, 163, 184, 150), pad_x=22, pad_y=11, border_w=2,
    )

    # 顶部高对比三行大字钩子（左右留白 >= 68px）
    max_w = W - 136
    t_h1 = "异星鱼眼爆款"
    t_h2 = "四张图换自家新鞋"
    t_sub = "锁立体鞋标与藏蓝红线 · 春运站台上脚实测"
    texts.extend([t_h1, t_h2, t_sub])

    f1 = fit_font(t_h1, max_w, 92, 60, bold=True)
    f2 = fit_font(t_h2, max_w, 96, 62, bold=True)
    f3 = fit_font(t_sub, max_w, 38, 26, bold=False)

    draw_shadow_text(draw, (68, 148), t_h1, f1, (255, 255, 255, 255), stroke_w=2, stroke_fill=(8, 10, 16, 255))
    draw_shadow_text(draw, (68, 252), t_h2, f2, (250, 204, 21, 255), stroke_w=3, stroke_fill=(12, 14, 20, 255))
    draw_shadow_text(draw, (68, 372), t_sub, f3, (232, 238, 248, 255), stroke_w=1, stroke_fill=(8, 10, 16, 220))

    # 右下侧高光圆形画中画（春运高铁站台上脚实拍帧，位置避开中央鞋身主视觉）
    lbl_inset = "春运站台上脚"
    texts.append(lbl_inset)
    canvas = paste_circle_inset(
        canvas, frame_station, cx=1004, cy=1208, radius=132,
        ring_color=(250, 204, 21, 255), label=lbl_inset, anchor_x=0.55, anchor_y=0.68,
    )

    # 底部三枚等宽圆角卖点胶囊
    draw = ImageDraw.Draw(canvas)
    pills = ["① 锁外侧立体鞋标", "② 纯白内衬不串色", "③ 当天出片看样"]
    texts.extend(pills)
    gap = 22
    pill_w = (W - 136 - gap * 2) // 3
    for i, pt in enumerate(pills):
        px = 68 + i * (pill_w + gap)
        fp = fit_font(pt, pill_w - 30, 30, 22, bold=True)
        draw_pill(
            draw, px, 1446, pt, fp,
            bg=(15, 20, 30, 235), fg=(255, 255, 255, 255), border=(250, 204, 21, 195),
            pad_x=14, pad_y=18, border_w=2, fixed_w=pill_w,
        )

    return canvas.convert("RGB"), texts


def build_v4a_douyin_4x3(frame_orbit: Image.Image, frame_station: Image.Image, pair_img: Image.Image) -> tuple[Image.Image, list[str]]:
    W, H = 1600, 1200
    canvas = Image.new("RGBA", (W, H), (10, 12, 18, 255))

    # 右侧完整无遮挡呈现 V4 异星光轨沧屿赤纹真鞋（宽 1020 x 高 1200，贴右放置）
    right_panel = cover_crop(frame_orbit, 1020, H, anchor_x=0.52, anchor_y=0.52).convert("RGBA")
    canvas.alpha_composite(right_panel, (W - 1020, 0))

    # 左侧 0..840 平滑渐变融合，保障右侧鞋子 100% 锐利零遮挡、左侧排版区高对比
    canvas = apply_horizontal_gradient(canvas, 0, 620, 255, 245, (10, 12, 18))
    canvas = apply_horizontal_gradient(canvas, 620, 900, 245, 0, (10, 12, 18))
    canvas = apply_vertical_gradient(canvas, 980, H, 0, 215, (10, 12, 18))

    draw = ImageDraw.Draw(canvas)
    texts: list[str] = []

    t_badge_l = "春节鞋靴测款 · 同运镜换款"
    t_badge_r = "AI辅助视觉演示"
    texts.extend([t_badge_l, t_badge_r])
    draw_pill(
        draw, 68, 60, t_badge_l, load_font(30, bold=True),
        bg=(28, 24, 14, 240), fg=(250, 204, 21, 255), border=(250, 204, 21, 235), pad_x=24, pad_y=12, border_w=2,
    )
    f_r = load_font(25, bold=False)
    br = draw.textbbox((0, 0), t_badge_r, font=f_r)
    rw = (br[2] - br[0]) + 40
    draw_pill(
        draw, W - 54 - rw, 44, t_badge_r, f_r,
        bg=(14, 18, 28, 205), fg=(226, 232, 240, 255), border=(148, 163, 184, 160), pad_x=20, pad_y=10, border_w=2,
    )

    # 左侧高对比三行大字钩子（宽度锁在 660px 内，绝不碰右侧鞋子）
    left_max_w = 660
    t_h1 = "异星鱼眼爆款"
    t_h2 = "四图换自家新鞋"
    t_sub = "春运站台上脚 · 藏蓝红线质感拉满"
    texts.extend([t_h1, t_h2, t_sub])

    f1 = fit_font(t_h1, left_max_w, 86, 56, bold=True)
    f2 = fit_font(t_h2, left_max_w, 90, 58, bold=True)
    f3 = fit_font(t_sub, left_max_w, 36, 24, bold=False)

    draw_shadow_text(draw, (68, 174), t_h1, f1, (255, 255, 255, 255), stroke_w=2)
    draw_shadow_text(draw, (68, 280), t_h2, f2, (250, 204, 21, 255), stroke_w=3)
    draw_shadow_text(draw, (68, 404), t_sub, f3, (226, 232, 240, 255), stroke_w=1)

    # 左下「4张无字实拍图 → 春运站台成片」双圆角对照卡
    lbl_c1 = "4张无字实拍图"
    lbl_c2 = "春运站台成片"
    texts.extend([lbl_c1, lbl_c2])
    canvas = paste_rounded_card(
        canvas, pair_img, x=68, y=530, w=292, h=370,
        label=lbl_c1, border_color=(148, 163, 184, 210), anchor_x=0.5, anchor_y=0.65,
    )
    canvas = paste_rounded_card(
        canvas, frame_station, x=420, y=530, w=292, h=370,
        label=lbl_c2, border_color=(250, 204, 21, 240), anchor_x=0.55, anchor_y=0.65,
    )
    draw = ImageDraw.Draw(canvas)
    # 中间金色箭头
    f_arr = load_font(54, bold=True)
    draw_shadow_text(draw, (366, 680), "→", f_arr, (250, 204, 21, 255), stroke_w=2)

    # 底部横条三枚卖点胶囊
    pills = ["① 锁立体鞋标红线", "② 纯白内衬零变形", "③ 按条定制当天看样"]
    texts.extend(pills)
    gap = 20
    px = 68
    for pt in pills:
        fp = load_font(28, bold=True)
        rect = draw_pill(
            draw, px, 1020, pt, fp,
            bg=(15, 20, 30, 235), fg=(255, 255, 255, 255), border=(250, 204, 21, 195),
            pad_x=24, pad_y=16, border_w=2,
        )
        px = rect[2] + gap

    return canvas.convert("RGB"), texts


def build_v4b_xhs_3x4(frame_floor: Image.Image, macro_img: Image.Image) -> tuple[Image.Image, list[str]]:
    W, H = 1200, 1600
    # 主视觉采用居家暖木地板上脚大特写（外侧 DC* 立体标 + 藏蓝反绒红线 + 纯白内衬占比超大，彻底杜绝遮挡人脸与旧鞋首帧）
    bg_fit = cover_crop(frame_floor, W, H, anchor_x=0.5, anchor_y=0.56).convert("RGBA")
    canvas = Image.new("RGBA", (W, H), (18, 14, 14, 255))
    canvas.alpha_composite(bg_fit, (0, 60))

    canvas = apply_vertical_gradient(canvas, 0, 500, 252, 0, (16, 13, 15))
    canvas = apply_vertical_gradient(canvas, 1270, H, 0, 250, (16, 13, 15))

    draw = ImageDraw.Draw(canvas)
    texts: list[str] = []

    t_badge_l = "小红书种草测款 · 口播换款"
    t_badge_r = "AI辅助视觉演示"
    texts.extend([t_badge_l, t_badge_r])
    draw_pill(
        draw, 68, 52, t_badge_l, load_font(30, bold=True),
        bg=(225, 29, 72, 235), fg=(255, 255, 255, 255), border=(253, 164, 175, 220), pad_x=26, pad_y=12, border_w=2,
    )
    f_r = load_font(26, bold=False)
    br = draw.textbbox((0, 0), t_badge_r, font=f_r)
    rw = (br[2] - br[0]) + 44
    draw_pill(
        draw, W - 68 - rw, 56, t_badge_r, f_r,
        bg=(22, 18, 22, 200), fg=(235, 228, 230, 255), border=(203, 213, 225, 145), pad_x=22, pad_y=11, border_w=2,
    )

    max_w = W - 136
    t_h1 = "千万别穿这双鞋过年"
    t_h2 = "口播爆款四图直接换"
    t_sub = "藏蓝反绒红线 + 木地板上脚测软弹 · 不撞鞋"
    texts.extend([t_h1, t_h2, t_sub])

    f1 = fit_font(t_h1, max_w, 86, 56, bold=True)
    f2 = fit_font(t_h2, max_w, 90, 58, bold=True)
    f3 = fit_font(t_sub, max_w, 36, 25, bold=False)

    draw_shadow_text(draw, (68, 146), t_h1, f1, (255, 255, 255, 255), stroke_w=2)
    draw_shadow_text(draw, (68, 250), t_h2, f2, (253, 224, 71, 255), stroke_w=3)
    draw_shadow_text(draw, (68, 368), t_sub, f3, (245, 240, 238, 255), stroke_w=1)

    # 右下侧微距品质圆窗（赤红鞋舌与反绒红车线真鞋特写，位于右下木地板空白区，0 遮挡主鞋）
    lbl_macro = "真鞋反绒红线"
    texts.append(lbl_macro)
    canvas = paste_circle_inset(
        canvas, macro_img, cx=1004, cy=1216, radius=130,
        ring_color=(251, 113, 133, 255), label=lbl_macro, anchor_x=0.5, anchor_y=0.5,
    )

    draw = ImageDraw.Draw(canvas)
    pills = ["① 告别寄样等排期", "② 反绒走线清晰", "③ 按条定制当天看样"]
    texts.extend(pills)
    gap = 22
    pill_w = (W - 136 - gap * 2) // 3
    for i, pt in enumerate(pills):
        px = 68 + i * (pill_w + gap)
        fp = fit_font(pt, pill_w - 28, 30, 21, bold=True)
        draw_pill(
            draw, px, 1446, pt, fp,
            bg=(28, 18, 22, 235), fg=(255, 255, 255, 255), border=(251, 113, 133, 210),
            pad_x=14, pad_y=18, border_w=2, fixed_w=pill_w,
        )

    return canvas.convert("RGB"), texts


def main() -> int:
    for p in (CLIP_VA_ORBIT, CLIP_VA_STATION, CLIP_VB_FLOOR, IMG_PAIR_45, IMG_TONGUE_MACRO):
        if not p.is_file():
            raise FileNotFoundError(f"缺少封面源素材: {p}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DESKTOP_DIR.mkdir(parents=True, exist_ok=True)

    f_orbit, t_orbit, sc_orbit = extract_sharpest_frame(CLIP_VA_ORBIT, 1.2, 3.2, 0.12)
    print(f"[FRAME] vA_orbit sharpest @ {t_orbit:.2f}s (score={sc_orbit:.1f}, size={f_orbit.size})")

    f_station, t_station, sc_station = extract_sharpest_frame(CLIP_VA_STATION, 1.5, 3.5, 0.12)
    print(f"[FRAME] vA_station sharpest @ {t_station:.2f}s (score={sc_station:.1f}, size={f_station.size})")

    f_floor, t_floor, sc_floor = extract_sharpest_frame(CLIP_VB_FLOOR, 0.8, 3.2, 0.12)
    print(f"[FRAME] vB_floor sharpest @ {t_floor:.2f}s (score={sc_floor:.1f}, size={f_floor.size})")

    pair_img = Image.open(IMG_PAIR_45).convert("RGB")
    macro_img = Image.open(IMG_TONGUE_MACRO).convert("RGB")

    c_dy_3x4, txt_dy_3x4 = build_v4a_douyin_3x4(f_orbit, f_station)
    c_dy_4x3, txt_dy_4x3 = build_v4a_douyin_4x3(f_orbit, f_station, pair_img)
    c_xhs_3x4, txt_xhs_3x4 = build_v4b_xhs_3x4(f_floor, macro_img)

    # 全部封面文案硬过合规闸门
    for name, txts in (
        ("v4a_douyin_3x4", txt_dy_3x4),
        ("v4a_douyin_4x3", txt_dy_4x3),
        ("v4b_xhs_3x4", txt_xhs_3x4),
    ):
        qa = qa_check_copy("\n".join(txts))
        if not qa.get("ok"):
            raise RuntimeError(f"封面 {name} 文案未过合规闸门: {qa}")
        print(f"[QA_OK] {name}: {len(txts)} text blocks passed")

    outputs = [
        (OUT_DIR / "v4a_douyin_cover_3x4_1200x1600.jpg", c_dy_3x4, (1200, 1600)),
        (OUT_DIR / "v4a_douyin_cover_4x3_1600x1200.jpg", c_dy_4x3, (1600, 1200)),
        (OUT_DIR / "v4b_xhs_cover_3x4_1200x1600.jpg", c_xhs_3x4, (1200, 1600)),
    ]
    for path, im, expected in outputs:
        assert im.size == expected, f"尺寸不符: {path.name} got {im.size}, expected {expected}"
        im.save(path, format="JPEG", quality=95, subsampling=0)
        shutil.copy2(path, DESKTOP_DIR / path.name)
        print(f"[SAVED] {path} ({path.stat().st_size:,} bytes, {im.size[0]}x{im.size[1]}) -> synced Desktop")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
