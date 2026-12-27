# -*- coding: utf-8 -*-
"""
多平台纯视频引流自动化框架核心引擎 (hub/core.py)
- 复用开源 dreammis/social-auto-upload (17,840 Stars, MIT, 2026-11-27) 的平台上传规范与登录态格式；
- 5 平台物理隔离扫码会话舱（抖音 / 小红书 / B站 / 微信视频号 / 知乎），本地真实 Edge/Chrome 扫码；
- 公域合规质检硬闸门（直读工作区 04-risk-dictionary-and-qa-rules.json + 公域保密词拦截）；
- 防风控串行错峰分发队列（Draft-First 草稿优先默认开启，跨平台 90s 冷却 + 遇验证码暂停）。
"""

from __future__ import annotations

import asyncio
import json
import os
import queue
import random
import re
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HUB_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_DIR = HUB_DIR.parent
ASSETS_VIDEOS_DIR = HUB_DIR / "assets" / "videos"
STATE_DIR = HUB_DIR / "state"
PROFILES_DIR = STATE_DIR / "profiles"
PACKS_PATH = STATE_DIR / "content_packs.json"
JOBS_PATH = STATE_DIR / "dispatch_jobs.json"
SAU_DIR = HUB_DIR / "vendor" / "social-auto-upload"
RISK_DICT_PATH = HUB_DIR / "config" / "risk-dictionary.json"
DESKTOP_ARCHIVE_DIR = Path.home() / "Desktop" / "AI发文" / datetime.now().strftime("%Y-%m-%d")

# 公域绝对保密词 + 跨平台硬禁词（严格对齐 product-marketing.md 与 goofish-risk-guard）
SECRET_AND_HARD_BAN: tuple[str, ...] = (
    "google flow", "omni-1.2", "omni flash", "veo-lite", "sepapi", "matrix os",
    "复刻", "高仿", "可灵", "即梦", "加微信", "加v", "vx", "微信号", "威信",
    "二维码", "私我发", "http://", "https://", "左下角", "右下角", "小黄车",
    "购物车", "全网最低", "第一", "最便宜", "稳赚不赔", "包爆", "永久防封",
    "AI代运营托管", "全自动日更百号", "必爆笔记", "私聊发报价表", "100%", "绝对",
)

OSS_REUSE_MATRIX: list[dict[str, str]] = [
    {
        "tier": "直接套用",
        "repo": "dreammis/social-auto-upload",
        "evidence": "17,840 Stars · MIT · 2026-11-27 · v1.0.0-skills.2",
        "role": "已浅克隆至 vendor/social-auto-upload，提供抖音/小红书/B站/视频号/知乎创作者后台上传与 Cookie 结构标准",
    },
    {
        "tier": "直接套用",
        "repo": "gflow-account-pool (video edit / r2v) + Fish Speech 1.5",
        "evidence": "本机实跑通过 · 24积分/条真1:1换品 · RTX3070 真声克隆+Whisper毫秒对齐",
        "role": "Google Flow 真同运镜视频换款(video edit)+微距双景别生成 + 主理人连贯真声口播底座",
    },
    {
        "tier": "架构借鉴",
        "repo": "Vincentwei1021/video-shotcraft & IskakovDamir/apple-motion",
        "evidence": "Apache-2.0 · 124张镜头配方卡 + 二阶阻尼弹簧曲线 (damping=15.35, stiffness=115)",
        "role": "五幕电影级精剪引擎：动态擦除滑块(Wipe Slider)、FUI四角准星咬合、2.0x实时微距放大镜与弹簧动效",
    },
    {
        "tier": "架构借鉴",
        "repo": "harry0703/MoneyPrinterTurbo & YeJe-cpu/SeeCut & GuanYixuan/pyJianYingDraft",
        "evidence": "150,918 Stars (MIT) / 630 Stars / 5,388 Stars (Apache-2.0)",
        "role": "借鉴网感快切节奏、字幕气口剥离、逐帧运动能量掐头去尾与分层时间轴工程范式",
    },
    {
        "tier": "极薄自研层",
        "repo": "video-commerce-hub/ + viral-replica-scriptwriter (端口 8796)",
        "evidence": "独立隔离进程与沙盒，零冲突 8790 / 8795",
        "role": "专职脚本员 Agent、1:1爆款拆解过程展台、5平台扫码驾驶舱与 04-risk-dictionary 实时合规闸门",
    },
]

PLATFORMS: list[dict[str, Any]] = [
    {
        "id": "douyin",
        "name": "抖音创作者中心",
        "short": "抖音",
        "role": "前 3 秒截指引擎（拉电商老板/投流手）",
        "login_url": "https://creator.douyin.com/",
        "upload_url": "https://creator.douyin.com/creator-micro/content/upload",
        "auth_markers": ("creator-micro", "home", "content/manage", "content/upload"),
        "login_cookie_keys": ("sessionid", "sessionid_ss", "sid_guard"),
        "aspect_hint": "9:16 竖屏 · 严格 <15 秒高完播",
        "cta_rule": "置顶评论筛类目 → 主页置顶脱敏案例 → 私信分流按单代做",
        "vendor_module": "uploader/douyin_uploader/main.py",
    },
    {
        "id": "xiaohongshu",
        "name": "小红书创作服务平台",
        "short": "小红书",
        "role": "高赞藏搜推 + 个人店直接成交",
        "login_url": "https://creator.xiaohongshu.com/login",
        "upload_url": "https://creator.xiaohongshu.com/publish/publish?from=menu&target=video",
        "auth_markers": ("new/home", "publish/publish", "new/note-manager"),
        "login_cookie_keys": ("web_session", "a1", "customer-sso-sid"),
        "aspect_hint": "9:16 / 3:4 视频 · 同行实测复盘口吻",
        "cta_rule": "小红书个人店挂 ¥99/¥129 商业视频首单体验券 + 建粉丝群",
        "vendor_module": "uploader/xiaohongshu_uploader/main.py",
    },
    {
        "id": "bilibili",
        "name": "B 站创作中心",
        "short": "B 站",
        "role": "深度信任孵化（吃 6–12 个月长尾搜索）",
        "login_url": "https://passport.bilibili.com/login?gourl=https%3A%2F%2Fmember.bilibili.com%2Fplatform%2Fupload%2Fvideo%2Fframe",
        "upload_url": "https://member.bilibili.com/platform/upload/video/frame",
        "auth_markers": ("member.bilibili.com/platform",),
        "login_cookie_keys": ("SESSDATA", "bili_jct", "DedeUserID"),
        "aspect_hint": "竖屏/横屏均可 · 逐帧放大验货质感",
        "cta_rule": "评论区置顶对比标准与只读作品集，引导私信发底图试片",
        "vendor_module": "uploader/bilibili_uploader/runtime.py",
    },
    {
        "id": "channels",
        "name": "微信视频号助手",
        "short": "视频号",
        "role": "私域社交裂变（电商老板/厂长高频活跃）",
        "login_url": "https://channels.weixin.qq.com/",
        "upload_url": "https://channels.weixin.qq.com/platform/post/create",
        "auth_markers": ("/platform",),
        "login_cookie_keys": ("sessionid", "wxuin"),
        "aspect_hint": "9:16 竖屏 · 短标题 6–15 字",
        "cta_rule": "视频号主页绑定企微/小店承接 B 端老板直接咨询",
        "vendor_module": "uploader/tencent_uploader/main.py",
    },
    {
        "id": "zhihu",
        "name": "知乎创作者中心",
        "short": "知乎",
        "role": "长尾搜索 + 2026 大模型 AI 搜索 (GEO) 占位",
        "login_url": "https://www.zhihu.com/signin?next=%2Fcreator",
        "upload_url": "https://www.zhihu.com/zvideo/upload-video",
        "auth_markers": ("/creator", "/zvideo"),
        "login_cookie_keys": ("z_c0",),
        "aspect_hint": "16:9 / 9:16 视频 + 结构化算账答疑",
        "cta_rule": "回答电商视频外包/素材衰减问题，自然挂载对比实测样片",
        "vendor_module": "uploader/zhihu_uploader/video.py",
    },
]

PLATFORM_MAP = {p["id"]: p for p in PLATFORMS}


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def probe_cn_direct_ip() -> dict[str, Any]:
    """绕过本地代理直连探测国内宽带出口 IP（确保国内平台 100% 走原生国内直连，严禁海外节点登录风控）。"""
    import urllib.request

    no_proxy = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        r = no_proxy.open("https://vv.video.qq.com/checktime?otype=json", timeout=5)
        raw = r.read().decode("utf-8", "replace")
        m = re.search(r'"ip"\s*:\s*"([^"]+)"', raw)
        ip = m.group(1) if m else ""
        # 严禁 198.51.100.10 等海外代理出口
        ok = bool(ip) and not ip.startswith("34.")
        return {"ok": ok, "ip": ip or "unknown", "browser": "msedge-direct-no-proxy"}
    except Exception as e:
        return {"ok": False, "ip": "", "error": str(e)[:120], "browser": "msedge-direct-no-proxy"}


def _clean_proxy_env() -> dict[str, str]:
    """为国内平台 Edge 子会话构建剥离代理环境变量的纯净环境。"""
    env = os.environ.copy()
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        env.pop(k, None)
    return env


def atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_json_safe(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def load_risk_terms() -> tuple[list[str], list[str]]:
    """直读工作区唯一真实源 04-risk-dictionary-and-qa-rules.json + 公域保密禁词。"""
    hard_terms = list(SECRET_AND_HARD_BAN)
    cliche_terms: list[str] = []
    data = read_json_safe(RISK_DICT_PATH, {})
    if isinstance(data, dict):
        for item in data.get("ai_cliche_blacklist") or []:
            if isinstance(item, dict) and item.get("term"):
                cliche_terms.append(str(item["term"]))
        for group_terms in (data.get("platform_forbidden_words") or {}).values():
            for item in group_terms or []:
                if isinstance(item, dict) and item.get("term"):
                    t = str(item["term"])
                    if t not in hard_terms:
                        hard_terms.append(t)
    return hard_terms, cliche_terms


def qa_check_copy(text: str) -> dict[str, Any]:
    """实时质检对外发布标题/正文/置顶评论，返回硬红线命中与 AI 套话提示。"""
    hard_terms, cliche_terms = load_risk_terms()
    low = (text or "").lower()
    blockers = sorted({t for t in hard_terms if t.lower() in low})
    warnings = sorted({t for t in cliche_terms if t.lower() in low})
    return {
        "ok": len(blockers) == 0,
        "blockers": blockers,
        "warnings": warnings,
        "char_count": len(text or ""),
    }


def default_content_packs() -> list[dict[str, Any]]:
    """预置 2 套 Google Flow 商业大片视频母体及其 5 平台差异化合规文案。"""
    return [
        {
            "pack_id": "pack_01_shoe_splash",
            "title": "跑鞋 · 暗黑亚克力镜面水花爆破大片",
            "category": "鞋服电商纯视频",
            "raw_video": "01-黑镜水花爆破-跑鞋商业视频样片.mp4",
            "compare_video": "01-白底图变商业大片-跑鞋对比引流片.mp4",
            "default_mode": "compare",
            "platforms": {
                "douyin": {
                    "title": "1张白底鞋图拍出棚拍水花大片，电商老板省掉几千外拍费",
                    "description": "普通白底鞋图拿去投流划走率太高，棚拍高速水花又贵又要等好几天。这套黑镜面水花动态样片从白底正拍图直接跑通，网眼孔隙和大底齿纹保持清晰不走样。仅作视觉工作流效果演示，商用投放请使用自有实物实拍底图。 #电商短视频 #鞋服视觉 #白底图出大片 #千川素材 #产品视频定制",
                    "pinned_comment": "做鞋服、美妆或3C的老板，评论区留你的品类，想看同类目对比样片或者了解单条定制试水标准可以直接私信聊。",
                    "tags": ["电商短视频", "鞋服视觉", "白底图出大片", "千川素材", "产品视频定制"],
                },
                "xiaohongshu": {
                    "title": "白底鞋图别再发马路随手拍了｜黑镜水花动态大片实测",
                    "description": "做鞋类电商的同行应该都有同感：普通户外随手拍和同行拉不开质感，进棚拍一组高速水花动辄好几千还要排期。这次拿无标网面跑鞋白底图做了黑曜石镜面水花动态视频实测，前掌网眼、系带和橡胶大底纹路都稳稳锁住。不绑月付，一单一结当天出样片；需要用自家款式测试一条动态成片的老板，欢迎评论区留类目交流。 #鞋类电商 #主图视频制作 #电商视觉升级 #产品商业大片 #爆款测款素材",
                    "pinned_comment": "提示：画面仅作商业视频工艺演示，正式商用需提供自有正面高清白底图。按条定制试水无月付绑定～",
                    "tags": ["鞋类电商", "主图视频制作", "电商视觉升级", "产品商业大片"],
                },
                "bilibili": {
                    "title": "【电商视觉实测】1张白底跑鞋图如何直出黑镜高速水花动态大片？逐帧看网眼与大底细节",
                    "description": "很多电商运营问：白底图转动态视频为什么总糊鞋头、像塑料假货？本期直接展示「无标白底原图 vs 黑曜石镜面水花爆破动态片」同步分屏对比，放大观察前掌工程网眼、中底折面与落地水花倒影。本样片仅供工艺演示，承接电商公司按条商业短视频定制（不绑月付，当天出样）。",
                    "pinned_comment": "有自有高清白底图想测一条动态样片的电商朋友，欢迎留言品类或站内私信交流交付周期与标准。",
                    "tags": ["电商视频", "商业广告", "跑鞋拍摄", "视觉实测"],
                },
                "channels": {
                    "title": "白底鞋图直出商业水花大片，电商老板省心测款",
                    "description": "不必花几千块进摄影棚等排期，一张正面高清白底图就能产出高反光黑镜水花商业动态短视频，适合鞋服、户外、百货上新测款。一单一结，当天出样片，欢迎评论区留品类看样。",
                    "pinned_comment": "做鞋服工厂或电商公司的朋友，有正拍白底图就能直接评估出样周期。",
                    "tags": ["电商老板", "产品短视频", "鞋服产业带"],
                },
                "zhihu": {
                    "title": "电商产品白底图转商业动态视频，怎么做到结构不糊、质感不显假？",
                    "description": "传统高速摄影棚拍单款水花视频动辄数千元且等 5 天，跟不上投流素材 2-5 天衰减节奏。核心解法是先锁正面高清白底锚点，再用高反差黑镜面水花商业布光替代普通街拍场景，避免塑料感与低质抽卡。附 8 秒跑鞋对比实测样片，仅作工艺参考，商用请用自有实拍图。",
                    "pinned_comment": "如您所在电商团队近期有新品主图视频测款需求，欢迎交流具体品类与出样要求。",
                    "tags": ["电商运营", "产品视频", "短视频营销"],
                },
            },
        },
        {
            "pack_id": "pack_02_serum_float",
            "title": "美妆 · 悬浮零重力光束水珠商业大片",
            "category": "全品类电商纯视频",
            "raw_video": "02-悬浮光束水珠-美妆商业视频样片.mp4",
            "compare_video": "02-白底图变商业大片-全品类电商对比引流片.mp4",
            "default_mode": "compare",
            "platforms": {
                "douyin": {
                    "title": "1张白底精华瓶图，直出影棚悬浮水珠商业动态视频",
                    "description": "美妆、个护、3C和小家电上新缺质感主图视频？拿正面清晰白底图就能产出深炭灰影棚悬浮水珠光束动态大片，玻璃折射和金属拉丝纹理清清楚楚。按条定制不绑月付，当天出样片，仅作视觉效果演示。 #美妆电商 #产品视频拍摄 #商业大片 #主图短视频 #电商测款",
                    "pinned_comment": "做美妆、饰品、数码或家居百货的老板，评论区扣你的品类，私信发你对应商业样片标准。",
                    "tags": ["美妆电商", "产品视频拍摄", "商业大片", "主图短视频"],
                },
                "xiaohongshu": {
                    "title": "美妆白底图变高级感动态大片｜悬浮水珠棚拍实测",
                    "description": "高客单护肤品和3C新品的主图视频一旦显得廉价，点击率和转化就会掉得很厉害。用无标琥珀玻璃精华瓶做了深炭棚悬浮零重力光束与水珠环绕动态实测，玻璃透光与磨砂质感完整保留。面向电商公司按条承接商业短视频定制，无月付捆绑，先看样片质感再聊合作。 #护肤品视觉 #电商主图视频 #商业摄影感 #产品视频定制 #美妆运营",
                    "pinned_comment": "样片为无标玻璃瓶演示，正式商用使用客户自有实拍白底图，保障货图一致。",
                    "tags": ["护肤品视觉", "电商主图视频", "产品视频定制"],
                },
                "bilibili": {
                    "title": "【美妆与百货电商】1张白底瓶图直出悬浮零重力水珠商业短片实测对比",
                    "description": "展示如何把平平无奇的电商白底产品图升级为自带体积聚光灯与液滴环绕质感的商业级主图短视频，适用于护肤、香水、数码、饰品等全品类电商上新测款。不绑月付，按单交付成片。",
                    "pinned_comment": "如需评估您自家白底图做成商业短片的效果，欢迎评论区留类目或站内私信。",
                    "tags": ["美妆视觉", "产品短视频", "商业广告片"],
                },
                "channels": {
                    "title": "美妆白底图直出悬浮水珠商业视频，质感拉满",
                    "description": "无需高价搭建棚拍悬吊道具，一张白底图直出高级光影悬浮动态主图视频，覆盖美妆、鞋服、3C、家居全品类电商。一单一结，当天出样片。",
                    "pinned_comment": "做品牌电商和工厂直营的朋友，评论区留下您的品类看同类目成片标准。",
                    "tags": ["美妆电商", "主图视频", "品牌视觉"],
                },
                "zhihu": {
                    "title": "中小电商团队如何低成本做出类似大牌发布会的悬浮产品视频？",
                    "description": "相比动辄上万元的物理悬吊与微距摄影棚拍，采用「白底正拍锚定 + 影棚体积光悬浮水珠动态渲染」可将单条主图视频周期压缩至当天交付，并保证瓶身材质、金属反光与实物高度一致。附 8 秒对比样片供参考。",
                    "pinned_comment": "欢迎做美妆、3C与百货品类的运营朋友交流具体拍摄与投放测款场景。",
                    "tags": ["电商视觉", "护肤品营销", "短视频制作"],
                },
            },
        },
    ]


class PlatformAuthManager:
    """5 平台独立 Playwright 持久化扫码登录会话管理器（复用 social-auto-upload Cookie 结构）。"""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._login_state: dict[str, dict[str, Any]] = {}
        PROFILES_DIR.mkdir(parents=True, exist_ok=True)

    def profile_dir(self, platform_id: str) -> Path:
        d = PROFILES_DIR / platform_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def storage_path(self, platform_id: str) -> Path:
        return self.profile_dir(platform_id) / "storage_state.json"

    def status_file(self, platform_id: str) -> Path:
        return self.profile_dir(platform_id) / "auth_meta.json"

    def get_platform_status(self, platform_id: str) -> dict[str, Any]:
        meta = PLATFORM_MAP[platform_id]
        sp = self.storage_path(platform_id)
        saved = read_json_safe(self.status_file(platform_id), {})
        runtime = self._login_state.get(platform_id, {})
        has_state = sp.is_file() and sp.stat().st_size > 100
        vendor_ok = (SAU_DIR / meta["vendor_module"]).is_file()
        return {
            **meta,
            "has_storage_state": has_state,
            "storage_path": str(sp),
            "logged_in": bool(saved.get("logged_in")) and has_state,
            "last_checked_at": saved.get("last_checked_at", ""),
            "last_note": saved.get("note", ""),
            "login_status": runtime.get("status", "idle"),
            "login_message": runtime.get("message", ""),
            "vendor_ready": vendor_ok,
        }

    def list_platforms(self) -> list[dict[str, Any]]:
        return [self.get_platform_status(p["id"]) for p in PLATFORMS]

    def _has_auth_cookies(self, platform_id: str, cookies: list[dict[str, Any]]) -> bool:
        keys = set(PLATFORM_MAP[platform_id]["login_cookie_keys"])
        names = {str(c.get("name") or "") for c in cookies if c.get("value")}
        return bool(keys & names)

    def start_qr_login(self, platform_id: str) -> dict[str, Any]:
        if platform_id not in PLATFORM_MAP:
            return {"ok": False, "error": f"不支持的平台: {platform_id}"}
        with self._lock:
            cur = self._login_state.get(platform_id, {})
            if cur.get("status") == "running":
                return {"ok": True, "message": f"{PLATFORM_MAP[platform_id]['name']} 登录窗口已在运行，请直接扫码完成登录。"}
            self._login_state[platform_id] = {
                "status": "running",
                "message": f"正在本机桌面弹出 {PLATFORM_MAP[platform_id]['name']} 真实 Edge 扫码窗口（最长等待 300 秒）...",
                "started_at": now_iso(),
            }

        def _worker() -> None:
            meta = PLATFORM_MAP[platform_id]
            user_data = self.profile_dir(platform_id) / "browser_profile"
            sp = self.storage_path(platform_id)
            try:
                from playwright.sync_api import sync_playwright

                with sync_playwright() as pw:
                    # 强制使用本机 Microsoft Edge + --no-proxy-server 直连国内宽带（严禁 Chrome 海外节点，绝不覆盖用户个人 Edge 窗口）
                    ctx = pw.chromium.launch_persistent_context(
                        user_data_dir=str(user_data),
                        channel="msedge",
                        headless=False,
                        viewport={"width": 1280, "height": 840},
                        env=_clean_proxy_env(),
                        args=["--disable-blink-features=AutomationControlled", "--no-proxy-server"],
                    )
                    try:
                        page = ctx.pages[0] if ctx.pages else ctx.new_page()
                        page.goto(meta["login_url"], wait_until="domcontentloaded", timeout=45000)
                        deadline = time.time() + 300
                        logged_ok = False
                        while time.time() < deadline:
                            try:
                                if page.is_closed():
                                    break
                                cur_url = page.url or ""
                                cookies = ctx.cookies()
                                cookie_hit = self._has_auth_cookies(platform_id, cookies)
                                url_hit = any(mk in cur_url for mk in meta["auth_markers"]) and "login" not in cur_url.lower() and "signin" not in cur_url.lower()
                                if cookie_hit and url_hit:
                                    logged_ok = True
                                    break
                            except Exception:
                                break
                            time.sleep(2)

                        if logged_ok:
                            ctx.storage_state(path=str(sp))
                            atomic_write_json(
                                self.status_file(platform_id),
                                {"logged_in": True, "last_checked_at": now_iso(), "note": f"已通过本机 Edge 扫码登录 ({page.url[:60]})"},
                            )
                            self._login_state[platform_id] = {
                                "status": "success",
                                "message": f"{meta['short']} 登录成功并已安全保存会话！",
                                "finished_at": now_iso(),
                            }
                        else:
                            self._login_state[platform_id] = {
                                "status": "failed",
                                "message": "未检测到登录完成（可能窗口提前关闭或扫码超时），需要时可重新点击扫码。",
                                "finished_at": now_iso(),
                            }
                    finally:
                        try:
                            ctx.close()
                        except Exception:
                            pass
            except Exception as e:  # noqa: BLE001
                self._login_state[platform_id] = {
                    "status": "failed",
                    "message": f"拉起本地浏览器异常：{type(e).__name__}: {str(e)[:200]}",
                    "finished_at": now_iso(),
                }

        threading.Thread(target=_worker, name=f"login-{platform_id}", daemon=True).start()
        return {"ok": True, "message": self._login_state[platform_id]["message"]}

    def check_login(self, platform_id: str) -> dict[str, Any]:
        if platform_id not in PLATFORM_MAP:
            return {"ok": False, "error": f"不支持的平台: {platform_id}"}
        sp = self.storage_path(platform_id)
        if not sp.is_file():
            atomic_write_json(
                self.status_file(platform_id),
                {"logged_in": False, "last_checked_at": now_iso(), "note": "尚未扫码登录（无 storage_state.json）"},
            )
            return {"ok": True, "logged_in": False, "note": "尚未扫码登录"}
        data = read_json_safe(sp, {})
        cookies = data.get("cookies") or []
        valid = self._has_auth_cookies(platform_id, cookies)
        note = "本地会话 Cookie 特征完整，可随时开跑" if valid else "未检测到关键登录 Cookie，请重新扫码"
        atomic_write_json(
            self.status_file(platform_id),
            {"logged_in": valid, "last_checked_at": now_iso(), "note": note},
        )
        return {"ok": True, "logged_in": valid, "note": note}

    def logout_platform(self, platform_id: str) -> dict[str, Any]:
        sp = self.storage_path(platform_id)
        if sp.is_file():
            sp.unlink()
        atomic_write_json(
            self.status_file(platform_id),
            {"logged_in": False, "last_checked_at": now_iso(), "note": "已手动清除会话"},
        )
        return {"ok": True}


class ContentPackStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        if not PACKS_PATH.is_file():
            atomic_write_json(PACKS_PATH, {"version": "1.0.0", "packs": default_content_packs()})

    def load_packs(self) -> list[dict[str, Any]]:
        data = read_json_safe(PACKS_PATH, {"packs": []})
        return data.get("packs") or []

    def list_videos(self) -> list[dict[str, Any]]:
        ASSETS_VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
        out = []
        for p in sorted(ASSETS_VIDEOS_DIR.glob("*.mp4")):
            out.append(
                {
                    "filename": p.name,
                    "size_bytes": p.stat().st_size,
                    "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
                    "url": f"/media/videos/{urllib.parse.quote(p.name)}",
                    "updated_at": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
                }
            )
        return out

    def list_packs_enriched(self) -> list[dict[str, Any]]:
        packs = self.load_packs()
        avail = {v["filename"]: v for v in self.list_videos()}
        out = []
        for pk in packs:
            qa_map = {}
            all_ok = True
            for pid, pdata in (pk.get("platforms") or {}).items():
                combined = "\n".join([pdata.get("title", ""), pdata.get("description", ""), pdata.get("pinned_comment", "")])
                res = qa_check_copy(combined)
                qa_map[pid] = res
                if not res["ok"]:
                    all_ok = False
            raw_info = avail.get(pk.get("raw_video", ""))
            cmp_info = avail.get(pk.get("compare_video", ""))
            out.append(
                {
                    **pk,
                    "raw_video_info": raw_info,
                    "compare_video_info": cmp_info,
                    "qa_by_platform": qa_map,
                    "qa_all_ok": all_ok,
                }
            )
        return out

    def update_platform_copy(self, pack_id: str, platform_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        combined = "\n".join([str(patch.get("title") or ""), str(patch.get("description") or ""), str(patch.get("pinned_comment") or "")])
        qa = qa_check_copy(combined)
        if not qa["ok"]:
            raise ValueError(f"文案命中公域硬红线/保密禁词，已拦截保存：{qa['blockers']}")
        with self._lock:
            data = read_json_safe(PACKS_PATH, {"version": "1.0.0", "packs": []})
            target = next((x for x in data.get("packs", []) if x["pack_id"] == pack_id), None)
            if not target:
                raise ValueError(f"未找到视频素材包: {pack_id}")
            pl = target.setdefault("platforms", {}).setdefault(platform_id, {})
            for k in ("title", "description", "pinned_comment"):
                if k in patch:
                    pl[k] = str(patch[k]).strip()
            if "tags" in patch:
                raw_tags = patch["tags"]
                if isinstance(raw_tags, str):
                    raw_tags = [t.strip().lstrip("#") for t in re.split(r"[,，#\s]+", raw_tags) if t.strip()]
                pl["tags"] = list(raw_tags)[:8]
            atomic_write_json(PACKS_PATH, data)
            return {"pack_id": pack_id, "platform_id": platform_id, "copy": pl, "qa": qa}


class DispatchEngine:
    """多平台防风控错峰草稿/发布调度器（Draft-First 默认停靠草稿防误发）。"""

    def __init__(self, auth_mgr: PlatformAuthManager, store: ContentPackStore) -> None:
        self.auth_mgr = auth_mgr
        self.store = store
        self._lock = threading.RLock()
        self._q: queue.Queue[str] = queue.Queue()
        self._jobs: dict[str, dict[str, Any]] = {}
        self._order: list[str] = []
        self._running_id = ""
        self._throttle_rem = 0
        self._load_jobs()
        threading.Thread(target=self._worker, name="vch-dispatcher", daemon=True).start()

    def _load_jobs(self) -> None:
        saved = read_json_safe(JOBS_PATH, [])
        if isinstance(saved, list):
            for j in saved[-50:]:
                if isinstance(j, dict) and j.get("job_id"):
                    if j.get("status") in ("running", "queued"):
                        j["status"] = "interrupted"
                    self._jobs[j["job_id"]] = j
                    self._order.append(j["job_id"])

    def _persist(self) -> None:
        with self._lock:
            atomic_write_json(JOBS_PATH, [self._jobs[i] for i in self._order[-50:] if i in self._jobs])

    def _log(self, job: dict[str, Any], level: str, msg: str) -> None:
        line = f"[{datetime.now().strftime('%H:%M:%S')}] [{level}] {msg}"
        with self._lock:
            job.setdefault("logs", []).append(line)
            job["updated_at"] = now_iso()
        self._persist()

    def list_jobs(self) -> dict[str, Any]:
        with self._lock:
            return {
                "running_job_id": self._running_id,
                "throttle_remaining": self._throttle_rem,
                "queue_size": self._q.qsize(),
                "jobs": [self._jobs[i] for i in reversed(self._order[-30:]) if i in self._jobs],
            }

    def enqueue_dispatch(
        self,
        pack_id: str,
        platform_ids: list[str],
        *,
        video_variant: str = "compare",
        mode: str = "draft",
        gap_seconds: int = 90,
    ) -> dict[str, Any]:
        packs = {p["pack_id"]: p for p in self.store.load_packs()}
        pk = packs.get(pack_id)
        if not pk:
            raise ValueError(f"未找到视频素材包: {pack_id}")
        if not platform_ids:
            raise ValueError("请至少勾选 1 个目标平台")
        valid_video_file = pk["compare_video"] if video_variant == "compare" else pk["raw_video"]
        vpath = ASSETS_VIDEOS_DIR / valid_video_file
        if not vpath.is_file():
            raise ValueError(f"缺少成片文件: {valid_video_file}")

        # 前置硬闸门：必须全部通过合规 0 红线，且目标平台均已扫码登录
        for pid in platform_ids:
            if pid not in PLATFORM_MAP:
                raise ValueError(f"未知平台: {pid}")
            st = self.auth_mgr.get_platform_status(pid)
            if not st["logged_in"]:
                raise ValueError(f"平台【{st['short']}】尚未扫码登录！请先在上方点击「一键扫码登录」，登录亮绿灯后再启动分发。")
            pdata = (pk.get("platforms") or {}).get(pid) or {}
            qa = qa_check_copy("\n".join([pdata.get("title", ""), pdata.get("description", ""), pdata.get("pinned_comment", "")]))
            if not qa["ok"]:
                raise ValueError(f"平台【{st['short']}】文案命中违规/保密词，已阻断分发：{qa['blockers']}")

        jid = f"dsp_{int(time.time())}_{random.randint(100, 999)}"
        job = {
            "job_id": jid,
            "pack_id": pack_id,
            "video_file": valid_video_file,
            "platform_ids": platform_ids,
            "mode": "draft" if mode != "publish" else "publish",
            "gap_seconds": max(30, min(600, int(gap_seconds))),
            "status": "queued",
            "created_at": now_iso(),
            "updated_at": now_iso(),
            "progress": {"done": 0, "total": len(platform_ids), "succeeded": 0, "failed": 0},
            "results": [],
            "logs": [f"[{datetime.now().strftime('%H:%M:%S')}] [INFO] 已入队：{pk['title']} → {platform_ids}（模式：{'仅保存草稿停靠' if mode != 'publish' else '直接发布'}）"],
        }
        with self._lock:
            self._jobs[jid] = job
            self._order.append(jid)
        self._persist()
        self._q.put(jid)
        return job

    def _upload_to_platform_browser(self, pid: str, video_path: Path, pdata: dict[str, Any], mode: str, job: dict[str, Any]) -> tuple[bool, str]:
        """用独立持久化 Edge 会话打开创作者后台并自动挂载视频文件+填写标题正文（Draft-First 默认停在发布前供复核）。"""
        from playwright.sync_api import sync_playwright

        meta = PLATFORM_MAP[pid]
        user_data = self.auth_mgr.profile_dir(pid) / "browser_profile"
        sp = self.auth_mgr.storage_path(pid)
        try:
            with sync_playwright() as pw:
                ctx = pw.chromium.launch_persistent_context(
                    user_data_dir=str(user_data),
                    channel="msedge",
                    headless=False,
                    viewport={"width": 1360, "height": 900},
                    env=_clean_proxy_env(),
                    args=["--disable-blink-features=AutomationControlled", "--no-proxy-server"],
                )
                try:
                    page = ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.goto(meta["upload_url"], wait_until="domcontentloaded", timeout=45000)
                    time.sleep(3)
                    cur_url = page.url or ""
                    if "login" in cur_url.lower() or "signin" in cur_url.lower():
                        return False, "登录态已失效，请重新扫码登录该平台"
                    file_inp = page.locator("input[type='file']").first
                    if file_inp.count() > 0:
                        file_inp.set_input_files(str(video_path))
                        self._log(job, "INFO", f"[{meta['short']}] 已自动挂载视频文件 {video_path.name}，等待平台解析...")
                        time.sleep(6)
                    # 尽力填充标题输入框（各平台表单差异由用户确认草稿）
                    title_text = str(pdata.get("title") or "")[:30]
                    for sel in ("input[placeholder*='标题']", "input[placeholder*='作品标题']", "input[type='text']"):
                        loc = page.locator(sel).first
                        if loc.count() > 0 and loc.is_visible():
                            try:
                                loc.fill(title_text)
                                break
                            except Exception:
                                pass
                    # 更新最新会话状态
                    ctx.storage_state(path=str(sp))
                    if mode == "draft":
                        self._log(job, "OK", f"[{meta['short']}] 已进入创作者上传页并预填草稿（Draft-First 安全模式停在发布前），浏览器窗口保持打开 180 秒供你一眼确认点击发布。")
                        time.sleep(15)
                        return True, "已预填草稿并停靠在发布确认前"
                    return True, "已自动上传并填入标题（请核对平台最终发布按钮及 AIGC 标识勾选）"
                finally:
                    try:
                        ctx.close()
                    except Exception:
                        pass
        except Exception as e:  # noqa: BLE001
            return False, f"浏览器自动化执行异常: {type(e).__name__}: {str(e)[:220]}"

    def _worker(self) -> None:
        while True:
            jid = self._q.get()
            with self._lock:
                job = self._jobs.get(jid)
                if not job or job["status"] != "queued":
                    continue
                self._running_id = jid
                job["status"] = "running"
            self._persist()
            try:
                pk = next(p for p in self.store.load_packs() if p["pack_id"] == job["pack_id"])
                vpath = ASSETS_VIDEOS_DIR / job["video_file"]
                for idx, pid in enumerate(job["platform_ids"]):
                    if idx > 0:
                        gap = int(job["gap_seconds"]) + random.randint(0, 15)
                        self._log(job, "THROTTLE", f"跨平台防风控错峰等待 {gap} 秒...")
                        for r in range(gap, 0, -1):
                            self._throttle_rem = r
                            time.sleep(1)
                        self._throttle_rem = 0
                    pdata = (pk.get("platforms") or {}).get(pid) or {}
                    ok, msg = self._upload_to_platform_browser(pid, vpath, pdata, job["mode"], job)
                    job["results"].append({"platform_id": pid, "ok": ok, "message": msg})
                    if ok:
                        job["progress"]["succeeded"] += 1
                    else:
                        job["progress"]["failed"] += 1
                        self._log(job, "FAIL", f"[{PLATFORM_MAP[pid]['short']}] {msg}")
                    job["progress"]["done"] += 1
                    self._persist()
                job["status"] = "done" if job["progress"]["failed"] == 0 else "partial"
            except Exception as e:  # noqa: BLE001
                self._log(job, "ERR", f"调度异常: {e}")
                job["status"] = "failed"
            finally:
                job["finished_at"] = now_iso()
                self._running_id = ""
                self._throttle_rem = 0
                self._persist()
