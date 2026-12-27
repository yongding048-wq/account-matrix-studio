#!/usr/bin/env python3
"""
每日 09:00 制作 + 17:00 后发布 A+B 双保险统一 CLI 入口 (scripts/daily_runner.py)
供 Antigravity 官方 Sidecar (方案 A)、Windows schtasks 兜底 (方案 B) 与人工 CLI 共用同一套原子互斥锁与质检熔断闸门。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HUB_ROOT = Path(r"<WORKSPACE>/video-commerce-hub")
sys.path.insert(0, str(HUB_ROOT))

from hub.daily_pipeline import (  # noqa: E402
    CheckpointManager,
    DedupLedger,
    VENV_PYTHON,
    append_alert,
    get_daily_overview,
    run_machine_4fps_qa,
    run_preflight_keepalive,
    today_str,
    write_desktop_resume_bat,
)


def cmd_status() -> int:
    ov = get_daily_overview()
    print(json.dumps(ov, ensure_ascii=False, indent=2))
    return 0


def cmd_preflight(run_date: str) -> int:
    rep = run_preflight_keepalive(run_date)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep.get("ok") else 2


def cmd_plan_next(run_date: str, caller: str, dry_run: bool) -> int:
    ledger = DedupLedger()
    ledger.seed_today_v4_records()

    if not dry_run:
        lock = ledger.acquire_daily_mutex("produce", run_date, caller=caller)
        if not lock.get("acquired"):
            print(json.dumps({"ok": True, **lock}, ensure_ascii=False, indent=2))
            return 0

    try:
        ckpt = CheckpointManager(run_date)
        plans = {}
        for platform in ("douyin", "xiaohongshu"):
            plans[platform] = ledger.pick_next_unique_plan(run_date, platform, commit=not dry_run)
        if not dry_run:
            ckpt.mark_stage("picked", True, {"caller": caller, "plans": {k: v["prototype_id"] for k, v in plans.items()}})
        print(json.dumps({"ok": True, "run_date": run_date, "caller": caller, "dry_run": dry_run, "plans": plans}, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        if not dry_run:
            ledger.release_daily_mutex("produce", run_date, final_state="FAILED", note=str(exc))
            append_alert("error", "PRODUCE_PLAN_FAILED", f"{run_date} 立项失败: {exc}")
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


def cmd_qa_gate(run_date: str, video_dy: str, video_xhs: str, cover_dy_3x4: str, cover_dy_4x3: str, cover_xhs_3x4: str) -> int:
    ledger = DedupLedger()
    ledger.seed_today_v4_records()
    ckpt = CheckpointManager(run_date)

    results = {}
    all_ok = True
    checks_map = [
        ("douyin", Path(video_dy), Path(cover_dy_3x4), Path(cover_dy_4x3) if cover_dy_4x3 else None),
        ("xiaohongshu", Path(video_xhs), Path(cover_xhs_3x4), None),
    ]
    for platform, vpath, c34, c43 in checks_map:
        if not str(vpath) or str(vpath) == ".":
            continue
        rep = run_machine_4fps_qa(
            video_path=vpath,
            cover_3x4_path=c34,
            cover_4x3_path=c43,
            copy_texts=["春节测款", "同运镜换款", "新年板鞋"],
            ledger=None,
        )
        results[platform] = rep
        ledger.update_qa_result(
            run_date,
            platform,
            qa_passed=rep["ok"],
            qa_report=rep,
            dhashes=(rep.get("checks") or {}).get("dhashes") or [],
            video_path=str(vpath),
            cover_3x4=str(c34),
            cover_4x3=str(c43) if c43 else "",
        )
        if not rep["ok"]:
            all_ok = False
            append_alert("error", f"QA_4FPS_FAIL_{platform.upper()}", f"{run_date} {platform} 未通过 4 FPS 质检: {rep['errors']}")

    ckpt.mark_stage("qa_passed", all_ok, {"results": {k: v["ok"] for k, v in results.items()}})
    if all_ok:
        ledger.release_daily_mutex("produce", run_date, final_state="COMPLETED", note="4 FPS QA 全部 PASS，已推进 READY_FOR_1700")
    else:
        ledger.release_daily_mutex("produce", run_date, final_state="FAILED", note="4 FPS QA 未通过，17:00 发布将自动熔断")

    print(json.dumps({"ok": all_ok, "run_date": run_date, "results": results}, ensure_ascii=False, indent=2))
    return 0 if all_ok else 3


def cmd_publish(run_date: str, caller: str, dry_run: bool) -> int:
    ledger = DedupLedger()
    ledger.seed_today_v4_records()

    # 1. 硬熔断死规：未通过 4 FPS 质检绝不带病外发！
    gate = ledger.assert_publish_gate(run_date)
    if not gate.get("ok"):
        print(json.dumps(gate, ensure_ascii=False, indent=2))
        return 4

    # 2. A + B 防撞车原子互斥锁
    if not dry_run:
        lock = ledger.acquire_daily_mutex("publish", run_date, caller=caller)
        if not lock.get("acquired"):
            print(json.dumps({"ok": True, **lock}, ensure_ascii=False, indent=2))
            return 0

    try:
        # 3. 前置国内直连 IP 与 Edge Cookie 预检
        pf = run_preflight_keepalive(run_date)
        if not pf.get("ok"):
            bat = write_desktop_resume_bat(run_date, "发布前 Edge 保活或国内直连 IP 未通过")
            if not dry_run:
                ledger.release_daily_mutex("publish", run_date, final_state="FAILED", note="preflight failed")
            print(json.dumps({"ok": False, "status": "preflight_blocked", "preflight": pf, "resume_bat": str(bat)}, ensure_ascii=False, indent=2))
            return 5

        if dry_run:
            print(json.dumps({"ok": True, "dry_run": True, "gate": gate, "preflight_ok": True}, ensure_ascii=False, indent=2))
            return 0

        # 4. 调用本机国内直连 Edge 挂载双封面与发布器
        pub_script = HUB_ROOT / "scripts" / "edge_stage_covers_and_schedule_v4.py"
        proc = subprocess.run([str(VENV_PYTHON), "-u", str(pub_script)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            bat = write_desktop_resume_bat(run_date, f"Edge 发布脚本返回码 {proc.returncode}")
            append_alert("error", "PUBLISH_SUBPROCESS_ERR", f"{run_date} 发布异常，已生成一键续发脚本: {bat}")
            ledger.release_daily_mutex("publish", run_date, final_state="FAILED", note=f"exit={proc.returncode}")
            print(proc.stdout[-800:])
            print(proc.stderr[-800:], file=sys.stderr)
            return proc.returncode

        ledger.release_daily_mutex("publish", run_date, final_state="COMPLETED", note=f"由 {caller} 完成 17:00 发布流程")
        print(json.dumps({"ok": True, "status": "published_or_staged", "caller": caller}, ensure_ascii=False))
        return 0
    except Exception as exc:
        if not dry_run:
            ledger.release_daily_mutex("publish", run_date, final_state="FAILED", note=str(exc))
        append_alert("error", "PUBLISH_EXCEPTION", str(exc)[:240])
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Daily 09:00 Producer & 17:00 Publisher Unified Runner")
    parser.add_argument("--action", required=True, choices=["status", "preflight", "plan-next", "qa-gate", "publish"])
    parser.add_argument("--date", default=today_str())
    parser.add_argument("--caller", default="manual", choices=["sidecar_A", "schtasks_B", "manual"])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--video-dy", default="")
    parser.add_argument("--video-xhs", default="")
    parser.add_argument("--cover-dy-3x4", default="")
    parser.add_argument("--cover-dy-4x3", default="")
    parser.add_argument("--cover-xhs-3x4", default="")
    args = parser.parse_args()

    if args.action == "status":
        return cmd_status()
    if args.action == "preflight":
        return cmd_preflight(args.date)
    if args.action == "plan-next":
        return cmd_plan_next(args.date, args.caller, args.dry_run)
    if args.action == "qa-gate":
        return cmd_qa_gate(args.date, args.video_dy, args.video_xhs, args.cover_dy_3x4, args.cover_dy_4x3, args.cover_xhs_3x4)
    if args.action == "publish":
        return cmd_publish(args.date, args.caller, args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
