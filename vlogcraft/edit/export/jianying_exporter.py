import hashlib
import json
import os
import platform
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ...collect.probe import probe_file

_ALL_MATERIAL_KEYS = (
    "ai_translates",
    "audio_balances",
    "audio_effects",
    "audio_fades",
    "audio_pannings",
    "audio_pitch_shifts",
    "audio_track_indexes",
    "audios",
    "beats",
    "canvases",
    "chromas",
    "color_curves",
    "common_mask",
    "digital_human_model_dressing",
    "digital_humans",
    "drafts",
    "effects",
    "flowers",
    "green_screens",
    "handwrites",
    "hsl",
    "hsl_curves",
    "images",
    "log_color_wheels",
    "loudnesses",
    "manual_beautys",
    "manual_deformations",
    "material_animations",
    "material_colors",
    "multi_language_refs",
    "placeholder_infos",
    "placeholders",
    "plugin_effects",
    "primary_color_wheels",
    "realtime_denoises",
    "shapes",
    "smart_crops",
    "smart_relights",
    "sound_channel_mappings",
    "speeds",
    "stickers",
    "tail_leaders",
    "text_templates",
    "texts",
    "time_marks",
    "transitions",
    "video_effects",
    "video_radius",
    "video_shadows",
    "video_strokes",
    "video_trackings",
    "videos",
    "vocal_beautifys",
    "vocal_separations",
)

_STANDARD_SUBDIRS = (
    "Resources/audioAlg",
    "Resources/videoAlg",
    "Resources/digitalHuman/video",
    "Resources/digitalHuman/bsinfo",
    "Resources/digitalHuman/audio",
    "adjust_mask",
    "common_attachment",
    "matting",
    "qr_upload",
    "smart_crop",
    "subdraft",
)


def get_default_jianying_draft_root() -> Path:
    """Returns macOS JianYing Pro default draft directory if exists."""
    home = Path.home()
    mac_draft = home / "Movies" / "JianyingPro" / "User Data" / "Projects" / "com.lveditor.draft"
    if mac_draft.exists():
        return mac_draft
    return Path("output/jianying_drafts")


def _us(sec: float) -> int:
    return int(round(float(sec) * 1_000_000))


def _new_uuid() -> str:
    return str(uuid.uuid4()).upper()


def _hex_to_rgb_floats(hex_color: str) -> List[float]:
    cleaned = (hex_color or "#FFFFFF").strip().lstrip("#")
    if len(cleaned) != 6:
        return [1.0, 1.0, 1.0]
    try:
        r = int(cleaned[0:2], 16) / 255.0
        g = int(cleaned[2:4], 16) / 255.0
        b = int(cleaned[4:6], 16) / 255.0
        return [round(r, 6), round(g, 6), round(b, 6)]
    except ValueError:
        return [1.0, 1.0, 1.0]


def _default_clip_transform(x: float = 0.0, y: float = 0.0, rotation: float = 0.0) -> Dict[str, Any]:
    return {
        "alpha": 1.0,
        "flip": {"horizontal": False, "vertical": False},
        "rotation": float(rotation),
        "scale": {"x": 1.0, "y": 1.0},
        "transform": {"x": float(x), "y": float(y)},
    }


def _default_crop() -> Dict[str, float]:
    return {
        "lower_left_x": 0.0,
        "lower_left_y": 1.0,
        "lower_right_x": 1.0,
        "lower_right_y": 1.0,
        "upper_left_x": 0.0,
        "upper_left_y": 0.0,
        "upper_right_x": 1.0,
        "upper_right_y": 0.0,
    }


def _platform_info() -> Dict[str, Any]:
    mac_ver = platform.mac_ver()[0] or "14.0"
    return {
        "app_id": 3704,
        "app_source": "lv",
        "app_version": "10.2.0",
        "device_id": "",
        "hard_disk_id": "",
        "mac_address": "",
        "os": "mac",
        "os_version": mac_ver,
    }


def _create_base_draft_content(
    draft_content_id: str,
    width: int,
    height: int,
    fps: float,
    total_us: int,
) -> Dict[str, Any]:
    plat = _platform_info()
    materials = {k: [] for k in _ALL_MATERIAL_KEYS}
    return {
        "canvas_config": {
            "background": None,
            "height": int(height),
            "ratio": "original",
            "width": int(width),
        },
        "color_space": 0,
        "config": {
            "adjust_max_index": 1,
            "attachment_info": [],
            "combination_max_index": 1,
            "export_range": None,
            "extract_audio_last_index": 1,
            "lyrics_recognition_id": "",
            "lyrics_sync": True,
            "lyrics_taskinfo": [],
            "maintrack_adsorb": True,
            "material_save_mode": 0,
            "multi_language_current": "none",
            "multi_language_list": [],
            "multi_language_main": "none",
            "multi_language_mode": "none",
            "original_sound_last_index": 1,
            "record_audio_last_index": 1,
            "sticker_max_index": 1,
            "subtitle_keywords_config": None,
            "subtitle_recognition_id": "",
            "subtitle_sync": True,
            "subtitle_taskinfo": [],
            "system_font_list": [],
            "use_float_render": False,
            "video_mute": False,
            "zoom_info_params": None,
        },
        "cover": None,
        "create_time": 0,
        "draft_type": "video",
        "duration": int(total_us),
        "extra_info": None,
        "fps": float(fps),
        "free_render_index_mode_on": False,
        "function_assistant_info": {
            "audio_noise_segid_list": [],
            "auto_adjust": False,
            "auto_adjust_fixed": False,
            "auto_adjust_fixed_value": 50.0,
            "auto_adjust_segid_list": [],
            "auto_caption": False,
            "auto_caption_segid_list": [],
            "auto_caption_template_id": "",
            "caption_opt": False,
            "caption_opt_segid_list": [],
            "color_correction": False,
            "color_correction_fixed": False,
            "color_correction_fixed_value": 50.0,
            "color_correction_segid_list": [],
            "deflicker_segid_list": [],
            "enhance_quality": False,
            "enhance_quality_fixed": False,
            "enhance_quality_segid_list": [],
            "enhance_voice_segid_list": [],
            "enhande_voice": False,
            "enhande_voice_fixed": False,
            "eye_correction": False,
            "eye_correction_segid_list": [],
            "fixed_rec_applied": False,
            "fps": {"den": 1, "num": 0},
            "normalize_loudness": False,
            "normalize_loudness_audio_denoise_segid_list": [],
            "normalize_loudness_fixed": False,
            "normalize_loudness_segid_list": [],
            "retouch": False,
            "retouch_fixed": False,
            "retouch_segid_list": [],
            "smart_rec_applied": False,
            "smart_segid_list": [],
            "smooth_slow_motion": False,
            "smooth_slow_motion_fixed": False,
            "video_noise_segid_list": [],
        },
        "group_container": None,
        "id": draft_content_id,
        "is_drop_frame_timecode": False,
        "keyframe_graph_list": [],
        "keyframes": {
            "adjusts": [],
            "audios": [],
            "effects": [],
            "filters": [],
            "handwrites": [],
            "stickers": [],
            "texts": [],
            "videos": [],
        },
        "last_modified_platform": dict(plat),
        "lyrics_effects": [],
        "materials": materials,
        "mutable_config": None,
        "name": "",
        "new_version": "75.0.0",
        "path": "",
        "platform": dict(plat),
        "relationships": [],
        "render_index_track_mode_on": False,
        "retouch_cover": None,
        "smart_ads_info": {"draft_url": "", "page_from": "", "routine": ""},
        "source": "default",
        "static_cover_image_path": "",
        "time_marks": None,
        "tracks": [],
        "uneven_animation_template_info": {
            "composition": "",
            "content": "",
            "order": "",
            "sub_template_info_list": [],
        },
        "update_time": 0,
        "version": 360000,
    }


def _materialize_media(
    src_path: Path,
    media_dir: Path,
    use_inline: bool,
    cache: Dict[Path, Tuple[Path, int]],
) -> Tuple[Path, int]:
    """Resolve media file path, optionally APFS-cloning into Resources/media for macOS sandbox access."""
    resolved = src_path.resolve()
    if resolved in cache:
        return cache[resolved]

    size_bytes = resolved.stat().st_size if resolved.is_file() else 0
    if not use_inline or not resolved.is_file():
        cache[resolved] = (resolved, size_bytes)
        return cache[resolved]

    media_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.md5(str(resolved).encode("utf-8")).hexdigest()[:8]
    dst = (media_dir / f"{digest}_{resolved.name}").resolve()

    need_copy = True
    if dst.is_file() and dst.stat().st_size == size_bytes:
        need_copy = False

    if need_copy:
        if dst.exists():
            dst.unlink()
        cloned = False
        if platform.system() == "Darwin":
            res = subprocess.run(
                ["cp", "-c", str(resolved), str(dst)],
                capture_output=True,
                text=True,
            )
            cloned = res.returncode == 0 and dst.is_file()
        if not cloned:
            shutil.copy2(resolved, dst)

    cache[resolved] = (dst, size_bytes)
    return cache[resolved]


def _make_companion_refs(
    materials: Dict[str, List[Dict[str, Any]]],
    *,
    speed_val: float = 1.0,
    include_speed: bool = True,
    include_canvas: bool = False,
    include_beats: bool = False,
    include_anim: bool = False,
    include_placeholder: bool = True,
    include_audio_maps: bool = True,
) -> List[str]:
    refs: List[str] = []

    if include_speed:
        speed_id = _new_uuid()
        materials["speeds"].append({
            "curve_speed": None,
            "id": speed_id,
            "mode": 0,
            "speed": float(speed_val),
            "type": "speed",
        })
        refs.append(speed_id)

    if include_placeholder:
        ph_id = _new_uuid()
        materials["placeholder_infos"].append({
            "error_path": "",
            "error_text": "",
            "id": ph_id,
            "meta_type": "none",
            "res_path": "",
            "res_text": "",
            "type": "placeholder_info",
        })
        refs.append(ph_id)

    if include_canvas:
        canvas_id = _new_uuid()
        materials["canvases"].append({
            "album_image": "",
            "blur": 0.0,
            "color": "",
            "id": canvas_id,
            "image": "",
            "image_id": "",
            "image_name": "",
            "source_platform": 0,
            "team_id": "",
            "type": "canvas_color",
        })
        refs.append(canvas_id)

    if include_beats:
        beat_id = _new_uuid()
        materials["beats"].append({
            "ai_beats": {"beat_speed_infos": [], "beats_path": "", "beats_url": "", "melody_path": "", "melody_percents": [0.0], "melody_url": ""},
            "enable_ai_beats": False,
            "gear": 404,
            "gear_count": 0,
            "id": beat_id,
            "mode": 404,
            "type": "beats",
            "user_beats": [],
            "user_delete_ai_beats": None,
        })
        refs.append(beat_id)

    if include_audio_maps:
        scm_id = _new_uuid()
        materials["sound_channel_mappings"].append({
            "audio_channel_mapping": 0,
            "id": scm_id,
            "is_config_open": False,
            "type": "",
        })
        refs.append(scm_id)

        vs_id = _new_uuid()
        materials["vocal_separations"].append({
            "choice": 0,
            "id": vs_id,
            "production_path": "",
            "removed_sounds": [],
            "time_range": None,
            "type": "vocal_separation",
        })
        refs.append(vs_id)

    if include_anim:
        anim_id = _new_uuid()
        materials["material_animations"].append({
            "animations": [],
            "id": anim_id,
            "multi_language_current": "none",
            "type": "sticker_animation",
        })
        refs.append(anim_id)

    return refs


def _build_video_material(
    vid_id: str,
    local_mat_id: str,
    src_path: Path,
    width: int,
    height: int,
    duration_us: int,
    has_audio: bool,
) -> Dict[str, Any]:
    return {
        "audio_fade": None,
        "category_id": "",
        "category_name": "local",
        "check_flag": 63487,
        "crop": _default_crop(),
        "crop_ratio": "free",
        "crop_scale": 1.0,
        "duration": int(duration_us),
        "extra_type_option": 0,
        "formula_id": "",
        "freeze": None,
        "has_audio": bool(has_audio),
        "height": int(height),
        "id": vid_id,
        "intensifies_audio_path": "",
        "intensifies_path": "",
        "is_ai_generate_content": False,
        "is_copyright": False,
        "is_text_edit_overdub": False,
        "is_unified_beauty_mode": False,
        "local_id": "",
        "local_material_id": local_mat_id,
        "material_id": "",
        "material_name": src_path.name,
        "material_url": "",
        "matting": {
            "flag": 0,
            "has_use_quick_brush": False,
            "has_use_quick_eraser": False,
            "interactiveTime": [],
            "path": "",
            "strokes": [],
        },
        "media_path": "",
        "object_locked": None,
        "origin_material_id": "",
        "path": str(src_path),
        "picture_from": "none",
        "picture_set_category_id": "",
        "picture_set_category_name": "",
        "request_id": "",
        "reverse_intensifies_path": "",
        "reverse_path": "",
        "smart_motion": None,
        "source": 0,
        "source_platform": 0,
        "stable": {
            "matrix_path": "",
            "stable_level": 0,
            "time_range": {"duration": 0, "start": 0},
        },
        "team_id": "",
        "type": "video",
        "video_algorithm": {
            "algorithms": [],
            "deflicker": None,
            "motion_blur_config": None,
            "noise_reduction": None,
            "path": "",
            "quality_enhance": None,
            "time_range": None,
        },
        "width": int(width),
    }


def _build_audio_material(
    aid: str,
    local_mat_id: str,
    src_path: Path,
    duration_us: int,
    role: str,
) -> Dict[str, Any]:
    return {
        "app_id": 0,
        "category_id": "",
        "category_name": "local",
        "check_flag": 1,
        "copyright_limit_type": "none",
        "duration": int(duration_us),
        "effect_id": "",
        "formula_id": "",
        "id": aid,
        "intensifies_path": "",
        "is_ai_clone_tone": False,
        "is_ai_clone_tone_post": False,
        "is_text_edit_overdub": False,
        "is_ugc": False,
        "local_material_id": local_mat_id,
        "music_id": _new_uuid(),
        "name": src_path.name,
        "path": str(src_path),
        "query": "",
        "request_id": "",
        "resource_id": "",
        "search_id": "",
        "source_from": "",
        "source_platform": 0,
        "team_id": "",
        "text_id": "",
        "tone_category_id": "",
        "tone_category_name": "",
        "tone_effect_id": "",
        "tone_effect_name": "",
        "tone_platform": "",
        "tone_second_category_id": "",
        "tone_second_category_name": "",
        "tone_speaker": "",
        "tone_type": "",
        "type": "extract_music" if role == "bgm" else "music",
        "video_id": "",
        "wave_points": [],
    }


def _build_text_material(
    tid: str,
    text: str,
    font_size: float,
    hex_color: str,
    mat_type: str = "subtitle",
) -> Dict[str, Any]:
    rgb = _hex_to_rgb_floats(hex_color)
    content_obj = {
        "styles": [
            {
                "fill": {
                    "alpha": 1.0,
                    "content": {
                        "render_type": "solid",
                        "solid": {"alpha": 1.0, "color": rgb},
                    },
                },
                "font": {"id": "", "path": ""},
                "range": [0, len(text)],
                "size": float(font_size),
                "strokes": [
                    {
                        "content": {
                            "solid": {"alpha": 1.0, "color": [0.0, 0.0, 0.0]},
                        },
                        "width": 0.08,
                    }
                ],
            }
        ],
        "text": text,
    }
    return {
        "add_type": 0,
        "alignment": 1,
        "background_alpha": 1.0,
        "background_color": "",
        "background_height": 0.14,
        "background_horizontal_offset": 0.0,
        "background_round_radius": 0.0,
        "background_style": 0,
        "background_vertical_offset": 0.0,
        "background_width": 0.14,
        "base_content": "",
        "bold_width": 0.0,
        "border_alpha": 1.0,
        "border_color": "#000000",
        "border_width": 0.08,
        "caption_template_info": {
            "category_id": "",
            "category_name": "",
            "effect_id": "",
            "is_new": False,
            "path": "",
            "request_id": "",
            "resource_id": "",
            "resource_name": "",
            "source_platform": 0,
            "third_resource_id": "",
        },
        "check_flag": 7,
        "combo_info": {"text_templates": []},
        "content": json.dumps(content_obj, ensure_ascii=False),
        "fixed_height": -1.0,
        "fixed_width": -1.0,
        "font_category_id": "",
        "font_category_name": "",
        "font_id": "",
        "font_name": "",
        "font_path": "",
        "font_resource_id": "",
        "font_size": float(font_size),
        "font_source_platform": 0,
        "font_team_id": "",
        "font_title": "none",
        "font_url": "",
        "fonts": [],
        "force_apply_line_max_width": False,
        "global_alpha": 1.0,
        "group_id": "",
        "has_shadow": False,
        "id": tid,
        "initial_scale": 1.0,
        "inner_padding": -1.0,
        "is_rich_text": False,
        "italic_degree": 0,
        "ktv_color": "",
        "language": "",
        "layer_weight": 1,
        "letter_spacing": 0.0,
        "line_feed": 1,
        "line_max_width": 0.82,
        "line_spacing": 0.02,
        "multi_language_current": "none",
        "name": "",
        "original_size": [],
        "preset_category": "",
        "preset_category_id": "",
        "preset_has_set_alignment": False,
        "preset_id": "",
        "preset_index": 0,
        "preset_name": "",
        "recognize_task_id": "",
        "recognize_type": 0,
        "relevance_segment": [],
        "shadow_alpha": 0.9,
        "shadow_angle": -45.0,
        "shadow_color": "",
        "shadow_distance": 5.0,
        "shadow_point": {"x": 0.6363961030678928, "y": -0.6363961030678928},
        "shadow_smoothing": 0.45,
        "shape_clip_x": False,
        "shape_clip_y": False,
        "source_from": "",
        "style_name": "",
        "sub_type": 0,
        "subtitle_keywords": None,
        "subtitle_template_original_fontsize": 0.0,
        "text_alpha": 1.0,
        "text_color": hex_color,
        "text_curve": None,
        "text_preset_resource_id": "",
        "text_size": 30,
        "text_to_audio_ids": [],
        "tts_auto_update": False,
        "type": mat_type,
        "typesetting": 0,
        "underline": False,
        "underline_offset": 0.22,
        "underline_width": 0.05,
        "use_effect_default_color": True,
        "words": {"end_time": [], "start_time": [], "text": []},
    }


def _make_base_segment(
    seg_id: str,
    material_id: str,
    start_us: int,
    dur_us: int,
    *,
    source_start_us: Optional[int] = None,
    source_dur_us: Optional[int] = None,
    speed: float = 1.0,
    volume: float = 1.0,
    extra_refs: Optional[List[str]] = None,
    clip: Optional[Dict[str, Any]] = None,
    render_index: int = 0,
    is_tone_modify: bool = False,
) -> Dict[str, Any]:
    src_tr = (
        {"start": int(source_start_us), "duration": int(source_dur_us)}
        if source_start_us is not None and source_dur_us is not None
        else None
    )
    return {
        "caption_info": None,
        "cartoon": False,
        "clip": clip,
        "common_keyframes": [],
        "enable_adjust": True,
        "enable_color_correct_adjust": False,
        "enable_color_curves": True,
        "enable_color_match_adjust": False,
        "enable_color_wheels": True,
        "enable_lut": True,
        "enable_smart_color_adjust": False,
        "extra_material_refs": extra_refs or [],
        "group_id": "",
        "hdr_settings": {"intensity": 1.0, "mode": 1, "nits": 1000},
        "id": seg_id,
        "intensifies_audio": False,
        "is_placeholder": False,
        "is_tone_modify": is_tone_modify,
        "keyframe_refs": [],
        "last_nonzero_volume": 1.0 if volume <= 0 else float(volume),
        "material_id": material_id,
        "render_index": int(render_index),
        "responsive_layout": {
            "enable": False,
            "horizontal_pos_layout": 0,
            "size_layout": 0,
            "target_follow": "",
            "vertical_pos_layout": 0,
        },
        "reverse": False,
        "source_timerange": src_tr,
        "speed": float(speed),
        "target_timerange": {"start": int(start_us), "duration": int(dur_us)},
        "template_id": "",
        "template_scene": "default",
        "track_attribute": 0,
        "track_render_index": 0,
        "uniform_scale": {"on": True, "value": 1.0},
        "visible": True,
        "volume": float(volume),
    }


def _generate_draft_cover(
    target_draft_dir: Path,
    cover_image: Optional[str | Path],
    video_clips: List[Dict[str, Any]],
) -> None:
    cover_dst = target_draft_dir / "draft_cover.jpg"
    try:
        if cover_image and Path(cover_image).is_file():
            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(Path(cover_image).resolve()),
                    "-frames:v", "1", "-vf", "scale=720:-2", "-q:v", "3",
                    str(cover_dst),
                ],
                capture_output=True,
                timeout=20,
            )
            if cover_dst.is_file() and cover_dst.stat().st_size > 0:
                return
        for clip in video_clips:
            src = Path(clip["src"])
            if src.is_file():
                seek_s = max(0.0, float(clip.get("in", 0.0)))
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                        "-ss", f"{seek_s:.3f}", "-i", str(src.resolve()),
                        "-frames:v", "1", "-vf", "scale=720:-2", "-q:v", "3",
                        str(cover_dst),
                    ],
                    capture_output=True,
                    timeout=20,
                )
                if cover_dst.is_file() and cover_dst.stat().st_size > 0:
                    return
    except Exception:
        pass


def _resolve_existing_draft_id(
    target_draft_dir: Path,
    draft_root: Path,
    draft_name: str,
) -> Optional[str]:
    meta_file = target_draft_dir / "draft_meta_info.json"
    if meta_file.is_file():
        try:
            data = json.loads(meta_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("draft_id"):
                return str(data["draft_id"])
        except Exception:
            pass
    root_meta = draft_root / "root_meta_info.json"
    if root_meta.is_file():
        try:
            rm = json.loads(root_meta.read_text(encoding="utf-8"))
            for item in rm.get("all_draft_store", []):
                if item.get("draft_name") == draft_name and item.get("draft_id"):
                    return str(item["draft_id"])
        except Exception:
            pass
    return None


def _build_draft_meta_info(
    draft_id: str,
    draft_name: str,
    draft_root: Path,
    target_draft_dir: Path,
    now_us: int,
    total_us: int,
    total_media_bytes: int,
    meta_materials: List[Dict[str, Any]],
) -> Dict[str, Any]:
    buckets = [{"type": t, "value": []} for t in (0, 1, 2, 3, 6, 7, 8)]
    buckets[0]["value"] = meta_materials
    return {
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
        "draft_cover": "draft_cover.jpg",
        "draft_deeplink_url": "",
        "draft_enterprise_info": {
            "draft_enterprise_extra": "",
            "draft_enterprise_id": "",
            "draft_enterprise_name": "",
            "enterprise_material": [],
        },
        "draft_fold_path": str(target_draft_dir.resolve()),
        "draft_id": draft_id,
        "draft_is_ae_produce": False,
        "draft_is_ai_packaging_used": False,
        "draft_is_ai_shorts": False,
        "draft_is_ai_translate": False,
        "draft_is_article_video_draft": False,
        "draft_is_cloud_temp_draft": False,
        "draft_is_from_deeplink": "false",
        "draft_is_invisible": False,
        "draft_is_web_article_video": False,
        "draft_materials": buckets,
        "draft_materials_copied_info": [],
        "draft_name": draft_name,
        "draft_need_rename_folder": False,
        "draft_new_version": "",
        "draft_removable_storage_device": "",
        "draft_root_path": str(draft_root.resolve()),
        "draft_segment_extra_info": [],
        "draft_timeline_materials_size_": int(total_media_bytes),
        "draft_type": "",
        "draft_web_article_video_enter_from": "",
        "tm_draft_cloud_completed": "",
        "tm_draft_cloud_entry_id": -1,
        "tm_draft_cloud_modified": 0,
        "tm_draft_cloud_parent_entry_id": -1,
        "tm_draft_cloud_space_id": -1,
        "tm_draft_cloud_user_id": -1,
        "tm_draft_create": int(now_us),
        "tm_draft_modified": int(now_us),
        "tm_draft_removed": 0,
        "tm_duration": int(total_us),
    }


def _write_sidecar_files(
    target_draft_dir: Path,
    now_s: int,
    local_mat_ids: List[str],
    height: int,
) -> None:
    for rel in _STANDARD_SUBDIRS:
        (target_draft_dir / rel).mkdir(parents=True, exist_ok=True)

    (target_draft_dir / "draft_settings").write_text(
        f"[General]\ndraft_create_time={now_s}\ndraft_last_edit_time={now_s}\nreal_edit_keys=1\nreal_edit_seconds=0\n",
        encoding="utf-8",
    )

    virtual_children = [{"child_id": mid, "parent_id": ""} for mid in local_mat_ids]
    draft_virtual_store = {
        "draft_materials": [],
        "draft_virtual_store": [
            {
                "type": 0,
                "value": [
                    {
                        "creation_time": 0,
                        "display_name": "",
                        "filter_type": 0,
                        "id": "",
                        "import_time": 0,
                        "import_time_us": 0,
                        "sort_sub_type": 0,
                        "sort_type": 0,
                        "subdraft_filter_type": 0,
                    }
                ],
            },
            {"type": 1, "value": virtual_children},
            {"type": 2, "value": []},
        ],
    }
    (target_draft_dir / "draft_virtual_store.json").write_text(
        json.dumps(draft_virtual_store, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    (target_draft_dir / "draft_agency_config.json").write_text(
        json.dumps(
            {
                "is_auto_agency_enabled": False,
                "is_auto_agency_popup": False,
                "is_single_agency_mode": False,
                "marterials": None,
                "use_converter": False,
                "video_resolution": 720 if int(height) <= 1280 else 1080,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    (target_draft_dir / "draft_biz_config.json").write_text("", encoding="utf-8")
    (target_draft_dir / "performance_opt_info.json").write_text(
        json.dumps(
            {"manual_cancle_precombine_segs": None, "need_auto_precombine_segs": None},
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    (target_draft_dir / "attachment_pc_common.json").write_text(
        json.dumps(
            {
                "ai_packaging_infos": [],
                "ai_packaging_report_info": {
                    "caption_id_list": [],
                    "commercial_material": "",
                    "material_source": "",
                    "method": "",
                    "page_from": "",
                    "style": "",
                    "task_id": "",
                    "text_style": "",
                    "tos_id": "",
                    "video_category": "",
                },
                "broll": {
                    "ai_packaging_infos": [],
                    "ai_packaging_report_info": {
                        "caption_id_list": [],
                        "commercial_material": "",
                        "material_source": "",
                        "method": "",
                        "page_from": "",
                        "style": "",
                        "task_id": "",
                        "text_style": "",
                        "tos_id": "",
                        "video_category": "",
                    },
                },
                "commercial_music_category_ids": [],
                "pc_feature_flag": 0,
                "recognize_tasks": [],
                "template_item_infos": [],
                "unlock_template_ids": [],
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    (target_draft_dir / "key_value.json").write_text("{}", encoding="utf-8")
    (target_draft_dir / "timeline_layout.json").write_text(
        json.dumps(
            {
                "dockItems": [
                    {
                        "dockIndex": 0,
                        "ratio": 1,
                        "timelineIds": [_new_uuid()],
                        "timelineNames": ["时间线01"],
                    }
                ],
                "layoutOrientation": 1,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )


def _update_root_meta_info(
    draft_root: Path,
    target_draft_dir: Path,
    draft_id: str,
    draft_name: str,
    now_us: int,
    total_us: int,
    total_media_bytes: int,
) -> None:
    root_meta_path = draft_root / "root_meta_info.json"
    if root_meta_path.is_file():
        data = json.loads(root_meta_path.read_text(encoding="utf-8"))
    else:
        data = {
            "all_draft_store": [],
            "draft_ids": 0,
            "root_path": str(draft_root.resolve()),
        }

    fold_str = str(target_draft_dir.resolve())
    root_str = str(draft_root.resolve())
    cover_str = str((target_draft_dir / "draft_cover.jpg").resolve())
    json_str = str((target_draft_dir / "draft_info.json").resolve())

    store: List[Dict[str, Any]] = list(data.get("all_draft_store", []))
    existing_idx = None
    for i, item in enumerate(store):
        if item.get("draft_name") == draft_name or item.get("draft_fold_path") == fold_str:
            existing_idx = i
            break

    base_entry = dict(store[existing_idx]) if existing_idx is not None else {}
    created_us = base_entry.get("tm_draft_create") or now_us

    updated_entry = {
        **base_entry,
        "cloud_draft_cover": False,
        "cloud_draft_sync": False,
        "draft_cloud_last_action_download": False,
        "draft_cloud_purchase_info": "",
        "draft_cloud_template_id": "",
        "draft_cloud_tutorial_info": "",
        "draft_cloud_videocut_purchase_info": "",
        "draft_cover": cover_str,
        "draft_fold_path": fold_str,
        "draft_id": draft_id,
        "draft_is_ai_shorts": False,
        "draft_is_cloud_temp_draft": False,
        "draft_is_invisible": False,
        "draft_is_web_article_video": False,
        "draft_json_file": json_str,
        "draft_name": draft_name,
        "draft_new_version": "",
        "draft_root_path": root_str,
        "draft_timeline_materials_size": int(total_media_bytes),
        "draft_type": "",
        "draft_web_article_video_enter_from": "",
        "streaming_edit_draft_ready": True,
        "tm_draft_cloud_completed": "",
        "tm_draft_cloud_entry_id": -1,
        "tm_draft_cloud_modified": 0,
        "tm_draft_cloud_parent_entry_id": -1,
        "tm_draft_cloud_space_id": -1,
        "tm_draft_cloud_user_id": -1,
        "tm_draft_create": int(created_us),
        "tm_draft_modified": int(now_us),
        "tm_draft_removed": 0,
        "tm_duration": int(total_us),
    }

    if existing_idx is not None:
        store[existing_idx] = updated_entry
    else:
        store.insert(0, updated_entry)

    data["all_draft_store"] = store
    data["root_path"] = root_str
    data["draft_ids"] = max(int(data.get("draft_ids", 0)), len(store))

    tmp_path = root_meta_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp_path, root_meta_path)


def _assign_non_overlapping_tracks(
    segments: List[Dict[str, Any]],
    track_type: str,
) -> List[Dict[str, Any]]:
    """Distribute segments across minimal non-overlapping tracks of the same type."""
    lanes: List[Tuple[int, List[Dict[str, Any]]]] = []
    for seg in sorted(segments, key=lambda s: s["target_timerange"]["start"]):
        st = seg["target_timerange"]["start"]
        en = st + seg["target_timerange"]["duration"]
        placed = False
        for idx, (last_end, lane_segs) in enumerate(lanes):
            if st >= last_end:
                lane_segs.append(seg)
                lanes[idx] = (en, lane_segs)
                placed = True
                break
        if not placed:
            lanes.append((en, [seg]))

    return [
        {
            "attribute": 0,
            "flag": 0,
            "id": _new_uuid(),
            "is_default_name": True,
            "name": "",
            "segments": lane_segs,
            "type": track_type,
        }
        for _, lane_segs in lanes
        if lane_segs
    ]


def export_to_jianying_draft(
    timeline_data: Dict[str, Any] | str | Path,
    draft_name: str = None,
    output_dir: Optional[str | Path] = None,
    cover_image: Optional[str | Path] = None,
    inline_materials: Optional[bool] = None,
    register_root_meta: Optional[bool] = None,
    cover_path: Optional[str | Path] = None,
    bundle_media: Optional[bool] = None,
) -> Path:
    """Export a VlogCraft timeline into a native JianYing Pro (macOS 10.2+ & legacy) draft project."""
    if cover_image is None and cover_path is not None:
        cover_image = cover_path
    if inline_materials is None and bundle_media is not None:
        inline_materials = bundle_media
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

    draft_root = draft_root.resolve()
    target_draft_dir = target_draft_dir.resolve()
    use_inline = ("JianyingPro" in str(draft_root)) if inline_materials is None else bool(inline_materials)
    media_dir = target_draft_dir / "Resources" / "media"

    canvas = timeline.get("canvas", {})
    w = int(canvas.get("width", 1080))
    h = int(canvas.get("height", 1920))
    fps = float(canvas.get("fps", 30.0))

    now_s = int(time.time())
    now_us = int(time.time() * 1_000_000)

    draft_content_id = _new_uuid()
    draft_id = _resolve_existing_draft_id(target_draft_dir, draft_root, name) or _new_uuid()

    video_clips = list(timeline.get("tracks", {}).get("video", []))
    audio_clips = list(timeline.get("tracks", {}).get("audio", []))
    captions = list(timeline.get("tracks", {}).get("captions", []))
    overlays = list(timeline.get("tracks", {}).get("overlays", []))

    draft_content = _create_base_draft_content(draft_content_id, w, h, fps, 0)
    materials = draft_content["materials"]

    materialized_cache: Dict[Path, Tuple[Path, int]] = {}
    vid_by_src: Dict[Path, Dict[str, Any]] = {}
    aud_by_src: Dict[Path, Dict[str, Any]] = {}
    meta_materials: List[Dict[str, Any]] = []
    local_mat_ids: List[str] = []
    total_media_bytes = 0

    def register_meta_asset(
        local_id: str,
        mat_path: Path,
        metetype: str,
        dur_us: int,
        mw: int,
        mh: int,
    ) -> None:
        local_mat_ids.append(local_id)
        meta_materials.append({
            "create_time": now_s,
            "duration": int(dur_us),
            "extra_info": mat_path.name,
            "file_Path": str(mat_path),
            "height": int(mh),
            "id": local_id,
            "import_time": now_s,
            "import_time_ms": int(now_s * 1000),
            "item_source": 1,
            "md5": "",
            "metetype": metetype,
            "roughcut_time_range": {"duration": int(dur_us), "start": 0},
            "sub_time_range": {"duration": -1, "start": -1},
            "type": 0,
            "width": int(mw),
        })

    # --- 1. Video track (de-overlapped, with companion material refs) ---
    video_clips_sorted = sorted(video_clips, key=lambda c: float(c.get("start", 0.0)))
    video_segments: List[Dict[str, Any]] = []
    prev_end_us = 0
    total_us = 0

    for idx, clip in enumerate(video_clips_sorted):
        orig_src = Path(clip["src"]).resolve()
        mat_path, fsize = _materialize_media(orig_src, media_dir, use_inline, materialized_cache)

        if orig_src not in vid_by_src:
            vid_id = _new_uuid()
            local_mat_id = _new_uuid()
            src_w, src_h = w, h
            has_audio = True
            src_dur_s = float(clip.get("out", float(clip.get("in", 0.0)) + float(clip.get("duration", 1.0))))
            try:
                p_info = probe_file(orig_src)
                src_w = int(p_info.get("display_width") or p_info.get("width") or w)
                src_h = int(p_info.get("display_height") or p_info.get("height") or h)
                src_dur_s = max(src_dur_s, float(p_info.get("duration") or src_dur_s))
                has_audio = bool(p_info.get("has_audio", True))
            except Exception:
                pass
            mat_dur_us = max(100_000, _us(src_dur_s))
            materials["videos"].append(
                _build_video_material(vid_id, local_mat_id, mat_path, src_w, src_h, mat_dur_us, has_audio)
            )
            register_meta_asset(local_mat_id, mat_path, "video", mat_dur_us, src_w, src_h)
            total_media_bytes += fsize
            vid_by_src[orig_src] = {"id": vid_id, "duration_us": mat_dur_us}

        vinfo = vid_by_src[orig_src]
        vid_id = vinfo["id"]
        mat_dur_us = vinfo["duration_us"]

        seg_speed = max(0.1, float(clip.get("speed", 1.0)))
        seg_start = max(prev_end_us, _us(clip.get("start", 0.0)))
        seg_dur = max(33_333, _us(clip.get("duration", 0.1)))

        if idx + 1 < len(video_clips_sorted):
            next_start = _us(video_clips_sorted[idx + 1].get("start", 0.0))
            if next_start > seg_start and seg_start + seg_dur > next_start:
                trimmed = next_start - seg_start
                if trimmed >= 33_333:
                    seg_dur = trimmed

        seg_in_us = max(0, _us(clip.get("in", 0.0)))
        if seg_in_us >= mat_dur_us:
            seg_in_us = max(0, mat_dur_us - 33_333)
        avail_src_us = max(1, mat_dur_us - seg_in_us)

        src_span_us = max(1, int(round(seg_dur * seg_speed)))
        if src_span_us > avail_src_us:
            src_span_us = avail_src_us
            seg_dur = max(1, int(round(src_span_us / seg_speed)))

        rot = 180.0 if clip.get("rotate_180") else 0.0
        extra_refs = _make_companion_refs(
            materials,
            speed_val=seg_speed,
            include_canvas=True,
            include_beats=False,
            include_anim=True,
            include_placeholder=True,
            include_audio_maps=True,
        )
        video_segments.append(
            _make_base_segment(
                _new_uuid(),
                vid_id,
                seg_start,
                seg_dur,
                source_start_us=seg_in_us,
                source_dur_us=src_span_us,
                speed=seg_speed,
                volume=0.0 if not clip.get("keep_audio", True) else 1.0,
                extra_refs=extra_refs,
                clip=_default_clip_transform(rotation=rot),
                render_index=0,
            )
        )
        prev_end_us = seg_start + seg_dur
        if prev_end_us > total_us:
            total_us = prev_end_us

    # --- 2. Audio tracks ---
    raw_audio_segments: List[Dict[str, Any]] = []
    for a_clip in audio_clips:
        orig_src = Path(a_clip["src"]).resolve()
        mat_path, fsize = _materialize_media(orig_src, media_dir, use_inline, materialized_cache)
        role = str(a_clip.get("role", "music"))

        if orig_src not in aud_by_src:
            aid = _new_uuid()
            local_mat_id = _new_uuid()
            fallback_out = float(a_clip.get("out", float(a_clip.get("in", 0.0)) + float(a_clip.get("duration", 60.0))))
            a_dur_s = fallback_out
            try:
                p_info = probe_file(orig_src)
                a_dur_s = max(a_dur_s, float(p_info.get("duration") or a_dur_s))
            except Exception:
                pass
            mat_dur_us = max(100_000, _us(a_dur_s))
            materials["audios"].append(
                _build_audio_material(aid, local_mat_id, mat_path, mat_dur_us, role)
            )
            register_meta_asset(local_mat_id, mat_path, "music", mat_dur_us, 0, 0)
            total_media_bytes += fsize
            aud_by_src[orig_src] = {"id": aid, "duration_us": mat_dur_us}

        ainfo = aud_by_src[orig_src]
        aid = ainfo["id"]
        mat_dur_us = ainfo["duration_us"]

        a_speed = max(0.1, float(a_clip.get("speed", 1.0)))
        a_in_us = max(0, _us(a_clip.get("in", 0.0)))
        if a_in_us >= mat_dur_us:
            a_in_us = max(0, mat_dur_us - 33_333)
        avail_us = max(1, mat_dur_us - a_in_us)

        raw_span_s = a_clip.get("duration")
        if raw_span_s is None:
            raw_span_s = max(0.1, float(a_clip.get("out", 60.0)) - float(a_clip.get("in", 0.0)))
        target_dur_us = max(33_333, _us(raw_span_s))
        src_dur_us = max(1, int(round(target_dur_us * a_speed)))
        if src_dur_us > avail_us:
            src_dur_us = avail_us
            target_dur_us = max(1, int(round(src_dur_us / a_speed)))

        a_start_us = max(0, _us(a_clip.get("start", 0.0)))
        vol = max(0.0, min(2.0, 10 ** (float(a_clip.get("gain_db", 0.0)) / 20.0)))

        extra_refs = _make_companion_refs(
            materials,
            speed_val=a_speed,
            include_canvas=False,
            include_beats=True,
            include_anim=False,
            include_placeholder=True,
            include_audio_maps=True,
        )
        raw_audio_segments.append(
            _make_base_segment(
                _new_uuid(),
                aid,
                a_start_us,
                target_dur_us,
                source_start_us=a_in_us,
                source_dur_us=src_dur_us,
                speed=a_speed,
                volume=vol,
                extra_refs=extra_refs,
                clip=None,
                render_index=0,
                is_tone_modify=True,
            )
        )
        if a_start_us + target_dur_us > total_us:
            total_us = a_start_us + target_dur_us

    # --- 3. Captions & Overlays (text tracks, strictly de-overlapped) ---
    sorted_caps = sorted(
        [c for c in captions if (c.get("text") or "").strip()],
        key=lambda c: float(c.get("start", 0.0)),
    )
    text_segments: List[Dict[str, Any]] = []
    for idx, c in enumerate(sorted_caps):
        txt = str(c["text"]).strip()
        c_start_s = max(0.0, float(c["start"]))
        c_end_s = float(c["end"])
        if idx + 1 < len(sorted_caps):
            next_s = float(sorted_caps[idx + 1]["start"])
            if c_end_s > next_s:
                c_end_s = next_s
        if c_end_s - c_start_s < 0.03:
            continue

        c_start_us = _us(c_start_s)
        c_dur_us = _us(c_end_s - c_start_s)
        tid = _new_uuid()
        materials["texts"].append(_build_text_material(tid, txt, 8.0, "#FFFFFF", mat_type="subtitle"))
        extra_refs = _make_companion_refs(
            materials,
            include_speed=False,
            include_canvas=False,
            include_beats=False,
            include_anim=True,
            include_placeholder=False,
            include_audio_maps=False,
        )
        text_segments.append(
            _make_base_segment(
                _new_uuid(),
                tid,
                c_start_us,
                c_dur_us,
                extra_refs=extra_refs,
                clip=_default_clip_transform(x=0.0, y=-0.68),
                render_index=14000 + idx,
            )
        )

    title_segments: List[Dict[str, Any]] = []
    for idx, ov in enumerate(overlays):
        txt = (ov.get("text") or "").strip()
        if not txt:
            continue
        is_title = ov.get("type") == "title_card"
        o_start_us = max(0, _us(float(ov.get("start", 0.4))))
        o_dur_us = max(100_000, _us(max(0.5, float(ov.get("end", 3.5)) - float(ov.get("start", 0.4)))))
        tid = _new_uuid()
        materials["texts"].append(
            _build_text_material(
                tid,
                txt,
                14.0 if is_title else 11.0,
                "#FFFFFF" if is_title else "#FFE066",
                mat_type="text",
            )
        )
        extra_refs = _make_companion_refs(
            materials,
            include_speed=False,
            include_canvas=False,
            include_beats=False,
            include_anim=True,
            include_placeholder=False,
            include_audio_maps=False,
        )
        title_segments.append(
            _make_base_segment(
                _new_uuid(),
                tid,
                o_start_us,
                o_dur_us,
                extra_refs=extra_refs,
                clip=_default_clip_transform(x=0.0, y=0.0 if is_title else 0.72),
                render_index=15000 + idx,
            )
        )

    tracks: List[Dict[str, Any]] = []
    if video_segments:
        tracks.append({
            "attribute": 0,
            "flag": 0,
            "id": _new_uuid(),
            "is_default_name": True,
            "name": "",
            "segments": video_segments,
            "type": "video",
        })
    if raw_audio_segments:
        tracks.extend(_assign_non_overlapping_tracks(raw_audio_segments, "audio"))
    if text_segments:
        tracks.extend(_assign_non_overlapping_tracks(text_segments, "text"))
    if title_segments:
        tracks.extend(_assign_non_overlapping_tracks(title_segments, "text"))

    draft_content["duration"] = int(total_us)
    draft_content["tracks"] = tracks

    draft_json_str = json.dumps(draft_content, ensure_ascii=False, separators=(",", ":"))
    (target_draft_dir / "draft_info.json").write_text(draft_json_str, encoding="utf-8")
    (target_draft_dir / "draft_info.json.bak").write_text(draft_json_str, encoding="utf-8")
    (target_draft_dir / "draft_content.json").write_text(draft_json_str, encoding="utf-8")

    _generate_draft_cover(target_draft_dir, cover_image, video_clips_sorted)

    draft_meta_info = _build_draft_meta_info(
        draft_id=draft_id,
        draft_name=name,
        draft_root=draft_root,
        target_draft_dir=target_draft_dir,
        now_us=now_us,
        total_us=total_us,
        total_media_bytes=total_media_bytes,
        meta_materials=meta_materials,
    )
    (target_draft_dir / "draft_meta_info.json").write_text(
        json.dumps(draft_meta_info, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    _write_sidecar_files(target_draft_dir, now_s, local_mat_ids, h)

    should_register = (
        bool(register_root_meta)
        if register_root_meta is not None
        else (draft_root / "root_meta_info.json").is_file()
    )
    if should_register:
        _update_root_meta_info(
            draft_root=draft_root,
            target_draft_dir=target_draft_dir,
            draft_id=draft_id,
            draft_name=name,
            now_us=now_us,
            total_us=total_us,
            total_media_bytes=total_media_bytes,
        )

    return target_draft_dir
