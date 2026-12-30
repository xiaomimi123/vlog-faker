"""Parallel content-hashed chunked video compositor for VlogCraft."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import subprocess
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from ...collect.probe import probe_file
from .hw_accel import hw_decode_args, optimal_workers, video_encoder_args


def _file_sig(p: Path) -> str:
    st = p.stat()
    return f"{p.name}:{st.st_size}:{st.st_mtime_ns}"


def _escape_ffmpeg_path(p: Path) -> str:
    return str(p).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def partition_chunks(base_dur: float, fps: int, chunk_dur_s: float = 30.0) -> List[Tuple[int, int]]:
    total_frames = max(2, int(round(base_dur * fps)))
    chunk_frames = max(fps * 5, int(round(chunk_dur_s * fps)))
    min_tail_frames = fps * 5

    ranges: List[Tuple[int, int]] = []
    cur = 0
    while cur < total_frames:
        nxt = min(total_frames, cur + chunk_frames)
        rem = total_frames - nxt
        if 0 < rem < min_tail_frames:
            nxt = total_frames
        ranges.append((cur, nxt))
        cur = nxt
    return ranges


_partition_chunks = partition_chunks


def composite_chunked_turbo(
    base_video: Path,
    base_dur: float,
    output_mp4: Path,
    cache_dir: Path,
    fps: int = 30,
    overlays: Optional[List[Dict[str, Any]]] = None,
    sub_overlay: Optional[Dict[str, Any]] = None,
    ass_path: Optional[Path] = None,
    progress_bar: Optional[Dict[str, Any]] = None,
    outro_video: Optional[Path] = None,
    outro_xfade_s: float = 0.25,
    mixed_audio_path: Optional[Path] = None,
    audio_builder: Optional[Callable[[Path], None]] = None,
    audio_sig: str = "",
    mode: str = "master",
    chunk_dur_s: float = 30.0,
    base_sig: str = "",
    target_w: int = 1080,
    target_h: int = 1920,
) -> Dict[str, Any]:
    """
    Composite base video + transparent ROI overlays + subtitles + optional outro in
    parallel content-hashed temporal chunks, then stream-copy mux with mixed audio.
    """
    t_start = time.perf_counter()
    output_mp4 = Path(output_mp4).resolve()
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    cache_dir = Path(cache_dir).resolve()
    chunks_dir = cache_dir / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)

    base_video = Path(base_video).resolve()
    eff_base_sig = base_sig or _file_sig(base_video)
    ov_list = overlays or []
    fps_int = max(1, int(round(fps)))
    chunk_ranges = _partition_chunks(base_dur, fps_int, chunk_dur_s)

    e2_dur = 0.0
    xf_dur = 0.0
    if outro_video is not None and Path(outro_video).is_file():
        outro_video = Path(outro_video).resolve()
        e2_meta = probe_file(outro_video)
        e2_dur = float(e2_meta.get("video_duration", e2_meta["duration"]))
        xf_frames = max(2, int(round(outro_xfade_s * fps_int)))
        xf_dur = xf_frames / fps_int

    ass_sig = ""
    if ass_path is not None and Path(ass_path).is_file():
        ass_path = Path(ass_path).resolve()
        ass_sig = hashlib.sha1(ass_path.read_bytes()).hexdigest()[:12]

    max_workers, threads_per_worker = optimal_workers("chunks")
    hw_base_dec, _ = hw_decode_args({"is_hdr": False}, want_scale_vt=False)
    v_enc = video_encoder_args(mode, fps=fps_int)

    chunk_paths: List[Path] = []
    render_tasks: List[Tuple[int, float, float, Path, Path, str, List[Dict[str, Any]], bool]] = []

    for k, (f0, f1) in enumerate(chunk_ranges):
        t0 = f0 / fps_int
        t1 = f1 / fps_int
        dur_k = (f1 - f0) / fps_int
        is_last = (k == len(chunk_ranges) - 1) and (outro_video is not None and e2_dur > 0.0)

        active_ovs: List[Dict[str, Any]] = []
        ov_sigs: List[Dict[str, Any]] = []
        for ov in ov_list:
            st_s = float(ov["start_s"])
            du_s = float(ov["dur"])
            if st_s + du_s > t0 + 1e-4 and st_s < t1 - 1e-4:
                ov_p = Path(ov["path"]).resolve()
                if not ov_p.is_file():
                    continue
                s_hash = str(ov.get("sig") or _file_sig(ov_p))
                x_pos = int(ov.get("x", 0))
                y_pos = int(ov.get("y", 0))
                active_ovs.append({
                    "path": ov_p,
                    "start_s": st_s,
                    "dur": du_s,
                    "x": x_pos,
                    "y": y_pos,
                })
                ov_sigs.append({
                    "p": ov_p.name,
                    "s": round(st_s, 4),
                    "d": round(du_s, 4),
                    "x": x_pos,
                    "y": y_pos,
                    "h": s_hash,
                })

        sub_chunk_paths = sub_overlay.get("chunk_paths") if sub_overlay else None
        has_chunk_sub = bool(
            isinstance(sub_chunk_paths, list)
            and k < len(sub_chunk_paths)
            and Path(sub_chunk_paths[k]).is_file()
        )
        has_mono_sub = bool(sub_overlay and sub_overlay.get("path") and Path(sub_overlay["path"]).is_file())
        sub_sig: Any = ""
        if sub_overlay is not None and (has_chunk_sub or has_mono_sub):
            if isinstance(sub_overlay.get("cues"), list):
                rel_cues = [
                    c for c in sub_overlay["cues"]
                    if float(c.get("end", 0.0)) > t0 - 0.15 and float(c.get("start", 0.0)) < t1 + 0.15
                ]
                sub_sig = {
                    "style": sub_overlay.get("style_sig", "sub1"),
                    "x": int(sub_overlay.get("x", 0)),
                    "y": int(sub_overlay.get("y", 0)),
                    "cues": rel_cues,
                }
            else:
                sub_src = Path(sub_chunk_paths[k]) if has_chunk_sub else Path(sub_overlay["path"])
                sub_sig = {
                    "h": str(sub_overlay.get("sig") or _file_sig(sub_src)),
                    "x": int(sub_overlay.get("x", 0)),
                    "y": int(sub_overlay.get("y", 0)),
                }

        sig_obj = {
            "v": "chunk_turbo_v1",
            "mode": mode,
            "fps": fps_int,
            "w": target_w,
            "h": target_h,
            "f0": f0,
            "f1": f1,
            "base": eff_base_sig,
            "ovs": ov_sigs,
            "sub": sub_sig,
            "ass": ass_sig,
            "pb": progress_bar if progress_bar else None,
            "outro": (_file_sig(outro_video) if (is_last and outro_video) else "") if is_last else "",
            "xf": xf_dur if is_last else 0.0,
        }
        chunk_sig = hashlib.sha1(
            json.dumps(sig_obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()[:16]
        c_mp4 = chunks_dir / f"chunk_{k:03d}.mp4"
        c_sig_f = chunks_dir / f"chunk_{k:03d}.sig"
        chunk_paths.append(c_mp4)

        if c_mp4.is_file() and c_sig_f.is_file() and c_sig_f.read_text(encoding="utf-8").strip() == chunk_sig:
            continue
        render_tasks.append((k, t0, t1, c_mp4, c_sig_f, chunk_sig, active_ovs, is_last))

    def _render_chunk(task: Tuple[int, float, float, Path, Path, str, List[Dict[str, Any]], bool]) -> None:
        k, t0, t1, c_mp4, c_sig_f, chunk_sig, active_ovs, is_last = task
        dur_k = t1 - t0
        pre = max(0.0, t0 - 1.5)
        read_base_dur = (t1 - pre) + 0.5

        cmd: List[str] = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-threads", str(threads_per_worker),
            "-filter_threads", str(threads_per_worker),
            *hw_base_dec,
            "-ss", f"{pre:.6f}",
            "-t", f"{read_base_dur:.6f}",
            "-i", str(base_video),
            "-copyts",
        ]
        fc: List[str] = [
            f"[0:v]trim=start={t0:.6f}:end={t1:.6f},setpts=PTS-STARTPTS,"
            f"fps={fps_int},settb=1/{fps_int},setsar=1,format=yuv420p[vbase]"
        ]
        cur_v = "[vbase]"
        in_idx = 1

        # Transparent ROI/full overlays intersecting [t0, t1)
        for ov_idx, ov in enumerate(active_ovs):
            ov_seek = max(0.0, t0 - ov["start_s"])
            ov_off = max(0.0, ov["start_s"] - t0)
            ov_end = min(dur_k, ov["start_s"] + ov["dur"] - t0)
            ov_read = max(0.08, (ov_end - ov_off) + 0.12)
            cmd.extend(["-ss", f"{ov_seek:.6f}", "-t", f"{ov_read:.6f}", "-i", str(ov["path"])])
            ov_lbl = f"[ov_{ov_idx}]"
            nxt_v = f"[vo_{ov_idx}]"
            fc.append(f"[{in_idx}:v]setpts=PTS-STARTPTS+{ov_off:.6f}/TB{ov_lbl}")
            fc.append(
                f"{cur_v}{ov_lbl}overlay={ov['x']}:{ov['y']}:"
                f"enable='between(t,{ov_off:.4f},{ov_end:.4f})':eof_action=pass{nxt_v}"
            )
            cur_v = nxt_v
            in_idx += 1

        # Canvas transparent subtitle track overlapping [t0, t1)
        sub_chunk_paths_in = sub_overlay.get("chunk_paths") if sub_overlay else None
        chunk_sub_p = (
            Path(sub_chunk_paths_in[k]).resolve()
            if isinstance(sub_chunk_paths_in, list) and k < len(sub_chunk_paths_in) and Path(sub_chunk_paths_in[k]).is_file()
            else None
        )
        if chunk_sub_p is not None:
            sx = int(sub_overlay.get("x", 0))
            sy = int(sub_overlay.get("y", 0))
            cmd.extend(["-i", str(chunk_sub_p)])
            fc.append(f"[{in_idx}:v]setpts=PTS-STARTPTS[vsub_ov]")
            fc.append(f"{cur_v}[vsub_ov]overlay={sx}:{sy}:eof_action=pass[vwith_sub]")
            cur_v = "[vwith_sub]"
            in_idx += 1
        elif sub_overlay is not None and sub_overlay.get("path") and Path(sub_overlay["path"]).is_file():
            sub_p = Path(sub_overlay["path"]).resolve()
            sx = int(sub_overlay.get("x", 0))
            sy = int(sub_overlay.get("y", 0))
            cmd.extend(["-ss", f"{t0:.6f}", "-t", f"{dur_k + 0.15:.6f}", "-i", str(sub_p)])
            fc.append(f"[{in_idx}:v]setpts=PTS-STARTPTS[vsub_ov]")
            fc.append(f"{cur_v}[vsub_ov]overlay={sx}:{sy}:eof_action=pass[vwith_sub]")
            cur_v = "[vwith_sub]"
            in_idx += 1

        # Optional ASS subtitle burn shifted to global timeline PTS
        if ass_path is not None and ass_path.is_file():
            esc_ass = _escape_ffmpeg_path(ass_path)
            fc.append(
                f"{cur_v}setpts=PTS+{t0:.6f}/TB,subtitles='{esc_ass}',setpts=PTS-STARTPTS[vass]"
            )
            cur_v = "[vass]"

        # Optional global timeline progress bar
        if progress_bar:
            pb_h = max(4, int(progress_bar.get("height", 6)))
            pb_path = progress_bar.get("path")
            if pb_path and Path(pb_path).is_file():
                cmd.extend(["-loop", "1", "-t", f"{dur_k:.6f}", "-i", str(Path(pb_path).resolve())])
                tot_d = max(0.5, float(progress_bar.get("total_dur", base_dur)))
                fc.append(
                    f"{cur_v}[{in_idx}:v]overlay=x='((t+{t0:.6f})/{tot_d:.4f}-1)*W':y=0:shortest=1[vpb]"
                )
                cur_v = "[vpb]"
                in_idx += 1
            else:
                tot_d = max(0.5, float(progress_bar.get("total_dur", base_dur)))
                color = str(progress_bar.get("color", "0xF59E0B@0.92"))
                fc.append(
                    f"{cur_v}drawbox=x=0:y=0:w='max(1,floor(iw*(t+{t0:.6f})/{tot_d:.4f}))':h={pb_h}:color={color}:t=fill[vpb]"
                )
                cur_v = "[vpb]"

        # Final chunk: lock main duration and splice optional outro via xfade
        if is_last and outro_video is not None and e2_dur > 0.0:
            local_xf_off = max(0.1, round(dur_k - xf_dur, 6))
            cmd.extend(["-i", str(outro_video)])
            fc.append(f"{cur_v}fps={fps_int},settb=1/{fps_int},trim=duration={dur_k:.6f},setpts=PTS-STARTPTS[vm_last]")
            fc.append(f"[{in_idx}:v]fps={fps_int},settb=1/{fps_int},setpts=PTS-STARTPTS[ve2_last]")
            fc.append(
                f"[vm_last][ve2_last]xfade=transition=fade:duration={xf_dur:.3f}:offset={local_xf_off:.6f},format=yuv420p[vout]"
            )
            cur_v = "[vout]"
            in_idx += 1
        else:
            fc.append(
                f"{cur_v}fps={fps_int},settb=1/{fps_int},trim=duration={dur_k:.6f},setpts=PTS-STARTPTS,format=yuv420p[vout]"
            )
            cur_v = "[vout]"

        cmd.extend([
            "-filter_complex", ";".join(fc),
            "-map", cur_v,
            "-an",
            *v_enc,
            "-g", str(fps_int * 2),
            str(c_mp4),
        ])
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"Chunk {k} composite failed: {res.stderr}")
        c_sig_f.write_text(chunk_sig, encoding="utf-8")

    # Resolve mixed audio path + optionally run audio builder concurrently with chunks
    if mixed_audio_path is None:
        mixed_audio_path = cache_dir / f"mixed_audio_{mode}.m4a"
    else:
        mixed_audio_path = Path(mixed_audio_path).resolve()

    audio_sig_file = mixed_audio_path.with_suffix(".sig")
    need_audio_build = bool(
        audio_builder is not None
        and (
            not mixed_audio_path.is_file()
            or not audio_sig_file.is_file()
            or (audio_sig and audio_sig_file.read_text(encoding="utf-8").strip() != audio_sig)
        )
    )

    def _run_audio():
        if audio_builder is not None:
            audio_builder(mixed_audio_path)
            if audio_sig:
                audio_sig_file.write_text(audio_sig, encoding="utf-8")

    audio_fut = None
    with ThreadPoolExecutor(max_workers=max(1, min(max_workers + (1 if need_audio_build else 0), 8))) as ex:
        if need_audio_build:
            audio_fut = ex.submit(_run_audio)
        if render_tasks:
            list(ex.map(_render_chunk, render_tasks))
        if audio_fut is not None:
            audio_fut.result()

    # Stream-copy assemble all chunks + mixed audio into output_mp4 (~0.5s)
    t_mux0 = time.perf_counter()
    concat_list = chunks_dir / "chunks_concat.txt"
    concat_list.write_text(
        "".join(f"file '{p.resolve()}'\n" for p in chunk_paths),
        encoding="utf-8",
    )
    res_mux = subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-i", str(mixed_audio_path),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c", "copy",
            "-shortest",
            "-movflags", "+faststart",
            str(output_mp4),
        ],
        capture_output=True,
        text=True,
    )
    if res_mux.returncode != 0:
        raise RuntimeError(f"Chunk stream-copy assembly failed: {res_mux.stderr}")
    mux_s = time.perf_counter() - t_mux0

    out_meta = probe_file(output_mp4)
    v_d = float(out_meta.get("video_duration", out_meta["duration"]))
    a_d = float(out_meta.get("audio_duration", 0.0))
    if out_meta.get("has_audio") and abs(v_d - a_d) > 0.5:
        raise RuntimeError(f"Turbo 分块合片音画时长不一致（video={v_d:.2f}s vs audio={a_d:.2f}s）")

    total_s = time.perf_counter() - t_start
    return {
        "output_file": str(output_mp4),
        "chunks_total": len(chunk_ranges),
        "chunks_rendered": len(render_tasks),
        "chunks_cached": len(chunk_ranges) - len(render_tasks),
        "audio_built": need_audio_build,
        "mux_s": round(mux_s, 3),
        "elapsed_s": round(total_s, 3),
        "video_duration": v_d,
        "audio_duration": a_d,
        "output_meta": out_meta,
    }
