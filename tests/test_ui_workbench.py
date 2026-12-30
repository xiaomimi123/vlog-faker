import base64
import io
import json
import re
import shutil
import subprocess
import tempfile
import unittest
import urllib.parse
from pathlib import Path

from vlogcraft.collect.probe import probe_file
from vlogcraft.edit.render.overlay_composer import build_overlay_schedule
from vlogcraft.ui.server import VlogCraftHandler
from vlogcraft.ui.studio_service import (
    TaskContext,
    TaskManager,
    _parse_trim_from_advice,
    _snap_trim_to_speech_bounds,
    create_project,
    generate_story_outline_for_project,
    get_motion_presets,
    get_or_create_clip_thumb,
    get_or_create_grid_frame,
    get_project_timeline_map,
    get_workspace_overview,
    load_project_bundle,
    run_full_produce_task,
    run_mux_final_task,
    run_render_base_task,
    run_sample_chapter_task,
    safe_resolve,
    save_audio_config,
    save_captions,
    save_cover_png,
    save_project_script,
    save_qa_state,
    save_story_outline,
    save_visual_config,
    select_project_storyline,
    split_storyline_to_project,
)

TINY_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


class _DummyServer:
    def __init__(self, workspace_root: Path):
        self.workspace_root = workspace_root


class _DummyRequest:
    def __init__(self, raw_http: bytes):
        self._rfile = io.BytesIO(raw_http)
        self._wfile = io.BytesIO()

    def makefile(self, mode: str, *args, **kwargs):
        return self._rfile if "r" in mode else self._wfile

    def sendall(self, data: bytes):
        self._wfile.write(data)


def _invoke_handler(
    workspace_root: Path,
    method: str,
    target: str,
    body: dict | bytes | None = None,
    headers: dict | None = None,
):
    payload = b""
    hdr_lines = [f"{method} {target} HTTP/1.1", "Host: localhost"]
    if isinstance(body, (bytes, bytearray)):
        payload = bytes(body)
        hdr_lines.append("Content-Type: application/octet-stream")
        hdr_lines.append(f"Content-Length: {len(payload)}")
    elif body is not None:
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        hdr_lines.append("Content-Type: application/json")
        hdr_lines.append(f"Content-Length: {len(payload)}")
    for k, v in (headers or {}).items():
        hdr_lines.append(f"{k}: {v}")
    raw = ("\r\n".join(hdr_lines) + "\r\n\r\n").encode("utf-8") + payload
    req = _DummyRequest(raw)
    VlogCraftHandler(req, ("127.0.0.1", 12345), _DummyServer(workspace_root))
    resp_raw = req._wfile.getvalue()
    head_bytes, _, resp_body = resp_raw.partition(b"\r\n\r\n")
    head_text = head_bytes.decode("utf-8", errors="ignore")
    status_line = head_text.splitlines()[0]
    status_code = int(status_line.split(" ")[1])
    return status_code, head_text, resp_body


class TestUIWorkbench(unittest.TestCase):
    def _build_sandbox_workspace(self, tmp_dir: Path) -> Path:
        root = Path(__file__).resolve().parents[1]
        (tmp_dir / "library" / "templates").mkdir(parents=True, exist_ok=True)
        (tmp_dir / "library" / "materials" / "demo_batch").mkdir(parents=True, exist_ok=True)
        (tmp_dir / "library" / "bgm").mkdir(parents=True, exist_ok=True)
        (tmp_dir / "output").mkdir(parents=True, exist_ok=True)

        shutil.copytree(root / "library" / "templates", tmp_dir / "library" / "templates", dirs_exist_ok=True)

        real_clip = root / "library" / "materials" / "2026-11-20" / "IMG_0006.MOV"
        if real_clip.is_file():
            shutil.copy2(real_clip, tmp_dir / "library" / "materials" / "demo_batch" / "IMG_0006.MOV")

        return tmp_dir

    def test_static_assets_zero_emoji_and_zero_external_cdn(self):
        static_dir = Path(__file__).resolve().parents[1] / "vlogcraft" / "ui" / "static"
        emoji_re = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
        for f in static_dir.iterdir():
            if not f.is_file():
                continue
            txt = f.read_text(encoding="utf-8")
            self.assertFalse(emoji_re.search(txt), f"Unexpected emoji found in {f.name}")
            self.assertNotRegex(txt, r"https?://", f"External URL found in offline static asset {f.name}")

    def test_path_traversal_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(PermissionError):
                safe_resolve("../../etc/passwd", root)

    def test_studio_service_project_lifecycle_sandboxed(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = self._build_sandbox_workspace(Path(tmp))
            bundle = create_project(ws, "2026-11-25_test", "demo_batch", template_id="laoma-vlog", title="测试日常")
            self.assertEqual(bundle["project"]["id"], "2026-11-25_test")
            self.assertEqual(bundle["story"]["title"], "测试日常")

            b2 = save_story_outline(
                ws,
                "2026-11-25_test",
                {
                    "title": "测试EP02",
                    "hook": "居然只花68块？",
                    "synopsis": "完整测试梗概内容。",
                    "acts": [{"name": "第一幕", "range": "IMG_0006", "narrative": "出门", "privacy": "无"}],
                    "dropped_clips": [{"src": "IMG_0099", "reason": "废话", "action": "剔除"}],
                },
            )
            self.assertEqual(b2["story"]["hook"], "居然只花68块？")
            self.assertTrue((ws / "output" / "2026-11-25_test" / "2026-11-25_test_storyboard.md").is_file())

            b3 = save_audio_config(ws, "2026-11-25_test", {"bgm_path": "", "gain_db": -8.5, "speech_gain_db": -22.0})
            self.assertAlmostEqual(b3["audio"]["gain_db"], -8.5)

            b4 = save_project_script(ws, "2026-11-25_test", b3["script"])
            self.assertEqual(b4["project"]["id"], "2026-11-25_test")

            b5 = save_visual_config(ws, "2026-11-25_test", {"color_profile": "c4_vivid", "overlays": {"intro": True}})
            self.assertEqual(b5["visual"]["color_profile"], "c4_vivid")

            b6 = save_captions(ws, "2026-11-25_test", [{"start": 0.5, "end": 1.8, "text": "测试圆体字幕", "sticker": "吐槽"}])
            self.assertEqual(len(b6["captions"]), 1)
            ass_file = ws / "output" / "2026-11-25_test" / "2026-11-25_test.ass"
            self.assertTrue(ass_file.is_file())
            self.assertIn("Yuanti SC", ass_file.read_text(encoding="utf-8"))

            b7 = save_cover_png(
                ws,
                "2026-11-25_test",
                f"data:image/png;base64,{TINY_PNG_B64}",
                f"data:image/png;base64,{TINY_PNG_B64}",
                {"headline": "居然只花68块？", "safezone": True},
            )
            self.assertTrue((ws / "output" / "2026-11-25_test" / "cover_D1_final.png").is_file())
            self.assertTrue((ws / "output" / "2026-11-25_test" / "cover_D1_final_safezone.png").is_file())
            self.assertEqual(b7["cover"]["headline"], "居然只花68块？")

            b8 = save_qa_state(ws, "2026-11-25_test", {"v_contact": True, "v_mosaic": True})
            self.assertTrue(b8["qa"]["checks"]["v_contact"])

            clip_p = ws / "library" / "materials" / "demo_batch" / "IMG_0006.MOV"
            if clip_p.is_file():
                thumb = get_or_create_clip_thumb(ws, "demo_batch", "IMG_0006.MOV", slot=1)
                self.assertTrue(thumb.is_file())
                frame = get_or_create_grid_frame(ws, "library/materials/demo_batch/IMG_0006.MOV", sec=0.5, rotate_180=False, show_grid=True)
                self.assertTrue(frame.is_file())

    def test_http_handler_routes_and_real_workspace_readonly(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = self._build_sandbox_workspace(Path(tmp))
            create_project(ws, "demo_proj", "demo_batch")

            for route in ("/", "/styles.css", "/icons.js", "/api.js", "/app.js"):
                code, hdrs, body = _invoke_handler(ws, "GET", route)
                self.assertEqual(code, 200, f"GET {route} failed")
                self.assertGreater(len(body), 50)
                if route == "/app.js":
                    self.assertIn("Cache-Control: no-store", hdrs)

            code, _, body = _invoke_handler(ws, "GET", "/api/workspace")
            self.assertEqual(code, 200)
            ws_data = json.loads(body.decode("utf-8"))
            self.assertEqual(ws_data["projects"][0]["id"], "demo_proj")
            self.assertGreaterEqual(len(ws_data["templates"]), 2)

            code, _, body = _invoke_handler(ws, "GET", "/api/projects/demo_proj")
            self.assertEqual(code, 200)
            proj = json.loads(body.decode("utf-8"))
            self.assertEqual(proj["project"]["id"], "demo_proj")

            code, _, body = _invoke_handler(
                ws,
                "POST",
                "/api/projects/demo_proj/story",
                {"title": "HTTP更新标题", "hook": "反差钩子", "synopsis": "梗概"},
            )
            self.assertEqual(code, 200)
            updated = json.loads(body.decode("utf-8"))
            self.assertEqual(updated["story"]["title"], "HTTP更新标题")

            # Verify HTTP Range 206 on static/media file
            test_media = ws / "output" / "demo_proj" / "sample.txt"
            test_media.write_bytes(b"0123456789ABCDEF")
            code, hdrs, body = _invoke_handler(
                ws,
                "GET",
                "/api/media?path=output/demo_proj/sample.txt",
                headers={"Range": "bytes=2-5"},
            )
            self.assertEqual(code, 206)
            self.assertEqual(body, b"2345")
            self.assertIn("bytes 2-5/16", hdrs)

            # Security: traversal must return 403
            code, _, _ = _invoke_handler(ws, "GET", "/api/media?path=../../etc/passwd")
            self.assertEqual(code, 403)

        # Verify read-only loading of real workspace project 2026-11-24_full_vlog if present
        real_root = Path(__file__).resolve().parents[1]
        if (real_root / "output" / "2026-11-24_full_vlog").is_dir():
            ov = get_workspace_overview(real_root)
            proj_ids = [p["id"] for p in ov["projects"]]
            arch_ids = [p["id"] for p in ov["archived_projects"]]
            self.assertIn("2026-11-24_full_vlog", proj_ids)
            self.assertIn("2026-11-24_ruanzong_vlog", proj_ids)
            self.assertNotIn("2026-11-24_stages_345", proj_ids)
            self.assertIn("2026-11-24_stages_345", arch_ids)
            ep01 = next(p for p in ov["projects"] if p["id"] == "2026-11-24_full_vlog")
            self.assertEqual(ep01["material_batch"], "2026-11-20")
            self.assertGreater(ep01["material_clip_count"], 0)
            full_bundle = load_project_bundle(real_root, "2026-11-24_full_vlog")
            self.assertEqual(len(full_bundle["script"]["beats"]), 77)
            self.assertGreater(len(full_bundle["captions"]), 50)
            self.assertGreaterEqual(len(full_bundle["story"]["acts"]), 5)

    def test_full_batch_story_outline_clustering_and_asr_cache(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            ws = self._build_sandbox_workspace(Path(tmp))
            # Pre-existing batch with ASR transcript cache
            cached_dir = ws / "library" / "materials" / "cached_batch"
            cached_dir.mkdir(parents=True, exist_ok=True)
            clip_names = [f"IMG_{i:04d}.MOV" for i in range(1, 17)]
            for idx, nm in enumerate(clip_names):
                f = cached_dir / nm
                f.write_bytes(b"0" * 100)
                # Set shooting timestamps on 2 distinct calendar days
                base_ts = 1763800000 + (0 if idx < 8 else 86400) + idx * 20
                os.utime(f, (base_ts, base_ts))

            cached_idx = [
                {
                    "index": 1,
                    "file": str(cached_dir / "IMG_0001.MOV"),
                    "filename": "IMG_0001.MOV",
                    "duration": 8.5,
                    "is_hdr": True,
                    "has_audio": True,
                    "segment_count": 1,
                    "full_text": "今天周日老板叫去会展中心加班？",
                    "segments": [{"start": 0.0, "end": 4.0, "text": "今天周日老板叫去会展中心加班？"}],
                },
                {
                    "index": 10,
                    "file": str(cached_dir / "IMG_0010.MOV"),
                    "filename": "IMG_0010.MOV",
                    "duration": 10.2,
                    "is_hdr": True,
                    "has_audio": True,
                    "segment_count": 1,
                    "full_text": "我们到咖啡店点了一杯冰美式。",
                    "segments": [{"start": 0.0, "end": 5.0, "text": "我们到咖啡店点了一杯冰美式。"}],
                },
            ]
            (cached_dir / "content_index.json").write_text(json.dumps(cached_idx, ensure_ascii=False), encoding="utf-8")

            # New batch without content_index.json initially (simulating fast import without ASR)
            new_dir = ws / "library" / "materials" / "new_batch"
            new_dir.mkdir(parents=True, exist_ok=True)
            new_idx = []
            for idx, nm in enumerate(clip_names):
                f = new_dir / nm
                f.write_bytes(b"0" * 100)
                base_ts = 1763800000 + (0 if idx < 8 else 86400) + idx * 20
                os.utime(f, (base_ts, base_ts))
                dur = 0.8 if nm == "IMG_0004.MOV" else (8.5 if nm == "IMG_0001.MOV" else (10.2 if nm == "IMG_0010.MOV" else 4.5))
                new_idx.append({
                    "index": idx + 1,
                    "file": str(f),
                    "filename": nm,
                    "duration": dur,
                    "is_hdr": True,
                    "has_audio": True,
                    "segment_count": 0,
                    "full_text": "",
                    "segments": [],
                })
            (new_dir / "content_index.json").write_text(json.dumps(new_idx, ensure_ascii=False), encoding="utf-8")

            bundle = create_project(ws, "2026-11-25_auto", "new_batch", template_id="laoma-vlog")
            # 2 distinct shooting dates => automatically split into 2 storylines!
            self.assertEqual(len(bundle["story"]["storylines"]), 2)
            self.assertGreaterEqual(len(bundle["story"]["sections"]), 1)
            self.assertGreaterEqual(len(bundle["story"]["ledger"]), 8)

            # Switch to storyline B (index 1) and verify visual/cover title sync + split to independent project
            b_line2 = select_project_storyline(ws, "2026-11-25_auto", 1)
            self.assertEqual(b_line2["story"]["active_storyline_idx"], 1)
            self.assertIn("咖啡", b_line2["story"]["synopsis"])
            self.assertEqual(b_line2["visual"]["intro_title"], b_line2["story"]["title"])
            self.assertTrue(len(b_line2["cover"]["headline"]) > 0)

            split_proj = split_storyline_to_project(ws, "2026-11-25_auto", 1, new_project_name="2026-11-25_line_b")
            self.assertEqual(split_proj["project"]["id"], "2026-11-25_line_b")
            self.assertEqual(len(split_proj["story"]["storylines"]), 1)

            # Verify curated ledger markdown parsing (Storyline A + Storyline B) inside sandbox
            src_real = Path(__file__).resolve().parents[1] / "11月23号vlog素材"
            md_a = src_real / "故事线A_11月22日_国际咖啡展杯测Vlog故事梗概与台账.md"
            md_b = src_real / "故事线B_11月23日_带爸爸医院复查Vlog故事梗概与台账.md"
            if md_a.is_file() and md_b.is_file():
                sbx_batch_dir = ws / "library" / "materials" / "ledger_batch"
                sbx_batch_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(md_a, sbx_batch_dir / md_a.name)
                shutil.copy2(md_b, sbx_batch_dir / md_b.name)
                # Seed clips with realistic durations (20s) to verify trim advice parsing
                for n in list(range(62, 123)) + list(range(129, 154)):
                    (sbx_batch_dir / f"IMG_{n:04d}.MOV").write_bytes(b"0" * 10)
                idx_seed = [
                    {
                        "index": i + 1,
                        "file": str(sbx_batch_dir / f"IMG_{n:04d}.MOV"),
                        "filename": f"IMG_{n:04d}.MOV",
                        "duration": 22.0,
                        "is_hdr": True,
                        "has_audio": True,
                        "segment_count": 0,
                        "full_text": "",
                        "segments": [],
                    }
                    for i, n in enumerate(list(range(62, 123)) + list(range(129, 154)))
                ]
                (sbx_batch_dir / "content_index.json").write_text(json.dumps(idx_seed), encoding="utf-8")
                md_bundle = create_project(ws, "2026-11-25_ledger", "ledger_batch", template_id="laoma-vlog")
                self.assertEqual(len(md_bundle["story"]["storylines"]), 2)
                self.assertEqual(len(md_bundle["story"]["storylines"][0]["ledger"]), 59)
                self.assertEqual(len(md_bundle["story"]["storylines"][1]["ledger"]), 25)
                self.assertGreaterEqual(len(md_bundle["story"]["sections"]), 4)
                self.assertGreaterEqual(len(md_bundle["story"]["editing_notes"]), 2)
                self.assertNotIn("日常 Vlog", md_bundle["visual"]["intro_title"])
                # Verify trim advice parsing trims long 22s B-roll down from 15+ minutes (49 * 22s)
                self.assertLess(md_bundle["project"]["est_duration"], 400.0)

                # Verify explicit range, mutually-exclusive alternative, and ambient drum audio fixes
                self.assertEqual(_parse_trim_from_advice("核心干货+笑点（保留 0–22s 核心结论）", 31.76, 1.05), (0.0, 22.0))
                t_rng = _parse_trim_from_advice("保留 3–4s", 24.72, 1.0)
                self.assertAlmostEqual(t_rng[1] - t_rng[0], 3.5, delta=0.1)
                self.assertEqual(_parse_trim_from_advice("建议保留完整问答主干，压缩到 ~55–65s", 110.31, 1.15), (0.0, 110.31))

                beats_by_src = {
                    b["src"]: b for b in md_bundle["script"]["beats"]
                    if b.get("role") != "hook"
                }
                self.assertEqual(beats_by_src["IMG_0113.MOV"]["in"], 0.0)
                self.assertGreaterEqual(beats_by_src["IMG_0113.MOV"]["out"], 21.8)
                self.assertFalse(beats_by_src["IMG_0116.MOV"].get("disabled", False))
                self.assertTrue(beats_by_src["IMG_0117.MOV"].get("disabled", False))
                self.assertTrue(beats_by_src["IMG_0107.MOV"]["keep_audio"])
                self.assertEqual(beats_by_src["IMG_0107.MOV"]["speed"], 1.0)
                self.assertTrue(beats_by_src["IMG_0108.MOV"]["keep_audio"])
                self.assertEqual(beats_by_src["IMG_0108.MOV"]["speed"], 1.0)

    def test_render_base_and_sample_chapter_end_to_end(self):
        repo_root = Path(__file__).resolve().parent.parent
        tpl_src = repo_root / "library" / "templates" / "laoma-vlog"
        if not tpl_src.is_dir():
            self.skipTest("laoma-vlog template missing")

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            shutil.copytree(tpl_src, ws / "library" / "templates" / "laoma-vlog")
            mat_dir = ws / "library" / "materials" / "render_batch"
            mat_dir.mkdir(parents=True, exist_ok=True)
            (ws / "output").mkdir(parents=True, exist_ok=True)

            # Generate 2 short valid vertical test clips with silent audio tracks
            clip_paths = []
            for idx, color in enumerate(("steelblue", "darkgoldenrod"), 1):
                clip_p = mat_dir / f"clip_{idx:02d}.mp4"
                subprocess.run([
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"color=c={color}:s=540x960:d=2.2:r=30",
                    "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                    "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(clip_p),
                ], check=True)
                clip_paths.append(clip_p)

            idx_seed = [
                {
                    "index": i + 1,
                    "file": str(p),
                    "filename": p.name,
                    "duration": 2.2,
                    "is_hdr": False,
                    "has_audio": True,
                    "segment_count": 0,
                    "full_text": "测试口播片段",
                    "segments": [{"start": 0.1, "end": 1.8, "text": "测试口播片段"}],
                }
                for i, p in enumerate(clip_paths)
            ]
            (mat_dir / "content_index.json").write_text(json.dumps(idx_seed), encoding="utf-8")

            overview = get_workspace_overview(ws)
            laoma = next((t for t in overview["templates"] if t["name"] == "laoma-vlog"), None)
            self.assertIsNotNone(laoma)
            self.assertEqual(laoma["hook_p50"], 1.27)
            self.assertEqual(laoma["body_p50"], 2.4)

            bundle = create_project(ws, "2026-11-25_render_e2e", "render_batch", template_id="laoma-vlog")
            first_chapter = bundle["script"]["beats"][0]["chapter"]

            tm = TaskManager()
            tid_sample = tm.submit("试剪", lambda c: {})["id"]
            sample_res = run_sample_chapter_task(TaskContext(tm, tid_sample), ws, "2026-11-25_render_e2e", first_chapter)
            self.assertGreater(sample_res["duration"], 0.5)
            self.assertTrue((ws / sample_res["sample_mp4_rel"]).is_file())

            tid_base = tm.submit("底片", lambda c: {})["id"]
            base_res = run_render_base_task(TaskContext(tm, tid_base), ws, "2026-11-25_render_e2e", preview=True)
            self.assertGreater(base_res["duration"], 1.0)
            self.assertTrue((ws / base_res["base_mp4_rel"]).is_file())

            after_bundle = load_project_bundle(ws, "2026-11-25_render_e2e")
            self.assertTrue(after_bundle["project"]["base_matches_storyline"])

    def test_speech_boundary_snap_and_mux_with_overlays(self):
        # 1. Speech boundary snapping avoids cutting mid-word & trims long silence
        segs = [{"start": 1.6, "end": 4.2, "text": "a"}, {"start": 4.8, "end": 6.4, "text": "b"}]
        snapped_in, snapped_out = _snap_trim_to_speech_bounds(2.0, 5.5, 12.0, segs)
        self.assertAlmostEqual(snapped_in, 1.38, places=2)
        self.assertAlmostEqual(snapped_out, 6.68, places=2)

        full_in, full_out = _snap_trim_to_speech_bounds(0.0, 12.0, 12.0, [{"start": 3.0, "end": 8.0, "text": "x"}])
        self.assertAlmostEqual(full_in, 2.65, places=2)
        self.assertAlmostEqual(full_out, 8.35, places=2)

        # 2. Overlay schedule + Pass 1/Pass 2 muxing end-to-end (pre-seeded ProRes alpha overlay)
        repo_root = Path(__file__).resolve().parent.parent
        tpl_src = repo_root / "library" / "templates" / "laoma-vlog"
        if not tpl_src.is_dir():
            self.skipTest("laoma-vlog template missing")

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            shutil.copytree(tpl_src, ws / "library" / "templates" / "laoma-vlog")
            mat_dir = ws / "library" / "materials" / "mux_batch"
            mat_dir.mkdir(parents=True, exist_ok=True)
            (ws / "output").mkdir(parents=True, exist_ok=True)
            sfx_src = repo_root / "refs/overlay-studio/motion-playground/public/sfx-default"
            if sfx_src.is_dir():
                shutil.copytree(sfx_src, ws / "refs/overlay-studio/motion-playground/public/sfx-default")

            idx_seed = []
            for idx, col in enumerate(("teal", "sienna", "darkslategray"), 1):
                clip_p = mat_dir / f"clip_{idx:02d}.mp4"
                subprocess.run([
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"color=c={col}:s=540x960:d=3.0:r=30",
                    "-f", "lavfi", "-i", f"sine=frequency={350 + idx * 80}:duration=3.0:sample_rate=48000",
                    "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(clip_p),
                ], check=True)
                idx_seed.append({
                    "index": idx, "file": str(clip_p), "filename": clip_p.name,
                    "duration": 3.0, "is_hdr": False, "has_audio": True,
                    "segment_count": 1, "full_text": "居然这么厉害",
                    "segments": [{"start": 0.2, "end": 2.4, "text": "居然这么厉害"}],
                })
            (mat_dir / "content_index.json").write_text(json.dumps(idx_seed), encoding="utf-8")

            create_project(ws, "2026-11-25_mux_e2e", "mux_batch", template_id="laoma-vlog")
            tm = TaskManager()
            tid_base = tm.submit("底片", lambda c: {})["id"]
            run_render_base_task(TaskContext(tm, tid_base), ws, "2026-11-25_mux_e2e", preview=True)

            # Verify bare timeline overlays were cleared on base render
            tl_saved = json.loads((ws / "output/2026-11-25_mux_e2e/2026-11-25_mux_e2e_timeline.json").read_text())
            self.assertEqual(tl_saved["tracks"]["overlays"], [])
            self.assertEqual(tl_saved["title"], "")

            save_captions(ws, "2026-11-25_mux_e2e", [
                {"start": 4.2, "end": 5.8, "text": "居然这么厉害", "sticker": "惊呆了"},
            ])
            bundle = load_project_bundle(ws, "2026-11-25_mux_e2e")
            sched = build_overlay_schedule(bundle, tl_saved, bundle["render_meta"], 9.0, ws)
            job_types = {j["type"] for j in sched["jobs"]}
            self.assertIn("intro", job_types)
            self.assertIn("sticker", job_types)
            self.assertIn("outro", job_types)

            # Pre-seed ProRes 4444 alpha overlay + sig + progress bar for deterministic fast mux test
            import hashlib
            ov_cache = ws / "output/2026-11-25_mux_e2e/overlays_cache"
            ov_cache.mkdir(parents=True, exist_ok=True)
            for j in sched["jobs"]:
                mov_p = ov_cache / j["filename"]
                subprocess.run([
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", "color=c=0xF59E0B@0.35:s=1080x1920:d=1.0:r=30,format=yuva444p10le",
                    "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le",
                    str(mov_p),
                ], check=True)
                sig = hashlib.sha1(json.dumps(j, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()[:12]
                (ov_cache / f"{j['filename']}.sig").write_text(sig, encoding="utf-8")
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=0xF59E0B:s=1080x6:d=1",
                "-frames:v", "1", str(ov_cache / "progress_bar.png"),
            ], check=True)

            tid_mux = tm.submit("合片", lambda c: {})["id"]
            mux_res = run_mux_final_task(TaskContext(tm, tid_mux), ws, "2026-11-25_mux_e2e")
            final_mp4 = ws / mux_res["final_mp4_rel"]
            self.assertTrue(final_mp4.is_file())
            pr = probe_file(final_mp4)
            self.assertGreater(mux_res["overlay_count"], 0)
            self.assertLess(abs(pr["video_duration"] - pr["audio_duration"]), 0.5)

    def test_v2_empty_task_upload_attach_remove_and_motion_presets(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = self._build_sandbox_workspace(Path(tmp))
            # 1. Create empty task without pre-existing material folder
            code, _, body = _invoke_handler(
                ws,
                "POST",
                "/api/projects",
                {"project_name": "2026-12-08_empty_task", "title": "十二月探店任务", "notes": "突出美食反差"},
            )
            self.assertEqual(code, 200)
            proj = json.loads(body.decode("utf-8"))
            self.assertEqual(proj["project"]["id"], "2026-12-08_empty_task")
            self.assertEqual(proj["project"]["notes"], "突出美食反差")
            self.assertFalse(proj["project"]["stage_done"]["2"])
            self.assertFalse(proj["visual"]["overlays"]["speed"])
            self.assertEqual(proj["visual"]["motion_preset"], "v1_minimal")

            # 2. Generate a valid tiny mp4 and upload via streaming binary route
            sample_mp4 = ws / "temp_upload.mp4"
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=sienna:s=540x960:d=1.5:r=30",
                "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(sample_mp4),
            ], check=True)
            mp4_bytes = sample_mp4.read_bytes()

            # Reject unsupported extension
            code_bad, _, _ = _invoke_handler(
                ws, "POST", "/api/projects/2026-12-08_empty_task/upload-materials?filename=evil.txt",
                body=b"hello", headers={"X-Filename": "evil.txt"},
            )
            self.assertEqual(code_bad, 400)

            # Accept real video upload (even with traversal prefix, basename is sanitized)
            code_up, _, body_up = _invoke_handler(
                ws, "POST", "/api/projects/2026-12-08_empty_task/upload-materials",
                body=mp4_bytes, headers={"X-Filename": "../../IMG_8801.mp4"},
            )
            self.assertEqual(code_up, 200)
            up_res = json.loads(body_up.decode("utf-8"))
            self.assertEqual(up_res["filename"], "IMG_8801.mp4")
            self.assertEqual(up_res["total_clips"], 1)

            # 3. Attach an extra local folder via hardlink
            extra_dir = ws / "raw_extra_folder"
            extra_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sample_mp4, extra_dir / "IMG_8802.mp4")
            code_att, _, body_att = _invoke_handler(
                ws, "POST", "/api/projects/2026-12-08_empty_task/attach-source-dir",
                {"source_dir": "raw_extra_folder", "hardlink": True},
            )
            self.assertEqual(code_att, 200)
            att_res = json.loads(body_att.decode("utf-8"))
            self.assertEqual(att_res["added"], 1)
            self.assertEqual(att_res["total_clips"], 2)

            # 4. Remove single material clip
            code_rm, _, body_rm = _invoke_handler(
                ws, "POST", "/api/projects/2026-12-08_empty_task/remove-material",
                {"filename": "IMG_8802.mp4"},
            )
            self.assertEqual(code_rm, 200)
            rm_res = json.loads(body_rm.decode("utf-8"))
            self.assertEqual(rm_res["total_clips"], 1)

            # 5. Verify motion presets, 5 effect categories & real FFmpeg /api/effect-frame
            code_mp, _, body_mp = _invoke_handler(ws, "GET", "/api/motion-presets")
            self.assertEqual(code_mp, 200)
            mp_data = json.loads(body_mp.decode("utf-8"))
            color_ids = {c["id"] for c in mp_data["color_profiles"]}
            self.assertIn("c4_vivid", color_ids)
            self.assertIn("c5_clean_beauty", color_ids)
            self.assertGreaterEqual(len(mp_data["motion_presets"]), 5)
            self.assertGreaterEqual(len(mp_data["subtitle_styles"]), 4)
            self.assertGreaterEqual(len(mp_data["beauty_presets"]), 3)
            self.assertGreaterEqual(len(mp_data["spotlight_presets"]), 3)

            # Real FFmpeg before/after effect-frame generation
            code_ef1, _, jpg_raw = _invoke_handler(
                ws, "GET", "/api/effect-frame?video=library/materials/2026-12-08_empty_task/IMG_8801.mp4&sec=0.5&color=raw"
            )
            code_ef2, _, jpg_bg = _invoke_handler(
                ws, "GET", "/api/effect-frame?video=library/materials/2026-12-08_empty_task/IMG_8801.mp4&sec=0.5&color=black_gold&spotlight=zoom_145"
            )
            self.assertEqual(code_ef1, 200)
            self.assertEqual(code_ef2, 200)
            self.assertGreater(len(jpg_raw), 1000)
            self.assertGreater(len(jpg_bg), 1000)
            self.assertNotEqual(jpg_raw, jpg_bg)

            sched = build_overlay_schedule(proj, {"canvas": {"fps": 30}}, {"clip_starts": [0.0], "clip_durs": [3.0]}, 10.0, ws)
            self.assertNotIn("speed", {j["type"] for j in sched["jobs"]})

    def test_v2_full_produce_timeline_map_and_review_loop(self):
        repo_root = Path(__file__).resolve().parent.parent
        tpl_src = repo_root / "library" / "templates" / "laoma-vlog"
        if not tpl_src.is_dir():
            self.skipTest("laoma-vlog template missing")

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            shutil.copytree(tpl_src, ws / "library" / "templates" / "laoma-vlog")
            mat_dir = ws / "library" / "materials" / "prod_batch"
            mat_dir.mkdir(parents=True, exist_ok=True)
            (ws / "output").mkdir(parents=True, exist_ok=True)

            idx_seed = []
            for idx, col in enumerate(("steelblue", "olive"), 1):
                clip_p = mat_dir / f"clip_{idx:02d}.mp4"
                subprocess.run([
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"color=c={col}:s=540x960:d=2.4:r=30",
                    "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                    "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(clip_p),
                ], check=True)
                idx_seed.append({
                    "index": idx, "file": str(clip_p), "filename": clip_p.name,
                    "duration": 2.4, "is_hdr": False, "has_audio": True,
                    "segment_count": 1, "full_text": f"第{idx}段测试口播",
                    "segments": [{"start": 0.1, "end": 2.0, "text": f"第{idx}段测试口播"}],
                })
            (mat_dir / "content_index.json").write_text(json.dumps(idx_seed), encoding="utf-8")

            create_project(ws, "2026-12-08_prod_e2e", "prod_batch", template_id="laoma-vlog")
            save_captions(ws, "2026-12-08_prod_e2e", [
                {"start": 0.2, "end": 1.6, "text": "第一段测试口播", "sticker": ""},
            ])

            tm = TaskManager()
            tid = tm.submit("一键出片", lambda c: {})["id"]
            prod_res = run_full_produce_task(TaskContext(tm, tid), ws, "2026-12-08_prod_e2e", preview=True, run_asr=False)
            self.assertTrue((ws / prod_res["final_mp4_rel"]).is_file())
            self.assertEqual(prod_res["version"]["id"], "v1")

            # Verify timeline-map alignment
            code_tm, _, body_tm = _invoke_handler(ws, "GET", "/api/projects/2026-12-08_prod_e2e/timeline-map")
            self.assertEqual(code_tm, 200)
            tmap = json.loads(body_tm.decode("utf-8"))
            self.assertGreaterEqual(len(tmap["segments"]), 2)
            self.assertGreater(tmap["duration"], 2.0)

            # Verify Review Studio CRUD + snapshot + AI Director Markdown export
            code_r1, _, body_r1 = _invoke_handler(
                ws, "POST", "/api/projects/2026-12-08_prod_e2e/reviews",
                {
                    "scope": "clip",
                    "time_s": 1.25,
                    "beat_idx": 0,
                    "beat_no": 1,
                    "src": "clip_01.mp4",
                    "trim_range": "0.0s-2.4s",
                    "caption_text": "第一段测试口播",
                    "category": "剪辑切口",
                    "comment": "这里尾音稍微有点急，多留 0.5 秒呼吸感",
                    "snapshot_b64": f"data:image/png;base64,{TINY_PNG_B64}",
                },
            )
            self.assertEqual(code_r1, 200)
            r1 = json.loads(body_r1.decode("utf-8"))["note"]
            self.assertTrue((ws / r1["snapshot_rel"]).is_file())

            code_r2, _, _ = _invoke_handler(
                ws, "POST", "/api/projects/2026-12-08_prod_e2e/reviews",
                {"scope": "global", "category": "声音BGM", "comment": "整片背景音乐再轻 2dB"},
            )
            self.assertEqual(code_r2, 200)

            code_exp, _, body_exp = _invoke_handler(
                ws, "GET", "/api/projects/2026-12-08_prod_e2e/reviews/export?format=json"
            )
            self.assertEqual(code_exp, 200)
            md = json.loads(body_exp.decode("utf-8"))["markdown"]
            self.assertIn("00:01.25", md)
            self.assertIn("clip_01.mp4", md)
            self.assertIn("整片背景音乐再轻 2dB", md)

            # Resolve r1 -> open export should no longer include r1
            code_upd, _, _ = _invoke_handler(
                ws, "POST", f"/api/projects/2026-12-08_prod_e2e/reviews/{r1['id']}/update",
                {"status": "resolved"},
            )
            self.assertEqual(code_upd, 200)
            _, _, body_exp2 = _invoke_handler(
                ws, "GET", "/api/projects/2026-12-08_prod_e2e/reviews/export?format=json"
            )
            md2 = json.loads(body_exp2.decode("utf-8"))["markdown"]
            self.assertNotIn("多留 0.5 秒呼吸感", md2)
            self.assertIn("整片背景音乐再轻 2dB", md2)

            # Delete r1 and verify handoff prompt route
            code_del, _, body_del = _invoke_handler(
                ws, "POST", f"/api/projects/2026-12-08_prod_e2e/reviews/{r1['id']}/delete", {}
            )
            self.assertEqual(code_del, 200)
            self.assertEqual(len(json.loads(body_del.decode("utf-8"))["reviews"]), 1)

            code_ho, _, body_ho = _invoke_handler(
                ws, "GET", "/api/projects/2026-12-08_prod_e2e/handoff?stage=story"
            )
            self.assertEqual(code_ho, 200)
            self.assertIn("2026-12-08_prod_e2e", json.loads(body_ho.decode("utf-8"))["prompt"])

    def test_nested_source_materials_and_master_project_discovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = self._build_sandbox_workspace(Path(tmp))
            nested_dir = ws / "阮总素材" / "12月3号咖啡口播素材"
            nested_dir.mkdir(parents=True, exist_ok=True)
            sample_clip = nested_dir / "咖啡_01.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", "color=c=0x446688:s=360x640:d=2.4:r=30",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(sample_clip),
                ],
                check=True,
            )

            # Project with nested master_1080p deliverable and metadata.json (no *_script.json)
            proj_dir = ws / "output" / "2026-12-07_vlog"
            master_dir = proj_dir / "master_1080p"
            master_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sample_clip, master_dir / "vlog_2026-12-07_1080p_master.mp4")
            (proj_dir / "metadata.json").write_text(
                json.dumps([{"file": str(sample_clip), "filename": "咖啡_01.mp4", "duration": 2.4}], ensure_ascii=False),
                encoding="utf-8",
            )

            ov = get_workspace_overview(ws)
            src_names = [s["rel_path"] for s in ov["source_dirs"]]
            self.assertIn("阮总素材/12月3号咖啡口播素材", src_names)
            proj_ids = [p["id"] for p in ov["projects"]]
            self.assertIn("2026-12-07_vlog", proj_ids)
            p_info = next(p for p in ov["projects"] if p["id"] == "2026-12-07_vlog")
            self.assertTrue(p_info["has_final"])
            self.assertEqual(p_info["material_batch"], "12月3号咖啡口播素材")
            self.assertEqual(p_info["material_clip_count"], 1)

            # Chinese batch name via HTTP API resolves without 404 and serves thumb
            code_m, _, body_m = _invoke_handler(
                ws, "GET", "/api/materials/" + urllib.parse.quote("12月3号咖啡口播素材")
            )
            self.assertEqual(code_m, 200)
            m_data = json.loads(body_m.decode("utf-8"))
            self.assertEqual(m_data["count"], 1)
            self.assertEqual(m_data["clips"][0]["rel_path"], "阮总素材/12月3号咖啡口播素材/咖啡_01.mp4")

            code_t, _, body_t = _invoke_handler(
                ws, "GET", f"/api/thumb?batch={urllib.parse.quote('12月3号咖啡口播素材')}&file={urllib.parse.quote('咖啡_01.mp4')}&slot=1"
            )
            self.assertEqual(code_t, 200)
            self.assertGreater(len(body_t), 100)

            # Traversal in material batch remains strictly blocked
            code_bad, _, _ = _invoke_handler(ws, "GET", "/api/materials/..%2F..%2Fetc")
            self.assertIn(code_bad, (403, 404))

    def test_effect_assets_registry_and_project_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = self._build_sandbox_workspace(Path(tmp))
            create_project(ws, "2026-12-18_asset_test", "demo_batch", template_id="laoma-vlog", title="资产库测试")

            # Seed sample demo asset file + registry
            demo_dir = ws / "output" / "demo_vfx"
            demo_dir.mkdir(parents=True, exist_ok=True)
            sample_jpg = demo_dir / "sample_sheet.jpg"
            sample_jpg.write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 32)
            reg_dir = ws / "library" / "motion_templates"
            reg_dir.mkdir(parents=True, exist_ok=True)
            (reg_dir / "registry.json").write_text(
                json.dumps({
                    "version": "2.0",
                    "updated_at": "2026-12-18",
                    "templates": [
                        {
                            "id": "s1_receipt_cards",
                            "code": "S1-Receipt",
                            "name": "精品咖啡热敏小票",
                            "group": "cards",
                            "status": "approved",
                            "tags": ["小票", "测评"],
                            "summary": "热敏小票风格卡片",
                            "verified_sheet": "output/demo_vfx/sample_sheet.jpg",
                            "reference_code": "library/motion_templates/s1_receipt_cards.mjs",
                        }
                    ],
                }, ensure_ascii=False),
                encoding="utf-8",
            )

            # GET /api/effect-assets
            c_get, _, b_get = _invoke_handler(ws, "GET", "/api/effect-assets")
            self.assertEqual(c_get, 200)
            lib_data = json.loads(b_get.decode("utf-8"))
            self.assertEqual(lib_data["total"], 1)
            self.assertTrue(lib_data["assets"][0]["has_sheet"])
            self.assertEqual(lib_data["assets"][0]["sheet_rel"], "output/demo_vfx/sample_sheet.jpg")

            # POST /api/effect-assets creates a candidate asset and updates it
            c_post, _, b_post = _invoke_handler(
                ws,
                "POST",
                "/api/effect-assets",
                {
                    "code": "S3-Sub",
                    "name": "综艺弹跳字幕",
                    "group": "subtitles",
                    "status": "candidate",
                    "tags": "弹跳, 芒果金",
                    "summary": "逐字踩点弹跳",
                },
            )
            self.assertEqual(c_post, 200)
            lib_after = json.loads(b_post.decode("utf-8"))
            self.assertEqual(lib_after["total"], 2)
            new_asset = next(a for a in lib_after["assets"] if a["code"] == "S3-Sub")
            self.assertEqual(new_asset["status"], "candidate")
            self.assertEqual(new_asset["tags"], ["弹跳", "芒果金"])

            # Bind selected assets onto project
            c_bind, _, b_bind = _invoke_handler(
                ws,
                "POST",
                "/api/projects/2026-12-18_asset_test/effect-assets",
                {"asset_ids": ["s1_receipt_cards", new_asset["id"], "s1_receipt_cards"]},
            )
            self.assertEqual(c_bind, 200)
            bundle = json.loads(b_bind.decode("utf-8"))
            self.assertEqual(bundle["visual"]["selected_assets"], ["s1_receipt_cards", new_asset["id"]])

            # save_visual_config without selected_assets must preserve existing selection
            save_visual_config(ws, "2026-12-18_asset_test", {"color_profile": "c4_vivid"})
            reloaded = load_project_bundle(ws, "2026-12-18_asset_test")
            self.assertEqual(reloaded["visual"]["selected_assets"], ["s1_receipt_cards", new_asset["id"]])

            # Handoff prompt lists selected assets + reference script
            c_ho, _, b_ho = _invoke_handler(ws, "GET", "/api/projects/2026-12-18_asset_test/handoff")
            self.assertEqual(c_ho, 200)
            prompt = json.loads(b_ho.decode("utf-8"))["prompt"]
            self.assertIn("S1-Receipt", prompt)
            self.assertIn("s1_receipt_cards.mjs", prompt)


if __name__ == "__main__":
    unittest.main()
