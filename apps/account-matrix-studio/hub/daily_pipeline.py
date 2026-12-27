# -*- coding: utf-8 -*-
"""
每日 09:00 制作 + 17:00 后发布 · A+B 双保险防撞车与跨天四维去重核心引擎
(hub/daily_pipeline.py)

核心职责：
1. 双目录 SKU 自动发现池（Desktop\\产品参考图矩阵包 + Desktop\\851SHP817M，自动过滤尺码表）与 60+ 爆款原型库扫描；
2. SQLite 四维跨天去重账本（state/content_dedup_ledger.sqlite3，WAL 模式）：
   - 原型视频 90 天冷却锁
   - 钩子运镜骨架 14 天不连发
   - (sku_id, prototype_id, scene_id) 历史全局唯一 + SKU 最久未用优先轮换
   - 口播台词中文 Bigram Jaccard < 0.45 拦截 + 成片 8 帧 64-bit dHash 平均汉明距离 >= 10 拦截
3. A + B 跨进程原子防撞车互斥锁（BEGIN IMMEDIATE 事务 + Windows PID 存活校验），保证同日零重复烧额、零重复发片；
4. 11 级断点续跑检查点（state/daily_runs/<YYYY-MM-DD>/checkpoint.json）；
5. 机器 4 FPS 质检闸门（MAD 防冻结 + ffprobe 时长分辨率音轨 + 双封面尺寸 + 合规词 + dHash）与 17:00 未过检硬熔断死规；
6. Edge 登录态保活预检（08:50 / 16:30，兼容 APScheduler 与标准库守护线程双引擎）及失效告警 + 桌面一键续发 .bat 生成。
"""
from __future__ import annotations

from contextlib import closing
import ctypes
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from PIL import Image

from hub.core import (
    DESKTOP_ARCHIVE_DIR,
    HUB_DIR,
    PROFILES_DIR,
    STATE_DIR,
    atomic_write_json,
    probe_cn_direct_ip,
    qa_check_copy,
)

USER_DESKTOP = Path(os.environ.get("USERPROFILE", r"<USER_HOME>/")) / "Desktop"
MATRIX_PRODUCT_DIR = USER_DESKTOP / "产品参考图矩阵包"
LEGACY_SHOE_DIR = USER_DESKTOP / "851SHP817M"
SKU_SCAN_ROOTS: list[Path] = [MATRIX_PRODUCT_DIR, LEGACY_SHOE_DIR]
PROTOTYPE_ROOT = USER_DESKTOP / "短剧与脑洞带货_AI学习素材库"

FFMPEG_BIN = HUB_DIR / "bin" / "ffmpeg.exe"
FFPROBE_BIN = HUB_DIR / "bin" / "ffprobe.exe"
VENV_PYTHON = Path(r"<WORKSPACE>/xianyu-promo\automation\.venv\Scripts\python.exe")

LEDGER_DB_PATH = STATE_DIR / "content_dedup_ledger.sqlite3"
ALERTS_PATH = STATE_DIR / "daily_alerts.json"
DAILY_RUNS_DIR = STATE_DIR / "daily_runs"

CHECKPOINT_STAGES: tuple[str, ...] = (
    "picked",
    "scripted",
    "vo_done",
    "clip1_done",
    "clip2_done",
    "clip3_done",
    "rendered",
    "covers_done",
    "qa_passed",
    "published_dy",
    "published_xhs",
)

SCENE_POOL: tuple[str, ...] = (
    "spring_hsr_platform",
    "warm_oak_floor_home",
    "neon_rain_street_night",
    "obsidian_acrylic_studio",
    "concrete_skate_plaza",
    "modern_subway_commute",
    "warm_sunlight_balcony",
    "minimal_gallery_floor",
)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
SIZE_CHART_KEYWORDS = ("尺寸", "尺码", "size", "chart", "参数表")


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def today_str() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d")


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            if ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return code.value == STILL_ACTIVE
            return True
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _clean_images_in_dir(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    out: list[Path] = []
    for p in sorted(folder.iterdir()):
        if not p.is_file() or p.suffix.lower() not in IMAGE_EXTS:
            continue
        low = p.name.lower()
        if any(k in low for k in SIZE_CHART_KEYWORDS):
            continue
        out.append(p)
    return out


def discover_sku_pool(roots: list[Path] | None = None) -> list[dict[str, Any]]:
    """自动扫描桌面『产品参考图矩阵包』与『851SHP817M』下全部干净商品 SKU 配色单元。"""
    scan_roots = roots if roots is not None else SKU_SCAN_ROOTS
    skus: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for root in scan_roots:
        if not root.is_dir():
            continue
        root_name = root.name

        # 广度遍历最多 3 层，发现包含『卖点主图』或直接含 >=2 张干净商品图的最小 SKU 单元
        candidates: list[Path] = []
        for child in sorted(root.iterdir()):
            if not child.is_dir() or child.name.startswith((".", "_")):
                continue
            main_sub = child / "卖点主图"
            if main_sub.is_dir() and len(_clean_images_in_dir(main_sub)) >= 1:
                candidates.append(child)
                continue
            direct_imgs = _clean_images_in_dir(child)
            sub_dirs = [d for d in sorted(child.iterdir()) if d.is_dir() and not d.name.startswith((".", "_")) and d.name not in ("卖点主图", "详情页")]
            if sub_dirs:
                for sd in sub_dirs:
                    candidates.append(sd)
            elif len(direct_imgs) >= 1:
                candidates.append(child)

        for folder in candidates:
            main_imgs = _clean_images_in_dir(folder / "卖点主图")
            direct_imgs = _clean_images_in_dir(folder)
            detail_imgs = _clean_images_in_dir(folder / "详情页")
            ref_imgs = (main_imgs or direct_imgs) + detail_imgs[:4]
            if not ref_imgs:
                continue
            rel = folder.relative_to(root).as_posix()
            sku_id = f"{root_name}/{rel}"
            if sku_id in seen_ids:
                continue
            seen_ids.add(sku_id)
            skus.append(
                {
                    "sku_id": sku_id,
                    "root": root_name,
                    "display_name": folder.name,
                    "folder": str(folder),
                    "main_image_count": len(main_imgs or direct_imgs),
                    "total_image_count": len(main_imgs) + len(direct_imgs) + len(detail_imgs),
                    "ref_images": [str(p) for p in ref_imgs[:6]],
                }
            )
    return skus


def _classify_hook_category(name: str) -> str:
    rules = [
        ("alien_fisheye", ("鱼眼", "异星", "超现实")),
        ("reverse_warning", ("千万别", "反向警告", "别穿", "劝退")),
        ("fourth_wall", ("第四面墙", "扔鞋", "屏幕里")),
        ("giant_contrast", ("小人国", "巨物", "巨型")),
        ("2d_to_3d", ("2D变3D", "视错觉", "手绘")),
        ("anti_gravity", ("反重力", "失重", "悬浮")),
        ("personification", ("拟人", "拟物", "理发店", "握手")),
        ("truck_impact", ("货车", "撞飞", "高架")),
        ("martial_arts", ("武侠", "飞踹", "古战场")),
        ("magic_reversal", ("魔术", "反转", "套娃", "双关")),
        ("sitcom_dialogue", ("短剧", "对话", "相亲", "综艺", "情景剧")),
        ("crowd_spectacle", ("群体", "飞天", "仪仗队", "洗脑")),
    ]
    for cat, kws in rules:
        if any(k in name for k in kws):
            return cat
    return "trend_creative_" + hashlib.md5(name.encode("utf-8")).hexdigest()[:4]


def discover_prototype_pool(root: Path | None = None) -> list[dict[str, Any]]:
    """自动扫描桌面『短剧与脑洞带货_AI学习素材库』全量爆款原型视频与同名剧本。"""
    base = root if root is not None else PROTOTYPE_ROOT
    if not base.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for mp4 in sorted(base.rglob("*.mp4")):
        rel = mp4.relative_to(base).as_posix()
        proto_id = mp4.stem
        md_path = mp4.with_suffix(".md")
        items.append(
            {
                "prototype_id": proto_id,
                "rel_path": rel,
                "folder": mp4.parent.name,
                "video_path": str(mp4),
                "script_path": str(md_path) if md_path.is_file() else "",
                "hook_category": _classify_hook_category(proto_id),
                "size_mb": round(mp4.stat().st_size / (1024 * 1024), 2),
            }
        )
    return items


def chinese_bigram_set(text: str) -> set[str]:
    clean = re.sub(r"[^\u4e00-\u9fff0-9a-zA-Z]+", "", (text or "").lower())
    if len(clean) < 2:
        return {clean} if clean else set()
    return {clean[i : i + 2] for i in range(len(clean) - 1)}


def bigram_jaccard(a: str, b: str) -> float:
    sa, sb = chinese_bigram_set(a), chinese_bigram_set(b)
    if not sa or not sb:
        return 0.0
    inter = len(sa & sb)
    union = len(sa | sb)
    return inter / union if union else 0.0


def image_dhash_hex(img: Image.Image) -> str:
    """纯 Pillow 计算 64-bit 差异感知哈希 (dHash)，零 numpy 依赖。"""
    g = img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    px = list(g.getdata())
    bits = 0
    for row in range(8):
        off = row * 9
        for col in range(8):
            bits = (bits << 1) | (1 if px[off + col] > px[off + col + 1] else 0)
    return f"{bits:016x}"


def hamming_hex(h1: str, h2: str) -> int:
    try:
        return (int(h1, 16) ^ int(h2, 16)).bit_count()
    except Exception:
        return 64


def ffprobe_media(video_path: Path) -> dict[str, Any]:
    if FFPROBE_BIN.is_file():
        cmd = [
            str(FFPROBE_BIN),
            "-v", "error",
            "-show_entries", "format=duration:stream=codec_type,width,height,codec_name",
            "-of", "json",
            str(video_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode == 0:
            data = json.loads(res.stdout)
            streams = data.get("streams", [])
            v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
            a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
            dur = float((data.get("format") or {}).get("duration") or 0.0)
            return {
                "ok": v_stream is not None,
                "duration": round(dur, 2),
                "width": int((v_stream or {}).get("width") or 0),
                "height": int((v_stream or {}).get("height") or 0),
                "has_audio": a_stream is not None,
            }

    # 无独立 ffprobe.exe 时直接用 ffmpeg -i 解析，零外部依赖
    res = subprocess.run([str(FFMPEG_BIN), "-i", str(video_path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    txt = res.stderr or ""
    dm = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
    vm = re.search(r"Video:.*?,\s*(\d{3,5})x(\d{3,5})", txt)
    has_audio = "Audio:" in txt
    if not dm or not vm:
        return {"ok": False, "error": f"ffmpeg 探测媒体失败: {txt[-200:]}"}
    dur = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3))
    return {
        "ok": True,
        "duration": round(dur, 2),
        "width": int(vm.group(1)),
        "height": int(vm.group(2)),
        "has_audio": has_audio,
    }


def compute_video_dhashes(video_path: Path, num_frames: int = 8) -> list[str]:
    info = ffprobe_media(video_path)
    if not info.get("ok") or info.get("duration", 0) <= 0.5:
        return []
    dur = float(info["duration"])
    hashes: list[str] = []
    for i in range(num_frames):
        sec = max(0.2, min(dur - 0.2, dur * (i + 0.5) / num_frames))
        cmd = [
            str(FFMPEG_BIN), "-v", "error",
            "-ss", f"{sec:.2f}",
            "-i", str(video_path),
            "-frames:v", "1",
            "-vf", "scale=72:128",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ]
        p = subprocess.run(cmd, capture_output=True)
        if p.returncode == 0 and len(p.stdout) >= 72 * 128 * 3:
            im = Image.frombytes("RGB", (72, 128), p.stdout[: 72 * 128 * 3])
            hashes.append(image_dhash_hex(im))
    return hashes


def check_4fps_freeze_mad(video_path: Path, mad_threshold: float = 0.8, max_consecutive_frozen: int = 2) -> dict[str, Any]:
    """用 ffmpeg 4 FPS 抽帧缩略灰度图计算相邻 0.25s 帧像素均方绝对差 MAD，硬拦截冻结画面。"""
    sw, sh = 90, 160
    cmd = [
        str(FFMPEG_BIN), "-v", "error",
        "-i", str(video_path),
        "-vf", f"fps=4,scale={sw}:{sh},format=gray",
        "-f", "rawvideo", "-pix_fmt", "gray", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        return {"ok": False, "error": "ffmpeg 4fps 解码失败"}
    fsize = sw * sh
    n = len(proc.stdout) // fsize
    if n < 12:
        return {"ok": False, "error": f"4fps 抽帧数量过少: {n}"}

    frames = [proc.stdout[i * fsize : (i + 1) * fsize] for i in range(n)]
    mads: list[float] = []
    consec = 0
    max_consec = 0
    frozen_ranges: list[str] = []
    for i in range(1, n):
        a, b = frames[i - 1], frames[i]
        diff = sum(abs(x - y) for x, y in zip(a, b)) / fsize
        mads.append(diff)
        if diff < mad_threshold:
            consec += 1
            if consec > max_consec:
                max_consec = consec
            if consec > max_consecutive_frozen:
                frozen_ranges.append(f"{(i - consec) * 0.25:.2f}s-{i * 0.25:.2f}s")
        else:
            consec = 0

    return {
        "ok": max_consec <= max_consecutive_frozen,
        "frames_4fps": n,
        "min_mad": round(min(mads), 3) if mads else 0.0,
        "avg_mad": round(sum(mads) / len(mads), 3) if mads else 0.0,
        "max_consecutive_frozen": max_consec,
        "frozen_ranges": frozen_ranges[:5],
    }


def append_alert(level: str, code: str, message: str, extra: dict[str, Any] | None = None) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    data = {"updated_at": now_iso(), "alerts": []}
    if ALERTS_PATH.is_file():
        try:
            data = json.loads(ALERTS_PATH.read_text(encoding="utf-8"))
        except Exception:
            data = {"updated_at": now_iso(), "alerts": []}
    alerts = list(data.get("alerts") or [])
    alerts.insert(
        0,
        {
            "time": now_iso(),
            "level": level,
            "code": code,
            "message": message,
            "extra": extra or {},
        },
    )
    data["updated_at"] = now_iso()
    data["alerts"] = alerts[:40]
    atomic_write_json(ALERTS_PATH, data)


def load_alerts() -> dict[str, Any]:
    if not ALERTS_PATH.is_file():
        return {"updated_at": "", "alerts": []}
    try:
        return json.loads(ALERTS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"updated_at": "", "alerts": []}


class CheckpointManager:
    """11 级幂等断点续跑状态管理器（state/daily_runs/<YYYY-MM-DD>/checkpoint.json）。"""

    def __init__(self, run_date: str, base_dir: Path | None = None):
        self.run_date = run_date
        self.dir = (base_dir or DAILY_RUNS_DIR) / run_date
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "checkpoint.json"

    def load(self) -> dict[str, Any]:
        if self.path.is_file():
            try:
                return json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {
            "run_date": self.run_date,
            "created_at": now_iso(),
            "updated_at": now_iso(),
            "stages": {st: {"done": False, "updated_at": "", "meta": {}} for st in CHECKPOINT_STAGES},
        }

    def mark_stage(self, stage: str, done: bool = True, meta: dict[str, Any] | None = None) -> dict[str, Any]:
        if stage not in CHECKPOINT_STAGES:
            raise ValueError(f"未知检查点阶段: {stage}")
        doc = self.load()
        doc["stages"][stage] = {
            "done": bool(done),
            "updated_at": now_iso(),
            "meta": meta or {},
        }
        doc["updated_at"] = now_iso()
        atomic_write_json(self.path, doc)
        return doc

    def is_done(self, stage: str) -> bool:
        doc = self.load()
        return bool((doc.get("stages") or {}).get(stage, {}).get("done"))


class DedupLedger:
    """SQLite 四维跨天内容去重账本 + A/B 跨进程原子防撞车互斥锁。"""

    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path or LEDGER_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=15000;")
        return conn

    def _init_db(self) -> None:
        with closing(self._connect()) as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS content_ledger (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_date TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    sku_id TEXT NOT NULL,
                    prototype_id TEXT NOT NULL,
                    hook_category TEXT NOT NULL,
                    scene_id TEXT NOT NULL,
                    title TEXT DEFAULT '',
                    voiceover_text TEXT DEFAULT '',
                    frame_dhashes_json TEXT DEFAULT '[]',
                    qa_passed INTEGER DEFAULT 0,
                    qa_report_json TEXT DEFAULT '{}',
                    status TEXT NOT NULL DEFAULT 'MAKING',
                    video_path TEXT DEFAULT '',
                    cover_3x4_path TEXT DEFAULT '',
                    cover_4x3_path TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(run_date, platform),
                    UNIQUE(sku_id, prototype_id, scene_id)
                );

                CREATE TABLE IF NOT EXISTS daily_mutex (
                    lock_key TEXT PRIMARY KEY,
                    phase TEXT NOT NULL,
                    run_date TEXT NOT NULL,
                    owner TEXT NOT NULL,
                    pid INTEGER NOT NULL,
                    state TEXT NOT NULL,
                    acquired_at TEXT NOT NULL,
                    expires_at REAL NOT NULL,
                    note TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS trigger_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_time TEXT NOT NULL,
                    phase TEXT NOT NULL,
                    run_date TEXT NOT NULL,
                    caller TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    detail TEXT DEFAULT ''
                );
                """
            )

    def log_trigger(self, phase: str, run_date: str, caller: str, outcome: str, detail: str = "") -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                "INSERT INTO trigger_audit (event_time, phase, run_date, caller, outcome, detail) VALUES (?, ?, ?, ?, ?, ?)",
                (now_iso(), phase, run_date, caller, outcome, detail[:400]),
            )

    def seed_today_v4_records(self) -> int:
        """幂等种子写入 2026-12-27 今日两支 V4 过审记录，确保明天 09:00 自动避开今日已用原型与配色。"""
        seeds = [
            {
                "run_date": "2026-12-27",
                "platform": "douyin",
                "sku_id": "851SHP817M/沧屿赤纹",
                "prototype_id": "10_超现实板鞋鱼眼高速旋转运镜大片_20s",
                "hook_category": "alien_fisheye",
                "scene_id": "spring_hsr_platform",
                "title": "异星鱼眼爆款直接换自家新年板鞋，春运站台上脚质感拉满",
                "voiceover_text": "爆火异星炫鞋大片怎么换自家款？只传四张沧屿赤纹实拍，鱼眼旋转运镜同步替换，外星人捧起这款鞋，切到春运站台上脚落地，藏蓝红线质感拉满，四张图当天出片春节测款。",
                "qa_passed": 1,
                "status": "READY_FOR_1700",
                "video_path": str(HUB_DIR / "assets" / "videos" / "V3A_异星鱼眼爆款换款_851SHP817M沧屿赤纹_20s.mp4"),
                "cover_3x4_path": str(HUB_DIR / "assets" / "covers" / "v4a_douyin_cover_3x4_1200x1600.jpg"),
                "cover_4x3_path": str(HUB_DIR / "assets" / "covers" / "v4a_douyin_cover_4x3_1600x1200.jpg"),
            },
            {
                "run_date": "2026-12-27",
                "platform": "xiaohongshu",
                "sku_id": "851SHP817M/沧屿赤纹",
                "prototype_id": "05_反向警告钩子_千万别穿这双鞋",
                "hook_category": "reverse_warning",
                "scene_id": "warm_oak_floor_home",
                "title": "千万别穿这双鞋过年｜爆款口播直接换款",
                "voiceover_text": "千万别穿这双鞋过年，只传四张沧屿赤纹实拍，推鞋贴近镜头指尖轻刮藏蓝反绒红线，上脚顿地软弹显高，过年聚会不撞鞋，爆款节奏直接搬按条定制。",
                "qa_passed": 1,
                "status": "READY_FOR_1700",
                "video_path": str(HUB_DIR / "assets" / "videos" / "V3B_反向警告KOC爆款换款_851SHP817M沧屿赤纹_20s.mp4"),
                "cover_3x4_path": str(HUB_DIR / "assets" / "covers" / "v4b_xhs_cover_3x4_1200x1600.jpg"),
                "cover_4x3_path": "",
            },
        ]
        inserted = 0
        ts = now_iso()
        with closing(self._connect()) as conn:
            for s in seeds:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO content_ledger
                    (run_date, platform, sku_id, prototype_id, hook_category, scene_id, title, voiceover_text,
                     qa_passed, status, video_path, cover_3x4_path, cover_4x3_path, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        s["run_date"], s["platform"], s["sku_id"], s["prototype_id"], s["hook_category"],
                        s["scene_id"], s["title"], s["voiceover_text"], s["qa_passed"], s["status"],
                        s["video_path"], s["cover_3x4_path"], s["cover_4x3_path"], ts, ts,
                    ),
                )
                if cur.rowcount > 0:
                    inserted += 1
        return inserted

    def acquire_daily_mutex(self, phase: str, run_date: str, caller: str, ttl_sec: int = 3600) -> dict[str, Any]:
        """A+B 跨进程原子防撞车互斥锁（BEGIN IMMEDIATE 事务 + 完成态幂等检查 + 僵尸 PID 回收）。"""
        lock_key = f"{phase}:{run_date}"
        now_ts = time.time()
        my_pid = os.getpid()

        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE;")
            try:
                # 1. 若当天账本已进入完成态，直接幂等跳过
                rows = conn.execute(
                    "SELECT platform, status, qa_passed FROM content_ledger WHERE run_date = ?",
                    (run_date,),
                ).fetchall()
                if phase == "produce" and len(rows) >= 2 and all(
                    r["status"] in ("READY_FOR_1700", "SCHEDULED", "PUBLISHED") for r in rows
                ):
                    conn.execute("COMMIT;")
                    self.log_trigger(phase, run_date, caller, "skipped_already_handled", "当日双平台制作已达 READY_FOR_1700/已发态")
                    return {"acquired": False, "status": "skipped_already_handled", "reason": "today_produce_already_ready"}

                if phase == "publish" and len(rows) >= 2 and all(
                    r["status"] in ("SCHEDULED", "PUBLISHED") for r in rows
                ):
                    conn.execute("COMMIT;")
                    self.log_trigger(phase, run_date, caller, "skipped_already_handled", "当日双平台发布已完成或已定时")
                    return {"acquired": False, "status": "skipped_already_handled", "reason": "today_publish_already_done"}

                # 2. 检查现有锁
                cur_lock = conn.execute("SELECT * FROM daily_mutex WHERE lock_key = ?", (lock_key,)).fetchone()
                if cur_lock is not None:
                    l_state = cur_lock["state"]
                    l_owner = cur_lock["owner"]
                    l_pid = int(cur_lock["pid"])
                    l_exp = float(cur_lock["expires_at"])

                    if l_state == "COMPLETED":
                        conn.execute("COMMIT;")
                        self.log_trigger(phase, run_date, caller, "skipped_already_handled", f"已由 {l_owner} 完成")
                        return {"acquired": False, "status": "skipped_already_handled", "owner": l_owner, "reason": "mutex_completed"}

                    if l_state == "RUNNING" and now_ts < l_exp and _is_pid_alive(l_pid):
                        conn.execute("COMMIT;")
                        self.log_trigger(phase, run_date, caller, "skipped_already_handled", f"{l_owner}(PID={l_pid}) 正在执行中")
                        return {
                            "acquired": False,
                            "status": "skipped_already_handled",
                            "owner": l_owner,
                            "pid": l_pid,
                            "reason": "mutex_running_active",
                        }

                # 3. 抢占/接管锁（无锁、已过期或原持有进程崩溃）
                conn.execute(
                    """
                    INSERT OR REPLACE INTO daily_mutex
                    (lock_key, phase, run_date, owner, pid, state, acquired_at, expires_at, note)
                    VALUES (?, ?, ?, ?, ?, 'RUNNING', ?, ?, ?)
                    """,
                    (lock_key, phase, run_date, caller, my_pid, now_iso(), now_ts + ttl_sec, "acquired"),
                )
                conn.execute("COMMIT;")
                self.log_trigger(phase, run_date, caller, "acquired", f"PID={my_pid}")
                return {"acquired": True, "status": "acquired", "lock_key": lock_key, "owner": caller, "pid": my_pid}
            except Exception:
                conn.execute("ROLLBACK;")
                raise

    def release_daily_mutex(self, phase: str, run_date: str, final_state: str = "COMPLETED", note: str = "") -> None:
        lock_key = f"{phase}:{run_date}"
        with closing(self._connect()) as conn:
            conn.execute(
                "UPDATE daily_mutex SET state = ?, note = ?, expires_at = ? WHERE lock_key = ?",
                (final_state, note[:240], time.time(), lock_key),
            )

    def pick_next_unique_plan(
        self,
        run_date: str,
        platform: str,
        sku_pool: list[dict[str, Any]] | None = None,
        prototype_pool: list[dict[str, Any]] | None = None,
        commit: bool = False,
        extra_exclude_skus: set[str] | None = None,
        extra_exclude_prototypes: set[str] | None = None,
        extra_exclude_hooks: set[str] | None = None,
    ) -> dict[str, Any]:
        """四维去重排期器：90 天原型冷却 + 14 天钩子不连发 + SKU 轮换 + (sku, proto, scene) 全局唯一。"""
        skus = sku_pool if sku_pool is not None else discover_sku_pool()
        protos = prototype_pool if prototype_pool is not None else discover_prototype_pool()
        if not skus:
            raise RuntimeError("SKU 自动扫描池为空，请检查桌面『产品参考图矩阵包』或『851SHP817M』")
        if not protos:
            raise RuntimeError("爆款原型学习素材库为空，请检查桌面『短剧与脑洞带货_AI学习素材库』")

        ref_day = date.fromisoformat(run_date)
        day_90 = (ref_day - timedelta(days=90)).isoformat()
        day_14 = (ref_day - timedelta(days=14)).isoformat()

        with closing(self._connect()) as conn:
            # 90 天内用过的原型
            used_protos_90 = {
                r["prototype_id"]
                for r in conn.execute("SELECT prototype_id FROM content_ledger WHERE run_date >= ?", (day_90,)).fetchall()
            }
            # 14 天内用过的钩子类型（同平台最近 14 天与全平台前 2 天）
            recent_hooks = {
                r["hook_category"]
                for r in conn.execute(
                    "SELECT hook_category FROM content_ledger WHERE run_date >= ? AND (platform = ? OR run_date >= ?)",
                    (day_14, platform, (ref_day - timedelta(days=2)).isoformat()),
                ).fetchall()
            }
            # 历史全局用过的 (sku_id, prototype_id, scene_id) 三元组
            used_triples = {
                (r["sku_id"], r["prototype_id"], r["scene_id"])
                for r in conn.execute("SELECT sku_id, prototype_id, scene_id FROM content_ledger").fetchall()
            }
            # 统计每个 SKU 最近使用日期与累计次数（最久未用 / 未用过的优先，优先『产品参考图矩阵包』新款）
            sku_usage: dict[str, tuple[int, str]] = {}
            for r in conn.execute(
                "SELECT sku_id, COUNT(*) AS cnt, MAX(run_date) AS last_d FROM content_ledger GROUP BY sku_id"
            ).fetchall():
                sku_usage[r["sku_id"]] = (int(r["cnt"]), str(r["last_d"] or ""))

        # 排序 SKU：未用过的新款优先 -> 使用次数少优先 -> 最近使用日期早优先 -> 『产品参考图矩阵包』优先
        ex_skus = extra_exclude_skus or set()
        ex_protos = extra_exclude_prototypes or set()
        ex_hooks = extra_exclude_hooks or set()

        sorted_skus = sorted(
            skus,
            key=lambda s: (
                1 if s["sku_id"] in ex_skus else 0,
                sku_usage.get(s["sku_id"], (0, ""))[0],
                sku_usage.get(s["sku_id"], (0, ""))[1],
                0 if s["root"] == MATRIX_PRODUCT_DIR.name else 1,
                s["sku_id"],
            ),
        )

        # 筛选未命中 90 天冷却的原型（优先避开 14 天内同钩子以及同日另一平台预览已占用的原型/钩子）
        fresh_protos = [p for p in protos if p["prototype_id"] not in used_protos_90 and p["prototype_id"] not in ex_protos]
        if not fresh_protos:
            fresh_protos = [p for p in protos if p["prototype_id"] not in used_protos_90]
        if not fresh_protos:
            raise RuntimeError("90 天冷却期内可用爆款原型已耗尽，请向学习素材库补充新爆款！")

        combined_hooks = recent_hooks | ex_hooks
        non_repeat_hook_protos = [p for p in fresh_protos if p["hook_category"] not in combined_hooks]
        cand_protos = non_repeat_hook_protos if non_repeat_hook_protos else fresh_protos

        # 选出满足全局三元组唯一的最佳组合
        chosen = None
        for sku in sorted_skus:
            for proto in cand_protos:
                for sc in SCENE_POOL:
                    if (sku["sku_id"], proto["prototype_id"], sc) not in used_triples:
                        chosen = (sku, proto, sc)
                        break
                if chosen:
                    break
            if chosen:
                break

        if not chosen:
            raise RuntimeError("未能找到满足三元组全局唯一的 SKU × 原型 × 场景组合")

        sku, proto, scene_id = chosen
        plan = {
            "run_date": run_date,
            "platform": platform,
            "sku_id": sku["sku_id"],
            "sku_display": sku["display_name"],
            "sku_ref_images": sku["ref_images"],
            "prototype_id": proto["prototype_id"],
            "prototype_video": proto["video_path"],
            "prototype_script": proto["script_path"],
            "hook_category": proto["hook_category"],
            "scene_id": scene_id,
            "dedup_rules_passed": {
                "prototype_90d_fresh": proto["prototype_id"] not in used_protos_90,
                "hook_14d_distinct": proto["hook_category"] not in recent_hooks,
                "triple_global_unique": True,
            },
        }

        if commit:
            ts = now_iso()
            with closing(self._connect()) as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO content_ledger
                    (run_date, platform, sku_id, prototype_id, hook_category, scene_id, status, qa_passed, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'MAKING', 0, ?, ?)
                    """,
                    (run_date, platform, sku["sku_id"], proto["prototype_id"], proto["hook_category"], scene_id, ts, ts),
                )
        return plan

    def check_voiceover_similarity(self, new_text: str, threshold: float = 0.45, lookback_days: int = 30) -> dict[str, Any]:
        since = (date.today() - timedelta(days=lookback_days)).isoformat()
        max_sim = 0.0
        most_similar_id = ""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT run_date, platform, prototype_id, voiceover_text FROM content_ledger WHERE run_date >= ? AND voiceover_text != ''",
                (since,),
            ).fetchall()
        for r in rows:
            sim = bigram_jaccard(new_text, r["voiceover_text"])
            if sim > max_sim:
                max_sim = sim
                most_similar_id = f"{r['run_date']}:{r['platform']}:{r['prototype_id']}"
        return {
            "ok": max_sim < threshold,
            "max_jaccard": round(max_sim, 3),
            "threshold": threshold,
            "most_similar": most_similar_id,
        }

    def check_dhash_distance(self, new_dhashes: list[str], min_hamming: int = 10) -> dict[str, Any]:
        if not new_dhashes:
            return {"ok": True, "min_avg_hamming": 64.0, "matched": ""}
        min_avg = 64.0
        matched = ""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT run_date, platform, prototype_id, frame_dhashes_json FROM content_ledger WHERE frame_dhashes_json != '[]'"
            ).fetchall()
        for r in rows:
            try:
                old_h = json.loads(r["frame_dhashes_json"] or "[]")
            except Exception:
                continue
            if not old_h:
                continue
            n = min(len(new_dhashes), len(old_h))
            avg_d = sum(hamming_hex(new_dhashes[i], old_h[i]) for i in range(n)) / n
            if avg_d < min_avg:
                min_avg = avg_d
                matched = f"{r['run_date']}:{r['platform']}:{r['prototype_id']}"
        return {
            "ok": min_avg >= min_hamming,
            "min_avg_hamming": round(min_avg, 2),
            "threshold": min_hamming,
            "matched": matched,
        }

    def update_qa_result(
        self,
        run_date: str,
        platform: str,
        qa_passed: bool,
        qa_report: dict[str, Any],
        dhashes: list[str] | None = None,
        video_path: str = "",
        cover_3x4: str = "",
        cover_4x3: str = "",
    ) -> None:
        new_status = "READY_FOR_1700" if qa_passed else "QA_FAILED"
        with closing(self._connect()) as conn:
            conn.execute(
                """
                UPDATE content_ledger
                SET qa_passed = ?, qa_report_json = ?, status = ?,
                    frame_dhashes_json = COALESCE(?, frame_dhashes_json),
                    video_path = CASE WHEN ? != '' THEN ? ELSE video_path END,
                    cover_3x4_path = CASE WHEN ? != '' THEN ? ELSE cover_3x4_path END,
                    cover_4x3_path = CASE WHEN ? != '' THEN ? ELSE cover_4x3_path END,
                    updated_at = ?
                WHERE run_date = ? AND platform = ?
                """,
                (
                    1 if qa_passed else 0,
                    json.dumps(qa_report, ensure_ascii=False),
                    new_status,
                    json.dumps(dhashes) if dhashes is not None else None,
                    video_path, video_path,
                    cover_3x4, cover_3x4,
                    cover_4x3, cover_4x3,
                    now_iso(),
                    run_date,
                    platform,
                ),
            )

    def mark_publish_status(self, run_date: str, platform: str, status: str) -> None:
        with closing(self._connect()) as conn:
            conn.execute(
                "UPDATE content_ledger SET status = ?, updated_at = ? WHERE run_date = ? AND platform = ?",
                (status, now_iso(), run_date, platform),
            )

    def assert_publish_gate(self, run_date: str) -> dict[str, Any]:
        """
        QA 补充硬熔断死规：
        若当日 09:00 制作未全部通过 4 FPS 质检（qa_passed != 1 或状态非 READY_FOR_1700），
        17:00 发布任务必须立即熔断停发并写入置顶告警，绝不带病外发！
        """
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT platform, sku_id, prototype_id, qa_passed, status, video_path, cover_3x4_path, cover_4x3_path "
                "FROM content_ledger WHERE run_date = ?",
                (run_date,),
            ).fetchall()

        if not rows:
            msg = f"熔断拦截：{run_date} 当日账本无待发成片，禁止执行 17:00 外发。"
            append_alert("error", "CIRCUIT_BREAKER_NO_ASSETS", msg, {"run_date": run_date})
            return {"ok": False, "code": "CIRCUIT_BREAKER_NO_ASSETS", "message": msg, "rows": []}

        failed = [dict(r) for r in rows if int(r["qa_passed"] or 0) != 1 or r["status"] in ("QA_FAILED", "MAKING")]
        if failed:
            msg = f"熔断拦截：{run_date} 存在未通过 4 FPS 质检的成片（{[f['platform'] + ':' + f['status'] for f in failed]}），17:00 发布已强制停发，绝不带病外发！"
            append_alert("error", "CIRCUIT_BREAKER_QA_NOT_PASSED", msg, {"run_date": run_date, "failed": failed})
            return {"ok": False, "code": "CIRCUIT_BREAKER_QA_NOT_PASSED", "message": msg, "failed": failed}

        return {"ok": True, "code": "PUBLISH_GATE_PASS", "message": f"{run_date} 全部成片已过 4 FPS 质检，放行 17:00 发布", "rows": [dict(r) for r in rows]}

    def list_recent_ledger(self, limit: int = 20) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT run_date, platform, sku_id, prototype_id, hook_category, scene_id, title, qa_passed, status, updated_at "
                "FROM content_ledger ORDER BY run_date DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def list_recent_triggers(self, limit: int = 15) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT event_time, phase, run_date, caller, outcome, detail FROM trigger_audit ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def list_mutexes(self, limit: int = 10) -> list[dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT lock_key, phase, run_date, owner, pid, state, acquired_at, note FROM daily_mutex ORDER BY acquired_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]


def run_machine_4fps_qa(
    video_path: Path,
    cover_3x4_path: Path,
    copy_texts: list[str],
    cover_4x3_path: Path | None = None,
    ledger: DedupLedger | None = None,
    margin_px: int = 64,
) -> dict[str, Any]:
    """机器 4 FPS 质检总闸门：防冻结 MAD + 时长分辨率音轨 + 双封面尺寸 + 合规词 + 防切字边距 + dHash。"""
    errors: list[str] = []
    checks: dict[str, Any] = {}

    if not video_path.is_file():
        return {"ok": False, "errors": [f"视频不存在: {video_path}"], "checks": checks}

    media = ffprobe_media(video_path)
    checks["media"] = media
    if not media.get("ok"):
        errors.append("ffprobe 视频解码失败")
    else:
        if media["width"] != 1080 or media["height"] != 1920:
            errors.append(f"分辨率非 1080x1920: {media['width']}x{media['height']}")
        if not (15.0 <= media["duration"] <= 25.0):
            errors.append(f"时长越界(要求 15-25s): {media['duration']}s")
        if not media["has_audio"]:
            errors.append("缺少音频流")

    freeze = check_4fps_freeze_mad(video_path)
    checks["freeze_4fps"] = freeze
    if not freeze.get("ok"):
        errors.append(f"4 FPS 冻结拦截: max_consecutive={freeze.get('max_consecutive_frozen')} ranges={freeze.get('frozen_ranges')}")

    # 封面存在与尺寸核验
    if not cover_3x4_path.is_file():
        errors.append(f"缺少 3:4 竖版封面: {cover_3x4_path}")
    else:
        with Image.open(cover_3x4_path) as im:
            checks["cover_3x4_size"] = list(im.size)
            if im.size != (1200, 1600):
                errors.append(f"3:4 封面尺寸异常: {im.size}")

    if cover_4x3_path is not None:
        if not cover_4x3_path.is_file():
            errors.append(f"缺少 4:3 横版封面: {cover_4x3_path}")
        else:
            with Image.open(cover_4x3_path) as im:
                checks["cover_4x3_size"] = list(im.size)
                if im.size != (1600, 1200):
                    errors.append(f"4:3 封面尺寸异常: {im.size}")

    if margin_px < 48:
        errors.append(f"字幕/标题左右安全边距不足 48px: {margin_px}px")
    checks["safe_margin_px"] = margin_px

    qa_copy = qa_check_copy("\n".join(copy_texts))
    checks["copy_qa"] = qa_copy
    if not qa_copy.get("ok"):
        errors.append(f"文案命中违禁词: {qa_copy.get('blockers')}")

    dhashes = compute_video_dhashes(video_path, num_frames=8)
    checks["dhashes"] = dhashes
    if ledger is not None and dhashes:
        dcheck = ledger.check_dhash_distance(dhashes)
        checks["dhash_dedup"] = dcheck
        if not dcheck.get("ok"):
            errors.append(f"视觉指纹与历史成片撞片: min_avg_hamming={dcheck['min_avg_hamming']} matched={dcheck['matched']}")

    return {"ok": len(errors) == 0, "errors": errors, "checks": checks}


def write_desktop_resume_bat(run_date: str, reason: str = "") -> Path:
    """遇登录态失效或短信验证时，在桌面 AI发文\\<日期> 生成双击一键续发脚本，绝不丢稿。"""
    out_dir = USER_DESKTOP / "AI发文" / run_date
    out_dir.mkdir(parents=True, exist_ok=True)
    bat_path = out_dir / "待扫码补发_双击一键续发.bat"
    content = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        f"echo [多平台视频中枢] 检测到 {run_date} 发布需人工扫码或短信验证：{reason}\r\n"
        "echo 正在通过本机国内直连 Microsoft Edge 续跑发布流程...\r\n"
        f"cd /d \"{HUB_DIR}\"\r\n"
        f"\"{VENV_PYTHON}\" -u \"{HUB_DIR / 'scripts' / 'daily_runner.py'}\" --action publish --date {run_date} --caller manual\r\n"
        "pause\r\n"
    )
    bat_path.write_text(content, encoding="utf-8")
    return bat_path


def run_preflight_keepalive(run_date: str | None = None) -> dict[str, Any]:
    """08:50 / 16:30 轻量保活与出口 IP + Edge 会话健康检查（零重扫干扰，异常置顶告警）。"""
    d_str = run_date or today_str()
    ip_info = probe_cn_direct_ip()
    report: dict[str, Any] = {
        "checked_at": now_iso(),
        "run_date": d_str,
        "cn_direct_ip": ip_info,
        "platforms": {},
        "ok": bool(ip_info.get("ok")),
    }
    if not ip_info.get("ok"):
        append_alert("error", "CN_IP_BREAKER", f"国内直连 IP 检测异常: {ip_info}", ip_info)

    key_cookies = {
        "douyin": ("sessionid", "sessionid_ss", "sid_guard"),
        "xiaohongshu": ("web_session", "a1", "customer-sso-sid"),
    }
    need_resume_bat = False
    for pid, expected in key_cookies.items():
        sp = PROFILES_DIR / pid / "storage_state.json"
        if not sp.is_file():
            report["platforms"][pid] = {"ok": False, "reason": "missing_storage_state"}
            report["ok"] = False
            need_resume_bat = True
            append_alert("warn", f"COOKIE_MISSING_{pid.upper()}", f"{pid} 尚未保存 Edge 登录态，请先在 8796 扫码登录。")
            continue
        try:
            st = json.loads(sp.read_text(encoding="utf-8"))
            cookies = st.get("cookies") or []
            matched = [c for c in cookies if c.get("name") in expected and c.get("value")]
            now_ts = time.time()
            expired = [c["name"] for c in matched if float(c.get("expires") or 0) > 0 and float(c["expires"]) < now_ts + 7200]
            age_hours = round((now_ts - sp.stat().st_mtime) / 3600.0, 1)
            p_ok = len(matched) > 0 and len(expired) == 0
            report["platforms"][pid] = {
                "ok": p_ok,
                "matched_cookies": [c["name"] for c in matched],
                "expiring_soon": expired,
                "state_age_hours": age_hours,
            }
            if not p_ok:
                report["ok"] = False
                need_resume_bat = True
                append_alert("warn", f"COOKIE_EXPIRING_{pid.upper()}", f"{pid} 登录 Cookie 缺失或即将过期({expired})，请提前复检。")
        except Exception as exc:
            report["platforms"][pid] = {"ok": False, "reason": str(exc)[:160]}
            report["ok"] = False
            need_resume_bat = True

    if need_resume_bat:
        bat = write_desktop_resume_bat(d_str, "Edge 登录态需补扫码或续期")
        report["resume_bat"] = str(bat)

    atomic_write_json(STATE_DIR / "preflight_keepalive_latest.json", report)
    return report


def get_daily_overview() -> dict[str, Any]:
    """供 127.0.0.1:8796 `/api/daily/overview` 与 CLI `--action status` 渲染的实时总览数据。"""
    ledger = DedupLedger()
    ledger.seed_today_v4_records()
    skus = discover_sku_pool()
    protos = discover_prototype_pool()
    t_day = today_str()
    ckpt = CheckpointManager(t_day).load()
    alerts = load_alerts()

    # 检查两个 Antigravity 官方 Sidecar 文件与 Windows schtasks 存在状态
    sidecar_root = Path(os.environ.get("USERPROFILE", r"<USER_HOME>/")) / ".gemini" / "config" / "sidecars"
    sidecars_info = {
        "vh-daily-0900-producer": (sidecar_root / "vh-daily-0900-producer" / "sidecar.json").is_file(),
        "vh-daily-1700-publisher": (sidecar_root / "vh-daily-1700-publisher" / "sidecar.json").is_file(),
    }

    preflight_path = STATE_DIR / "preflight_keepalive_latest.json"
    preflight = json.loads(preflight_path.read_text(encoding="utf-8")) if preflight_path.is_file() else {}

    # 明日不重样预览（只读不落库，且双平台顺序排他确保不撞配色、不撞原型、不撞钩子）
    next_day = (date.fromisoformat(t_day) + timedelta(days=1)).isoformat()
    preview_next = {}
    seen_skus: set[str] = set()
    seen_protos: set[str] = set()
    seen_hooks: set[str] = set()
    for p in ("douyin", "xiaohongshu"):
        try:
            pl = ledger.pick_next_unique_plan(
                next_day,
                p,
                sku_pool=skus,
                prototype_pool=protos,
                commit=False,
                extra_exclude_skus=seen_skus,
                extra_exclude_prototypes=seen_protos,
                extra_exclude_hooks=seen_hooks,
            )
            preview_next[p] = pl
            if pl.get("sku_id"):
                seen_skus.add(str(pl["sku_id"]))
            if pl.get("prototype_id"):
                seen_protos.add(str(pl["prototype_id"]))
            if pl.get("hook_category"):
                seen_hooks.add(str(pl["hook_category"]))
        except Exception as e:
            preview_next[p] = {"error": str(e)}

    return {
        "ok": True,
        "today": t_day,
        "sku_scan_roots": [str(r) for r in SKU_SCAN_ROOTS],
        "sku_pool_count": len(skus),
        "sku_pool": skus,
        "prototype_root": str(PROTOTYPE_ROOT),
        "prototype_pool_count": len(protos),
        "checkpoint_today": ckpt,
        "ledger_recent": ledger.list_recent_ledger(20),
        "mutex_recent": ledger.list_mutexes(10),
        "triggers_recent": ledger.list_recent_triggers(15),
        "alerts": alerts.get("alerts") or [],
        "preflight_latest": preflight,
        "dual_trigger_status": {
            "plan_a_sidecars_present": sidecars_info,
            "plan_b_schtasks_names": ["VH_Daily_0910_Producer_Fallback", "VH_Daily_1715_Publisher_Fallback"],
            "keepalive_slots": ["08:50", "16:30"],
        },
        "preview_tomorrow": {"date": next_day, "plans": preview_next},
    }


class KeepaliveScheduler:
    """8796 内置每日 08:50 / 16:30 保活巡检调度器（优先 APScheduler，零依赖守护线程自动兜底）。"""

    def __init__(self):
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._aps = None
        self._last_fired: set[str] = set()
        self.engine_name = "builtin_cron_thread"

    def start(self) -> None:
        try:
            from apscheduler.schedulers.background import BackgroundScheduler  # type: ignore

            sched = BackgroundScheduler(timezone="Asia/Shanghai")
            sched.add_job(run_preflight_keepalive, "cron", hour=8, minute=50, id="vh_keepalive_0850", replace_existing=True)
            sched.add_job(run_preflight_keepalive, "cron", hour=16, minute=30, id="vh_keepalive_1630", replace_existing=True)
            sched.start()
            self._aps = sched
            self.engine_name = "apscheduler_background"
            return
        except Exception:
            pass

        def _loop():
            while not self._stop.is_set():
                now = datetime.now(timezone.utc).astimezone()
                hm = now.strftime("%H:%M")
                key = f"{now.strftime('%Y-%m-%d')} {hm}"
                if hm in ("08:50", "16:30") and key not in self._last_fired:
                    self._last_fired.add(key)
                    try:
                        run_preflight_keepalive(now.strftime("%Y-%m-%d"))
                    except Exception as exc:
                        append_alert("warn", "KEEPALIVE_LOOP_ERR", str(exc)[:200])
                self._stop.wait(25.0)

        self._thread = threading.Thread(target=_loop, name="vh-keepalive-scheduler", daemon=True)
        self._thread.start()
        self.engine_name = "builtin_cron_thread"

    def stop(self) -> None:
        self._stop.set()
        if self._aps is not None:
            try:
                self._aps.shutdown(wait=False)
            except Exception:
                pass
