#!/usr/bin/env python3
r"""
阶段二 A+B 双保险每日 09:00/17:00 去重自动化全链路自检测试 (scripts/test_daily_pipeline_selfcheck.py)
覆盖 5 项硬断言：
1. 双目录 SKU 自动扫描池（Desktop\产品参考图矩阵包 + Desktop\851SHP817M）与 60+ 爆款原型库发现；
2. 连续 7 天双平台共 14 次排期四维跨天去重（100% 零重复原型、自动避开今日沧屿赤纹原型、全配色轮换、重复口播 Jaccard 拦截）；
3. A + B 同日并发防撞车原子互斥锁（A 持锁或完成后 B 100% 返回 skipped_already_handled）；
4. 机器 4 FPS 质检闸门（真 V4 成片与双封面实测 PASS；未过检日期 100% 触发 CIRCUIT_BREAKER_QA_NOT_PASSED 熔断拒发）；
5. 127.0.0.1:8796 /api/daily/overview 存活核验与 schtasks 任务核验。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import urllib.request
from datetime import date, timedelta
from pathlib import Path

HUB_ROOT = Path(r"<WORKSPACE>/video-commerce-hub")
sys.path.insert(0, str(HUB_ROOT))

from hub.daily_pipeline import (  # noqa: E402
    CheckpointManager,
    DedupLedger,
    MATRIX_PRODUCT_DIR,
    discover_prototype_pool,
    discover_sku_pool,
    run_machine_4fps_qa,
    run_preflight_keepalive,
)


def main() -> int:
    print("=== [TEST 1] 双目录 SKU 扫描池 & 爆款原型学习素材库 ===")
    assert MATRIX_PRODUCT_DIR.is_dir(), f"缺少桌面目录: {MATRIX_PRODUCT_DIR}"
    assert (MATRIX_PRODUCT_DIR / "_放入说明.txt").is_file(), "缺少 _放入说明.txt"
    skus = discover_sku_pool()
    protos = discover_prototype_pool()
    sku_names = [s["display_name"] for s in skus]
    print(f"SKU 发现数={len(skus)} -> {sku_names}")
    print(f"爆款原型发现数={len(protos)}")
    assert len(skus) >= 3, f"SKU 数量不足 3: {skus}"
    for req in ("云白浅澜", "沧屿赤纹", "雾杏藏星"):
        assert req in sku_names, f"未发现配色 {req}"
    assert len(protos) >= 50, f"爆款原型数量不足 50: {len(protos)}"
    print("[PASS] TEST 1 通过！\n")

    with tempfile.TemporaryDirectory(prefix="vh_dedup_test_") as td:
        tmp_db = Path(td) / "test_ledger.sqlite3"
        ledger = DedupLedger(db_path=tmp_db)
        seeded = ledger.seed_today_v4_records()
        assert seeded == 2, f"期望写入 2 条今日种子，实际={seeded}"

        print("=== [TEST 2] 连续 7 天双平台共 14 次排期四维跨天去重模拟 ===")
        used_protos: set[str] = set()
        used_skus: set[str] = set()
        today_protos = {"10_超现实板鞋鱼眼高速旋转运镜大片_20s", "05_反向警告钩子_千万别穿这双鞋"}
        start_d = date(2026, 12, 28)
        for offset in range(7):
            d_str = (start_d + timedelta(days=offset)).isoformat()
            for plat in ("douyin", "xiaohongshu"):
                p = ledger.pick_next_unique_plan(d_str, plat, sku_pool=skus, prototype_pool=protos, commit=True)
                assert p["prototype_id"] not in today_protos, f"撞上了今日原型: {p['prototype_id']}"
                assert p["prototype_id"] not in used_protos, f"7 天内原型重复: {p['prototype_id']}"
                used_protos.add(p["prototype_id"])
                used_skus.add(p["sku_display"])
        print(f"14 次排期唯一原型数={len(used_protos)}/14，覆盖配色={sorted(used_skus)}")
        assert len(used_protos) == 14
        assert len(used_skus) == len(set(sku_names)), f"未均匀轮换全部 SKU: {used_skus}"

        # 重复台词 Jaccard 拦截实测
        dup_sim = ledger.check_voiceover_similarity("爆火异星炫鞋大片怎么换自家款？只传四张沧屿赤纹实拍，鱼眼旋转运镜同步替换，切到春运站台上脚落地。")
        fresh_sim = ledger.check_voiceover_similarity("今天用巨型鞋盒探头反差短剧，展示雾杏藏星透气网面鞋头，街头慢跑防滑大底回弹实测。")
        print(f"重复口播检测: {dup_sim}")
        print(f"全新口播检测: {fresh_sim}")
        assert dup_sim["ok"] is False and dup_sim["max_jaccard"] >= 0.45
        assert fresh_sim["ok"] is True
        print("[PASS] TEST 2 通过！\n")

        print("=== [TEST 3] A + B 并发防撞车跨进程原子互斥锁 ===")
        test_day = "2027-01-10"
        lock_a = ledger.acquire_daily_mutex("produce", test_day, caller="sidecar_A")
        lock_b_while_running = ledger.acquire_daily_mutex("produce", test_day, caller="schtasks_B")
        ledger.release_daily_mutex("produce", test_day, final_state="COMPLETED", note="A done")
        lock_b_after_done = ledger.acquire_daily_mutex("produce", test_day, caller="schtasks_B")
        print(f"A 抢锁: {lock_a}")
        print(f"A 运行中 B 抢锁: {lock_b_while_running}")
        print(f"A 完成后 B 抢锁: {lock_b_after_done}")
        assert lock_a["acquired"] is True
        assert lock_b_while_running["acquired"] is False and lock_b_while_running["status"] == "skipped_already_handled"
        assert lock_b_after_done["acquired"] is False and lock_b_after_done["status"] == "skipped_already_handled"

        # 11 级检查点读写核验
        ckpt = CheckpointManager(test_day, base_dir=Path(td) / "runs")
        ckpt.mark_stage("picked", True, {"caller": "sidecar_A"})
        ckpt.mark_stage("clip1_done", True, {"file": "clip1.mp4"})
        assert ckpt.is_done("picked") is True and ckpt.is_done("clip1_done") is True and ckpt.is_done("clip2_done") is False
        print("[PASS] TEST 3 通过！\n")

        print("=== [TEST 4] 机器 4 FPS 质检闸门 & 17:00 未过检硬熔断死规 ===")
        vA = HUB_ROOT / "assets" / "videos" / "V3A_异星鱼眼爆款换款_851SHP817M沧屿赤纹_20s.mp4"
        c34 = HUB_ROOT / "assets" / "covers" / "v4a_douyin_cover_3x4_1200x1600.jpg"
        c43 = HUB_ROOT / "assets" / "covers" / "v4a_douyin_cover_4x3_1600x1200.jpg"
        qa_real = run_machine_4fps_qa(
            video_path=vA,
            cover_3x4_path=c34,
            cover_4x3_path=c43,
            copy_texts=["异星鱼眼爆款直接换自家新年板鞋，春运站台上脚质感拉满"],
            ledger=ledger,
            margin_px=68,
        )
        print(f"真实 V4 成片 + 双封面 4 FPS 质检: ok={qa_real['ok']}, freeze={qa_real['checks'].get('freeze_4fps')}, errors={qa_real['errors']}")
        assert qa_real["ok"] is True, f"真实过审成片未通过机器质检: {qa_real}"

        # 测试防切字安全边距拦截
        qa_bad_margin = run_machine_4fps_qa(video_path=vA, cover_3x4_path=c34, copy_texts=["春节测款"], margin_px=12)
        assert qa_bad_margin["ok"] is False and any("边距" in e for e in qa_bad_margin["errors"])

        # 测试 17:00 未过检强制熔断（2026-12-28 刚立项处于 MAKING 且 qa_passed=0）
        gate_blocked = ledger.assert_publish_gate("2026-12-28")
        print(f"未过检日期 17:00 闸门返回: ok={gate_blocked['ok']}, code={gate_blocked['code']}")
        assert gate_blocked["ok"] is False and gate_blocked["code"] == "CIRCUIT_BREAKER_QA_NOT_PASSED"

        # 测试已过检日期 2026-12-27 放行
        gate_pass = ledger.assert_publish_gate("2026-12-27")
        print(f"已过检日期 17:00 闸门返回: ok={gate_pass['ok']}, code={gate_pass['code']}")
        assert gate_pass["ok"] is True and gate_pass["code"] == "PUBLISH_GATE_PASS"
        print("[PASS] TEST 4 通过！\n")

    print("=== [TEST 5] 127.0.0.1:8796 API、保活预检与 Windows schtasks 核验 ===")
    pf = run_preflight_keepalive()
    print(f"保活预检: ok={pf['ok']}, ip={pf['cn_direct_ip']}, platforms={pf['platforms']}")
    assert pf["cn_direct_ip"].get("ok") is True

    with urllib.request.urlopen("http://127.0.0.1:8796/api/daily/overview", timeout=6) as resp:
        assert resp.status == 200
        ov = json.loads(resp.read().decode("utf-8"))
        assert ov.get("ok") is True and ov.get("sku_pool_count", 0) >= 3 and ov.get("prototype_pool_count", 0) >= 50
        print(
            f"8796 /api/daily/overview HTTP 200 | sku_pool={ov['sku_pool_count']} | "
            f"prototypes={ov['prototype_pool_count']} | sidecars={ov['dual_trigger_status']['plan_a_sidecars_present']}"
        )

    for tn in ("VH_Daily_0910_Producer_Fallback", "VH_Daily_1715_Publisher_Fallback"):
        r = subprocess.run(["schtasks", "/Query", "/TN", tn], capture_output=True, text=True, encoding="gbk", errors="replace")
        assert r.returncode == 0, f"Windows 计划任务未就绪: {tn} -> {r.stderr}"
        print(f"schtasks 就绪核验 OK: {tn}")
    print("[PASS] TEST 5 通过！\n")
    print("ALL_5_TESTS_PASSED=TRUE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
