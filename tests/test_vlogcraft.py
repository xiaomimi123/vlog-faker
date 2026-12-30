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
        if not materials_json.is_file():
            self.skipTest("batch_demo batch not present")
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
        with tempfile.TemporaryDirectory() as tmp:
            draft_dir = export_to_jianying_draft(tl, draft_name="UnitTestDraft", output_dir=tmp)
            content = json.loads((draft_dir / "draft_content.json").read_text(encoding="utf-8"))
            self.assertGreater(len(content["materials"]["videos"]), 0)
            for v in content["materials"]["videos"]:
                self.assertEqual(v["width"], 1080)
                self.assertEqual(v["height"], 1920)
                self.assertGreater(v["duration"], 0)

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
                }
            ],
        }
        tl = build_timeline_from_script(script, get_template("laoma-vlog"), seed=1, include_captions=False)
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

        with tempfile.TemporaryDirectory() as tmp:
            ass_s4 = Path(tmp) / "s4.ass"
            generate_ass_subtitles(
                [
                    {"start": 0.5, "end": 1.5, "text": "测试圆体字幕"},
                    {"start": 1.5, "end": 2.3, "text": "童声高亮", "style": "child_hi"},
                ],
                ass_s4,
                style_preset="s4_variety",
            )
            ass_txt = ass_s4.read_text(encoding="utf-8")
            self.assertIn("Yuanti SC", ass_txt)
            self.assertIn(",440,1", ass_txt)
            self.assertIn("Style: ChildHi,", ass_txt)
            self.assertIn(",ChildHi,,0,0,0,,童声高亮", ass_txt)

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

    def test_beauty_profile_and_lossless_zoom(self):
        """Ensure c4_beauty color profile and source-resolution zoom/focus render cleanly."""
        from vlogcraft.collect.probe import probe_file
        from vlogcraft.edit.render.ffmpeg_renderer import COLOR_PROFILES, render_timeline

        self.assertIn("c4_beauty", COLOR_PROFILES)
        self.assertIn("bilateral=", COLOR_PROFILES["c4_beauty"])
        self.assertIn("brightness=0.0", COLOR_PROFILES["c4_beauty"])

        with tempfile.TemporaryDirectory() as tmp:
            tp = Path(tmp)
            seg_files = []
            for i in range(2):
                p = tp / f"hd_{i}.mp4"
                subprocess.run([
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"testsrc2=size=720x1280:rate=30:duration=1.5",
                    "-f", "lavfi", "-i", f"sine=frequency={440 + i * 110}:duration=1.5:sample_rate=48000",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-ar", "48000", "-ac", "2", "-shortest", str(p),
                ], check=True)
                seg_files.append(p)

            tl = {
                "template": "laoma",
                "seed": 1,
                "mode": "scripted",
                "title": "",
                "keep_source_audio": True,
                "denoise_audio": False,
                "color_profile": "c4_beauty",
                "canvas": {"width": 540, "height": 960, "fps": 30.0},
                "duration": 3.0,
                "tracks": {
                    "video": [
                        {
                            "id": "z0", "src": str(seg_files[0]), "start": 0.0, "duration": 1.5,
                            "in": 0.0, "out": 1.5, "speed": 1.0, "keep_audio": True,
                            "zoom": 1.25, "focus_x": 0.5, "focus_y": 0.4,
                            "transition_in": {"type": "cut", "duration_ms": 0},
                            "motion": {"type": "static"},
                        },
                        {
                            "id": "z1", "src": str(seg_files[1]), "start": 1.5, "duration": 1.5,
                            "in": 0.0, "out": 1.5, "speed": 1.0, "keep_audio": True,
                            "transition_in": {"type": "cut", "duration_ms": 0},
                            "motion": {"type": "static"},
                        },
                    ],
                    "audio": [], "overlays": [], "captions": [],
                },
            }
            out_mp4 = tp / "beauty_zoom.mp4"
            res = render_timeline(tl, out_mp4, preview=True)
            pr = probe_file(out_mp4)
            self.assertEqual(pr["width"], 540)
            self.assertEqual(pr["height"], 960)
            self.assertLess(abs(pr["video_duration"] - pr["audio_duration"]), 0.15)
            self.assertEqual(len(res["clip_starts"]), 2)

    def test_probe_10bit_sdr_not_hdr(self):
        """Ensure 10-bit BT.709 SDR footage (yuv420p10le) is not misclassified as HDR."""
        from vlogcraft.collect.probe import probe_file

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sdr_10bit_bt709.mp4"
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=gray:s=160x160:d=0.5:r=30",
                "-vf", "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709",
                "-c:v", "libx264", "-pix_fmt", "yuv420p10le",
                str(p),
            ], check=True)
            meta = probe_file(p)
            self.assertEqual(meta["pix_fmt"], "yuv420p10le")
            self.assertEqual(meta["color_transfer"], "bt709")
            self.assertFalse(meta["is_hdr"])

    def test_jianying_export_macos_schema_and_deoverlap(self):
        """Ensure exported JianYing draft matches macOS 10.2.0 schema, de-overlaps segments, inlines media, and updates root_meta_info."""
        with tempfile.TemporaryDirectory() as tmp:
            tp = Path(tmp)
            vid_path = tp / "clip.mp4"
            aud_path = tp / "bgm.wav"
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=blue:s=360x640:d=3.0:r=30",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=3.0",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ar", "48000", "-ac", "2", "-shortest", str(vid_path),
            ], check=True)
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "sine=frequency=220:duration=5.0",
                "-ar", "48000", "-ac", "2", str(aud_path),
            ], check=True)

            draft_root = tp / "com.lveditor.draft"
            draft_root.mkdir()
            existing_root_meta = {
                "all_draft_store": [
                    {
                        "draft_name": "3月31日",
                        "draft_id": "KEEP-ME-UUID",
                        "draft_fold_path": str(draft_root / "3月31日"),
                        "draft_json_file": str(draft_root / "3月31日/draft_info.json"),
                        "tm_duration": 13700000,
                    }
                ],
                "draft_ids": 1,
                "root_path": str(draft_root),
            }
            (draft_root / "root_meta_info.json").write_text(json.dumps(existing_root_meta), encoding="utf-8")

            tl = {
                "canvas": {"width": 1080, "height": 1920, "fps": 30.0},
                "duration": 2.4,
                "tracks": {
                    "video": [
                        {
                            "src": str(vid_path), "start": 0.0, "duration": 1.2,
                            "in": 0.0, "out": 1.2, "speed": 1.0, "keep_audio": True,
                        },
                        {
                            "src": str(vid_path), "start": 1.0, "duration": 1.4,
                            "in": 0.5, "out": 2.6, "speed": 1.5, "keep_audio": False, "rotate_180": True,
                        },
                    ],
                    "audio": [
                        {
                            "src": str(aud_path), "start": 0.0, "in": 0.0, "out": 2.4,
                            "role": "bgm", "gain_db": -12.0,
                        }
                    ],
                    "captions": [
                        {"start": 0.1, "end": 1.1, "text": "第一句"},
                        {"start": 0.9, "end": 2.0, "text": "第二句"},
                    ],
                    "overlays": [{"type": "title_card", "start": 0.0, "end": 1.5, "text": "测试标题"}],
                },
            }

            draft_dir = export_to_jianying_draft(
                tl,
                draft_name="MacTestDraft",
                output_dir=draft_root,
                inline_materials=True,
            )

            for fname in (
                "draft_info.json",
                "draft_info.json.bak",
                "draft_content.json",
                "draft_meta_info.json",
                "draft_cover.jpg",
                "draft_settings",
                "draft_virtual_store.json",
                "draft_agency_config.json",
                "key_value.json",
                "timeline_layout.json",
            ):
                self.assertTrue((draft_dir / fname).is_file(), f"Missing {fname}")

            self.assertGreater((draft_dir / "draft_cover.jpg").stat().st_size, 1000)
            info_text = (draft_dir / "draft_info.json").read_text(encoding="utf-8")
            self.assertEqual(info_text, (draft_dir / "draft_content.json").read_text(encoding="utf-8"))
            self.assertEqual(info_text, (draft_dir / "draft_info.json.bak").read_text(encoding="utf-8"))

            info = json.loads(info_text)
            self.assertEqual(info["version"], 360000)
            self.assertEqual(info["new_version"], "75.0.0")
            self.assertGreater(info["duration"], 0)
            for req_key in ("speeds", "canvases", "sound_channel_mappings", "vocal_separations", "material_animations", "placeholder_infos", "beats"):
                self.assertIn(req_key, info["materials"])

            # Verify all extra_material_refs resolve and tracks have attribute=0 & no overlaps
            all_mat_ids = {
                item["id"]
                for items in info["materials"].values()
                if isinstance(items, list)
                for item in items
                if isinstance(item, dict) and "id" in item
            }
            for tr in info["tracks"]:
                self.assertEqual(tr["attribute"], 0)
                segs = tr["segments"]
                for i in range(len(segs) - 1):
                    end_i = segs[i]["target_timerange"]["start"] + segs[i]["target_timerange"]["duration"]
                    self.assertLessEqual(end_i, segs[i + 1]["target_timerange"]["start"])
                for seg in segs:
                    for ref in seg["extra_material_refs"]:
                        self.assertIn(ref, all_mat_ids)

            # Verify speed/source alignment and inline media under Resources/media
            vsegs = [t for t in info["tracks"] if t["type"] == "video"][0]["segments"]
            self.assertEqual(vsegs[1]["clip"]["rotation"], 180.0)
            expected_src_dur = int(round(vsegs[1]["target_timerange"]["duration"] * vsegs[1]["speed"]))
            self.assertLessEqual(abs(vsegs[1]["source_timerange"]["duration"] - expected_src_dur), 2)

            for vm in info["materials"]["videos"]:
                self.assertTrue(vm["local_material_id"])
                self.assertIn("Resources/media", vm["path"])
                self.assertTrue(Path(vm["path"]).is_file())

            meta = json.loads((draft_dir / "draft_meta_info.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["draft_root_path"], str(draft_root.resolve()))
            self.assertEqual(meta["draft_fold_path"], str(draft_dir.resolve()))
            self.assertGreater(meta["tm_duration"], 0)
            self.assertGreater(meta["draft_timeline_materials_size_"], 0)
            self.assertGreaterEqual(len(meta["draft_materials"][0]["value"]), 2)

            rm = json.loads((draft_root / "root_meta_info.json").read_text(encoding="utf-8"))
            names = [item["draft_name"] for item in rm["all_draft_store"]]
            self.assertIn("3月31日", names)
            self.assertIn("MacTestDraft", names)
            mac_entry = [item for item in rm["all_draft_store"] if item["draft_name"] == "MacTestDraft"][0]
            self.assertGreater(mac_entry["tm_duration"], 0)
            self.assertGreater(mac_entry["draft_timeline_materials_size"], 0)
            self.assertTrue(mac_entry["draft_json_file"].endswith("draft_info.json"))

    def test_c5_clean_beauty_and_script_passthrough(self):
        """Ensure c5_clean_beauty, dynamic zoom, focus, and audio_gain_db passthrough work end-to-end."""
        from vlogcraft.collect.probe import probe_file
        from vlogcraft.edit.render.ffmpeg_renderer import COLOR_PROFILES, render_timeline

        self.assertIn("c5_clean_beauty", COLOR_PROFILES)
        with tempfile.TemporaryDirectory() as tmp:
            tp = Path(tmp)
            clip_p = tp / "talk.mp4"
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "testsrc2=size=540x960:rate=30:duration=2.0",
                "-f", "lavfi", "-i", "sine=frequency=520:duration=2.0:sample_rate=48000",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ar", "48000", "-ac", "2", "-shortest", str(clip_p),
            ], check=True)
            script = {
                "title": "",
                "material_dir": str(tp),
                "beats": [
                    {
                        "role": "body",
                        "src": "talk.mp4",
                        "in": 0.0,
                        "out": 1.8,
                        "speed": 1.0,
                        "dialogue": False,
                        "keep_audio": True,
                        "zoom": 1.12,
                        "zoom_start": 1.00,
                        "zoom_end": 1.45,
                        "zoom_ramp_s": 0.15,
                        "crop_x": 0.46,
                        "crop_y": 0.30,
                        "focus_x": 0.48,
                        "focus_y": 0.35,
                        "audio_gain_db": 8.0,
                        "transition": "cut",
                    }
                ],
            }
            tl = build_timeline_from_script(script, get_template("laoma-vlog"), seed=7, include_captions=False)
            v0 = tl["tracks"]["video"][0]
            self.assertAlmostEqual(v0["zoom"], 1.12)
            self.assertAlmostEqual(v0["zoom_start"], 1.00)
            self.assertAlmostEqual(v0["zoom_end"], 1.45)
            self.assertAlmostEqual(v0["zoom_ramp_s"], 0.15)
            self.assertAlmostEqual(v0["crop_x"], 0.46)
            self.assertAlmostEqual(v0["crop_y"], 0.30)
            self.assertAlmostEqual(v0["focus_x"], 0.48)
            self.assertAlmostEqual(v0["focus_y"], 0.35)
            self.assertAlmostEqual(v0["audio_gain_db"], 8.0)

            tl["color_profile"] = "c5_clean_beauty"
            tl["tracks"]["overlays"] = []
            out_mp4 = tp / "c5_dyn.mp4"
            res = render_timeline(tl, out_mp4, preview=True)
            pr = probe_file(out_mp4)
            self.assertEqual(pr["width"], 540)
            self.assertEqual(pr["height"], 960)
            self.assertGreater(res["duration"], 1.5)

    def test_hw_accel_and_preview_filter_stripping(self):
        from vlogcraft.edit.render.hw_accel import (
            detect_hw_accel,
            optimal_workers,
            strip_slow_filters_for_preview,
            video_encoder_args,
        )
        hw = detect_hw_accel()
        self.assertIn("cpu_count", hw)
        self.assertIn("h264_videotoolbox", hw)
        for m in ("preview", "intermediate", "master", "alpha_overlay"):
            args = video_encoder_args(m, fps=30.0)
            self.assertIn("-c:v", args)
        nw, th = optimal_workers("clips")
        self.assertGreaterEqual(nw, 2)
        self.assertGreaterEqual(th, 1)
        cleaned = strip_slow_filters_for_preview("bilateral=sigmaS=3.5:sigmaR=0.045:planes=1,eq=contrast=1.1")
        self.assertNotIn("bilateral", cleaned)
        self.assertEqual(cleaned, "eq=contrast=1.1")

    def test_probe_cache_hit_and_mtime_invalidation(self):
        import os
        import time
        from vlogcraft.collect.probe import probe_file

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "c.mp4"
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=blue:s=128x128:d=1.0:r=30",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(p),
            ], check=True)
            m1 = probe_file(p)
            m2 = probe_file(p)
            self.assertEqual(m1["width"], 128)
            self.assertEqual(m1["duration"], m2["duration"])
            # Touch mtime -> invalidates cache entry and re-probes cleanly
            os.utime(p, (time.time() + 5, time.time() + 5))
            m3 = probe_file(p)
            self.assertEqual(m3["width"], 128)

    def test_funasr_resolve_local_model_dir(self):
        from vlogcraft.edit.analyze.funasr_engine import _resolve_local_model_dir
        res = _resolve_local_model_dir("paraformer-zh")
        self.assertTrue(isinstance(res, str) and len(res) > 0)
        # If local modelscope snapshot exists, should resolve to an actual directory path
        if Path(res).is_dir():
            self.assertTrue((Path(res) / "model.pt").is_file() or (Path(res) / "model.onnx").is_file())

    def test_chunk_compositor_cache_hit_and_partial_rebuild(self):
        from vlogcraft.collect.probe import probe_file
        from vlogcraft.edit.render.chunk_compositor import composite_chunked_turbo

        with tempfile.TemporaryDirectory() as tmp:
            tp = Path(tmp)
            base_mp4 = tp / "base_12s.mp4"
            ov1 = tp / "ov1.mov"
            ov2 = tp / "ov2.mov"
            aud = tp / "aud.m4a"
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=navy:s=360x640:d=12.0:r=30",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(base_mp4),
            ], check=True)
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=12.0:sample_rate=48000",
                "-c:a", "aac", "-ar", "48000", "-ac", "2", str(aud),
            ], check=True)
            for col, p in [("red@0.8", ov1), ("yellow@0.8", ov2)]:
                subprocess.run([
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"color=c={col}:s=120x60:d=2.0:r=30",
                    "-c:v", "qtrle", "-pix_fmt", "argb", str(p),
                ], check=True)

            ovs = [
                {"path": ov1, "start_s": 1.0, "dur": 2.0, "x": 20, "y": 20, "sig": "ov1_a"},
                {"path": ov2, "start_s": 7.0, "dur": 2.0, "x": 40, "y": 40, "sig": "ov2_a"},
            ]
            out_mp4 = tp / "out.mp4"
            cache_d = tp / "cache"
            r1 = composite_chunked_turbo(
                base_video=base_mp4, base_dur=12.0, output_mp4=out_mp4, cache_dir=cache_d,
                fps=30, overlays=ovs, mixed_audio_path=aud, mode="preview", chunk_dur_s=6.0,
                target_w=360, target_h=640,
            )
            self.assertEqual(r1["chunks_total"], 2)
            self.assertEqual(r1["chunks_rendered"], 2)
            pr = probe_file(out_mp4)
            self.assertAlmostEqual(pr["video_duration"], 12.0, delta=0.15)

            # 2nd run identical -> full cache hit (0 chunks rendered)
            r2 = composite_chunked_turbo(
                base_video=base_mp4, base_dur=12.0, output_mp4=out_mp4, cache_dir=cache_d,
                fps=30, overlays=ovs, mixed_audio_path=aud, mode="preview", chunk_dur_s=6.0,
                target_w=360, target_h=640,
            )
            self.assertEqual(r2["chunks_rendered"], 0)
            self.assertEqual(r2["chunks_cached"], 2)

            # Mutate ONLY ov2 (chunk 1) -> only 1 chunk rebuilt!
            ovs_mod = [ovs[0], {**ovs[1], "sig": "ov2_b"}]
            r3 = composite_chunked_turbo(
                base_video=base_mp4, base_dur=12.0, output_mp4=out_mp4, cache_dir=cache_d,
                fps=30, overlays=ovs_mod, mixed_audio_path=aud, mode="preview", chunk_dur_s=6.0,
                target_w=360, target_h=640,
            )
            self.assertEqual(r3["chunks_rendered"], 1)
            self.assertEqual(r3["chunks_cached"], 1)

    def test_deliverables_timeline_and_download_header(self):
        import threading
        import urllib.request
        from vlogcraft.ui.server import VlogCraftHandler, VlogCraftThreadingServer
        from vlogcraft.ui.studio_service import list_deliverables

        data = list_deliverables(Path("."))
        self.assertIn("summary", data)
        self.assertIn("items", data)
        self.assertIn("groups", data)
        dates = [g["date"] for g in data["groups"]]
        self.assertEqual(dates, sorted(dates, reverse=True))
        # Ensure duplicate copies inside 2026-12-03 & 2026-12-10 are deduplicated
        names = [it["filename"] for it in data["items"]]
        self.assertNotIn(" v2.mp4", names)
        self.assertNotIn(" 7分30秒.mp4", names)
        if not data["items"]:
            return

        srv = VlogCraftThreadingServer(("127.0.0.1", 0), VlogCraftHandler)
        srv.workspace_root = Path(".").resolve()
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/deliverables", timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                payload = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(payload["summary"]["finals_count"], data["summary"]["finals_count"])

            sample_rel = data["items"][0]["rel_path"]
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/media?path={urllib.request.quote(sample_rel)}&download=1",
                headers={"Range": "bytes=0-15"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                self.assertEqual(resp.status, 206)
                cd = resp.headers.get("Content-Disposition", "")
                self.assertIn("attachment;", cd)
                self.assertEqual(len(resp.read()), 16)
        finally:
            srv.shutdown()
            srv.server_close()

if __name__ == "__main__":
    unittest.main()
