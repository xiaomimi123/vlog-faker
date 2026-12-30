from concurrent.futures import ThreadPoolExecutor
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional
from ...collect.probe import probe_file, probe_files_parallel
from ..render.hw_accel import detect_hw_accel


DEFAULT_WHISPER_MODELS = [
    Path.home() / ".cache" / "whisper-cpp" / "ggml-small.bin",
    Path.home() / ".cache" / "whisper-cpp" / "ggml-medium.bin",
    Path.home() / ".cache" / "whisper-cpp" / "ggml-base.bin",
]


def find_whisper_model(model_path: Optional[str | Path] = None) -> Path:
    if model_path:
        p = Path(model_path).expanduser().resolve()
        if p.is_file():
            return p
        raise FileNotFoundError(f"Whisper model not found: {p}")
    for cand in DEFAULT_WHISPER_MODELS:
        if cand.is_file():
            return cand
    raise FileNotFoundError("No whisper.cpp ggml model found in ~/.cache/whisper-cpp/")


def transcribe_with_whisper_cli(
    media_path: str | Path,
    model_path: Optional[str | Path] = None,
    language: str = "zh"
) -> List[Dict[str, Any]]:
    """
    Transcribes a media file using local whisper-cli (whisper.cpp with Metal acceleration).
    Returns sentence-level timestamped segments: [{"start": float, "end": float, "text": str}].
    """
    whisper_bin = shutil.which("whisper-cli")
    if not whisper_bin:
        raise RuntimeError("whisper-cli not found in PATH")

    model = find_whisper_model(model_path)
    src = Path(media_path).resolve()

    with tempfile.TemporaryDirectory(prefix="vlogcraft_asr_") as tmp:
        tmp_p = Path(tmp)
        wav_path = tmp_p / "audio.wav"
        out_prefix = tmp_p / "out"

        cmd_wav = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(src),
            "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
            str(wav_path)
        ]
        res_w = subprocess.run(cmd_wav, capture_output=True, text=True)
        if res_w.returncode != 0 or not wav_path.is_file():
            return []

        cmd_asr = [
            whisper_bin,
            "-m", str(model),
            "-l", language,
            "--prompt", "以下是简体中文日常vlog对话，保留自然口语和标点。",
            "-oj",
            "-of", str(out_prefix),
            str(wav_path)
        ]
        res_a = subprocess.run(cmd_asr, capture_output=True, text=True)
        json_file = tmp_p / "out.json"
        if res_a.returncode != 0 or not json_file.is_file():
            return []

        data = json.loads(json_file.read_text(encoding="utf-8"))
        segments = []
        for item in data.get("transcription", []):
            txt = (item.get("text") or "").strip()
            if not txt:
                continue
            # Filter common Whisper silence hallucinations
            if txt in {"字幕由", "谢谢观看", "感谢观看", "谢谢收看", "请不吝点赞", "字幕制作", "..."}:
                continue
            offsets = item.get("offsets", {})
            start_s = round(offsets.get("from", 0) / 1000.0, 2)
            end_s = round(offsets.get("to", 0) / 1000.0, 2)
            if end_s <= start_s:
                continue
            segments.append({
                "start": start_s,
                "end": end_s,
                "text": txt
            })
        return segments


def build_contact_sheets(
    video_files: List[Path],
    output_dir: str | Path,
    cols: int = 6,
    rows: int = 3
) -> List[Path]:
    """
    Extracts a representative HDR-tonemapped frame from each video with filename overlay
    and tiles them into contact sheets for quick visual content review.
    """
    out_p = Path(output_dir).resolve()
    out_p.mkdir(parents=True, exist_ok=True)
    per_sheet = cols * rows
    sheets: List[Path] = []

    use_hw = bool(detect_hw_accel().get("videotoolbox"))
    with tempfile.TemporaryDirectory(prefix="vlogcraft_thumbs_") as tmp:
        tmp_p = Path(tmp)

        def make_thumb(idx_file):
            idx, vf = idx_file
            thumb = tmp_p / f"t_{idx:03d}.jpg"
            try:
                meta = probe_file(vf)
                seek = round(min(max(0.5, meta["duration"] * 0.35), max(0.5, meta["duration"] - 0.5)), 2)
                is_hdr = meta.get("is_hdr", False)
                color_transfer = meta.get("color_transfer")
            except Exception:
                seek = 1.0
                is_hdr = False
                color_transfer = None

            filters = ["scale=270:480:force_original_aspect_ratio=increase,crop=270:480"]
            if is_hdr:
                npl = 100 if color_transfer == "smpte2084" else 300
                filters.append(
                    f"zscale=t=linear:npl={npl},format=gbrpf32le,"
                    "zscale=p=bt709,tonemap=tonemap=hable:desat=0,"
                    "zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
                )
            label = vf.stem.replace(":", "\\:")
            filters.append(
                f"drawbox=x=0:y=0:w=270:h=36:color=black@0.65:t=fill,"
                f"drawtext=text='{label}':fontcolor=white:fontsize=20:x=8:y=8"
            )
            cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
            if use_hw:
                cmd.extend(["-hwaccel", "videotoolbox"])
            cmd.extend([
                "-ss", str(seek), "-i", str(vf),
                "-vframes", "1", "-vf", ",".join(filters),
                "-q:v", "4", str(thumb)
            ])
            subprocess.run(cmd, capture_output=True, text=True)
            return thumb if thumb.is_file() else None

        with ThreadPoolExecutor(max_workers=8) as ex:
            thumbs = list(ex.map(make_thumb, enumerate(video_files)))

        valid_thumbs = [t for t in thumbs if t is not None]
        for s_idx in range(0, len(valid_thumbs), per_sheet):
            chunk = valid_thumbs[s_idx:s_idx + per_sheet]
            sheet_file = out_p / f"sheet_{(s_idx // per_sheet) + 1:02d}.jpg"
            # Pad with black frames if last sheet is incomplete
            inputs = []
            for t in chunk:
                inputs.extend(["-i", str(t)])
            n = len(chunk)
            cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
            cmd.extend(inputs)
            concat_in = "".join(f"[{i}:v]" for i in range(n))
            cmd.extend([
                "-filter_complex", f"{concat_in}concat=n={n}:v=1:a=0,tile={cols}x{rows}:margin=4:padding=4[out]",
                "-map", "[out]", "-frames:v", "1", "-q:v", "3",
                str(sheet_file)
            ])
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode == 0 and sheet_file.is_file():
                sheets.append(sheet_file)

    return sheets


def index_batch_content(
    batch_dir: str | Path,
    model_path: Optional[str | Path] = None
) -> Dict[str, Any]:
    """
    Full content indexing for a material batch:
    1. Transcribes all videos with timestamps using whisper-cli.
    2. Builds visual contact sheets for all clips.
    3. Saves content_index.json and readable transcripts.md.
    """
    b_dir = Path(batch_dir).resolve()
    video_exts = {".mp4", ".mov", ".mkv", ".m4v"}
    files = [
        item for item in sorted(b_dir.glob("*"))
        if item.is_file() and not item.name.startswith(".") and item.suffix.lower() in video_exts
    ]

    # 1. Pre-probe all files in parallel & load incremental content_index cache if available
    metas = probe_files_parallel(files, max_workers=8)
    index_path = b_dir / "content_index.json"
    cached_by_sig: Dict[Tuple[str, int, int], Dict[str, Any]] = {}
    if index_path.is_file():
        try:
            old_entries = json.loads(index_path.read_text(encoding="utf-8"))
            if isinstance(old_entries, list):
                for oe in old_entries:
                    fn = oe.get("filename")
                    sz = oe.get("size_bytes")
                    mt = oe.get("mtime_ns")
                    if fn is not None and sz is not None and mt is not None:
                        cached_by_sig[(str(fn), int(sz), int(mt))] = oe
        except Exception:
            pass

    # 2. Visual contact sheets (fast, ~3s for 54 clips)
    sheets = build_contact_sheets(files, b_dir / "sheets")

    # 3. Full ASR transcription (reuse unchanged entries; sequential Metal whisper-cli for new files)
    entries = []
    for idx, (f, meta) in enumerate(zip(files, metas), 1):
        st = f.stat()
        sig = (f.name, int(st.st_size), int(st.st_mtime_ns))
        cached = cached_by_sig.get(sig)
        if cached is not None:
            segs = cached.get("segments", [])
            full_text = cached.get("full_text", "")
        else:
            segs = transcribe_with_whisper_cli(f, model_path=model_path) if meta.get("has_audio") else []
            full_text = " ".join(s["text"] for s in segs).strip()
        entries.append({
            "index": idx,
            "file": str(f),
            "filename": f.name,
            "size_bytes": int(st.st_size),
            "mtime_ns": int(st.st_mtime_ns),
            "duration": round(meta["duration"], 2),
            "is_hdr": meta.get("is_hdr", False),
            "has_audio": meta.get("has_audio", False),
            "segment_count": len(segs),
            "full_text": full_text,
            "segments": segs
        })
        print(f"[{idx}/{len(files)}] {f.name} ({meta['duration']:.1f}s): {len(segs)} segs | {full_text[:45]}", flush=True)
    index_path.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")

    # Write human-readable transcript markdown
    md_lines = [f"# 素材全量逐字稿索引（共 {len(entries)} 条）\n"]
    for e in entries:
        md_lines.append(f"## {e['index']:02d}. {e['filename']} ({e['duration']}s)")
        if not e["segments"]:
            md_lines.append("- *（无明显人声 / 纯环境音或空镜）*\n")
        else:
            for s in e["segments"]:
                md_lines.append(f"- `[{s['start']:05.1f}s - {s['end']:05.1f}s]` {s['text']}")
            md_lines.append("")

    md_path = b_dir / "transcripts.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")

    return {
        "index_json": str(index_path),
        "transcripts_md": str(md_path),
        "sheets": [str(s) for s in sheets],
        "count": len(entries)
    }
