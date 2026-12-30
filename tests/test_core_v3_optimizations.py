import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from vlogcraft.clean import clean_workspace_caches
from vlogcraft.collect.probe import probe_file
from vlogcraft.edit.analyze.funasr_engine import split_timestamped_text
from vlogcraft.edit.plan.script_planner import build_timeline_from_script
from vlogcraft.edit.produce_v4 import (
    find_timeline_word_time,
    predict_beat_timings,
    resolve_library_bgm,
    resolve_library_sfx,
)
from vlogcraft.edit.render.ffmpeg_renderer import COLOR_PROFILES, _build_bgm_envelope_expr, render_timeline
from vlogcraft.templates.manager import get_template
from vlogcraft.ui.studio_service import create_project, get_workspace_overview, save_visual_config
from tests.test_ui_workbench import _invoke_handler


class TestCoreV3Optimizations(unittest.TestCase):
    def test_official_dual_category_templates_and_project_defaults(self):
        root = Path(__file__).resolve().parents[1]
        tpl_dir = root / "library" / "templates"

        koubo = get_template("koubo-review-v4", base_dir=tpl_dir)
        vlog = get_template("daily-vlog-v2", base_dir=tpl_dir)
        self.assertEqual(koubo["id"], "koubo-review-v4")
        self.assertEqual(vlog["id"], "daily-vlog-v2")

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "library" / "templates").mkdir(parents=True)
            (ws / "library" / "bgm").mkdir(parents=True)
            (ws / "output").mkdir(parents=True)
            for tid in ("koubo-review-v4", "daily-vlog-v2", "laoma-vlog"):
                src_t = tpl_dir / tid
                if src_t.is_dir():
                    import shutil
                    shutil.copytree(src_t, ws / "library" / "templates" / tid)

            b_koubo = create_project(ws, "test_koubo", "batch_k", template_id="koubo-review-v4", title="四款水洗盲测")
            self.assertEqual(b_koubo["visual"]["color_profile"], "jy_j2_clean")
            self.assertEqual(b_koubo["visual"]["subtitle_style"], "sub1_weibei")
            self.assertEqual(b_koubo["visual"]["motion_preset"], "luxe_glass")
            self.assertEqual(b_koubo["cover"]["kicker"], "REVIEW LAB")

            b_vlog = create_project(ws, "test_vlog", "batch_v", template_id="daily-vlog-v2", title="周末日常记录")
            self.assertEqual(b_vlog["visual"]["color_profile"], "b2_rosy_porcelain")
            self.assertEqual(b_vlog["visual"]["beauty_mode"], "b2_rosy_porcelain")
            self.assertEqual(b_vlog["visual"]["subtitle_style"], "s4_variety")

            b_vis = save_visual_config(
                ws,
                "test_vlog",
                {"color_profile": "b2_rosy_porcelain", "beauty_mode": "b2_rosy_porcelain", "subtitle_style": "sub1_weibei"},
            )
            self.assertEqual(b_vis["visual"]["beauty_mode"], "b2_rosy_porcelain")
            self.assertEqual(b_vis["visual"]["subtitle_style"], "sub1_weibei")

            ov = get_workspace_overview(ws)
            tpl_ids = [t["id"] for t in ov["templates"]]
            self.assertEqual(tpl_ids[:2], ["koubo-review-v4", "daily-vlog-v2"])

    def test_protected_word_dp_balanced_subtitle_wrapping(self):
        sentence = "我们今天一起来盲测这款云南水洗浅中烘焙咖啡豆"
        ts = [[i * 180, (i + 1) * 180 - 20] for i in range(len(sentence))]
        cues = split_timestamped_text(sentence, ts, max_chars=12)
        self.assertGreaterEqual(len(cues), 2)
        joined = "".join(c["text"] for c in cues)
        self.assertEqual(joined, sentence)
        for c in cues:
            self.assertLessEqual(len(c["text"]), 12, f"Line exceeded 12 chars: {c['text']}")
        # Ensure protected domain words were not split across line boundaries
        for pw in ("盲测", "云南水洗", "浅中烘焙", "咖啡豆"):
            self.assertTrue(
                any(pw in c["text"] for c in cues),
                f"Protected word '{pw}' was split across lines: {[c['text'] for c in cues]}",
            )

    def test_bgm_hard_duck_envelope_and_two_stage_copyts_cut(self):
        self.assertIn("b2_rosy_porcelain", COLOR_PROFILES)
        self.assertIn("jy_j2_clean", COLOR_PROFILES)

        expr = _build_bgm_envelope_expr(
            [(1.0, 3.0)],
            broll_db=-9.5,
            speech_db=-23.0,
            hard_duck_intervals=[(4.0, 7.0)],
            hard_duck_db=-54.0,
        )
        # -54 dB linear amplitude is ~0.001995 and FFmpeg eval=frame must parse cleanly
        self.assertIn("0.001995", expr)
        env_check = subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "sine=frequency=220:duration=0.5",
                "-af", f"volume='{expr}':eval=frame",
                "-f", "null", "-",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(env_check.returncode, 0, f"FFmpeg volume eval failed: {env_check.stderr}")

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            src_mp4 = tdir / "spoken_src.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", "testsrc=size=360x640:rate=30:duration=4.0",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=4.0",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(src_mp4),
                ],
                check=True,
            )
            script = {
                "title": "TwoStageCut",
                "color_profile": "b2_rosy_porcelain",
                "beats": [
                    {"src": str(src_mp4), "in": 1.25, "out": 3.55, "speed": 1.15, "keep_audio": True, "duck_bgm_hard": True}
                ],
            }
            tl = build_timeline_from_script(script, {})
            self.assertTrue(tl["tracks"]["video"][0]["duck_bgm_hard"])
            out_mp4 = tdir / "rendered.mp4"
            render_timeline(tl, out_mp4, preview=True)
            meta = probe_file(out_mp4)
            # (3.55 - 1.25) / 1.15 = 2.00s
            self.assertAlmostEqual(float(meta["duration"]), 2.0, delta=0.12)
            self.assertTrue(meta["has_audio"])

    def test_shared_library_resolvers_and_new_http_routes(self):
        root = Path(__file__).resolve().parents[1]
        self.assertIsNotNone(resolve_library_bgm("koubo", root))
        self.assertIsNotNone(resolve_library_bgm("vlog", root))
        self.assertIsNotNone(resolve_library_sfx("whoosh_soft.wav", root))

        starts, durs, total = predict_beat_timings(
            [{"in": 0.0, "out": 2.3, "speed": 1.15}, {"in": 1.0, "out": 4.0, "speed": 2.0}],
            fps=30,
        )
        self.assertEqual(starts, [0.0, 2.0])
        self.assertEqual(durs, [2.0, 1.5])
        self.assertAlmostEqual(total, 3.5, places=4)

        hit_t = find_timeline_word_time(
            [{"src": "a.mp4", "in": 0.0, "out": 3.0, "speed": 1.0, "keep_audio": True}],
            [5.0],
            {"a.mp4": [{"tok": "云南", "s": 1000, "e": 1400}, {"tok": "水洗", "s": 1400, "e": 1800}]},
            ["水洗"],
            after_s=4.5,
            lead_s=0.4,
        )
        self.assertAlmostEqual(hit_t, 6.0, places=2)

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "library" / "templates").mkdir(parents=True)
            (ws / "output").mkdir(parents=True)
            src_mp4 = ws / "output" / "qa_proj" / "qa_proj_final.mp4"
            create_project(ws, "qa_proj", "demo")
            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", "color=c=navy:s=540x960:r=30:d=1.5",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                    "-shortest", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(src_mp4),
                ],
                check=True,
            )

            for static_js in ("/cover_renderer.js", "/publish_modal.js", "/captions_pane.js"):
                code, _, body = _invoke_handler(ws, "GET", static_js)
                self.assertEqual(code, 200, f"GET {static_js} failed")
                self.assertGreater(len(body), 100)

            code, _, body = _invoke_handler(ws, "GET", "/api/clean-cache?keep_recent=2")
            self.assertEqual(code, 200)
            clean_data = json.loads(body.decode("utf-8"))
            self.assertTrue(clean_data["dry_run"])
            self.assertEqual(clean_data["file_count"], 0)

            code, _, body = _invoke_handler(ws, "GET", "/api/projects/qa_proj/qa-gate?fast=1")
            self.assertEqual(code, 200)
            qa_data = json.loads(body.decode("utf-8"))
            self.assertEqual(qa_data["project_id"], "qa_proj")
            self.assertEqual(len(qa_data["checks"]), 5)
            self.assertIn("score", qa_data)

        # Dry-run cache check against real workspace must report 0 error and preserve recent projects
        dry_real = clean_workspace_caches(root, keep_recent=2, dry_run=True)
        self.assertTrue(dry_real["dry_run"])
        self.assertLessEqual(len(dry_real["kept_recent_projects"]), 2)


if __name__ == "__main__":
    unittest.main()
