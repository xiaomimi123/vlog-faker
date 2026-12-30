import base64
import json
import subprocess
import tempfile
import unittest
import urllib.parse
from pathlib import Path

from tests.test_ui_workbench import TINY_PNG_B64, _invoke_handler
from vlogcraft.collect.probe import probe_file
from vlogcraft.ui.studio_service import (
    create_project,
    export_project_short_clip_bundle,
    get_effective_corrections_and_protected,
    load_project_bundle,
    save_project_script,
)


def _make_tiny_mp4(dest: Path, duration_s: float = 2.0) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"color=c=darkslategray:s=360x640:r=30:d={duration_s}",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration_s}",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", str(dest),
        ],
        check=True,
    )


class TestFiveNewModules(unittest.TestCase):
    def _setup_ws(self, tmp: Path) -> Path:
        (tmp / "library" / "templates").mkdir(parents=True, exist_ok=True)
        (tmp / "library" / "bgm").mkdir(parents=True, exist_ok=True)
        (tmp / "library" / "sfx").mkdir(parents=True, exist_ok=True)
        (tmp / "library" / "materials" / "2026-12-20_coffee").mkdir(parents=True, exist_ok=True)
        (tmp / "library" / "materials" / "2026-12-23_vlog").mkdir(parents=True, exist_ok=True)
        (tmp / "output").mkdir(parents=True, exist_ok=True)

        # Create dummy BGM WAV
        bgm_wav = tmp / "library" / "bgm" / "custom_piano.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "sine=frequency=260:duration=2.0",
                str(bgm_wav),
            ],
            check=True,
        )
        return tmp

    def test_lexicon_audio_and_template_bgm_binding(self):
        with tempfile.TemporaryDirectory() as tmp_str:
            ws = self._setup_ws(Path(tmp_str))

            for js_route in (
                "/lexicon_audio_view.js",
                "/ab_compare.js",
                "/sku_sheet_view.js",
                "/vault_view.js",
                "/publish_analytics_view.js",
            ):
                code, _, body = _invoke_handler(ws, "GET", js_route)
                self.assertEqual(code, 200, f"GET {js_route} failed")
                self.assertGreater(len(body), 200)

            code, _, body = _invoke_handler(ws, "GET", "/api/lexicon-audio")
            self.assertEqual(code, 200)
            data = json.loads(body.decode("utf-8"))
            self.assertGreater(len(data["lexicon"]["corrections"]), 10)
            self.assertGreaterEqual(len(data["bgms"]), 1)
            self.assertGreaterEqual(len(data["sfx"]), 10)

            # Save custom correction & protected word
            code, _, body = _invoke_handler(
                ws,
                "POST",
                "/api/lexicon",
                {
                    "corrections": [{"wrong": "贵夏", "right": "瑰夏", "category": "coffee"}],
                    "protected_words": ["水洗瑰夏", "浅中烘焙"],
                },
            )
            self.assertEqual(code, 200)
            corr, pw = get_effective_corrections_and_protected(ws)
            self.assertIn(["贵夏", "瑰夏"], corr)
            self.assertIn("水洗瑰夏", pw)

            # Bind template default BGM and verify new koubo-review-v4 project inherits it
            code, _, _ = _invoke_handler(
                ws,
                "POST",
                "/api/audio/bind-template-bgm",
                {"template_id": "koubo-review-v4", "bgm_rel": "library/bgm/custom_piano.wav"},
            )
            self.assertEqual(code, 200)
            bundle = create_project(ws, "proj_bgm_test", "2026-12-20_coffee", template_id="koubo-review-v4")
            self.assertEqual(bundle["audio"]["bgm_path"], "library/bgm/custom_piano.wav")

            # Verify zero-effort auto-learning when user edits a typo inline in review captions
            from vlogcraft.ui.studio_service import save_captions
            save_captions(ws, "proj_bgm_test", [{"start": 1.0, "end": 2.5, "text": "今天盲测这款水洗乐加"}])
            b_cap = save_captions(ws, "proj_bgm_test", [{"start": 1.0, "end": 2.5, "text": "今天盲测这款水洗耶加"}])
            self.assertTrue(b_cap.get("learned_corrections"))
            corr2, _ = get_effective_corrections_and_protected(ws)
            self.assertTrue(any(pair[0] == "乐加" and pair[1] == "耶加" for pair in corr2))

    def test_ab_primary_version_and_sku_single_source_sync(self):
        with tempfile.TemporaryDirectory() as tmp_str:
            ws = self._setup_ws(Path(tmp_str))
            clip_a = ws / "library" / "materials" / "2026-12-20_coffee" / "C01.mp4"
            _make_tiny_mp4(clip_a, duration_s=2.0)

            create_project(ws, "2026-12-24_coffee_test", "2026-12-20_coffee", title="云南四款处理法盲测")
            save_project_script(
                ws,
                "2026-12-24_coffee_test",
                {
                    "title": "云南四款处理法盲测",
                    "material_dir": "library/materials/2026-12-20_coffee",
                    "beats": [
                        {"src": "C01.mp4", "in": 0.0, "out": 1.5, "speed": 1.0, "keep_audio": True, "chapter": "开场", "effects": []},
                        {"src": "C01.mp4", "in": 0.0, "out": 1.5, "speed": 1.0, "keep_audio": True, "chapter": "1号水洗", "effects": []},
                        {"src": "C01.mp4", "in": 0.0, "out": 1.5, "speed": 1.0, "keep_audio": True, "chapter": "2号日晒", "effects": []},
                    ],
                },
            )
            v1_mp4 = ws / "output" / "2026-12-24_coffee_test" / "2026-12-24_coffee_test_final.mp4"
            v2_mp4 = ws / "output" / "2026-12-24_coffee_test" / "v2_preview.mp4"
            _make_tiny_mp4(v1_mp4, duration_s=2.0)
            _make_tiny_mp4(v2_mp4, duration_s=2.0)

            # Promote v2 as primary version
            code, _, body = _invoke_handler(
                ws,
                "POST",
                "/api/projects/2026-12-24_coffee_test/versions/primary",
                {"rel_path": "output/2026-12-24_coffee_test/v2_preview.mp4"},
            )
            self.assertEqual(code, 200)
            b_after = json.loads(body.decode("utf-8"))
            self.assertEqual(b_after["project"]["preferred_video_rel"], "output/2026-12-24_coffee_test/v2_preview.mp4")

            # SKU sheet save + sync to effects + summary PNG + sync to publish copy
            code, _, body = _invoke_handler(ws, "GET", "/api/projects/2026-12-24_coffee_test/sku-sheet")
            self.assertEqual(code, 200)
            sheet = json.loads(body.decode("utf-8"))
            self.assertGreaterEqual(len(sheet["items"]), 2)

            code, _, body = _invoke_handler(
                ws,
                "POST",
                "/api/projects/2026-12-24_coffee_test/sku-sheet",
                {
                    "title": "云南四款实测总榜",
                    "category": "coffee",
                    "axes": ["酸度", "香气", "甜感", "醇厚", "干净度"],
                    "items": [
                        {"code": "1号杯", "name": "云南日晒", "price": "¥68", "spec": "日晒·中烘", "scores": [3, 5, 5, 4, 4], "votes": 5, "verdict": "果香甜感断层第一", "stamp": "闭眼入", "beat_idx": 1},
                        {"code": "2号杯", "name": "云南水洗", "price": "¥58", "spec": "水洗·浅中烘", "scores": [4, 4, 4, 3, 5], "votes": 2, "verdict": "干净明亮", "stamp": "推荐", "beat_idx": 2},
                    ],
                },
            )
            self.assertEqual(code, 200)

            code, _, body = _invoke_handler(ws, "POST", "/api/projects/2026-12-24_coffee_test/sku-sheet/sync-effects", {})
            self.assertEqual(code, 200)
            sync_res = json.loads(body.decode("utf-8"))
            self.assertEqual(sync_res["synced_effects"], 6)
            b_now = load_project_bundle(ws, "2026-12-24_coffee_test")
            eff_types_1 = [e["type"] for e in b_now["script"]["beats"][1]["effects"]]
            self.assertIn("roastMeter", eff_types_1)
            self.assertIn("flavorRadar", eff_types_1)
            self.assertIn("tastingVerdict", eff_types_1)

            code, _, body = _invoke_handler(
                ws,
                "POST",
                "/api/projects/2026-12-24_coffee_test/sku-sheet/card-png",
                {"png_b64": f"data:image/png;base64,{TINY_PNG_B64}"},
            )
            self.assertEqual(code, 200)
            self.assertTrue((ws / "output" / "2026-12-24_coffee_test" / "sku_summary_card.png").is_file())

            code, _, body = _invoke_handler(ws, "POST", "/api/projects/2026-12-24_coffee_test/sku-sheet/sync-publish", {})
            self.assertEqual(code, 200)
            pub_res = json.loads(body.decode("utf-8"))
            self.assertIn("云南日晒", pub_res["publish_copy"]["xiaohongshu"]["desc"])

    def test_cross_batch_vault_publish_board_and_shorts_clipper(self):
        with tempfile.TemporaryDirectory() as tmp_str:
            ws = self._setup_ws(Path(tmp_str))
            c1 = ws / "library" / "materials" / "2026-12-20_coffee" / "pour_v60.mp4"
            c2 = ws / "library" / "materials" / "2026-12-23_vlog" / "ruan_laugh.mp4"
            _make_tiny_mp4(c1, duration_s=2.0)
            _make_tiny_mp4(c2, duration_s=2.0)
            (c1.parent / "content_index.json").write_text(
                json.dumps([{
                    "filename": "pour_v60.mp4",
                    "duration": 2.0,
                    "full_text": "手冲萃取柑橘花香",
                    "segments": [{"start": 0.0, "end": 1.8, "text": "手冲萃取柑橘花香"}],
                }], ensure_ascii=False),
                encoding="utf-8",
            )
            (c2.parent / "content_index.json").write_text(
                json.dumps([{
                    "filename": "ruan_laugh.mp4",
                    "duration": 2.0,
                    "full_text": "哈哈哈这也太离谱了",
                    "segments": [{"start": 0.0, "end": 1.8, "text": "哈哈哈这也太离谱了"}],
                }], ensure_ascii=False),
                encoding="utf-8",
            )

            create_project(ws, "2026-12-25_demo", "2026-12-20_coffee", title="咖啡切片测试")

            # Search vault by transcript keyword
            q_enc = urllib.parse.quote("手冲")
            code, _, body = _invoke_handler(ws, "GET", f"/api/vault?q={q_enc}")
            self.assertEqual(code, 200)
            vres = json.loads(body.decode("utf-8"))
            self.assertEqual(len(vres["items"]), 1, f"vault result={vres}")
            self.assertEqual(vres["items"][0]["filename"], "pour_v60.mp4")

            # Bookmark + tag clip, then append to project script
            code, _, _ = _invoke_handler(
                ws,
                "POST",
                "/api/vault/item",
                {"rel_path": "library/materials/2026-12-23_vlog/ruan_laugh.mp4", "favorite": True, "tags": ["人物表情包"]},
            )
            self.assertEqual(code, 200)
            code, _, body = _invoke_handler(
                ws,
                "POST",
                "/api/projects/2026-12-25_demo/vault-append",
                {"rel_path": "library/materials/2026-12-23_vlog/ruan_laugh.mp4", "keep_audio": True},
            )
            self.assertEqual(code, 200)
            app_res = json.loads(body.decode("utf-8"))
            self.assertGreaterEqual(app_res["beat_count"], 1)

            # Publish tracker & analytics entry
            code, _, body = _invoke_handler(
                ws,
                "POST",
                "/api/publish-board/entry",
                {
                    "rel_path": "output/2026-12-25_demo/2026-12-25_demo_final.mp4",
                    "hook_note": "老板娘盲测现场翻车",
                    "platforms": {
                        "douyin": {"status": "published", "publish_date": "2026-12-28", "views": 18500, "completion_rate": 42.5, "likes": 620, "saves": 190, "comments": 88}
                    },
                },
            )
            self.assertEqual(code, 200)

            # Shorts recommendations & actual FFmpeg export
            final_mp4 = ws / "output" / "2026-12-25_demo" / "2026-12-25_demo_final.mp4"
            _make_tiny_mp4(final_mp4, duration_s=20.0)
            code, _, body = _invoke_handler(ws, "GET", "/api/projects/2026-12-25_demo/shorts")
            self.assertEqual(code, 200)
            sh_rec = json.loads(body.decode("utf-8"))
            self.assertEqual(len(sh_rec["proposals"]), 3)

            cut_res = export_project_short_clip_bundle(
                ws,
                "2026-12-25_demo",
                {"title": "开场高能切片", "start_s": 1.0, "end_s": 4.0},
            )
            self.assertTrue(cut_res["ok"])
            out_short = ws / cut_res["rel_path"]
            self.assertTrue(out_short.is_file())
            self.assertAlmostEqual(float(probe_file(out_short)["duration"]), 3.0, delta=0.25)


if __name__ == "__main__":
    unittest.main()
