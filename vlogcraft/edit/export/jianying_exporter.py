import json
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Optional
from ...collect.probe import probe_file

def get_default_jianying_draft_root() -> Path:
    """Returns macOS JianYing Pro default draft directory if exists."""
    home = Path.home()
    mac_draft = home / "Movies" / "JianyingPro" / "User Data" / "Projects" / "com.lveditor.draft"
    if mac_draft.exists():
        return mac_draft
    # fallback to local output
    return Path("output/jianying_drafts")

def export_to_jianying_draft(
    timeline_data: Dict[str, Any] | str | Path,
    draft_name: str = None,
    output_dir: Optional[str | Path] = None
) -> Path:
    """
    Exports a VlogCraft timeline into a native JianYing Pro (剪映) draft project.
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
        # Fallback to workspace directory if sandbox denies access to Movies
        draft_root = Path("output/jianying_drafts").resolve()
        target_draft_dir = draft_root / name
        target_draft_dir.mkdir(parents=True, exist_ok=True)
        print(f"Note: Saved to workspace drafts directory ({target_draft_dir}) due to filesystem permissions.")

    canvas = timeline.get("canvas", {})
    w = canvas.get("width", 1080)
    h = canvas.get("height", 1920)
    fps = canvas.get("fps", 30.0)

    # Convert seconds to microseconds (1s = 1,000,000us)
    def us(sec: float) -> int:
        return int(round(sec * 1_000_000))

    video_clips = timeline.get("tracks", {}).get("video", [])
    audio_clips = timeline.get("tracks", {}).get("audio", [])
    captions = timeline.get("tracks", {}).get("captions", [])

    materials_videos = []
    materials_audios = []
    materials_texts = []
    materials_transitions = []

    video_segments = []
    audio_segments = []
    text_segments = []

    # Map video files to IDs
    path_to_vid_id = {}
    total_us = 0

    for idx, clip in enumerate(video_clips):
        src_p = str(Path(clip["src"]).resolve())
        if src_p not in path_to_vid_id:
            vid_id = str(uuid.uuid4()).upper()
            path_to_vid_id[src_p] = vid_id
            src_w, src_h = w, h
            src_dur_s = clip["duration"] + clip["in"]
            try:
                p_info = probe_file(src_p)
                src_w = p_info.get("display_width") or p_info.get("width") or w
                src_h = p_info.get("display_height") or p_info.get("height") or h
                src_dur_s = max(src_dur_s, p_info.get("duration", src_dur_s))
            except Exception:
                pass
            materials_videos.append({
                "id": vid_id,
                "type": "video",
                "path": src_p,
                "width": src_w,
                "height": src_h,
                "duration": us(src_dur_s),
                "material_name": Path(src_p).name
            })
        else:
            vid_id = path_to_vid_id[src_p]

        seg_start = us(clip["start"])
        seg_dur = us(clip["duration"])
        seg_in = us(clip["in"])
        src_span_s = max(0.1, float(clip.get("out", clip["in"] + clip["duration"])) - float(clip["in"]))
        seg_id = str(uuid.uuid4()).upper()

        video_segments.append({
            "id": seg_id,
            "material_id": vid_id,
            "render_index": idx,
            "speed": clip.get("speed", 1.0),
            "target_timerange": {
                "start": seg_start,
                "duration": seg_dur
            },
            "source_timerange": {
                "start": seg_in,
                "duration": us(src_span_s)
            },
            "volume": 0.0 if not clip.get("keep_audio", True) else 1.0
        })
        if seg_start + seg_dur > total_us:
            total_us = seg_start + seg_dur

    # Map audio clips
    for idx, a_clip in enumerate(audio_clips):
        a_path = str(Path(a_clip["src"]).resolve())
        aid = str(uuid.uuid4()).upper()
        materials_audios.append({
            "id": aid,
            "path": a_path,
            "type": "extract_music" if a_clip.get("role") == "bgm" else "music",
            "duration": us(a_clip.get("out", 60.0))
        })
        audio_segments.append({
            "id": str(uuid.uuid4()).upper(),
            "material_id": aid,
            "render_index": idx,
            "speed": 1.0,
            "target_timerange": {
                "start": us(a_clip["start"]),
                "duration": us(a_clip.get("out", 60.0) - a_clip.get("in", 0.0))
            },
            "source_timerange": {
                "start": us(a_clip.get("in", 0.0)),
                "duration": us(a_clip.get("out", 60.0) - a_clip.get("in", 0.0))
            },
            "volume": 10 ** (a_clip.get("gain_db", 0.0) / 20.0)
        })

    # Map captions and title/chapter overlays to JianYing text tracks
    overlays = timeline.get("tracks", {}).get("overlays", [])
    title_segments = []
    for idx, ov in enumerate(overlays):
        txt = (ov.get("text") or "").strip()
        if not txt:
            continue
        tid = str(uuid.uuid4()).upper()
        is_title = ov.get("type") == "title_card"
        materials_texts.append({
            "id": tid,
            "content": json.dumps({"text": txt}, ensure_ascii=False),
            "font_size": 18.0 if is_title else 15.0,
            "text_color": "#FFFFFF" if is_title else "#FFE066",
            "typesetting": 0
        })
        o_start = us(float(ov.get("start", 0.4)))
        o_dur = us(max(0.5, float(ov.get("end", 3.5)) - float(ov.get("start", 0.4))))
        title_segments.append({
            "id": str(uuid.uuid4()).upper(),
            "material_id": tid,
            "render_index": idx,
            "target_timerange": {
                "start": o_start,
                "duration": o_dur
            }
        })

    for idx, c in enumerate(captions):
        tid = str(uuid.uuid4()).upper()
        materials_texts.append({
            "id": tid,
            "content": json.dumps({"text": c["text"]}, ensure_ascii=False),
            "font_size": 13.0,
            "text_color": "#FFFFFF",
            "typesetting": 0
        })
        c_start = us(c["start"])
        c_dur = us(max(0.2, c["end"] - c["start"]))
        text_segments.append({
            "id": str(uuid.uuid4()).upper(),
            "material_id": tid,
            "render_index": idx,
            "target_timerange": {
                "start": c_start,
                "duration": c_dur
            }
        })

    tracks = []
    if video_segments:
        tracks.append({
            "id": str(uuid.uuid4()).upper(),
            "type": "video",
            "attribute": 1,  # Main video track
            "segments": video_segments
        })
    if audio_segments:
        tracks.append({
            "id": str(uuid.uuid4()).upper(),
            "type": "audio",
            "attribute": 0,
            "segments": audio_segments
        })
    if text_segments:
        tracks.append({
            "id": str(uuid.uuid4()).upper(),
            "type": "text",
            "attribute": 0,
            "segments": text_segments
        })
    if title_segments:
        tracks.append({
            "id": str(uuid.uuid4()).upper(),
            "type": "text",
            "attribute": 0,
            "segments": title_segments
        })

    draft_content = {
        "version": 3000000,
        "platform": {
            "app_version": "5.9.0",
            "os": "mac"
        },
        "canvas_config": {
            "width": w,
            "height": h,
            "ratio": "original"
        },
        "fps": fps,
        "duration": total_us,
        "materials": {
            "videos": materials_videos,
            "audios": materials_audios,
            "texts": materials_texts,
            "transitions": materials_transitions,
            "speeds": [],
            "canvases": []
        },
        "tracks": tracks
    }

    now_ts = int(time.time() * 1_000_000)
    draft_meta_info = {
        "draft_id": str(uuid.uuid4()).upper(),
        "draft_name": name,
        "draft_root_path": str(target_draft_dir),
        "tm_draft_create": now_ts,
        "tm_draft_modified": now_ts,
        "draft_timeline_materials_size_": 0
    }

    # Write files
    with open(target_draft_dir / "draft_content.json", "w", encoding="utf-8") as f:
        json.dump(draft_content, f, ensure_ascii=False, indent=2)

    with open(target_draft_dir / "draft_meta_info.json", "w", encoding="utf-8") as f:
        json.dump(draft_meta_info, f, ensure_ascii=False, indent=2)

    return target_draft_dir
