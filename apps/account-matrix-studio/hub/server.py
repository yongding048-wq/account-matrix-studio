# -*- coding: utf-8 -*-
"""
多平台纯视频引流自动化中枢 HTTP 服务 (hub/server.py)
独立监听 127.0.0.1:8796（与 8790 矩阵工作室、8795 闲鱼总控台完全物理隔离）。
"""

from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
import urllib.parse
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from hub.core import (
    ASSETS_VIDEOS_DIR,
    DESKTOP_ARCHIVE_DIR,
    HUB_DIR,
    OSS_REUSE_MATRIX,
    SAU_DIR,
    ContentPackStore,
    DispatchEngine,
    PlatformAuthManager,
    qa_check_copy,
)
from hub.daily_pipeline import (
    DedupLedger,
    KeepaliveScheduler,
    PROTOTYPE_ROOT,
    SKU_SCAN_ROOTS,
    get_daily_overview,
    run_preflight_keepalive,
    today_str,
)
from hub.flow_bridge import (
    get_matrix_studio_bundle,
    is_allowed_desktop_file,
    open_sku_folder_in_explorer,
)
from hub.scriptwriter import (
    STYLE_PRESETS,
    generate_custom_script,
    list_custom_scripts,
    list_replica_cases,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
ASSETS_ROOT_DIR = HUB_DIR / "assets"

auth_mgr = PlatformAuthManager()
store = ContentPackStore()
engine = DispatchEngine(auth_mgr, store)
keepalive_sched = KeepaliveScheduler()


def _err(msg: str, status_code: int = 400) -> JSONResponse:
    return JSONResponse({"ok": False, "error": msg}, status_code=status_code)


async def serve_index(request: Request) -> Response:
    return FileResponse(STATIC_DIR / "index.html")


async def api_overview(request: Request) -> JSONResponse:
    platforms = auth_mgr.list_platforms()
    packs = store.list_packs_enriched()
    videos = store.list_videos()
    jobs = engine.list_jobs()
    return JSONResponse(
        {
            "ok": True,
            "summary": {
                "platforms_total": len(platforms),
                "platforms_logged_in": sum(1 for p in platforms if p["logged_in"]),
                "packs_total": len(packs),
                "videos_total": len(videos),
                "qa_all_ok": all(p["qa_all_ok"] for p in packs) if packs else True,
                "sau_cloned": (SAU_DIR / "uploader").is_dir(),
                "desktop_archive_dir": str(DESKTOP_ARCHIVE_DIR),
            },
            "platforms": platforms,
            "packs": packs,
            "videos": videos,
            "jobs_state": jobs,
            "oss_reuse_matrix": OSS_REUSE_MATRIX,
        }
    )


async def api_videos(request: Request) -> JSONResponse:
    return JSONResponse({"ok": True, "videos": store.list_videos()})


async def api_platform_login(request: Request) -> JSONResponse:
    pid = request.path_params["platform_id"]
    res = auth_mgr.start_qr_login(pid)
    return JSONResponse(res, status_code=200 if res.get("ok") else 400)


async def api_platform_check(request: Request) -> JSONResponse:
    pid = request.path_params["platform_id"]
    res = auth_mgr.check_login(pid)
    return JSONResponse(res, status_code=200 if res.get("ok") else 400)


async def api_platform_logout(request: Request) -> JSONResponse:
    pid = request.path_params["platform_id"]
    return JSONResponse(auth_mgr.logout_platform(pid))


async def api_pack_update_copy(request: Request) -> JSONResponse:
    pack_id = request.path_params["pack_id"]
    pid = request.path_params["platform_id"]
    try:
        body = await request.json()
        res = store.update_platform_copy(pack_id, pid, body)
        return JSONResponse({"ok": True, **res})
    except Exception as e:  # noqa: BLE001
        return _err(str(e))


async def api_qa_check(request: Request) -> JSONResponse:
    try:
        body = await request.json()
        return JSONResponse({"ok": True, "qa": qa_check_copy(str(body.get("text") or ""))})
    except Exception as e:  # noqa: BLE001
        return _err(str(e))


async def api_jobs_dispatch(request: Request) -> JSONResponse:
    try:
        body = await request.json()
        job = engine.enqueue_dispatch(
            pack_id=str(body.get("pack_id") or ""),
            platform_ids=list(body.get("platform_ids") or []),
            video_variant=str(body.get("video_variant") or "compare"),
            mode=str(body.get("mode") or "draft"),
            gap_seconds=int(body.get("gap_seconds") or 90),
        )
        return JSONResponse({"ok": True, "job": job})
    except Exception as e:  # noqa: BLE001
        return _err(str(e))


async def api_jobs_list(request: Request) -> JSONResponse:
    return JSONResponse({"ok": True, **engine.list_jobs()})


async def api_replicas_list(request: Request) -> JSONResponse:
    return JSONResponse(
        {
            "ok": True,
            "cases": list_replica_cases(),
            "custom_scripts": list_custom_scripts(),
            "style_presets": [
                {"key": k, "name": v["name"], "platform": v["platform"], "bpm": v["bpm"]}
                for k, v in STYLE_PRESETS.items()
            ],
        }
    )


async def api_scriptwriter_generate(request: Request) -> JSONResponse:
    try:
        body = await request.json()
        script = generate_custom_script(
            product_name=str(body.get("product_name") or ""),
            category=str(body.get("category") or "鞋服电商"),
            style_key=str(body.get("style_key") or "douyin_splash"),
            selling_point=str(body.get("selling_point") or "结构清晰不走样、商业棚拍光影"),
            product_en=str(body.get("product_en") or ""),
        )
        return JSONResponse({"ok": True, "script": script})
    except Exception as e:  # noqa: BLE001
        return _err(str(e))


async def api_daily_overview(request: Request) -> JSONResponse:
    try:
        ov = get_daily_overview()
        ov["scheduler_engine"] = keepalive_sched.engine_name
        return JSONResponse(ov)
    except Exception as e:  # noqa: BLE001
        return _err(str(e))


async def api_daily_preflight(request: Request) -> JSONResponse:
    try:
        rep = run_preflight_keepalive()
        return JSONResponse({"ok": True, "preflight": rep})
    except Exception as e:  # noqa: BLE001
        return _err(str(e))


async def api_daily_preview_next(request: Request) -> JSONResponse:
    try:
        body = await request.json()
    except Exception:
        body = {}
    run_date = str(body.get("date") or "").strip() or today_str()
    try:
        ledger = DedupLedger()
        ledger.seed_today_v4_records()
        plans = {}
        seen_skus, seen_protos, seen_hooks = set(), set(), set()
        for p in ("douyin", "xiaohongshu"):
            pl = ledger.pick_next_unique_plan(
                run_date,
                p,
                commit=False,
                extra_exclude_skus=seen_skus,
                extra_exclude_prototypes=seen_protos,
                extra_exclude_hooks=seen_hooks,
            )
            plans[p] = pl
            if pl.get("sku_id"):
                seen_skus.add(str(pl["sku_id"]))
            if pl.get("prototype_id"):
                seen_protos.add(str(pl["prototype_id"]))
            if pl.get("hook_category"):
                seen_hooks.add(str(pl["hook_category"]))
        return JSONResponse({"ok": True, "date": run_date, "plans": plans})
    except Exception as e:  # noqa: BLE001
        return _err(str(e))


async def serve_video(request: Request) -> Response:
    raw_name = urllib.parse.unquote(request.path_params["filename"])
    full = (ASSETS_VIDEOS_DIR / raw_name).resolve()
    if not str(full).startswith(str(ASSETS_VIDEOS_DIR.resolve())) or not full.is_file():
        return Response("Not found", status_code=404)
    if full.suffix.lower() != ".mp4":
        return Response("Forbidden", status_code=403)
    return FileResponse(full, media_type="video/mp4")


async def api_studio_matrix(request: Request) -> JSONResponse:
    return JSONResponse(get_matrix_studio_bundle())


async def api_studio_open_sku_folder(request: Request) -> JSONResponse:
    res = open_sku_folder_in_explorer()
    return JSONResponse(res, status_code=200 if res.get("ok") else 400)


async def api_studio_sku_thumb(request: Request) -> Response:
    raw = urllib.parse.unquote(request.query_params.get("path", ""))
    full = is_allowed_desktop_file(raw, list(SKU_SCAN_ROOTS), {".jpg", ".jpeg", ".png", ".webp"})
    if not full:
        return Response("Not found", status_code=404)
    mime = "image/png" if full.suffix.lower() == ".png" else "image/webp" if full.suffix.lower() == ".webp" else "image/jpeg"
    return FileResponse(full, media_type=mime)


async def api_studio_ref_video(request: Request) -> Response:
    raw = urllib.parse.unquote(request.query_params.get("path", ""))
    full = is_allowed_desktop_file(raw, [PROTOTYPE_ROOT], {".mp4"})
    if not full:
        return Response("Not found", status_code=404)
    return FileResponse(full, media_type="video/mp4")


async def serve_asset(request: Request) -> Response:
    raw_rel = urllib.parse.unquote(request.path_params["relpath"])
    full = (ASSETS_ROOT_DIR / raw_rel).resolve()
    if not str(full).startswith(str(ASSETS_ROOT_DIR.resolve())) or not full.is_file():
        return Response("Not found", status_code=404)
    ext = full.suffix.lower()
    mime_map = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".wav": "audio/wav"}
    if ext not in mime_map:
        return Response("Forbidden", status_code=403)
    return FileResponse(full, media_type=mime_map[ext])


routes = [
    Route("/", serve_index, methods=["GET"]),
    Route("/api/overview", api_overview, methods=["GET"]),
    Route("/api/videos", api_videos, methods=["GET"]),
    Route("/api/replicas", api_replicas_list, methods=["GET"]),
    Route("/api/scriptwriter/generate", api_scriptwriter_generate, methods=["POST"]),
    Route("/api/platforms/{platform_id}/login", api_platform_login, methods=["POST"]),
    Route("/api/platforms/{platform_id}/check", api_platform_check, methods=["POST"]),
    Route("/api/platforms/{platform_id}/logout", api_platform_logout, methods=["POST"]),
    Route("/api/packs/{pack_id}/platforms/{platform_id}", api_pack_update_copy, methods=["PUT"]),
    Route("/api/qa-check", api_qa_check, methods=["POST"]),
    Route("/api/jobs/dispatch", api_jobs_dispatch, methods=["POST"]),
    Route("/api/jobs", api_jobs_list, methods=["GET"]),
    Route("/api/daily/overview", api_daily_overview, methods=["GET"]),
    Route("/api/daily/preflight", api_daily_preflight, methods=["POST"]),
    Route("/api/daily/preview-next", api_daily_preview_next, methods=["POST"]),
    Route("/api/studio/matrix", api_studio_matrix, methods=["GET"]),
    Route("/api/studio/open-sku-folder", api_studio_open_sku_folder, methods=["POST"]),
    Route("/api/studio/sku-thumb", api_studio_sku_thumb, methods=["GET"]),
    Route("/api/studio/ref-video", api_studio_ref_video, methods=["GET"]),
    Route("/media/videos/{filename:path}", serve_video, methods=["GET"]),
    Route("/media/assets/{relpath:path}", serve_asset, methods=["GET"]),
    Mount("/static", app=StaticFiles(directory=str(STATIC_DIR)), name="static"),
]

@asynccontextmanager
async def lifespan(_app: Starlette):
    keepalive_sched.start()
    try:
        yield
    finally:
        keepalive_sched.stop()


app = Starlette(debug=False, routes=routes, lifespan=lifespan)


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-Platform Video Commerce Hub")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8796)
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
