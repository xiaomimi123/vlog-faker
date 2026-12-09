import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from vlogcraft.collect.probe import probe_file
from vlogcraft.schemas.validator import validate_data, load_schema
from vlogcraft.templates.manager import get_template, list_templates
from vlogcraft.edit.plan.planner import plan_timeline
from vlogcraft.edit.plan.script_planner import build_timeline_from_script
from vlogcraft.edit.analyze.funasr_engine import split_timestamped_text
from vlogcraft.edit.render.ffmpeg_renderer import (
    COLOR_PROFILES,
    _build_atempo_chain,
    _build_bgm_envelope_expr,
    _merge_voice_intervals,
    render_timeline,
)
from vlogcraft.edit.export.jianying_exporter import export_to_jianying_draft
from vlogcraft.eval.fidelity import evaluate_fidelity

class TestVlogCraft(unittest.TestCase):
    def test_templates_registered(self):
        tpls = list_templates()
        names = [t["name"] for t in tpls]
        self.assertIn("xusiying-vlog", names)
        self.assertIn("laoma-vlog", names)

    def test_style_schema_validation(self):
        tpl = get_template("xusiying-vlog")
        valid, errors = validate_data(tpl, "style")
        self.assertTrue(valid, f"Validation errors: {errors}")

    def test_timeline_planning(self):
        tpl = get_template("xusiying-vlog")
        materials_json = Path("library/materials/batch_demo/analysis.json")
        self.assertTrue(materials_json.is_file())
        timeline = plan_timeline(tpl, materials_json, target_duration=10.0, seed=123)
        self.assertIn("tracks", timeline)
        self.assertIn("video", timeline["tracks"])
        self.assertGreater(len(timeline["tracks"]["video"]), 0)
        valid, errors = validate_data(timeline, "timeline")
        self.assertTrue(valid, f"Timeline validation errors: {errors}")

    def test_chronological_planning_and_pacing_diff(self):
        materials_json = Path("library/materials/2026-11-20/analysis.json")
        if not materials_json.is_file():
            self.skipTest("2026-11-20 batch not present")
        tl_xsy = plan_timeline(get_template("xusiying-vlog"), materials_json, seed=1120, mode="chronological")
        tl_lm = plan_timeline(get_template("laoma-vlog"), materials_json, seed=2026, mode="chronological")
        self.assertTrue(tl_xsy.get("keep_source_audio"))
        self.assertTrue(tl_lm.get("keep_source_audio"))
        # Validate against timeline schema
        valid1, err1 = validate_data(tl_xsy, "timeline")
        valid2, err2 = validate_data(tl_lm, "timeline")
        self.assertTrue(valid1, f"xusiying chronological timeline invalid: {err1}")
        self.assertTrue(valid2, f"laoma chronological timeline invalid: {err2}")
        # Verify body clips follow chronological order
        body_srcs = [Path(c["src"]).name for c in tl_lm["tracks"]["video"] if c.get("role") == "body"]
        self.assertEqual(body_srcs, sorted(body_srcs))

    def test_jianying_export_uses_real_source_duration(self):
        materials_json = Path("library/materials/2026-11-20/analysis.json")
        if not materials_json.is_file():
            self.skipTest("2026-11-20 batch not present")
        tl = plan_timeline(get_template("xusiying-vlog"), materials_json, target_duration=20.0, seed=7, mode="chronological")
        first_src = tl["tracks"]["video"][0]["src"]
        tl["tracks"]["video_overlays"] = [
            {"src": first_src, "start": 0.5, "duration": 2.0, "in": 0.0, "out": 2.0, "keep_audio": False},
            {"src": first_src, "start": 1.0, "duration": 1.5, "in": 0.2, "out": 1.7, "keep_audio": False},
        ]
        tl["tracks"]["captions"] = [
            {"start": 0.2, "end": 1.4, "text": "测试普通字幕"},
            {"start": 1.4, "end": 2.2, "text": "童声高亮", "style": "child_hi"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            draft_dir = export_to_jianying_draft(tl, draft_name="UnitTestDraft", output_dir=tmp)
            for req in ("draft_info.json", "draft_content.json", "draft_meta_info.json", "draft_cover.jpg", "draft_virtual_store.json"):
                fp = draft_dir / req
                self.assertTrue(fp.is_file(), f"Missing {req}")
                self.assertGreater(fp.stat().st_size, 0, f"Empty {req}")

            info = json.loads((draft_dir / "draft_info.json").read_text(encoding="utf-8"))
            meta = json.loads((draft_dir / "draft_meta_info.json").read_text(encoding="utf-8"))
            self.assertEqual(info["version"], 360000)
            self.assertGreater(info["duration"], 0)
            self.assertGreater(len(info["materials"]["videos"]), 0)
            self.assertEqual(len(info["materials"]["texts"]), 2)
            self.assertGreater(meta["tm_duration"], 0)
            self.assertGreater(meta["draft_timeline_materials_size_"], 0)
            self.assertGreater(len(meta["draft_materials"][0]["value"]), 0)
            res_local = (draft_dir / "Resources" / "local").resolve()
            for v in info["materials"]["videos"]:
                self.assertEqual(v["width"], 1080)
                self.assertEqual(v["height"], 1920)
                self.assertGreater(v["duration"], 0)
                vp = Path(v["path"]).resolve()
                self.assertEqual(vp.parent, res_local)
                self.assertTrue(vp.is_file())
            for tr in info["tracks"]:
                self.assertEqual(tr["attribute"], 0)
                prev_end = 0
                for seg in tr["segments"]:
                    if tr["type"] == "video":
                        self.assertGreater(len(seg.get("extra_material_refs", [])), 0)
                    st = seg["target_timerange"]["start"]
                    du = seg["target_timerange"]["duration"]
                    self.assertGreaterEqual(st, prev_end)
                    prev_end = st + du

    def test_script_planner_generates_valid_differentiated_timelines(self):
        script_path = Path("output/2026-11-20_story/story_script.json")
        if not script_path.is_file():
            self.skipTest("story_script.json not present")
        tl_xsy = build_timeline_from_script(script_path, get_template("xusiying-vlog"), seed=1120)
        tl_lm = build_timeline_from_script(script_path, get_template("laoma-vlog"), seed=2026)
        valid1, err1 = validate_data(tl_xsy, "timeline")
        valid2, err2 = validate_data(tl_lm, "timeline")
        self.assertTrue(valid1, f"xusiying script timeline invalid: {err1}")
        self.assertTrue(valid2, f"laoma script timeline invalid: {err2}")
        self.assertLess(tl_xsy["duration"], tl_lm["duration"])

    def test_script_planner_speed_rotate_mosaic_and_caption_scaling(self):
        mat_dir = Path("library/materials/2026-11-20")
        if not (mat_dir / "IMG_0015.MOV").is_file() or not (mat_dir / "IMG_0024.MOV").is_file():
            self.skipTest("2026-11-20 batch not present")
        script = {
            "title": "Test eSIM Features",
            "material_dir": str(mat_dir),
            "beats": [
                {
                    "chapter": "Test",
                    "role": "body",
                    "src": "IMG_0015.MOV",
                    "in": 0.0,
                    "out": 9.0,
                    "speed": 3.0,
                    "dialogue": True,
                    "transition": "cut",
                },
                {
                    "chapter": "Test",
                    "role": "body",
                    "src": "IMG_0024.MOV",
                    "in": 0.2,
                    "out": 3.2,
                    "speed": 1.5,
                    "dialogue": False,
                    "keep_audio": False,
                    "rotate_180": True,
                    "mosaic": [{"x": 220, "y": 1140, "w": 400, "h": 180, "start_s": 1.3, "end_s": 3.0}],
                    "zoom": 1.12,
                    "zoom_start": 1.00,
                    "zoom_end": 1.45,
                    "zoom_ramp_s": 0.15,
                    "crop_x": 0.46,
                    "crop_y": 0.30,
                    "audio_gain_db": 8.0,
                    "transition": "cut",
                },
            ],
        }
        tl = build_timeline_from_script(script, get_template("laoma-vlog"), seed=42)
        valid, errs = validate_data(tl, "timeline")
        self.assertTrue(valid, f"Timeline invalid: {errs}")
        v0, v1 = tl["tracks"]["video"]
        self.assertAlmostEqual(v0["speed"], 3.0)
        self.assertAlmostEqual(v0["duration"], 3.0)
        self.assertEqual(v1["transition_in"]["type"], "cut")
        self.assertEqual(v1["transition_in"]["duration_ms"], 0)
        self.assertTrue(v1["rotate_180"])
        self.assertFalse(v1["keep_audio"])
        self.assertEqual(len(v1["mosaic"]), 1)
        self.assertAlmostEqual(v1["zoom"], 1.12)
        self.assertAlmostEqual(v1["zoom_start"], 1.00)
        self.assertAlmostEqual(v1["zoom_end"], 1.45)
        self.assertAlmostEqual(v1["zoom_ramp_s"], 0.15)
        self.assertAlmostEqual(v1["crop_x"], 0.46)
        self.assertAlmostEqual(v1["crop_y"], 0.30)
        self.assertAlmostEqual(v1["audio_gain_db"], 8.0)
        # Verify scaled caption timestamps for 3.0x speed
        for cap in tl["tracks"]["captions"]:
            self.assertLessEqual(cap["end"], 3.05)

    def test_renderer_atempo_chain_and_mosaic_segment(self):
        c_fast = _build_atempo_chain(3.0)
        self.assertEqual(c_fast, ["atempo=2.0", "atempo=1.5000"])
        c_slow = _build_atempo_chain(0.4)
        self.assertEqual(c_slow, ["atempo=0.5", "atempo=0.8000"])

        src_24 = Path("library/materials/2026-11-20/IMG_0024.MOV")
        if not src_24.is_file():
            self.skipTest("IMG_0024.MOV not present")
        script = {
            "title": "",
            "material_dir": str(src_24.parent),
            "beats": [
                {
                    "role": "body",
                    "src": "IMG_0024.MOV",
                    "in": 0.2,
                    "out": 3.2,
                    "speed": 2.5,
                    "dialogue": False,
                    "keep_audio": False,
                    "rotate_180": True,
                    "mosaic": [{"x": 220, "y": 1140, "w": 400, "h": 180, "start_s": 1.3, "end_s": 3.0}],
                    "zoom_start": 1.00,
                    "zoom_end": 1.45,
                    "zoom_ramp_s": 0.15,
                    "crop_x": 0.46,
                    "crop_y": 0.30,
                }
            ],
        }
        tl = build_timeline_from_script(script, get_template("laoma-vlog"), seed=1, include_captions=False)
        tl["color_profile"] = "c5_clean_beauty"
        tl["tracks"]["overlays"] = []
        with tempfile.TemporaryDirectory() as tmp:
            out_mp4 = Path(tmp) / "mosaic_preview.mp4"
            res = render_timeline(tl, out_mp4, preview=True)
            self.assertTrue(out_mp4.is_file())
            self.assertGreater(res["duration"], 0.8)
            self.assertEqual(res["width"], 540)
            self.assertEqual(res["height"], 960)

    def test_bgm_envelope_expr_and_clean_mix(self):
        import subprocess
        clips = [
            {"role": "hook", "start": 0.0, "keep_audio": False},
            {"role": "body", "start": 1.0, "keep_audio": True},
            {"role": "body", "start": 2.2, "keep_audio": True},
            {"role": "body", "start": 4.0, "keep_audio": False},
            {"role": "body", "start": 6.0, "keep_audio": True},
        ]
        durs = [1.0, 1.0, 1.0, 2.0, 1.0]
        shifts = [0.0, 0.0, 0.2, 0.4, 0.4]
        ivs = _merge_voice_intervals(clips, durs, shifts, gap_merge_s=0.6)
        self.assertEqual(len(ivs), 2)
        self.assertAlmostEqual(ivs[0][0], 1.0)
        self.assertAlmostEqual(ivs[0][1], 3.0)
        self.assertAlmostEqual(ivs[1][0], 5.6)
        expr = _build_bgm_envelope_expr(ivs, broll_db=-9.5, speech_db=-23.0, ramp_s=0.45)
        self.assertIn("clip(", expr)
        # Verify FFmpeg parses and evaluates the expression cleanly on real audio
        with tempfile.TemporaryDirectory() as tmp:
            out_wav = Path(tmp) / "env_test.wav"
            res = subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-t", "3.0", "-i", "sine=frequency=440:sample_rate=48000",
                "-af", f"volume='{expr}':eval=frame",
                str(out_wav),
            ], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"FFmpeg volume envelope failed: {res.stderr}")
            self.assertTrue(out_wav.is_file())

    def test_color_profiles_and_funasr_timestamp_splitting(self):
        from vlogcraft.edit.render.ffmpeg_renderer import generate_ass_subtitles
        self.assertIn("vlog_warm", COLOR_PROFILES)
        self.assertIn("appetite_pop", COLOR_PROFILES)
        self.assertIn("black_gold", COLOR_PROFILES)
        self.assertIn("fuji_film", COLOR_PROFILES)
        self.assertIn("c4_vivid", COLOR_PROFILES)
        self.assertIn("c5_clean_beauty", COLOR_PROFILES)

        with tempfile.TemporaryDirectory() as tmp:
            ass_s4 = Path(tmp) / "s4.ass"
            generate_ass_subtitles(
                [
                    {"start": 0.5, "end": 1.5, "text": "测试圆体字幕"},
                    {"start": 1.6, "end": 2.4, "text": "孩子开口高亮", "style": "child_hi"},
                ],
                ass_s4,
                style_preset="s4_variety",
            )
            ass_txt = ass_s4.read_text(encoding="utf-8")
            self.assertIn("Yuanti SC", ass_txt)
            self.assertIn(",440,1", ass_txt)
            self.assertIn("Style: ChildHi", ass_txt)
            self.assertIn(",ChildHi,,0,0,0,,孩子开口高亮", ass_txt)

        # Verify long silent gap is NOT smeared into subtitle duration and max_chars <= 12
        text = "菜品清单，今天就是这个菜单，eSIM激活完成。"
        # 17 spoken units (13 CJK + 1 ASCII word "eSIM" + 4 CJK) -> 18 units
        ts = [
            [3000, 3200], [3200, 3400], [3400, 3600], [3600, 3800],  # 菜品清单 (3.0-3.8s)
            [5100, 5300], [5300, 5500], [5500, 5700], [5700, 5900],  # 今天就是 (5.1-5.9s)
            [5900, 6100], [6100, 6300], [6300, 6500], [6500, 6800],  # 这个菜单 (5.9-6.8s)
            [8000, 8400],                                            # eSIM
            [8400, 8600], [8600, 8800], [8800, 9000], [9000, 9200],  # 激活完成
        ]
        cues = split_timestamped_text(text, ts, speed=1.0, max_chars=12)
        self.assertEqual(len(cues), 3)
        self.assertEqual(cues[0]["text"], "菜品清单")
        self.assertAlmostEqual(cues[0]["start"], 3.0)
        self.assertAlmostEqual(cues[0]["end"], 3.8)
        self.assertEqual(cues[1]["text"], "今天就是这个菜单")
        self.assertAlmostEqual(cues[1]["start"], 5.1)
        self.assertAlmostEqual(cues[1]["end"], 6.8)
        self.assertEqual(cues[2]["text"], "eSIM激活完成")
        for c in cues:
            self.assertLessEqual(len(c["text"]), 12)

    def test_xfade_stitch_no_video_truncation_with_cut_and_audio(self):
        from vlogcraft.collect.probe import probe_file
        from vlogcraft.edit.render.ffmpeg_renderer import render_timeline

        with tempfile.TemporaryDirectory() as tmp:
            tp = Path(tmp)
            durs = [1.13, 1.13, 1.13, 7.40, 13.77, 3.00]
            trans_in = ["cut", "cut", "cut", "fadewhite", "cut", "cut"]
            vclips = []
            cur_st = 0.0
            for i, d in enumerate(durs):
                p = tp / f"seg_{i}.mp4"
                subprocess.run([
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"color=c=navy:s=270x480:d={d}:r=30",
                    "-f", "lavfi", "-i", f"sine=frequency={300 + i * 90}:duration={d}:sample_rate=48000",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-ar", "48000", "-ac", "2", "-shortest", str(p),
                ], check=True)
                vclips.append({
                    "id": f"v_{i}",
                    "src": str(p),
                    "start": round(cur_st, 2),
                    "duration": d,
                    "in": 0.0,
                    "out": d,
                    "speed": 1.0,
                    "keep_audio": True,
                    "transition_in": {"type": trans_in[i], "duration_ms": 450 if trans_in[i] == "fadewhite" else 0},
                    "motion": {"type": "static"},
                })
                cur_st += d

            tl = {
                "template": "laoma",
                "seed": 1,
                "mode": "scripted",
                "title": "",
                "keep_source_audio": True,
                "denoise_audio": False,
                "color_profile": "c4_vivid",
                "canvas": {"width": 540, "height": 960, "fps": 30.0},
                "duration": round(cur_st, 2),
                "tracks": {"video": vclips, "audio": [], "overlays": [], "captions": []},
            }
            out_mp4 = tp / "stitched.mp4"
            res = render_timeline(tl, out_mp4, preview=True)
            pr = probe_file(out_mp4)
            self.assertAlmostEqual(pr["video_duration"], 26.87, delta=0.35)
            self.assertAlmostEqual(pr["audio_duration"], 26.87, delta=0.35)
            self.assertLess(abs(pr["video_duration"] - pr["audio_duration"]), 0.15)
            self.assertEqual(len(res["clip_starts"]), 6)

    def test_high_gain_child_audio_denoise_renders_cleanly(self):
        from vlogcraft.collect.probe import probe_file
        from vlogcraft.edit.render.ffmpeg_renderer import render_timeline

        with tempfile.TemporaryDirectory() as tmp:
            tp = Path(tmp)
            seg = tp / "quiet_child.mp4"
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=black:s=270x480:d=1.2:r=30",
                "-f", "lavfi", "-i", "sine=frequency=600:duration=1.2:sample_rate=48000",
                "-af", "volume=-24dB",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ar", "48000", "-ac", "2", "-shortest", str(seg),
            ], check=True)
            tl = {
                "template": "laoma",
                "seed": 1,
                "mode": "scripted",
                "title": "",
                "keep_source_audio": True,
                "denoise_audio": True,
                "color_profile": "c5_clean_beauty",
                "canvas": {"width": 540, "height": 960, "fps": 30.0},
                "duration": 1.2,
                "tracks": {
                    "video": [{
                        "id": "v_0",
                        "src": str(seg),
                        "start": 0.0,
                        "duration": 1.2,
                        "in": 0.0,
                        "out": 1.2,
                        "speed": 0.85,
                        "keep_audio": True,
                        "audio_gain_db": 16.0,
                        "transition_in": {"type": "cut", "duration_ms": 0},
                        "motion": {"type": "static"},
                    }],
                    "audio": [],
                    "overlays": [],
                    "captions": [],
                },
            }
            out_mp4 = tp / "child_boost.mp4"
            res = render_timeline(tl, out_mp4, preview=True)
            pr = probe_file(out_mp4)
            self.assertAlmostEqual(res["duration"], pr["audio_duration"], delta=0.15)
            self.assertGreater(pr["audio_duration"], 1.25)

if __name__ == "__main__":
    unittest.main()
