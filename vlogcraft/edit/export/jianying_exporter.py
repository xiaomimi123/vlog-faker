import hashlib
import json
import math
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from ...collect.probe import probe_file


def get_default_jianying_draft_root() -> Path:
    """Returns macOS JianYing Pro default draft directory if it exists."""
    home = Path.home()
    mac_draft = home / "Movies" / "JianyingPro" / "User Data" / "Projects" / "com.lveditor.draft"
    if mac_draft.exists():
        return mac_draft
    return Path("output/jianying_drafts")


def _us(sec: float) -> int:
    return max(0, int(round(float(sec) * 1_000_000)))


def _new_uuid() -> str:
    return str(uuid.uuid4()).upper()


def _pack_into_lanes(segments: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
    """Packs timeline segments greedily into non-overlapping lanes."""
    ordered = sorted(
        segments,
        key=lambda s: (s["target_timerange"]["start"], s["target_timerange"]["duration"]),
    )
    lanes: List[List[Dict[str, Any]]] = []
    lane_ends: List[int] = []
    for seg in ordered:
        st = seg["target_timerange"]["start"]
        du = max(1, seg["target_timerange"]["duration"])
        placed = False
        for i, end_t in enumerate(lane_ends):
            if st >= end_t:
                lanes[i].append(seg)
                lane_ends[i] = st + du
                placed = True
                break
        if not placed:
            lanes.append([seg])
            lane_ends.append(st + du)
    return lanes


def _generate_draft_cover(
    target_cover: Path,
    cover_path: Optional[str | Path],
    video_clips: List[Dict[str, Any]],
) -> bool:
    """Generates draft_cover.jpg from explicit cover_path or first video frame."""
    candidates: List[Tuple[Path, Optional[float]]] = []
    if cover_path:
        cp = Path(cover_path).resolve()
        if cp.is_file():
            candidates.append((cp, None))
    if video_clips:
        first_src = Path(video_clips[0]["src"]).resolve()
        if first_src.is_file():
            ss = max(0.0, float(video_clips[0].get("in", 0.0)) + 0.3)
            candidates.append((first_src, ss))

    for src_p, seek_s in candidates:
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        if seek_s is not None:
            cmd.extend(["-ss", f"{seek_s:.2f}"])
        cmd.extend(["-i", str(src_p), "-frames:v", "1", "-vf", "scale=540:-2", "-q:v", "3", str(target_cover)])
        res = subprocess.run(cmd, capture_output=True)
        if res.returncode == 0 and target_cover.is_file() and target_cover.stat().st_size > 0:
            return True
    return False


def _platform_info() -> Dict[str, Any]:
    return {
        "app_id": 3704,
        "app_source": "lv",
        "app_version": "11.8.0",
        "device_id": "c4ca4238a0b923820dcc509a6f75849b",
        "hard_disk_id": "ac9664bf2d9bd0da18f8af0e043c6698",
        "mac_address": "e4d590373ece31c10eab98e5dfd85838",
        "os": "mac",
        "os_version": "15.0.0",
    }


def _empty_materials() -> Dict[str, List[Any]]:
    keys = [
        "ai_text_effects", "ai_translates", "audio_balances", "audio_effects",
        "audio_fades", "audio_pannings", "audio_pitch_shifts", "audio_track_indexes",
        "audios", "beats", "canvases", "chromas", "color_curves", "common_mask",
        "digital_human_model_dressing", "digital_humans", "drafts", "effects",
        "flowers", "green_screens", "handwrites", "hsl", "hsl_curves", "images",
        "log_color_wheels", "loudnesses", "manual_beautys", "manual_deformations",
        "material_animations", "material_colors", "multi_language_refs",
        "placeholder_infos", "placeholders", "plugin_effects", "primary_color_wheels",
        "realtime_denoises", "shapes", "smart_crops", "smart_relights",
        "sound_channel_mappings", "speeds", "stickers", "tail_leaders",
        "text_templates", "texts", "time_marks", "transitions", "video_effects",
        "video_radius", "video_shadows", "video_strokes", "video_trackings",
        "videos", "vocal_beautifys", "vocal_separations",
    ]
    return {k: [] for k in keys}


def _make_video_material(
    vid_id: str,
    local_id: str,
    src_p: str,
    src_w: int,
    src_h: int,
    dur_us: int,
    has_audio: bool,
) -> Dict[str, Any]:
    return {
        "aigc_history_id": "",
        "aigc_item_id": "",
        "aigc_type": "none",
        "audio_fade": None,
        "beauty_body_auto_preset": None,
        "beauty_body_preset_id": "",
        "beauty_face_auto_preset": {"name": "", "preset_id": "", "rate_map": "", "scene": ""},
        "beauty_face_auto_preset_infos": [],
        "beauty_face_preset_infos": [],
        "cartoon_path": "",
        "category_id": "",
        "category_name": "local",
        "check_flag": 62978047,
        "content_feature_info": None,
        "corner_pin": None,
        "crop": {
            "lower_left_x": 0.0, "lower_left_y": 1.0,
            "lower_right_x": 1.0, "lower_right_y": 1.0,
            "upper_left_x": 0.0, "upper_left_y": 0.0,
            "upper_right_x": 1.0, "upper_right_y": 0.0,
        },
        "crop_ratio": "free",
        "crop_scale": 1.0,
        "duration": dur_us,
        "extra_type_option": 0,
        "formula_id": "",
        "freeze": None,
        "has_audio": has_audio,
        "has_sound_separated": False,
        "height": int(src_h),
        "id": vid_id,
        "intensifies_audio_path": "",
        "intensifies_path": "",
        "is_ai_generate_content": False,
        "is_copyright": False,
        "is_set_beauty_mode": False,
        "is_text_edit_overdub": False,
        "is_unified_beauty_mode": False,
        "live_photo_cover_path": "",
        "live_photo_timestamp": -1,
        "local_id": "",
        "local_material_from": "",
        "local_material_id": local_id,
        "material_id": "",
        "material_name": Path(src_p).name,
        "material_url": "",
        "matting": {
            "cloud_product_fps": 0.0, "custom_matting_id": "",
            "enable_matting_stroke": False, "expansion": 0, "feather": 0, "flag": 0,
            "has_use_quick_brush": False, "has_use_quick_eraser": False,
            "interactiveTime": [], "is_clould": False,
            "mask_video_path": "", "path": "", "reverse": False, "strokes": [],
        },
        "media_path": "",
        "multi_camera_info": None,
        "object_locked": None,
        "origin_material_id": "",
        "path": src_p,
        "picture_from": "none",
        "picture_set_category_id": "",
        "picture_set_category_name": "",
        "pre_applied_vip_materials": [],
        "request_id": "",
        "reverse_intensifies_path": "",
        "reverse_path": "",
        "smart_match_info": None,
        "smart_motion": None,
        "source": 0,
        "source_platform": 0,
        "stable": {"matrix_path": "", "stable_level": 0, "time_range": {"duration": 0, "start": 0}},
        "surface_trackings": [],
        "team_id": "",
        "type": "video",
        "unique_id": "",
        "video_algorithm": {
            "ai_background_configs": [], "ai_expression_driven": None,
            "ai_in_painting_config": [], "ai_motion_driven": None,
            "aigc_generate": None, "aigc_generate_list": [], "algorithms": [],
            "complement_frame_config": None, "deflicker": None,
            "gameplay_configs": [], "image_interpretation": None,
            "motion_blur_config": None, "mouth_shape_driver": None,
            "noise_reduction": None, "path": "", "quality_enhance": None,
            "skip_algorithm_index": [], "smart_complement_frame": None,
            "story_video_modify_video_config": {
                "generate_card_id": "", "generate_id": "",
                "is_overwrite_last_video": False, "task_id": "", "tracker_task_id": "",
            },
            "super_resolution": None, "time_range": None,
        },
        "video_mask_shadow": {"alpha": 0.0, "angle": 0.0, "blur": 0.0, "color": "", "distance": 0.0, "path": "", "resource_id": ""},
        "video_mask_stroke": {"alpha": 0.0, "color": "", "distance": 0.0, "horizontal_shift": 0.0, "path": "", "resource_id": "", "size": 0.0, "texture": 0.0, "type": "", "vertical_shift": 0.0},
        "width": int(src_w),
        "workflow_node_id": "",
    }


def _make_audio_material(aud_id: str, local_id: str, src_p: str, dur_us: int) -> Dict[str, Any]:
    return {
        "app_id": 0,
        "category_id": "",
        "category_name": "local",
        "check_flag": 1,
        "duration": dur_us,
        "effect_id": "",
        "file_uri": "",
        "formula_id": "",
        "id": aud_id,
        "intensifies_path": "",
        "is_ai_clone_tone": False,
        "is_text_edit_overdub": False,
        "is_ugc": False,
        "local_material_id": local_id,
        "music_id": "",
        "name": Path(src_p).name,
        "path": src_p,
        "resource_id": "",
        "source_platform": 0,
        "team_id": "",
        "type": "extract_music",
        "wave_points": [],
    }


def _make_text_material(
    tid: str,
    txt: str,
    font_size: float,
    color_rgb: List[float],
    hex_color: str,
    stroke_rgb: List[float],
    text_type: str = "subtitle",
) -> Dict[str, Any]:
    rich_content = json.dumps(
        {
            "styles": [
                {
                    "fill": {
                        "alpha": 1.0,
                        "content": {
                            "render_type": "solid",
                            "solid": {"alpha": 1.0, "color": color_rgb},
                        },
                    },
                    "font": {"id": "", "path": ""},
                    "range": [0, len(txt)],
                    "size": font_size,
                    "bold": True,
                    "strokes": [
                        {
                            "alpha": 1.0,
                            "content": {
                                "render_type": "solid",
                                "solid": {"alpha": 1.0, "color": stroke_rgb},
                            },
                            "width": 0.08,
                        }
                    ],
                }
            ],
            "text": txt,
        },
        ensure_ascii=False,
    )
    return {
        "alignment": 1,
        "alpha": 1.0,
        "background_alpha": 1.0,
        "background_color": "",
        "bold_width": 0.0,
        "border_alpha": 1.0,
        "border_color": "#3B2314",
        "border_width": 0.08,
        "check_flag": 7,
        "content": rich_content,
        "font_category_name": "",
        "font_name": "",
        "font_path": "",
        "font_size": font_size,
        "global_alpha": 1.0,
        "has_shadow": True,
        "id": tid,
        "italic_degree": 0,
        "shadow_alpha": 0.85,
        "shadow_angle": -45.0,
        "shadow_color": "#000000",
        "shadow_distance": 4.0,
        "shadow_smoothing": 0.45,
        "style_name": "",
        "text_color": hex_color,
        "text_size": int(round(font_size * 4)),
        "type": text_type,
        "typesetting": 0,
    }


def _update_root_meta_info(draft_root: Path, entry: Dict[str, Any]) -> None:
    """Updates macOS JianYing Pro root_meta_info.json if present and writable."""
    rmi_path = draft_root / "root_meta_info.json"
    if not rmi_path.is_file():
        return
    try:
        rmi = json.loads(rmi_path.read_text(encoding="utf-8"))
        stores = rmi.get("all_draft_store")
        if not isinstance(stores, list):
            return
        draft_fold = entry["draft_fold_path"]
        draft_name = entry["draft_name"]
        new_stores = [
            s for s in stores
            if s.get("draft_fold_path") != draft_fold and s.get("draft_name") != draft_name
        ]
        new_stores.insert(0, entry)
        rmi["all_draft_store"] = new_stores
        rmi_path.write_text(json.dumps(rmi, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    except Exception:
        pass


def _stage_media_into_draft(
    src_path: Path,
    res_dir: Path,
    used_names: Dict[str, str],
) -> Path:
    """Copies or APFS-clones media into the draft Resources/local folder so sandboxed JianYing can read it."""
    if not src_path.is_file():
        return src_path
    try:
        if src_path.resolve().parent == res_dir.resolve():
            return src_path
    except Exception:
        pass

    res_dir.mkdir(parents=True, exist_ok=True)
    src_str = str(src_path)
    fname = src_path.name
    if fname in used_names and used_names[fname] != src_str:
        digest = hashlib.md5(src_str.encode("utf-8")).hexdigest()[:8]
        fname = f"{digest}_{fname}"
    used_names[fname] = src_str

    dst = res_dir / fname
    src_sz = src_path.stat().st_size
    if not (dst.is_file() and dst.stat().st_size == src_sz):
        res = subprocess.run(["cp", "-c", src_str, str(dst)], capture_output=True)
        if res.returncode != 0:
            shutil.copy2(src_str, dst)
    try:
        os.chmod(dst, 0o644)
    except OSError:
        pass
    return dst


def export_to_jianying_draft(
    timeline_data: Dict[str, Any] | str | Path,
    draft_name: Optional[str] = None,
    output_dir: Optional[str | Path] = None,
    cover_path: Optional[str | Path] = None,
    bundle_media: bool = True,
) -> Path:
    """
    Exports a VlogCraft timeline into a native macOS JianYing Pro (11.x) draft project.
    """
    if isinstance(timeline_data, (str, Path)):
        with open(timeline_data, "r", encoding="utf-8") as f:
            timeline = json.load(f)
    else:
        timeline = timeline_data

    name = draft_name or f"VlogCraft_{int(time.time())}"
    draft_root = Path(output_dir) if output_dir else get_default_jianying_draft_root()
    target_draft_dir = draft_root / name
    try:
        target_draft_dir.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        draft_root = Path("output/jianying_drafts").resolve()
        target_draft_dir = draft_root / name
        target_draft_dir.mkdir(parents=True, exist_ok=True)
        print(f"Note: Saved to workspace drafts directory ({target_draft_dir}) due to filesystem permissions.")

    timelines_dir = target_draft_dir / "Timelines"
    if timelines_dir.is_dir() and not (target_draft_dir / ".locked").exists():
        shutil.rmtree(timelines_dir, ignore_errors=True)

    res_dir = target_draft_dir / "Resources" / "local"
    used_staged_names: Dict[str, str] = {}

    canvas = timeline.get("canvas", {})
    w = int(canvas.get("width", 1080))
    h = int(canvas.get("height", 1920))
    fps = float(canvas.get("fps", 30.0))

    tracks_in = timeline.get("tracks", {})
    video_clips = tracks_in.get("video", [])
    overlay_clips = tracks_in.get("video_overlays", [])
    audio_clips = tracks_in.get("audio", [])
    captions = tracks_in.get("captions", [])
    overlays = tracks_in.get("overlays", [])

    materials = _empty_materials()
    media_pool_items: List[Dict[str, Any]] = []
    virtual_children: List[Dict[str, str]] = []
    probe_cache: Dict[str, Dict[str, Any]] = {}
    path_to_vid: Dict[str, Tuple[str, str, int]] = {}
    path_to_aud: Dict[str, Tuple[str, str, int]] = {}

    now_s = int(time.time())
    now_us = int(time.time() * 1_000_000)

    def _safe_probe(src_p: str) -> Dict[str, Any]:
        if src_p not in probe_cache:
            try:
                probe_cache[src_p] = probe_file(src_p)
            except Exception:
                probe_cache[src_p] = {}
        return probe_cache[src_p]

    def _register_video(clip: Dict[str, Any]) -> Tuple[str, int]:
        src_p = str(Path(clip["src"]).resolve())
        if src_p in path_to_vid:
            return path_to_vid[src_p][0], path_to_vid[src_p][2]
        vid_id = _new_uuid()
        local_id = str(uuid.uuid4())
        p_info = _safe_probe(src_p)
        staged_p = str(_stage_media_into_draft(Path(src_p), res_dir, used_staged_names)) if bundle_media else src_p
        src_w = int(p_info.get("display_width") or p_info.get("width") or w)
        src_h = int(p_info.get("display_height") or p_info.get("height") or h)
        min_span = float(clip.get("in", 0.0)) + float(clip.get("duration", 1.0))
        src_dur_s = max(min_span, float(p_info.get("duration") or min_span))
        has_audio = float(p_info.get("audio_duration") or 0.0) > 0.05
        dur_us = _us(src_dur_s)

        materials["videos"].append(
            _make_video_material(vid_id, local_id, staged_p, src_w, src_h, dur_us, has_audio)
        )
        media_pool_items.append({
            "ai_group_type": "",
            "create_time": now_s,
            "duration": dur_us,
            "enter_from": 0,
            "extra_info": Path(src_p).name,
            "file_Path": staged_p,
            "height": src_h,
            "id": local_id,
            "import_time": now_s,
            "import_time_ms": now_us,
            "item_source": 1,
            "material_color_tag": "",
            "md5": "",
            "metetype": "video",
            "roughcut_time_range": {"duration": dur_us, "start": 0},
            "sub_time_range": {"duration": -1, "start": -1},
            "type": 0,
            "width": src_w,
        })
        virtual_children.append({"child_id": local_id, "parent_id": ""})
        path_to_vid[src_p] = (vid_id, local_id, dur_us)
        return vid_id, dur_us

    def _register_audio(a_clip: Dict[str, Any]) -> Tuple[str, int]:
        src_p = str(Path(a_clip["src"]).resolve())
        if src_p in path_to_aud:
            return path_to_aud[src_p][0], path_to_aud[src_p][2]
        aud_id = _new_uuid()
        local_id = str(uuid.uuid4())
        p_info = _safe_probe(src_p)
        staged_p = str(_stage_media_into_draft(Path(src_p), res_dir, used_staged_names)) if bundle_media else src_p
        fallback_dur = float(a_clip.get("out") or a_clip.get("duration") or 60.0)
        src_dur_s = max(fallback_dur, float(p_info.get("audio_duration") or p_info.get("duration") or fallback_dur))
        dur_us = _us(src_dur_s)

        materials["audios"].append(_make_audio_material(aud_id, local_id, staged_p, dur_us))
        media_pool_items.append({
            "ai_group_type": "",
            "create_time": now_s,
            "duration": dur_us,
            "enter_from": 0,
            "extra_info": Path(src_p).name,
            "file_Path": staged_p,
            "height": 0,
            "id": local_id,
            "import_time": now_s,
            "import_time_ms": now_us,
            "item_source": 1,
            "material_color_tag": "",
            "md5": "",
            "metetype": "music",
            "roughcut_time_range": {"duration": -1, "start": -1},
            "sub_time_range": {"duration": -1, "start": -1},
            "type": 0,
            "width": 0,
        })
        virtual_children.append({"child_id": local_id, "parent_id": ""})
        path_to_aud[src_p] = (aud_id, local_id, dur_us)
        return aud_id, dur_us

    def _add_video_extras(speed_val: float) -> List[str]:
        sp_id, ph_id, cv_id = _new_uuid(), _new_uuid(), _new_uuid()
        sc_id, mc_id, vs_id = _new_uuid(), _new_uuid(), _new_uuid()
        materials["speeds"].append({"curve_speed": None, "id": sp_id, "mode": 0, "speed": speed_val, "type": "speed"})
        materials["placeholder_infos"].append({"error_path": "", "error_text": "", "id": ph_id, "meta_type": "none", "res_path": "", "res_text": "", "type": "placeholder_info"})
        materials["canvases"].append({"album_image": "", "blur": 0.0, "color": "", "id": cv_id, "image": "", "image_id": "", "image_name": "", "source_platform": 0, "team_id": "", "type": "canvas_color"})
        materials["sound_channel_mappings"].append({"audio_channel_mapping": 0, "id": sc_id, "is_config_open": False, "type": ""})
        materials["material_colors"].append({"gradient_angle": 90.0, "gradient_colors": [], "gradient_percents": [], "height": 0.0, "id": mc_id, "is_color_clip": False, "is_gradient": False, "solid_color": "", "width": 0.0})
        materials["vocal_separations"].append({"choice": 0, "enter_from": "", "final_algorithm": "", "id": vs_id, "production_path": "", "removed_sounds": [], "time_range": None, "type": "vocal_separation"})
        return [sp_id, ph_id, cv_id, sc_id, mc_id, vs_id]

    def _add_audio_extras(speed_val: float) -> List[str]:
        sp_id, sc_id, vs_id = _new_uuid(), _new_uuid(), _new_uuid()
        materials["speeds"].append({"curve_speed": None, "id": sp_id, "mode": 0, "speed": speed_val, "type": "speed"})
        materials["sound_channel_mappings"].append({"audio_channel_mapping": 0, "id": sc_id, "is_config_open": False, "type": ""})
        materials["vocal_separations"].append({"choice": 0, "enter_from": "", "final_algorithm": "", "id": vs_id, "production_path": "", "removed_sounds": [], "time_range": None, "type": "vocal_separation"})
        return [sp_id, sc_id, vs_id]

    def _build_video_segment(clip: Dict[str, Any], seg_idx: int, track_idx: int) -> Tuple[Dict[str, Any], int]:
        vid_id, src_dur_us = _register_video(clip)
        spd = max(0.1, float(clip.get("speed", 1.0)))
        seg_start = _us(clip.get("start", 0.0))
        seg_dur = max(1, _us(clip.get("duration", 1.0)))
        seg_in = _us(clip.get("in", 0.0))
        src_span_s = max(0.05, float(clip.get("out", float(clip.get("in", 0.0)) + float(clip.get("duration", 1.0)) * spd)) - float(clip.get("in", 0.0)))
        src_span_us = min(max(1, _us(src_span_s)), max(1, src_dur_us - seg_in))
        z_scale = float(clip.get("zoom_end", clip.get("zoom", 1.0)) or 1.0)
        flip = bool(clip.get("rotate_180", False))
        vol = 0.0 if not clip.get("keep_audio", True) else 1.0
        gain_db = float(clip.get("audio_gain_db", 0.0) or 0.0)
        if vol > 0.0 and abs(gain_db) > 0.05:
            vol = min(10.0, round(10 ** (gain_db / 20.0), 3))

        seg = {
            "caption_info": None,
            "cartoon": False,
            "clip": {
                "alpha": 1.0,
                "flip": {"horizontal": flip, "vertical": flip},
                "rotation": 0.0,
                "scale": {"x": round(z_scale, 3), "y": round(z_scale, 3)},
                "transform": {"x": 0.0, "y": 0.0},
            },
            "color_correct_alg_result": "",
            "common_keyframes": [],
            "desc": "",
            "digital_human_template_group_id": "",
            "enable_adjust": True,
            "enable_adjust_mask": False,
            "enable_color_adjust_pro": False,
            "enable_color_correct_adjust": False,
            "enable_color_curves": True,
            "enable_color_match_adjust": False,
            "enable_color_wheels": True,
            "enable_hsl": False,
            "enable_hsl_curves": True,
            "enable_lut": True,
            "enable_mask_shadow": False,
            "enable_mask_stroke": False,
            "enable_smart_color_adjust": False,
            "enable_video_mask": True,
            "extra_material_refs": _add_video_extras(spd),
            "group_id": "",
            "hdr_settings": {"intensity": 1.0, "mode": 1, "nits": 1000},
            "id": _new_uuid(),
            "intensifies_audio": False,
            "is_loop": False,
            "is_placeholder": False,
            "is_tone_modify": False,
            "keyframe_refs": [],
            "last_nonzero_volume": max(1.0, vol),
            "lyric_keyframes": None,
            "material_id": vid_id,
            "raw_segment_id": "",
            "render_index": seg_idx,
            "render_timerange": {"duration": 0, "start": 0},
            "responsive_layout": {"enable": False, "horizontal_pos_layout": 0, "size_layout": 0, "target_follow": "", "vertical_pos_layout": 0},
            "reverse": False,
            "segment_color_tag": "",
            "source": "segmentsourcenormal",
            "source_timerange": {"duration": src_span_us, "start": seg_in},
            "speed": spd,
            "state": 0,
            "target_timerange": {"duration": seg_dur, "start": seg_start},
            "template_id": "",
            "template_scene": "default",
            "track_attribute": 0,
            "track_render_index": track_idx,
            "uniform_scale": {"on": True, "value": 1.0},
            "visible": True,
            "volume": vol,
        }
        return seg, seg_start + seg_dur

    tracks_out: List[Dict[str, Any]] = []
    total_us = 0
    track_render_idx = 0

    # 1. Main video track (strictly non-overlapping, attribute=0)
    if video_clips:
        main_segs = []
        cursor_us = 0
        for idx, clip in enumerate(video_clips):
            fixed_clip = dict(clip)
            desired_st = _us(fixed_clip.get("start", 0.0))
            if desired_st < cursor_us:
                fixed_clip["start"] = cursor_us / 1_000_000.0
            seg, end_us = _build_video_segment(fixed_clip, idx, track_render_idx)
            cursor_us = end_us
            total_us = max(total_us, end_us)
            main_segs.append(seg)
        tracks_out.append({
            "attribute": 0,
            "flag": 0,
            "id": _new_uuid(),
            "is_default_name": True,
            "name": "",
            "segments": main_segs,
            "type": "video",
        })
        track_render_idx += 1

    # 2. Picture-in-picture / cutaway / ProRes overlay tracks (packed into non-overlapping lanes)
    if overlay_clips:
        raw_ov_segs = []
        for idx, ov in enumerate(overlay_clips):
            seg, end_us = _build_video_segment(ov, idx, track_render_idx)
            total_us = max(total_us, end_us)
            raw_ov_segs.append(seg)
        for lane in _pack_into_lanes(raw_ov_segs):
            for s_idx, seg in enumerate(lane):
                seg["render_index"] = s_idx
                seg["track_render_index"] = track_render_idx
            tracks_out.append({
                "attribute": 0,
                "flag": 2,
                "id": _new_uuid(),
                "is_default_name": True,
                "name": "",
                "segments": lane,
                "type": "video",
            })
            track_render_idx += 1

    # 3. Audio tracks (BGM, VO, SFX packed into non-overlapping lanes)
    if audio_clips:
        raw_aud_segs = []
        for idx, a_clip in enumerate(audio_clips):
            aud_id, src_dur_us = _register_audio(a_clip)
            in_s = float(a_clip.get("in", 0.0))
            if "duration" in a_clip:
                dur_s = float(a_clip["duration"])
            else:
                dur_s = max(0.05, float(a_clip.get("out", src_dur_us / 1_000_000.0)) - in_s)
            dur_us = min(max(1, _us(dur_s)), max(1, src_dur_us - _us(in_s)))
            st_us = _us(a_clip.get("start", 0.0))
            if "volume" in a_clip:
                vol = float(a_clip["volume"])
            else:
                vol = min(4.0, round(math.pow(10.0, float(a_clip.get("gain_db", 0.0)) / 20.0), 3))
            raw_aud_segs.append({
                "caption_info": None,
                "cartoon": False,
                "clip": None,
                "color_correct_alg_result": "",
                "common_keyframes": [],
                "desc": "",
                "digital_human_template_group_id": "",
                "extra_material_refs": _add_audio_extras(1.0),
                "group_id": "",
                "id": _new_uuid(),
                "intensifies_audio": False,
                "is_loop": False,
                "is_tone_modify": False,
                "keyframe_refs": [],
                "last_nonzero_volume": max(0.1, vol),
                "lyric_keyframes": None,
                "material_id": aud_id,
                "raw_segment_id": "",
                "render_index": idx,
                "render_timerange": {"duration": 0, "start": 0},
                "reverse": False,
                "segment_color_tag": "",
                "source": "segmentsourcenormal",
                "source_timerange": {"duration": dur_us, "start": _us(in_s)},
                "speed": 1.0,
                "state": 0,
                "target_timerange": {"duration": dur_us, "start": st_us},
                "template_id": "",
                "template_scene": "default",
                "track_attribute": 0,
                "track_render_index": track_render_idx,
                "visible": True,
                "volume": vol,
            })
            total_us = max(total_us, st_us + dur_us)
        for lane in _pack_into_lanes(raw_aud_segs):
            for s_idx, seg in enumerate(lane):
                seg["render_index"] = s_idx
                seg["track_render_index"] = track_render_idx
            tracks_out.append({
                "attribute": 0,
                "flag": 0,
                "id": _new_uuid(),
                "is_default_name": True,
                "name": "",
                "segments": lane,
                "type": "audio",
            })
            track_render_idx += 1

    def _build_text_segment(txt: str, st_us: int, du_us: int, font_size: float, color_rgb: List[float], hex_c: str, y_pos: float, t_type: str) -> Dict[str, Any]:
        tid = _new_uuid()
        materials["texts"].append(
            _make_text_material(tid, txt, font_size, color_rgb, hex_c, [0.231, 0.137, 0.078], text_type=t_type)
        )
        return {
            "caption_info": None,
            "cartoon": False,
            "clip": {
                "alpha": 1.0,
                "flip": {"horizontal": False, "vertical": False},
                "rotation": 0.0,
                "scale": {"x": 1.0, "y": 1.0},
                "transform": {"x": 0.0, "y": y_pos},
            },
            "common_keyframes": [],
            "desc": "",
            "enable_adjust": False,
            "extra_material_refs": [],
            "group_id": "",
            "id": _new_uuid(),
            "keyframe_refs": [],
            "material_id": tid,
            "render_index": 14000,
            "source_timerange": None,
            "speed": 1.0,
            "target_timerange": {"duration": du_us, "start": st_us},
            "track_attribute": 0,
            "track_render_index": 0,
            "uniform_scale": {"on": True, "value": 1.0},
            "visible": True,
            "volume": 1.0,
        }

    # 4. Captions track (packed into non-overlapping lanes)
    if captions:
        raw_cap_segs = []
        for c in captions:
            txt = (c.get("text") or "").strip()
            if not txt:
                continue
            is_child = c.get("style") == "child_hi"
            c_rgb = [1.0, 0.941, 0.4] if is_child else [1.0, 1.0, 1.0]
            hex_c = "#FFF066" if is_child else "#FFFFFF"
            f_sz = 9.0 if is_child else 7.5
            st_us = _us(c["start"])
            du_us = max(200_000, _us(c["end"]) - st_us)
            total_us = max(total_us, st_us + du_us)
            raw_cap_segs.append(_build_text_segment(txt, st_us, du_us, f_sz, c_rgb, hex_c, -0.55, "subtitle"))
        for lane in _pack_into_lanes(raw_cap_segs):
            for s_idx, seg in enumerate(lane):
                seg["render_index"] = 14000 + s_idx
                seg["track_render_index"] = track_render_idx
            tracks_out.append({
                "attribute": 0,
                "flag": 1,
                "id": _new_uuid(),
                "is_default_name": True,
                "name": "",
                "segments": lane,
                "type": "text",
            })
            track_render_idx += 1

    # 5. Text overlays (when timeline carries legacy text overlays)
    raw_ov_texts = []
    for ov in overlays:
        txt = (ov.get("text") or "").strip()
        if not txt:
            continue
        is_title = ov.get("type") == "title_card"
        c_rgb = [1.0, 1.0, 1.0] if is_title else [1.0, 0.878, 0.4]
        hex_c = "#FFFFFF" if is_title else "#FFE066"
        st_us = _us(float(ov.get("start", 0.4)))
        du_us = max(500_000, _us(float(ov.get("end", 3.5))) - st_us)
        total_us = max(total_us, st_us + du_us)
        raw_ov_texts.append(_build_text_segment(txt, st_us, du_us, 12.0 if is_title else 9.5, c_rgb, hex_c, 0.65, "text"))
    if raw_ov_texts:
        for lane in _pack_into_lanes(raw_ov_texts):
            for s_idx, seg in enumerate(lane):
                seg["render_index"] = 15000 + s_idx
                seg["track_render_index"] = track_render_idx
            tracks_out.append({
                "attribute": 0,
                "flag": 1,
                "id": _new_uuid(),
                "is_default_name": True,
                "name": "",
                "segments": lane,
                "type": "text",
            })
            track_render_idx += 1

    draft_id = _new_uuid()
    plat = _platform_info()
    draft_info = {
        "canvas_config": {"background": None, "height": h, "ratio": "original", "width": w},
        "color_space": 0,
        "config": {
            "adjust_max_index": 1, "attachment_info": [], "combination_max_index": 1,
            "export_range": None, "extract_audio_last_index": 1, "lyrics_recognition_id": "",
            "lyrics_sync": True, "lyrics_taskinfo": [], "maintrack_adsorb": True,
            "material_save_mode": 1 if bundle_media else 0, "multi_language_current": "none", "multi_language_list": [],
            "multi_language_main": "none", "multi_language_mode": "none",
            "original_sound_last_index": 1, "record_audio_last_index": 1, "sticker_max_index": 1,
            "subtitle_keywords_config": None, "subtitle_recognition_id": "", "subtitle_sync": True,
            "subtitle_taskinfo": [], "system_font_list": [], "use_float_render": False,
            "video_mute": False, "voice_change_sync": False, "zoom_info_params": None,
        },
        "cover": None,
        "create_time": 0,
        "draft_type": "video",
        "duration": total_us,
        "extra_info": None,
        "fps": fps,
        "free_render_index_mode_on": False,
        "function_assistant_info": {
            "audio_noise_segid_list": [], "auto_adjust": False, "auto_adjust_fixed": False,
            "auto_adjust_fixed_value": 50.0, "auto_adjust_segid_list": [], "auto_caption": False,
            "auto_caption_segid_list": [], "auto_caption_template_id": "", "caption_opt": False,
            "caption_opt_segid_list": [], "color_correction": False, "color_correction_fixed": False,
            "color_correction_fixed_value": 50.0, "color_correction_segid_list": [],
            "deflicker_segid_list": [], "enhance_quality": False, "enhance_quality_fixed": False,
            "enhance_quality_segid_list": [], "enhance_voice_segid_list": [], "enhande_voice": False,
            "enhande_voice_fixed": False, "eye_correction": False, "eye_correction_segid_list": [],
            "fixed_rec_applied": False, "fps": {"den": 1, "num": 0}, "normalize_loudness": False,
            "normalize_loudness_audio_denoise_segid_list": [], "normalize_loudness_fixed": False,
            "normalize_loudness_segid_list": [], "retouch": False, "retouch_fixed": False,
            "retouch_segid_list": [], "smart_rec_applied": False, "smart_segid_list": [],
            "smooth_slow_motion": False, "smooth_slow_motion_fixed": False, "video_noise_segid_list": [],
        },
        "group_container": None,
        "id": draft_id,
        "is_drop_frame_timecode": False,
        "keyframe_graph_list": [],
        "keyframes": {k: [] for k in ("adjusts", "audios", "effects", "filters", "handwrites", "stickers", "texts", "videos")},
        "last_modified_platform": plat,
        "lyrics_effects": [],
        "materials": materials,
        "mixed_track_mode_on": False,
        "mutable_config": None,
        "name": "",
        "new_version": "179.0.0",
        "path": "",
        "platform": plat,
        "relationships": [],
        "render_index_track_mode_on": False,
        "retouch_cover": None,
        "smart_ads_info": {"draft_url": "", "page_from": "", "routine": ""},
        "source": "default",
        "static_cover_image_path": "",
        "time_marks": None,
        "tracks": tracks_out,
        "uneven_animation_template_info": {"composition": "", "content": "", "order": "", "sub_template_info_list": []},
        "update_time": 0,
        "version": 360000,
    }

    info_text = json.dumps(draft_info, ensure_ascii=False, separators=(",", ":"))
    info_bytes_len = len(info_text.encode("utf-8"))
    for fname in ("draft_info.json", "draft_info.json.bak", "draft_content.json", "template-2.tmp"):
        (target_draft_dir / fname).write_text(info_text, encoding="utf-8")

    has_cover = _generate_draft_cover(target_draft_dir / "draft_cover.jpg", cover_path, video_clips)

    draft_meta_info = {
        "cloud_draft_cover": False,
        "cloud_draft_sync": False,
        "cloud_package_completed_time": "",
        "draft_cloud_capcut_purchase_info": "",
        "draft_cloud_last_action_download": False,
        "draft_cloud_package_type": "",
        "draft_cloud_purchase_info": "",
        "draft_cloud_template_id": "",
        "draft_cloud_tutorial_info": "",
        "draft_cloud_videocut_purchase_info": "",
        "draft_cover": "draft_cover.jpg" if has_cover else "",
        "draft_deeplink_url": "",
        "draft_enterprise_info": {"draft_enterprise_extra": "", "draft_enterprise_id": "", "draft_enterprise_name": "", "enterprise_material": []},
        "draft_fold_path": str(target_draft_dir),
        "draft_id": draft_id,
        "draft_is_ae_produce": False,
        "draft_is_ai_packaging_used": False,
        "draft_is_ai_shorts": False,
        "draft_is_ai_translate": False,
        "draft_is_article_video_draft": False,
        "draft_is_cloud_temp_draft": False,
        "draft_is_from_deeplink": "false",
        "draft_is_invisible": False,
        "draft_is_pippit_draft": False,
        "draft_is_web_article_video": False,
        "draft_materials": [
            {"type": 0, "value": media_pool_items},
            {"type": 1, "value": []},
            {"type": 2, "value": []},
            {"type": 3, "value": []},
            {"type": 6, "value": []},
            {"type": 7, "value": []},
        ],
        "draft_materials_copied_info": [],
        "draft_name": name,
        "draft_need_rename_folder": False,
        "draft_new_version": "",
        "draft_removable_storage_device": "",
        "draft_root_path": str(draft_root),
        "draft_segment_extra_info": [],
        "draft_timeline_materials_size_": info_bytes_len,
        "draft_type": "",
        "draft_web_article_video_enter_from": "",
        "pippit_avatar_url": "",
        "pippit_extra_info": "",
        "pippit_id": "",
        "pippit_user_name": "",
        "tm_draft_cloud_completed": "",
        "tm_draft_cloud_entry_id": -1,
        "tm_draft_cloud_modified": 0,
        "tm_draft_cloud_parent_entry_id": -1,
        "tm_draft_cloud_space_id": -1,
        "tm_draft_cloud_user_id": -1,
        "tm_draft_create": now_us,
        "tm_draft_modified": now_us,
        "tm_draft_removed": 0,
        "tm_duration": total_us,
    }
    (target_draft_dir / "draft_meta_info.json").write_text(
        json.dumps(draft_meta_info, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )

    virtual_store = {
        "draft_materials": [],
        "draft_virtual_store": [
            {"type": 0, "value": [{"creation_time": 0, "display_name": "", "filter_type": 0, "id": "", "import_time": 0, "import_time_us": 0, "material_color_tag": "", "sort_sub_type": 0, "sort_type": 0, "subdraft_filter_type": 0}]},
            {"type": 1, "value": virtual_children},
            {"type": 2, "value": []},
        ],
    }
    (target_draft_dir / "draft_virtual_store.json").write_text(
        json.dumps(virtual_store, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )

    tl_id = _new_uuid()
    (target_draft_dir / "draft_settings").write_text(
        f"[General]\ncloud_last_modify_platform=mac\ndraft_create_time={now_s}\ndraft_last_edit_time={now_s}\nenable10bit_render=false\n",
        encoding="utf-8",
    )
    (target_draft_dir / "performance_opt_info.json").write_text(
        '{"manual_cancle_precombine_segs":null,"need_auto_precombine_segs":null}',
        encoding="utf-8",
    )
    (target_draft_dir / "draft_agency_config.json").write_text(
        '{"is_auto_agency_enabled":false,"is_auto_agency_popup":false,"is_single_agency_mode":false,"marterials":null,"use_converter":false,"video_resolution":720}',
        encoding="utf-8",
    )
    (target_draft_dir / "timeline_layout.json").write_text(
        json.dumps({
            "activeTimeline": tl_id,
            "dockItems": [{"dockIndex": 0, "ratio": 1, "timelineIds": [tl_id], "timelineNames": [tl_id]}],
            "layoutOrientation": 1,
        }, separators=(",", ":")),
        encoding="utf-8",
    )
    common_dir = target_draft_dir / "common_attachment"
    common_dir.mkdir(exist_ok=True)
    (common_dir / "attachment_pc_timeline.json").write_text(
        '{"reference_lines_config":{"horizontal_lines":[],"is_lock":false,"is_visible":false,"vertical_lines":[]}}',
        encoding="utf-8",
    )
    (common_dir / "attachment_id_mapping.json").write_text(
        '{"id_mapping":{"mapping":[],"next_index":1000,"version":"1.0.0"}}',
        encoding="utf-8",
    )

    _update_root_meta_info(draft_root, {
        "cloud_draft_cover": False,
        "cloud_draft_sync": False,
        "draft_cloud_last_action_download": False,
        "draft_cloud_purchase_info": "",
        "draft_cloud_template_id": "",
        "draft_cloud_tutorial_info": "",
        "draft_cloud_videocut_purchase_info": "",
        "draft_cover": str(target_draft_dir / "draft_cover.jpg") if has_cover else "",
        "draft_fold_path": str(target_draft_dir),
        "draft_id": draft_id,
        "draft_is_ai_shorts": False,
        "draft_is_cloud_temp_draft": False,
        "draft_is_infinite_canvas_draft": False,
        "draft_is_invisible": False,
        "draft_is_pippit_draft": False,
        "draft_is_web_article_video": False,
        "draft_json_file": str(target_draft_dir / "draft_info.json"),
        "draft_name": name,
        "draft_new_version": "",
        "draft_root_path": str(draft_root),
        "draft_timeline_materials_size": info_bytes_len,
        "draft_type": "",
        "draft_web_article_video_enter_from": "",
        "pippit_avatar_url": "",
        "pippit_extra_info": "",
        "pippit_id": "",
        "pippit_user_name": "",
        "streaming_edit_draft_ready": True,
        "tm_draft_cloud_completed": "",
        "tm_draft_cloud_entry_id": -1,
        "tm_draft_cloud_modified": 0,
        "tm_draft_cloud_parent_entry_id": -1,
        "tm_draft_cloud_space_id": -1,
        "tm_draft_cloud_user_id": -1,
        "tm_draft_create": now_us,
        "tm_draft_modified": now_us,
        "tm_draft_removed": 0,
        "tm_duration": total_us,
    })

    return target_draft_dir
