import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from ...collect.probe import probe_file

RENDER_OVERLAYS_MJS = Path(__file__).resolve().with_name("render_overlays.mjs")
SFX_REL_DIR = Path("refs/overlay-studio/motion-playground/public/sfx-default")


def _clean_label_text(raw: str, max_len: int = 22) -> str:
    txt = re.sub(r"^\d+\.\s*", "", str(raw or "")).strip()
    txt = re.sub(r"\s+", " ", txt)
    return txt[:max_len].strip()


def _resolve_sfx(root: Path, sfx_map: Dict[str, Dict[str, Any]], filename: str, default_vol: float) -> Optional[Dict[str, Any]]:
    cfg = sfx_map.get(filename)
    if cfg is not None and not cfg.get("enabled", True):
        return None
    sfx_path = root / SFX_REL_DIR / filename
    if not sfx_path.is_file():
        return None
    vol = float(cfg.get("volume", default_vol)) if cfg is not None else default_vol
    if vol <= 0.0:
        return None
    return {"file": str(sfx_path), "volume": vol}


def build_overlay_schedule(
    bundle: Dict[str, Any],
    timeline: Dict[str, Any],
    render_meta: Dict[str, Any],
    base_dur: float,
    root: Path,
) -> Dict[str, Any]:
    """
    Build a restrained V1 + S4 overlay and layered SFX schedule from project state,
    rendered clip_starts, and dialogue captions.
    """
    visual = bundle.get("visual", {})
    ov_flags = visual.get("overlays", {})
    sfx_map = {s["file"]: s for s in bundle.get("sfx", []) if isinstance(s, dict) and s.get("file")}

    beats = [b for b in bundle.get("script", {}).get("beats", []) if not b.get("disabled")]
    clip_starts = render_meta.get("clip_starts") or []
    clip_durs = render_meta.get("clip_durs") or []
    if len(clip_starts) != len(beats):
        cur = 0.0
        clip_starts = []
        clip_durs = []
        for b in beats:
            d = round(max(0.2, float(b.get("out", 2.0)) - float(b.get("in", 0.0))) / max(0.25, float(b.get("speed", 1.0))), 2)
            clip_starts.append(cur)
            clip_durs.append(d)
            cur = round(cur + d, 2)

    jobs: List[Dict[str, Any]] = []
    events: List[Dict[str, Any]] = []
    sfx_events: List[Dict[str, Any]] = []

    # 1. Opening transparent title card (3.6s) + intro whoosh & hook flash shutters
    if ov_flags.get("intro", True) and base_dur >= 3.8:
        intro_title = str(visual.get("intro_title") or bundle.get("story", {}).get("title") or "日常 Vlog").strip()
        intro_sub = str(visual.get("intro_subtitle") or "DAILY VLOG").strip()
        hook_line = str(bundle.get("story", {}).get("hook") or "").strip()
        sub_line = hook_line[:26] if hook_line and hook_line != intro_title else intro_sub
        jobs.append({
            "filename": "ov_intro_v1.mov",
            "type": "intro",
            "dur": 3.6,
            "badge": intro_sub[:24] or "DAILY VLOG",
            "title": intro_title[:24],
            "subtitle": sub_line[:30],
        })
        events.append({"filename": "ov_intro_v1.mov", "start": 0.0, "dur": 3.6})

        whoosh = _resolve_sfx(root, sfx_map, "whoosh-soft.mp3", 0.40)
        if whoosh:
            sfx_events.append({**whoosh, "start": 0.20})
        shutter = _resolve_sfx(root, sfx_map, "shutter.mp3", 0.24)
        if shutter:
            sfx_events.append({**shutter, "start": 1.14})
            sfx_events.append({**shutter, "start": 2.28})

    # 2. Chapter checkin badges (top-left, max 5, skip hook chapter)
    if ov_flags.get("checkin", True):
        seen_chapters = set()
        loc_idx = 0
        last_loc_t = -10.0
        for idx, b in enumerate(beats):
            if b.get("role") in ("hook", "outro"):
                continue
            ch = str(b.get("chapter") or "").strip()
            if not ch or ch in seen_chapters or "片头" in ch or "Hook" in ch:
                continue
            st_t = round(float(clip_starts[idx]), 2)
            if st_t < 3.6 or st_t > max(4.0, base_dur - 7.0) or st_t - last_loc_t < 14.0:
                continue
            seen_chapters.add(ch)
            loc_idx += 1
            last_loc_t = st_t
            main_txt = _clean_label_text(ch, 18)
            sub_txt = _clean_label_text(str(b.get("note", "")).split("：", 1)[-1] or "现场实拍", 18)
            fname = f"ov_loc_{loc_idx}.mov"
            jobs.append({
                "filename": fname,
                "type": "checkin",
                "dur": 3.5,
                "mainText": main_txt,
                "subText": sub_txt or "现场记录",
            })
            events.append({"filename": fname, "start": st_t, "dur": 3.5})
            click = _resolve_sfx(root, sfx_map, "click.mp3", 0.22)
            if click:
                sfx_events.append({**click, "start": st_t})
            if loc_idx >= 5:
                break

    # 3. Speed-ramp pills (deprecated by default to avoid top-right player UI clash)
    if ov_flags.get("speed", False):
        spd_idx = 0
        last_spd_t = -25.0
        for idx, b in enumerate(beats):
            if b.get("role") in ("hook", "outro"):
                continue
            spd = float(b.get("speed", 1.0))
            st_t = round(float(clip_starts[idx]), 2)
            du_t = float(clip_durs[idx])
            if spd < 1.5 or du_t < 1.8 or st_t < 3.0 or st_t > max(4.0, base_dur - 8.0):
                continue
            if st_t - last_spd_t < 24.0:
                continue
            spd_idx += 1
            last_spd_t = st_t
            desc = _clean_label_text(str(b.get("note", "")).split("：", 1)[-1] or "快速过场", 10)
            fname = f"ov_spd_{spd_idx}.mov"
            jobs.append({
                "filename": fname,
                "type": "speed",
                "dur": 2.6,
                "label": f"{spd:.1f}x {desc}",
            })
            events.append({"filename": fname, "start": st_t, "dur": 2.6})
            click = _resolve_sfx(root, sfx_map, "click.mp3", 0.20)
            if click:
                sfx_events.append({**click, "start": st_t})
            if spd_idx >= 4:
                break

    # 4. Prop / dish highlight tags (right mid, max 4)
    if ov_flags.get("itemTag", True):
        prop_keywords = ("小米", "Ultra", "iPhone", "eSIM", "咖啡", "瑰夏", "冷萃", "拉花", "手冲", "挂耳", "机车", "特写", "菜单", "面线", "亮点", "展示")
        prop_idx = 0
        last_prop_t = -20.0
        for idx, b in enumerate(beats):
            if b.get("role") in ("hook", "outro"):
                continue
            note = str(b.get("note", ""))
            st_t = round(float(clip_starts[idx]), 2)
            du_t = float(clip_durs[idx])
            if du_t < 2.2 or st_t < 8.0 or st_t > max(9.0, base_dur - 9.0) or st_t - last_prop_t < 22.0:
                continue
            if not any(k in note for k in prop_keywords):
                continue
            prop_idx += 1
            last_prop_t = st_t
            parts = note.split("：", 1)
            t1 = _clean_label_text(parts[0] if len(parts) > 1 else note, 14) or "画面亮点"
            t2 = _clean_label_text(parts[1] if len(parts) > 1 else "现场细节记录", 18) or "现场细节"
            fname = f"ov_prop_{prop_idx}.mov"
            jobs.append({
                "filename": fname,
                "type": "itemTag",
                "dur": 3.4,
                "title": t1,
                "sub": t2,
            })
            events.append({"filename": fname, "start": st_t, "dur": 3.4})
            pop = _resolve_sfx(root, sfx_map, "pop-light.mp3", 0.25)
            if pop:
                sfx_events.append({**pop, "start": st_t})
            if prop_idx >= 4:
                break

    # 5. Handwritten S4 stickers (explicit caption stickers first, then standout quotes, max 5)
    if ov_flags.get("sticker", True):
        captions = bundle.get("captions", [])
        explicit_cands = [c for c in captions if str(c.get("sticker", "")).strip()]
        auto_cands = [
            c for c in captions
            if not str(c.get("sticker", "")).strip()
            and float(c.get("start", 0.0)) >= 8.0
            and float(c.get("start", 0.0)) <= max(9.0, base_dur - 9.0)
            and (
                len(str(c.get("text", ""))) >= 6
                and any(k in str(c.get("text", "")) for k in ("居然", "其实", "真的", "终于", "没想到", "厉害", "好喝", "直接", "老板", "哈哈", "怎么", "不是", "还是", "买单"))
            )
        ]
        chosen = []
        last_co_t = -20.0
        min_st = min(6.0, max(3.6, base_dur * 0.25))
        max_st = max(min_st + 0.5, base_dur - min(7.5, base_dur * 0.35))
        for c in explicit_cands + auto_cands:
            st_t = round(float(c.get("start", 0.0)), 2)
            if st_t < min_st or st_t > max_st:
                continue
            if st_t - last_co_t < 18.0:
                continue
            txt = str(c.get("sticker", "")).strip() or str(c.get("text", "")).strip()
            if not txt:
                continue
            chosen.append((st_t, txt[:18]))
            last_co_t = st_t
            if len(chosen) >= 5:
                break

        for co_idx, (st_t, txt) in enumerate(chosen, 1):
            align = "left" if co_idx % 2 == 1 else "right"
            theme = "yellow" if co_idx % 2 == 1 else "blue"
            fname = f"ov_co_{co_idx}.mov"
            jobs.append({
                "filename": fname,
                "type": "sticker",
                "dur": 3.4,
                "text": txt,
                "align": align,
                "theme": theme,
            })
            events.append({"filename": fname, "start": st_t, "dur": 3.4})
            sfx_name = "sparkle.mp3" if co_idx % 2 == 1 else "pop-light.mp3"
            sfx_hit = _resolve_sfx(root, sfx_map, sfx_name, 0.25)
            if sfx_hit:
                sfx_events.append({**sfx_hit, "start": st_t})

    # 6. Transparent frosted outro overlay (5.0s at tail)
    if ov_flags.get("outro", True) and base_dur >= 6.0:
        outro_dur = min(5.0, max(2.5, base_dur * 0.25))
        outro_st = round(max(0.0, base_dur - outro_dur), 2)
        outro_txt = str(visual.get("outro_text") or "今日记录完成 · 下期见").strip()
        jobs.append({
            "filename": "ov_outro_v1.mov",
            "type": "outro",
            "dur": round(outro_dur, 2),
            "text": outro_txt[:24],
            "subText": "感谢观看 · 真实 Vlog 日常记录",
        })
        events.append({"filename": "ov_outro_v1.mov", "start": outro_st, "dur": round(outro_dur, 2)})

    return {
        "jobs": jobs,
        "events": events,
        "sfx_events": sfx_events,
        "progressBar": bool(ov_flags.get("progress", True)),
        "fps": int(round(timeline.get("canvas", {}).get("fps", 30.0))),
    }


def composite_final_with_overlays(
    base_mp4: Path,
    ass_path: Path,
    final_mp4: Path,
    schedule: Dict[str, Any],
    cache_dir: Path,
    log_cb: Optional[Callable[[int, str, str], None]] = None,
) -> Dict[str, Any]:
    """
    Composite Puppeteer transparent overlays + progress bar (Pass 1),
    then burn S4 subtitles + mix layered SFX with graceful fallback (Pass 2).
    """
    base_meta = probe_file(base_mp4)
    base_w = max(2, int(base_meta.get("width") or 1080))
    base_h = max(2, int(base_meta.get("height") or 1920))
    base_dur = max(0.5, float(base_meta.get("video_duration") or base_meta.get("duration") or 10.0))

    cache_dir.mkdir(parents=True, exist_ok=True)
    jobs = schedule.get("jobs", [])
    events = list(schedule.get("events", []))
    sfx_events = list(schedule.get("sfx_events", []))
    want_progress = bool(schedule.get("progressBar", True))

    overlays_rendered = False
    if (jobs or want_progress) and RENDER_OVERLAYS_MJS.is_file():
        if log_cb:
            log_cb(35, "Chrome 渲染透明 V1/S4 动效贴片", f"准备渲染 {len(jobs)} 个透明 ProRes 4444 贴片...")
        spec_path = cache_dir / "overlay_spec.json"
        spec_path.write_text(json.dumps({
            "fps": schedule.get("fps", 30),
            "progressBar": want_progress,
            "jobs": jobs,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        res_node = subprocess.run(
            ["node", str(RENDER_OVERLAYS_MJS), str(spec_path), str(cache_dir)],
            capture_output=True,
            text=True,
        )
        if res_node.returncode == 0:
            overlays_rendered = True
        else:
            err_tail = (res_node.stderr or res_node.stdout or "unknown error").strip()[-240:]
            if log_cb:
                log_cb(45, "贴片渲染降级", f"Chrome/Puppeteer 不可用，自动降级为 S4 字幕+音效合成（{err_tail}）")

    valid_events = [ev for ev in events if (cache_dir / ev["filename"]).is_file()]
    progress_png = cache_dir / "progress_bar.png"
    has_progress_png = want_progress and progress_png.is_file()

    with tempfile.TemporaryDirectory(prefix="vlogcraft_mux_") as tmp_dir:
        tmp_p = Path(tmp_dir)
        pass2_input = base_mp4

        # Pass 1: Composite transparent .mov overlays + progress bar
        if valid_events or has_progress_png:
            if log_cb:
                log_cb(65, "叠加透明包装层", f"合成 {len(valid_events)} 个透明动效贴片到 {base_w}x{base_h} 画布...")
            ov_mp4 = tmp_p / "pass1_overlays.mp4"
            cmd_p1 = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(base_mp4)]
            fc_p1 = []
            cur_v = "[0:v]"
            idx_in = 1
            need_scale = (base_w != 1080 or base_h != 1920)
            for ev in valid_events:
                mov_p = cache_dir / ev["filename"]
                st_t = max(0.0, float(ev.get("start", 0.0)))
                du_t = max(0.2, float(ev.get("dur", 3.4)))
                if st_t > 0.0:
                    cmd_p1.extend(["-itsoffset", f"{st_t:.2f}", "-i", str(mov_p)])
                else:
                    cmd_p1.extend(["-i", str(mov_p)])
                src_lbl = f"[{idx_in}:v]"
                if need_scale:
                    scaled_lbl = f"[ovs_{idx_in}]"
                    fc_p1.append(f"[{idx_in}:v]scale={base_w}:{base_h}{scaled_lbl}")
                    src_lbl = scaled_lbl
                nxt_v = f"[vo_{idx_in}]"
                en_t = min(base_dur, st_t + du_t + 0.05)
                fc_p1.append(f"{cur_v}{src_lbl}overlay=0:0:eof_action=pass:enable='between(t,{st_t:.2f},{en_t:.2f})'{nxt_v}")
                cur_v = nxt_v
                idx_in += 1

            if has_progress_png:
                cmd_p1.extend(["-loop", "1", "-t", f"{base_dur:.2f}", "-i", str(progress_png)])
                pb_lbl = f"[{idx_in}:v]"
                if need_scale:
                    pb_h = max(4, int(round(6 * base_w / 1080.0)))
                    fc_p1.append(f"[{idx_in}:v]scale={base_w}:{pb_h}[pb_s]")
                    pb_lbl = "[pb_s]"
                nxt_v = f"[vo_pb]"
                fc_p1.append(f"{cur_v}{pb_lbl}overlay=x='(t/{base_dur:.3f}-1)*W':y=0:shortest=1{nxt_v}")
                cur_v = nxt_v

            cmd_p1.extend([
                "-filter_complex", ";".join(fc_p1),
                "-map", cur_v, "-map", "0:a",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "copy",
                str(ov_mp4),
            ])
            res_p1 = subprocess.run(cmd_p1, capture_output=True, text=True)
            if res_p1.returncode != 0:
                raise RuntimeError(f"Pass 1 透明贴片叠加失败: {res_p1.stderr}")
            pass2_input = ov_mp4

        # Pass 2: Burn S4 ASS subtitles + mix layered SFX
        if log_cb:
            log_cb(85, "烧录 S4 字幕与音效混音", f"烧录字幕并混入 {len(sfx_events)} 处轻音效...")
        escaped_ass = str(ass_path).replace(":", "\\:").replace("'", "\\'")
        vf_p2 = f"[0:v]subtitles='{escaped_ass}'[v_sub]"
        if want_progress and not has_progress_png:
            pb_h = max(4, int(round(6 * base_w / 1080.0)))
            vf_p2 = (
                f"[0:v]subtitles='{escaped_ass}',"
                f"drawbox=x=0:y=0:w='max(1,floor(iw*t/{base_dur:.3f}))':h={pb_h}:color=0xF59E0B@0.92:t=fill[v_sub]"
            )

        cmd_p2 = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(pass2_input)]
        fc_p2 = [vf_p2]
        a_labels = ["[0:a]"]
        valid_sfx = [
            sx for sx in sfx_events
            if Path(sx["file"]).is_file() and 0.0 <= float(sx.get("start", 0.0)) < base_dur
        ]
        for s_idx, sx in enumerate(valid_sfx, start=1):
            cmd_p2.extend(["-i", str(sx["file"])])
            ms = int(round(float(sx["start"]) * 1000))
            vol = max(0.05, min(1.0, float(sx.get("volume", 0.25))))
            lbl = f"[sx_{s_idx}]"
            fc_p2.append(f"[{s_idx}:a]adelay={ms}|{ms},volume={vol:.2f}{lbl}")
            a_labels.append(lbl)

        fade_st = max(0.0, base_dur - 1.8)
        if len(a_labels) > 1:
            fc_p2.append(
                f"{''.join(a_labels)}amix=inputs={len(a_labels)}:duration=first:normalize=0,"
                f"afade=t=out:st={fade_st:.2f}:d=1.8,alimiter=limit=0.90[a_out]"
            )
        else:
            fc_p2.append(f"[0:a]afade=t=out:st={fade_st:.2f}:d=1.8,alimiter=limit=0.90[a_out]")

        cmd_p2.extend([
            "-filter_complex", ";".join(fc_p2),
            "-map", "[v_sub]", "-map", "[a_out]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            str(final_mp4),
        ])
        res_p2 = subprocess.run(cmd_p2, capture_output=True, text=True)
        if res_p2.returncode != 0:
            raise RuntimeError(f"Pass 2 合片失败: {res_p2.stderr}")

    out_meta = probe_file(final_mp4)
    v_d = float(out_meta.get("video_duration", out_meta["duration"]))
    a_d = float(out_meta.get("audio_duration", 0.0))
    if out_meta.get("has_audio") and abs(v_d - a_d) > 1.0:
        raise RuntimeError(f"成片音画时长不一致（video={v_d:.2f}s vs audio={a_d:.2f}s）")

    return {
        "duration": round(v_d, 2),
        "overlay_count": len(valid_events),
        "sfx_count": len(valid_sfx),
        "overlays_rendered": overlays_rendered,
        "has_progress_bar": has_progress_png or want_progress,
    }
