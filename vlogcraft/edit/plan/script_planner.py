import json
import random
from pathlib import Path
from typing import Any, Dict, List, Optional


def _clean_caption_text(txt: str) -> str:
    txt = txt.strip()
    bad_phrases = [
        "以下是简体中文日常vlog对话",
        "保留自然口语和标点",
        "谢谢收看",
        "请不吝点赞",
        "请订阅我的频道",
        "中文字幕",
        "字幕製作",
        "字幕君",
    ]
    for bp in bad_phrases:
        if bp in txt:
            return ""
    # Trim leading stray punctuation
    txt = txt.lstrip(" ,，.。、;；:：")
    return txt


def _wrap_caption(txt: str, max_chars: int = 16) -> str:
    if len(txt) <= max_chars:
        return txt
    # Split near middle or at punctuation
    mid = len(txt) // 2
    for sep in ["，", ",", "。", "？", "！", " "]:
        idx = txt.find(sep, max(4, mid - 5), min(len(txt) - 2, mid + 6))
        if idx != -1:
            return txt[:idx + 1].strip() + "\n" + txt[idx + 1:].strip()
    return txt[:max_chars] + "\n" + txt[max_chars:]


def _load_transcript_map(base_dir: Path) -> Dict[str, List[Dict[str, Any]]]:
    idx_file = base_dir / "content_index.json"
    if not idx_file.is_file():
        return {}
    try:
        entries = json.loads(idx_file.read_text(encoding="utf-8"))
        return {e["filename"]: e.get("segments", []) for e in entries}
    except Exception:
        return {}


def build_timeline_from_script(
    story_script: Dict[str, Any] | str | Path,
    style_data: Dict[str, Any] | str | Path,
    bgm_file: Optional[str | Path] = None,
    seed: int = 42,
    include_captions: bool = True
) -> Dict[str, Any]:
    """
    Converts a curated narrative story_script into a renderable timeline.json,
    applying blogger style pacing (tight vs relaxed), smooth transitions, camera motion,
    title/chapter cards, and aligned dialogue captions from content_index.json.
    """
    random.seed(seed)

    if isinstance(story_script, (str, Path)):
        script = json.loads(Path(story_script).read_text(encoding="utf-8"))
    else:
        script = story_script

    if isinstance(style_data, (str, Path)):
        style = json.loads(Path(style_data).read_text(encoding="utf-8"))
    else:
        style = style_data

    canvas = style.get("canvas", {"width": 1080, "height": 1920, "fps": 30.0})
    sections = style.get("structure", {}).get("sections", [])
    body_sec = next((s for s in sections if s["role"] == "body"), {})
    body_p50 = body_sec.get("shot_len_s", {}).get("p50", 2.0)

    is_tight = body_p50 < 2.0

    if is_tight:
        motion_mix = {"static": 0.55, "push-in": 0.35, "pan-left": 0.10}
    else:
        motion_mix = {"static": 0.74, "push-in": 0.20, "pan-left": 0.06}
    motion_types = list(motion_mix.keys())
    motion_weights = list(motion_mix.values())

    base_dir = Path(script.get("material_dir", ".")).resolve()
    transcript_map = _load_transcript_map(base_dir) if include_captions else {}

    video_track: List[Dict[str, Any]] = []
    captions: List[Dict[str, Any]] = []
    overlays: List[Dict[str, Any]] = []
    current_time = 0.0

    # Opening main title card
    main_title = script.get("short_title") or script.get("title", "")
    if main_title:
        overlays.append({
            "type": "title_card",
            "text": main_title,
            "start": 0.4,
            "end": 3.8
        })

    for idx, beat in enumerate(script.get("beats", [])):
        if is_tight and beat.get("relaxed_only", False):
            continue
        if not is_tight and beat.get("tight_only", False):
            continue

        src_path = Path(beat["src"])
        if not src_path.is_absolute():
            src_path = (base_dir / src_path).resolve()

        c_in = float(beat.get("tight_in" if is_tight else "relaxed_in", beat["in"]))
        c_out = float(beat.get("tight_out" if is_tight else "relaxed_out", beat["out"]))
        src_dur = max(0.5, c_out - c_in)
        speed = float(beat.get("speed", 1.0))
        speed = max(0.5, min(12.0, speed))
        c_dur = round(src_dur / speed, 2)

        role = beat.get("role", "body")
        is_chapter_start = bool(beat.get("chapter_start", False))

        # Smooth transition selection:
        # - Chapter boundaries use noticeable smooth xfade (fadewhite / dissolve)
        # - Explicit "cut" uses 0ms cut
        # - Non-dialogue or scene-change cuts use gentle dissolve
        if current_time == 0.0:
            t_type = "cut"
            t_ms = 0
        elif is_chapter_start:
            t_type = beat.get("transition") or ("fadewhite" if is_tight else "dissolve")
            t_ms = 0 if t_type == "cut" else (350 if is_tight else 450)
        else:
            t_type = beat.get("transition") or "dissolve"
            t_ms = 0 if t_type == "cut" else (220 if is_tight else 280)

        if beat.get("motion"):
            m_type = beat["motion"]
        elif role == "outro" or c_dur >= 8.0:
            m_type = "static"
        else:
            m_type = random.choices(motion_types, weights=motion_weights)[0]

        clip_start = round(current_time, 2)
        clip_entry: Dict[str, Any] = {
            "src": str(src_path),
            "in": round(c_in, 2),
            "out": round(c_out, 2),
            "start": clip_start,
            "duration": c_dur,
            "speed": speed,
            "crop": "center",
            "motion": {
                "type": m_type,
                "from": 1.0,
                "to": 1.04 if m_type == "push-in" else 1.0
            },
            "transition_in": {
                "type": t_type,
                "duration_ms": t_ms
            },
            "role": role,
            "chapter": beat.get("chapter", ""),
            "note": beat.get("note", ""),
            "keep_audio": bool(beat.get("keep_audio", True)),
            "rotate_180": bool(beat.get("rotate_180", False)),
        }
        if beat.get("mosaic"):
            clip_entry["mosaic"] = beat["mosaic"]
        if beat.get("zoom") is not None:
            clip_entry["zoom"] = float(beat["zoom"])
        if beat.get("zoom_start") is not None:
            clip_entry["zoom_start"] = float(beat["zoom_start"])
        if beat.get("zoom_end") is not None:
            clip_entry["zoom_end"] = float(beat["zoom_end"])
        if beat.get("zoom_ramp_s") is not None:
            clip_entry["zoom_ramp_s"] = float(beat["zoom_ramp_s"])
        if beat.get("crop_x") is not None:
            clip_entry["crop_x"] = float(beat["crop_x"])
        if beat.get("crop_y") is not None:
            clip_entry["crop_y"] = float(beat["crop_y"])
        if beat.get("focus_x") is not None:
            clip_entry["focus_x"] = float(beat["focus_x"])
        if beat.get("focus_y") is not None:
            clip_entry["focus_y"] = float(beat["focus_y"])
        if beat.get("audio_gain_db") is not None:
            clip_entry["audio_gain_db"] = float(beat["audio_gain_db"])
        if beat.get("duck_bgm_hard"):
            clip_entry["duck_bgm_hard"] = True
        if beat.get("effects"):
            clip_entry["effects"] = list(beat["effects"]) if isinstance(beat["effects"], list) else [beat["effects"]]
        video_track.append(clip_entry)

        # Chapter title overlay at chapter boundaries
        if is_chapter_start and beat.get("chapter"):
            ch_start = round(clip_start + 0.35, 2)
            ch_end = round(min(clip_start + c_dur - 0.1, ch_start + 2.8), 2)
            if ch_end > ch_start + 0.6:
                overlays.append({
                    "type": "chapter_card",
                    "text": beat["chapter"],
                    "start": ch_start,
                    "end": ch_end
                })

        # Map ASR dialogue captions for this clip
        if include_captions and beat.get("dialogue", True):
            segs = transcript_map.get(src_path.name, [])
            for s in segs:
                s_start = float(s.get("start", 0))
                s_end = float(s.get("end", 0))
                # Overlap with [c_in, c_out]
                ov_in = max(c_in, s_start)
                ov_out = min(c_out, s_end)
                if ov_out - ov_in < 0.35:
                    continue
                txt = _clean_caption_text(s.get("text", ""))
                if not txt:
                    continue
                cap_start = round(clip_start + (ov_in - c_in) / speed, 2)
                cap_end = round(clip_start + (ov_out - c_in) / speed, 2)
                # Split very long whisper segments (> 22 chars) into readable chunks
                if len(txt) > 26:
                    parts = [p.strip() for p in txt.replace("，", ",").replace("。", ",").split(",") if p.strip()]
                    if len(parts) > 1:
                        total_chars = sum(len(p) for p in parts)
                        cur_t = cap_start
                        span = cap_end - cap_start
                        for p_txt in parts:
                            p_dur = max(0.6, span * (len(p_txt) / max(1, total_chars)))
                            p_end = min(cap_end, round(cur_t + p_dur, 2))
                            if p_end > cur_t + 0.25:
                                captions.append({
                                    "text": _wrap_caption(p_txt, 15),
                                    "start": round(cur_t, 2),
                                    "end": p_end,
                                    "style": "default",
                                    "clip_idx": len(video_track) - 1
                                })
                            cur_t = p_end
                        continue
                captions.append({
                    "text": _wrap_caption(txt, 15),
                    "start": cap_start,
                    "end": cap_end,
                    "style": "default",
                    "clip_idx": len(video_track) - 1
                })

        current_time = round(current_time + c_dur, 2)

    audio_track = []
    if bgm_file:
        audio_track.append({
            "src": str(Path(bgm_file).resolve()),
            "start": 0.0,
            "in": 0.0,
            "out": round(current_time, 2),
            "gain_db": style.get("audio", {}).get("bgm_gain_db", -18.0),
            "duck": True,
            "role": "bgm"
        })

    return {
        "template": f"{style.get('id', 'custom')}@v{style.get('version', 1)}",
        "seed": seed,
        "mode": "script",
        "title": main_title,
        "keep_source_audio": True,
        "denoise_audio": True,
        "color_profile": "vlog_warm",
        "canvas": canvas,
        "duration": round(current_time, 2),
        "tracks": {
            "video": video_track,
            "audio": audio_track,
            "captions": captions,
            "overlays": overlays
        }
    }
