import array
import json
import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

from vlogcraft.edit.audio.sfx_synth import SFX_FILENAMES, ensure_sfx_library
from vlogcraft.edit.plan.script_planner import build_timeline_from_script
from vlogcraft.edit.render.overlay_composer import (
    RENDER_OVERLAYS_MJS,
    _find_node_bin,
    build_overlay_schedule,
)
from vlogcraft.ui.server import VlogCraftHandler, VlogCraftThreadingServer
from vlogcraft.ui.studio_service import (
    _build_beats_from_storyline,
    _parse_inline_effect_cues,
    add_review_note,
    build_director_handoff_prompt,
    create_project,
    export_review_markdown,
    get_motion_catalog,
    get_motion_presets,
    list_effect_assets,
    update_beat_effects,
)


class TestMotionEngineV2(unittest.TestCase):
    def test_procedural_sfx_library_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            sfx_dir = ensure_sfx_library(Path(tmp), force=True)
            self.assertEqual(len(SFX_FILENAMES), 12)
            self.assertIn("coffee_pour.wav", SFX_FILENAMES)
            self.assertIn("roast_tick.wav", SFX_FILENAMES)
            for name in SFX_FILENAMES:
                p = sfx_dir / name
                self.assertTrue(p.is_file(), f"Missing SFX {name}")
                with wave.open(str(p), "rb") as wf:
                    self.assertEqual(wf.getnchannels(), 2)
                    self.assertEqual(wf.getsampwidth(), 2)
                    self.assertEqual(wf.getframerate(), 48000)
                    raw = wf.readframes(wf.getnframes())
                    samples = array.array("h")
                    samples.frombytes(raw)
                    peak = max(abs(s) for s in samples) / 32767.0
                    self.assertGreater(peak, 0.25, f"{name} unexpectedly quiet: {peak}")
                    self.assertLessEqual(peak, 0.92, f"{name} peak too hot: {peak}")

    def test_semantic_schedule_themes_and_no_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            bundle = {
                "story": {"title": "五款咖啡实测", "hook": "到底哪款最香？"},
                "visual": {
                    "motion_preset": "p2_fluid",
                    "overlays": {
                        "intro": True,
                        "checkin": True,
                        "speed": False,
                        "itemTag": True,
                        "sticker": True,
                        "doodle": True,
                        "statCard": True,
                        "keywordPop": True,
                        "progress": True,
                        "outro": True,
                    },
                },
                "script": {
                    "beats": [
                        {"role": "hook", "chapter": "片头", "in": 0, "out": 4, "speed": 1.0, "note": "开场"},
                        {"role": "body", "chapter": "到店开测", "in": 0, "out": 20, "speed": 1.0, "note": "手冲咖啡：特写展示"},
                        {"role": "body", "chapter": "价格对比", "in": 0, "out": 25, "speed": 1.0, "note": "实测账单"},
                        {"role": "outro", "chapter": "收尾", "in": 0, "out": 8, "speed": 1.0, "note": "结束"},
                    ]
                },
                "captions": [
                    {"start": 10.0, "end": 12.0, "text": "原价32块 实付只要5块", "sticker": ""},
                    {"start": 18.0, "end": 20.0, "text": "居然只要68元太香了", "sticker": ""},
                    {"start": 29.0, "end": 31.0, "text": "这杯咖啡真的太绝了", "sticker": ""},
                    {"start": 38.0, "end": 40.0, "text": "太封神了", "sticker": "直接封神"},
                    {"start": 56.0, "end": 58.0, "text": "老板直接给免单", "sticker": ""},
                ],
                "sfx": [],
            }
            sched = build_overlay_schedule(
                bundle,
                {"canvas": {"fps": 30}},
                {"clip_starts": [0.0, 4.0, 24.0, 66.0], "clip_durs": [4.0, 20.0, 42.0, 8.0]},
                74.0,
                ws,
            )
            self.assertEqual(sched["theme"], "p2_fluid")
            types = {j["type"] for j in sched["jobs"]}
            self.assertIn("intro", types)
            self.assertIn("outro", types)
            self.assertIn("vsCompare", types)
            self.assertIn("statCounter", types)
            self.assertIn("doodleCallout", types)
            self.assertIn("sticker", types)
            self.assertIn("keywordHighlight", types)
            self.assertNotIn("speed", types)
            self.assertGreaterEqual(len(sched["sfx_events"]), 5)
            for j in sched["jobs"]:
                self.assertEqual(j["theme"], "p2_fluid")

            # Verify no two top-zone events overlap
            top_ev = sorted(
                [
                    (e["start"], e["start"] + e["dur"], j["type"])
                    for e, j in zip(sched["events"], sched["jobs"])
                    if j["type"] not in ("itemTag", "speed")
                ],
                key=lambda x: x[0],
            )
            for i in range(len(top_ev) - 1):
                self.assertLessEqual(
                    top_ev[i][1], top_ev[i + 1][0] + 0.01,
                    f"Top-zone overlap detected: {top_ev[i]} vs {top_ev[i + 1]}",
                )

    def test_alimiter_disables_auto_level(self):
        src = (Path(__file__).resolve().parents[1] / "vlogcraft/edit/render/overlay_composer.py").read_text(encoding="utf-8")
        self.assertIn("alimiter=limit=0.80:level=disabled", src)
        self.assertNotIn("alimiter=limit=0.90", src)

    def test_motion_presets_expose_v2_metadata(self):
        mp = get_motion_presets(Path(__file__).resolve().parents[1])
        ids = {p["id"] for p in mp["motion_presets"]}
        self.assertEqual(ids, {"v1_minimal", "p1_handdrawn", "p2_fluid", "p3_glass3d", "p4_cinematic", "luxe_glass", "editorial_receipt"})

    def test_render_overlays_mjs_qtrle_and_readcheck(self):
        node_bin = _find_node_bin()
        if not shutil.which(node_bin) and not Path(node_bin).is_file():
            self.skipTest("node not installed")
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            spec = {
                "fps": 15,
                "theme": "p1_handdrawn",
                "progressBar": False,
                "jobs": [
                    {
                        "filename": "test_doodle.mov",
                        "type": "doodleCallout",
                        "dur": 0.6,
                        "icon": "coffee_steam",
                        "text": "实测好喝",
                        "sub": "手绘动态插画",
                        "align": "left",
                    }
                ],
            }
            spec_path = out_dir / "spec.json"
            spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            res = subprocess.run([node_bin, str(RENDER_OVERLAYS_MJS), str(spec_path), str(out_dir)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, msg=f"{res.stderr}\n{res.stdout}")
            mov_p = out_dir / "test_doodle.mov"
            meta_p = out_dir / "test_doodle.mov.meta.json"
            self.assertTrue(mov_p.is_file())
            self.assertTrue(meta_p.is_file())
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
            self.assertEqual(meta["engine"], "v2_motion_engine")
            self.assertEqual(meta["theme"], "p1_handdrawn")
            self.assertEqual(meta["readcheck"]["clipped_count"], 0)
            # Confirm real artistic font loaded rather than missing
            self.assertTrue(any(v == "loaded" for v in meta["fonts"].values()), f"No fonts loaded: {meta['fonts']}")


    def test_coffee_vlog_pack_scheduling_and_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            bundle = {
                "story": {"title": "深中浅烘咖啡盲测与探店", "hook": "到底差多少？"},
                "visual": {
                    "motion_preset": "p1_handdrawn",
                    "overlays": {
                        "intro": True, "checkin": True, "speed": False,
                        "itemTag": True, "sticker": True, "doodle": True,
                        "statCard": True, "keywordPop": True,
                        "coffeeCards": True, "vlogStrip": True,
                        "progress": True, "outro": True,
                    },
                },
                "script": {
                    "beats": [
                        {"role": "hook", "chapter": "片头", "in": 0, "out": 4, "speed": 1.0, "note": "开场"},
                        {"role": "body", "chapter": "出发探店", "in": 0, "out": 12, "speed": 1.0, "note": "开车前往"},
                        {"role": "body", "chapter": "盲测开冲", "in": 0, "out": 28, "speed": 1.0, "note": "V60手冲"},
                        {"role": "body", "chapter": "演唱会收尾", "in": 0, "out": 20, "speed": 1.0, "note": "荧光棒现场"},
                        {"role": "outro", "chapter": "收尾", "in": 0, "out": 6, "speed": 1.0, "note": "结束"},
                    ]
                },
                "captions": [
                    {"start": 20.0, "end": 22.0, "text": "这支豆子是浅中烘"},
                    {"start": 28.0, "end": 30.0, "text": "用15克粉92度水温1:15手冲"},
                    {"start": 36.0, "end": 38.0, "text": "柑橘果酸和白花香特别干净顺滑"},
                ],
                "sfx": [],
            }
            sched = build_overlay_schedule(
                bundle,
                {"canvas": {"fps": 30}},
                {"clip_starts": [0.0, 4.0, 16.0, 44.0, 64.0], "clip_durs": [4.0, 12.0, 28.0, 20.0, 6.0]},
                70.0,
                ws,
            )
            types = {j["type"] for j in sched["jobs"]}
            self.assertIn("vlogTimelineStrip", types)
            self.assertIn("roastMeter", types)
            self.assertIn("brewRecipeCard", types)
            self.assertIn("flavorRadar", types)

            # Real headless Chrome QTRLE render + ReadCheck on flavorRadar & roastMeter
            node_bin = _find_node_bin()
            if shutil.which(node_bin) or Path(node_bin).is_file():
                out_dir = ws / "render_cv"
                out_dir.mkdir(parents=True, exist_ok=True)
                spec = {
                    "fps": 15,
                    "theme": "p3_glass3d",
                    "progressBar": False,
                    "jobs": [
                        {
                            "filename": "test_radar.mov", "type": "flavorRadar", "dur": 0.6,
                            "title": "埃塞水洗", "subtitle": "风味拆解", "tags": ["果酸", "花香", "甜感"],
                            "icon": "citrus_berry",
                        },
                        {
                            "filename": "test_roast.mov", "type": "roastMeter", "dur": 0.6,
                            "title": "烘焙度定位", "level": 2.0, "levelLabel": "浅中烘", "note": "果香明亮",
                            "icon": "coffee_beans_trio",
                        },
                    ],
                }
                spec_p = out_dir / "spec.json"
                spec_p.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
                res = subprocess.run([node_bin, str(RENDER_OVERLAYS_MJS), str(spec_p), str(out_dir)], capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, msg=f"{res.stderr}\n{res.stdout}")
                for fn in ("test_radar.mov", "test_roast.mov"):
                    meta = json.loads((out_dir / f"{fn}.meta.json").read_text(encoding="utf-8"))
                    self.assertEqual(meta["readcheck"]["clipped_count"], 0, f"Clipped text in {fn}")

    def test_step1_beat_effects_priority0_and_planner_passthrough(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            planned_eff = {
                "type": "tastingVerdict",
                "theme": "p3_glass3d",
                "dur": 3.2,
                "offset_s": 0.5,
                "title": "盲测 1 号",
                "summary": "干净柑橘调",
                "stamp": "闭眼入",
                "icon": "iced_americano",
            }
            bundle = {
                "story": {"title": "测试前置动效", "hook": "Hook"},
                "visual": {
                    "motion_preset": "v1_minimal",
                    "overlays": {
                        "intro": True, "checkin": True, "speed": False,
                        "itemTag": True, "sticker": True, "doodle": True,
                        "statCard": True, "keywordPop": True,
                        "coffeeCards": True, "vlogStrip": True,
                        "progress": True, "outro": True,
                    },
                },
                "script": {
                    "beats": [
                        {"role": "hook", "chapter": "片头", "in": 0, "out": 4, "speed": 1.0, "note": "Hook"},
                        {"role": "body", "chapter": "试喝", "in": 0, "out": 15, "speed": 1.0, "note": "试喝", "effects": [planned_eff]},
                        {"role": "outro", "chapter": "结尾", "in": 0, "out": 6, "speed": 1.0, "note": "End"},
                    ]
                },
                "captions": [
                    # Heuristic roastMeter near t=4.8 should NOT overwrite Priority-0 planned effect slot
                    {"start": 4.8, "end": 6.5, "text": "浅中烘果酸特别明亮"},
                ],
                "sfx": [],
            }
            sched = build_overlay_schedule(
                bundle,
                {"canvas": {"fps": 30}},
                {"clip_starts": [0.0, 4.0, 19.0], "clip_durs": [4.0, 15.0, 6.0]},
                25.0,
                ws,
            )
            verdict_jobs = [j for j in sched["jobs"] if j["type"] == "tastingVerdict"]
            self.assertEqual(len(verdict_jobs), 1)
            self.assertEqual(verdict_jobs[0]["theme"], "p3_glass3d")
            self.assertEqual(verdict_jobs[0]["stamp"], "闭眼入")
            # Confirm script_planner keeps beat.effects onto timeline clip_entry
            tl = build_timeline_from_script(
                {"material_dir": str(ws), "title": "测试", "beats": [
                    {"src": "a.mp4", "in": 0, "out": 3, "effects": [planned_eff]},
                ]},
                {"canvas": {"width": 1080, "height": 1920, "fps": 30}, "structure": {"sections": []}},
                include_captions=False,
            )
            self.assertEqual(tl["tracks"]["video"][0]["effects"][0]["type"], "tastingVerdict")

    def test_inline_effect_cue_parser_and_catalog(self):
        cues = _parse_inline_effect_cues("[roastMeter:浅中烘] [flavorRadar:柑橘果酸,白花香] [brewRecipeCard:15g,92°C,1:15,2:10] [doodleCallout:pour_over_v60:手冲细节] [statCounter:¥68:实付]")
        types = [c["type"] for c in cues]
        self.assertEqual(types, ["roastMeter", "flavorRadar", "brewRecipeCard", "doodleCallout", "statCounter"])

        beats = _build_beats_from_storyline({
            "sections": [{"name": "试喝", "range": "a.mp4", "bullets": []}],
            "ledger": [
                {"filename": "a.mp4", "duration": 6.0, "clip_type": "口播", "visual": "浅中烘展示", "dialogue": "浅中烘", "advice": "保留", "keep": True, "effects": cues[:1]},
            ],
        })
        self.assertTrue(any(b.get("effects") for b in beats))

        repo_root = Path(__file__).resolve().parents[1]
        cat = get_motion_catalog(repo_root)
        self.assertEqual(len(cat["themes"]), 7)
        self.assertGreaterEqual(len(cat["components"]), 15)
        self.assertEqual(len(cat["illustrations"]), 32)
        self.assertEqual(len(cat["sfx"]), 12)
        assets = list_effect_assets(repo_root)
        g_ids = {g["id"] for g in assets["groups"]}
        self.assertIn("coffee_vlog", g_ids)
        self.assertIn("illustrations", g_ids)

    def test_beat_effects_api_review_replace_and_handoff(self):
        import threading
        import urllib.request

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            tpl_src = Path(__file__).resolve().parents[1] / "library" / "templates" / "laoma-vlog"
            import shutil as _sh
            _sh.copytree(tpl_src, ws / "library" / "templates" / "laoma-vlog")
            mat_dir = ws / "library" / "materials" / "cv_batch"
            mat_dir.mkdir(parents=True, exist_ok=True)
            (ws / "output").mkdir(parents=True, exist_ok=True)
            clip_p = mat_dir / "c01.mp4"
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=teal:s=360x640:d=2.0:r=30",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip_p),
            ], check=True)
            (mat_dir / "content_index.json").write_text(json.dumps([{
                "index": 1, "file": str(clip_p), "filename": "c01.mp4", "duration": 2.0,
                "is_hdr": False, "has_audio": False, "segment_count": 0, "full_text": "", "segments": [],
            }]), encoding="utf-8")

            create_project(ws, "2026-12-21_cv_test", "cv_batch", template_id="laoma-vlog", title="咖啡实测")
            proj_dir = ws / "output" / "2026-12-21_cv_test"
            (proj_dir / "2026-12-21_cv_test_script.json").write_text(json.dumps({
                "title": "咖啡实测",
                "material_dir": str(mat_dir),
                "beats": [{"src": "c01.mp4", "in": 0.0, "out": 2.0, "note": "开场"}],
            }, ensure_ascii=False), encoding="utf-8")

            b_upd = update_beat_effects(ws, "2026-12-21_cv_test", 0, [
                {"type": "roastMeter", "level": 2.0, "levelLabel": "浅中烘", "theme": "p1_handdrawn"}
            ])
            self.assertEqual(b_upd["script"]["beats"][0]["effects"][0]["type"], "roastMeter")

            add_review_note(ws, "2026-12-21_cv_test", {
                "scope": "clip",
                "time_s": 1.2,
                "beat_no": 1,
                "src": "c01.mp4",
                "category": "动效包装",
                "comment": "换成五维风味雷达",
                "replace_effect": {
                    "id": "cv_flavor_radar",
                    "code": "CV-Radar",
                    "name": "五维风味雷达卡",
                    "engine_type": "flavorRadar",
                    "theme": "p3_glass3d",
                    "icon": "citrus_berry",
                },
            })
            md = export_review_markdown(ws, "2026-12-21_cv_test")
            self.assertIn("指定替换动效", md)
            self.assertIn("[CV-Radar] 五维风味雷达卡", md)
            self.assertIn("flavorRadar", md)

            handoff = build_director_handoff_prompt(ws, "2026-12-21_cv_test", stage="story")
            self.assertIn("建议动效", handoff)
            self.assertIn('beat["effects"]', handoff)

            # Verify HTTP routes /api/motion-catalog and /api/projects/<id>/beats/0/effects
            srv = VlogCraftThreadingServer(("127.0.0.1", 0), VlogCraftHandler)
            srv.workspace_root = ws
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            try:
                base_url = f"http://127.0.0.1:{srv.server_address[1]}"
                with urllib.request.urlopen(f"{base_url}/api/motion-catalog") as r:
                    data = json.loads(r.read().decode())
                    self.assertEqual(len(data["illustrations"]), 32)
                req = urllib.request.Request(
                    f"{base_url}/api/projects/2026-12-21_cv_test/beats/0/effects",
                    data=json.dumps({"effects": [{"type": "flavorRadar", "title": "水洗浅烘"}]}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req) as r:
                    b_http = json.loads(r.read().decode())
                    self.assertEqual(b_http["script"]["beats"][0]["effects"][0]["type"], "flavorRadar")
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main()
