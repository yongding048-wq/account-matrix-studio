# -*- coding: utf-8 -*-
"""
爆款带货视频 1:1 替换脚本员 Agent 后端模块 (hub/scriptwriter.py)
- 加载两版已实跑的爆款 1:1 替换复刻工程档案（原片、上传商品白底图、脚本单、双景别成片、8 帧质检图）；
- 支持在 8796 控制台输入任意新商品，实时按脚本员 Agent 规范生成结构化 1:1 替换创作脚本并直过合规闸门。
"""

from __future__ import annotations

import json
import re
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .core import HUB_DIR, atomic_write_json, qa_check_copy, read_json_safe

REPLICAS_DIR = HUB_DIR / "assets" / "replicas"
CUSTOM_SCRIPTS_PATH = HUB_DIR / "state" / "custom_scripts.json"

STYLE_PRESETS: dict[str, dict[str, Any]] = {
    "douyin_splash": {
        "name": "抖音高燃快切 · 暗黑镜面水花爆破",
        "platform": "douyin",
        "bpm": 126,
        "accent": "#F59E0B",
        "hook_pattern": "满屏动态擦除滑块（原爆款秒变新款）+ 省棚拍费算账反差",
        "skeleton": [
            {"shot": "镜01", "time": "0.0-3.2s", "framing": "低机位近景", "motion": "贴近黑曜石镜面急推撞停，落水瞬间冠状水花爆破"},
            {"shot": "镜02", "time": "3.2-6.2s", "framing": "100mm微距特写", "motion": "贴面慢扫产品表面织物/材质细节，水珠滚落零变形"},
            {"shot": "镜03", "time": "6.2-8.0s", "framing": "中近景弧线环绕", "motion": "20度慢速轨道环绕定格轮廓与倒影，稳态呼吸收尾"},
        ],
        "flow_shot_a_tpl": (
            "Replace the main product in the reference video with the exact {product_en} from the uploaded white-background image. "
            "Preserve the exact low-angle dolly-in motion, landing impact timing onto the glossy black obsidian mirror stage, "
            "exploding crystal-clear water splash crown, and crisp mirror reflection. Keep surface texture razor-sharp, zero logos, zero text."
        ),
        "flow_shot_b_tpl": (
            "Extreme 100mm commercial macro slow-motion shot gliding across the authentic surface texture and structural seams "
            "of the exact {product_en} from the reference image inside a dark titanium lighting studio. Crystal-clear micro water droplets "
            "bead up and roll off under 45-degree directional rim lighting, surgical focus, zero warping, zero logos, zero text."
        ),
    },
    "xhs_float": {
        "name": "小红书高定种草 · 悬浮光束水珠棚拍",
        "platform": "xiaohongshu",
        "bpm": 116,
        "accent": "#10B981",
        "hook_pattern": "满屏丝滑擦除显影 + 高客单材质通透感同行复盘钩子",
        "skeleton": [
            {"shot": "镜01", "time": "0.0-3.0s", "framing": "中近景仰拍", "motion": "深炭无影棚斜射体积光束点亮，主体零重力轻旋悬浮"},
            {"shot": "镜02", "time": "3.0-5.8s", "framing": "100mm微距特写", "motion": "贴近瓶身/主体边缘轨道推近，透明水珠环绕折射光斑"},
            {"shot": "镜03", "time": "5.8-8.0s", "framing": "全景呼吸定格", "motion": "缓缓拉远展现完整高定比例与细腻哑光/磨砂质感"},
        ],
        "flow_shot_a_tpl": (
            "Replace the hero product in the reference video with the exact {product_en} from the uploaded white-background image. "
            "Keep the exact zero-gravity floating rotation, diagonal warm-white volumetric spotlight beam against a deep charcoal cyclorama, "
            "and orbiting translucent droplets with authentic light refraction. Zero distortion, zero logos, zero text."
        ),
        "flow_shot_b_tpl": (
            "Extreme 100mm luxury commercial macro slow-motion orbital glide along the crisp edges and material finish "
            "of the exact {product_en} from the reference image inside a deep slate-charcoal studio. Delicate crystal droplets "
            "glide smoothly across the surface catching soft caustic highlights, razor-sharp focus, zero text, zero logos."
        ),
    },
    "cyber_storm": {
        "name": "千川起量冲锋 · 暴雨霓虹暗光高速追拍",
        "platform": "douyin",
        "bpm": 128,
        "accent": "#38BDF8",
        "hook_pattern": "高速动态模糊急刹定格 + 户外/机能产品防风防水实测反差",
        "skeleton": [
            {"shot": "镜01", "time": "0.0-2.8s", "framing": "超低机位追焦", "motion": "贴湿润深黑玄武岩舞台高速前追，斜向细雨在逆光下拉出银丝"},
            {"shot": "镜02", "time": "2.8-5.6s", "framing": "子弹时间变速定格", "motion": "高潮瞬间触发升格慢放，青蓝与琥珀双轮廓光锁死主体轮廓"},
            {"shot": "镜03", "time": "5.6-8.0s", "framing": "微距侧逆光特写", "motion": "水珠滑落反光材质特写，证明实物质感与做工细节"},
        ],
        "flow_shot_a_tpl": (
            "Replace the product in the reference clip with the exact {product_en} from the reference image inside a rain-swept "
            "dark studio basalt stage with dual-tone cyan and warm amber rim lights, preserving kinetic tracking camera motion and "
            "speed-ramp rain droplet freeze, razor-sharp material fidelity, zero logos, zero text."
        ),
        "flow_shot_b_tpl": (
            "100mm macro commercial test shot of the exact {product_en} from the reference image under fine mist spray in a dark "
            "basalt studio, water beads repelling crisply off the authentic material weave with dual-tone rim light, zero text."
        ),
    },
}

_SAFE_PUBLIC_REPL = (
    (re.compile(r"1\s*[:：比]\s*1"), "同运镜保真"),
    (re.compile(r"一比一"), "同运镜保真"),
    (re.compile(r"复刻"), "同运镜换款"),
    (re.compile(r"(?i)google\s*flow"), "商业视觉工坊"),
    (re.compile(r"(?i)omni[\-\d\.a-z]*"), "动态视频引擎"),
    (re.compile(r"最|第一|绝对|100%|稳赚|包爆|微信|加v|vx", re.I), ""),
)


def _media_url_from_abs(path: Path) -> str:
    try:
        rel = path.resolve().relative_to((HUB_DIR / "assets").resolve())
        quoted = "/".join(urllib.parse.quote(part) for part in rel.parts)
        return f"/media/assets/{quoted}"
    except Exception:
        return ""


def _sanitize_public(text: str) -> str:
    cur = (text or "").strip()
    for pat, repl in _SAFE_PUBLIC_REPL:
        cur = pat.sub(repl, cur)
    return re.sub(r"\s{2,}", " ", cur).strip()


def list_replica_cases() -> list[dict[str, Any]]:
    """扫描 assets/replicas/*/script_and_edl.json，返回所有已建档的爆款 1:1 替换案例。"""
    if not REPLICAS_DIR.is_dir():
        return []
    cases: list[dict[str, Any]] = []
    for d in sorted(REPLICAS_DIR.iterdir()):
        if not d.is_dir():
            continue
        edl_path = d / "script_and_edl.json"
        if not edl_path.is_file():
            continue
        data = read_json_safe(edl_path, {})
        if not isinstance(data, dict) or not data.get("version_id"):
            continue

        # 补齐本地实文件状态与可访问媒体 URL
        files = data.get("files") or {}
        resolved_urls: dict[str, str] = {}
        file_sizes_kb: dict[str, int] = {}
        for key, raw_p in files.items():
            if not raw_p:
                continue
            if isinstance(raw_p, list):
                resolved_urls[key] = [
                    _media_url_from_abs(Path(x)) for x in raw_p if isinstance(x, str) and Path(x).is_file()
                ]
                continue
            if not isinstance(raw_p, str):
                continue
            p = Path(raw_p)
            if p.is_file():
                resolved_urls[key] = _media_url_from_abs(p)
                file_sizes_kb[key] = max(1, int(p.stat().st_size // 1024))

        vo_blob = "\n".join(data.get("voiceover_4") or [])
        ui_blob = json.dumps(data.get("ui_copy") or {}, ensure_ascii=False)
        qa = qa_check_copy(vo_blob + "\n" + ui_blob)
        cases.append(
            {
                **data,
                "media_urls": resolved_urls,
                "file_sizes_kb": file_sizes_kb,
                "qa": qa,
                "ready": bool(resolved_urls.get("final_master_mp4")),
            }
        )
    return cases


def list_custom_scripts() -> list[dict[str, Any]]:
    data = read_json_safe(CUSTOM_SCRIPTS_PATH, {"items": []})
    return list(data.get("items") or [])


def generate_custom_script(
    product_name: str,
    category: str = "鞋服电商",
    style_key: str = "douyin_splash",
    selling_point: str = "材质细节还原、高质感商业布光",
    product_en: str = "",
) -> dict[str, Any]:
    """脚本员 Agent 一键为新商品生成 1:1 爆款分镜替换脚本，并自动通过合规词库硬闸门。"""
    prod = _sanitize_public(product_name) or "新款透气运动跑鞋"
    cat = _sanitize_public(category) or "鞋服电商"
    sp = _sanitize_public(selling_point) or "结构细节清晰、商业棚拍质感"
    preset = STYLE_PRESETS.get(style_key) or STYLE_PRESETS["douyin_splash"]
    prod_en_clean = (product_en or "").strip() or f"unbranded commercial {prod} product with crisp authentic material details"

    vo4 = [
        _sanitize_public(f"刷到同行高赞{cat}带货大片，不用花几千进影棚重拍，直接同运镜换成你家{prod}。"),
        _sanitize_public(f"第一步拆出原片三镜运镜骨骼，第二步上传一张正面高清白底{prod}图锁定轮廓材质。"),
        _sanitize_public(f"看满屏成片和微距放大细节，{sp}，原片黄金节奏和光影氛围稳稳保留不走样。"),
        _sanitize_public(f"按条定制一单一结，当天出样片验质感，评论区留你的主营类目看同品类换款样片。"),
    ]
    qa = qa_check_copy("\n".join(vo4))

    script_obj = {
        "script_id": f"scr_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "product_name": prod,
        "category": cat,
        "style_key": style_key,
        "style_name": preset["name"],
        "platform": preset["platform"],
        "bpm": preset["bpm"],
        "hook_pattern": preset["hook_pattern"],
        "upload_requirements": [
            f"@图片1：{prod} 正面或 3/4 侧面纯白底高清实拍图（无杂物、无文字贴纸）",
            f"@图片2（可选）：{prod} 关键细节近拍图（锁死{sp[:14]}）",
        ],
        "skeleton_shots": preset["skeleton"],
        "voiceover_4": vo4,
        "voiceover_chars": sum(len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", s)) for s in vo4),
        "flow_prompts": {
            "shot_a_main_replace": preset["flow_shot_a_tpl"].format(product_en=prod_en_clean),
            "shot_b_macro_verify": preset["flow_shot_b_tpl"].format(product_en=prod_en_clean),
        },
        "qa": qa,
    }

    existing = list_custom_scripts()
    existing.insert(0, script_obj)
    atomic_write_json(CUSTOM_SCRIPTS_PATH, {"items": existing[:20]})
    return script_obj
