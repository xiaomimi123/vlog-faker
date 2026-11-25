import json
import random
from pathlib import Path
from typing import Any, Dict, List, Optional

def _plan_chronological(
    style: Dict[str, Any],
    mat_list: List[Dict[str, Any]],
    target_duration: Optional[float],
    bgm_file: Optional[str | Path],
    seed: int
) -> Dict[str, Any]:
    """
    Plans a documentary / daily-record Vlog timeline in chronological order.
    Respects natural speech pauses and differentiates pacing by blogger style.
    """
    canvas = style.get("canvas", {"width": 1080, "height": 1920, "fps": 30.0})
    struct = style.get("structure", {})
    sections = struct.get("sections", [])
    hook_sec = next((s for s in sections if s["role"] == "hook"), {})
    body_sec = next((s for s in sections if s["role"] == "body"), {})
    outro_sec = next((s for s in sections if s["role"] == "outro"), {})

    body_p50 = body_sec.get("shot_len_s", {}).get("p50", 2.0)
    body_p90 = body_sec.get("shot_len_s", {}).get("p90", 6.0)
    hook_p50 = hook_sec.get("shot_len_s", {}).get("p50", 1.2)

    # Faster blogger (lower body p50 like xusiying ~1.67s) -> tighter record Vlog;
    # Slower blogger (higher body p50 like laoma ~2.40s) -> calmer, longer dialogue shots.
    pace_factor = max(0.8, min(1.6, body_p50 / 1.8))

    if target_duration:
        total_target = float(target_duration)
    else:
        # Random natural record-vlog duration scaled by blogger pacing
        lo = round(75.0 * pace_factor, 1)
        hi = round(105.0 * pace_factor, 1)
        total_target = round(random.uniform(lo, hi), 1)

    # Filter materials with valid shots, preserving chronological filename order
    ordered_mats = [m for m in mat_list if m.get("shots")]
    if not ordered_mats:
        raise ValueError("No valid candidate shots found in materials!")

    trans_mix = style.get("transitions", {}).get("mix", {"cut": 0.88, "dissolve": 0.08, "fadewhite": 0.04})
    trans_types = list(trans_mix.keys())
    trans_weights = list(trans_mix.values())

    motion_mix = style.get("motion", {}).get("mix", {"static": 0.55, "push-in": 0.35, "pan-left": 0.10})
    # Record vlogs with dialogue feel calmer with more static shots
    if pace_factor > 1.1:
        motion_mix = {"static": 0.68, "push-in": 0.24, "pan-left": 0.08}
    motion_types = list(motion_mix.keys())
    motion_weights = list(motion_mix.values())

    def pick_shot_from_material(mat: Dict[str, Any], desired_len: float, max_cap: float, prefer_speech: bool = True) -> Dict[str, Any]:
        shots = mat.get("shots", [])
        # Prefer shots with speech and duration close to desired_len
        pool = [s for s in shots if s["duration"] >= 1.2] or shots
        if prefer_speech:
            speech_pool = [s for s in pool if s.get("has_speech")]
            if speech_pool:
                pool = speech_pool
        # Choose a shot whose duration best fits the natural range without abrupt truncation
        best = min(pool, key=lambda s: abs(min(s["duration"], max_cap) - desired_len) + random.uniform(0, 0.8))
        s_in = best["start"]
        s_dur = best["duration"]
        if s_dur <= max_cap:
            # Keep the entire pause-bounded sentence intact!
            use_dur = round(s_dur, 2)
        else:
            # Take from the start of the speech segment so we don't jump in mid-sentence
            use_dur = round(max(1.4, min(desired_len, max_cap)), 2)
        return {
            "src": mat["file"],
            "in": round(s_in, 2),
            "out": round(s_in + use_dur, 2),
            "duration": use_dur
        }

    video_track = []
    current_time = 0.0

    def append_clip(seg: Dict[str, Any], role: str, force_cut: bool = False):
        nonlocal current_time
        t_type = "cut" if (force_cut or current_time == 0.0) else random.choices(trans_types, weights=trans_weights)[0]
        m_type = "static" if role == "outro" else random.choices(motion_types, weights=motion_weights)[0]
        item = {
            "src": seg["src"],
            "in": seg["in"],
            "out": seg["out"],
            "start": round(current_time, 2),
            "duration": seg["duration"],
            "speed": 1.0,
            "crop": "center",
            "motion": {
                "type": m_type,
                "from": 1.0,
                "to": 1.05 if m_type == "push-in" else 1.0
            },
            "transition_in": {
                "type": t_type,
                "duration_ms": 300
            },
            "role": role,
            "keep_audio": True
        }
        video_track.append(item)
        current_time = round(current_time + seg["duration"], 2)

    # 1. Hook (4-6s): select 2-3 energetic speech/highlight moments as teaser
    hook_target = random.uniform(4.0, 5.5) if pace_factor < 1.1 else random.uniform(5.0, 7.0)
    vocal_mats = [m for m in ordered_mats if m.get("voice_mean_db", -60) > -30 and m.get("duration", 0) >= 4.0]
    hook_pool = vocal_mats if len(vocal_mats) >= 3 else ordered_mats
    hook_picks = random.sample(hook_pool, min(3, len(hook_pool)))
    hook_accum = 0.0
    for hm in hook_picks:
        if hook_accum >= hook_target:
            break
        desired = round(max(1.3, min(2.8, hook_p50 * 1.45)), 2)
        seg = pick_shot_from_material(hm, desired_len=desired, max_cap=3.2, prefer_speech=True)
        append_clip(seg, role="hook", force_cut=(hook_accum == 0.0))
        hook_accum += seg["duration"]

    # 2. Body: chronological story arc across the full day (from first clip to near-end)
    outro_reserve = 6.0 if pace_factor < 1.1 else 8.0
    body_target = max(15.0, total_target - hook_accum - outro_reserve)

    # Natural shot duration per clip in record vlog mode
    avg_body_shot = max(2.2, min(6.5, body_p50 * 1.65))
    max_body_shot = max(4.5, min(9.5, body_p90 * 1.05))
    est_shots = max(6, int(round(body_target / avg_body_shot)))

    body_candidates = ordered_mats[:-2] if len(ordered_mats) > 4 else ordered_mats
    n_avail = len(body_candidates)

    # Sample evenly across the chronological timeline so morning->noon->afternoon are all represented
    if est_shots <= n_avail:
        step = n_avail / est_shots
        chosen_indices = [min(n_avail - 1, int(i * step + random.uniform(0, max(0.01, step * 0.4)))) for i in range(est_shots)]
        # Deduplicate while preserving chronological order
        chosen_indices = sorted(set(chosen_indices))
        chosen_mats = [body_candidates[i] for i in chosen_indices]
    else:
        chosen_mats = list(body_candidates)

    body_accum = 0.0
    for m in chosen_mats:
        if body_accum >= body_target:
            break
        desired = round(random.gauss(avg_body_shot, avg_body_shot * 0.25), 2)
        desired = max(1.8, min(desired, max_body_shot))
        # Avoid tiny leftover tail
        if body_accum + desired > body_target + 2.5 and body_accum > body_target * 0.85:
            break
        seg = pick_shot_from_material(m, desired_len=desired, max_cap=max_body_shot, prefer_speech=True)
        append_clip(seg, role="body")
        body_accum += seg["duration"]

    # 3. Outro: last 1-2 chronological clips for natural wrap-up
    outro_mats = ordered_mats[-2:] if len(ordered_mats) >= 2 else ordered_mats[-1:]
    outro_accum = 0.0
    for om in outro_mats:
        if outro_accum >= outro_reserve:
            break
        desired = round(max(2.5, min(5.5, outro_reserve / len(outro_mats))), 2)
        seg = pick_shot_from_material(om, desired_len=desired, max_cap=6.5, prefer_speech=True)
        append_clip(seg, role="outro")
        outro_accum += seg["duration"]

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
        "mode": "chronological",
        "keep_source_audio": True,
        "canvas": canvas,
        "duration": round(current_time, 2),
        "tracks": {
            "video": video_track,
            "audio": audio_track,
            "captions": [],
            "overlays": []
        }
    }


def plan_timeline(
    style_data: Dict[str, Any] | str | Path,
    materials: List[Dict[str, Any]] | str | Path,
    target_duration: float = None,
    bgm_file: Optional[str | Path] = None,
    seed: int = 42,
    mode: str = "shuffle"
) -> Dict[str, Any]:
    """
    Plans a timeline according to a Style Template and available raw materials.
    mode='shuffle' (default): classic montage sampling.
    mode='chronological': documentary/record Vlog keeping shooting order & speech pauses.
    """
    random.seed(seed)

    if isinstance(style_data, (str, Path)):
        with open(style_data, "r", encoding="utf-8") as f:
            style = json.load(f)
    else:
        style = style_data

    if isinstance(materials, (str, Path)):
        with open(materials, "r", encoding="utf-8") as f:
            mat_list = json.load(f)
    else:
        mat_list = materials

    if mode == "chronological":
        return _plan_chronological(style, mat_list, target_duration, bgm_file, seed)

    canvas = style.get("canvas", {"width": 1080, "height": 1920, "fps": 30.0})
    struct = style.get("structure", {})
    t_min, t_max = struct.get("target_duration_s", [30.0, 60.0])
    total_target = target_duration if target_duration else (t_min + t_max) / 2.0

    # Build candidate pool
    candidates = []
    for m in mat_list:
        fpath = m["file"]
        for s in m.get("shots", []):
            if s["duration"] >= 1.0:
                candidates.append({
                    "src": fpath,
                    "in": s["start"],
                    "out": s["end"],
                    "max_dur": s["duration"]
                })
    
    if not candidates:
        raise ValueError("No valid candidate shots found in materials!")

    # Shuffle pool with seed
    random.shuffle(candidates)

    sections = struct.get("sections", [
        {"role": "hook", "duration_s": [3.0, 5.0], "shot_len_s": {"p50": 1.2}},
        {"role": "body", "shot_len_s": {"p50": 2.2}},
        {"role": "outro", "duration_s": [3.0, 5.0], "shot_len_s": {"p50": 2.5}}
    ])

    # Transition & motion sampling pools
    trans_mix = style.get("transitions", {}).get("mix", {"cut": 0.85, "dissolve": 0.15})
    trans_types = list(trans_mix.keys())
    trans_weights = list(trans_mix.values())

    motion_mix = style.get("motion", {}).get("mix", {"static": 0.5, "push-in": 0.35, "pan-left": 0.15})
    motion_types = list(motion_mix.keys())
    motion_weights = list(motion_mix.values())

    video_track = []
    current_time = 0.0
    cand_idx = 0

    def pick_next_candidate():
        nonlocal cand_idx
        cand = candidates[cand_idx % len(candidates)]
        cand_idx += 1
        return cand

    # Distribute sections
    hook_sec = next((s for s in sections if s["role"] == "hook"), None)
    outro_sec = next((s for s in sections if s["role"] == "outro"), None)
    body_sec = next((s for s in sections if s["role"] == "body"), None)

    hook_dur = random.uniform(*(hook_sec.get("duration_s", [3.0, 5.0]))) if hook_sec else 4.0
    outro_dur = random.uniform(*(outro_sec.get("duration_s", [3.0, 5.0]))) if outro_sec else 4.0
    body_dur = max(5.0, total_target - hook_dur - outro_dur)

    section_plan = [
        ("hook", hook_dur, hook_sec.get("shot_len_s", {}).get("p50", 1.2) if hook_sec else 1.2),
        ("body", body_dur, body_sec.get("shot_len_s", {}).get("p50", 2.2) if body_sec else 2.2),
        ("outro", outro_dur, outro_sec.get("shot_len_s", {}).get("p50", 2.5) if outro_sec else 2.5)
    ]

    for role, sec_dur, avg_shot_len in section_plan:
        accum = 0.0
        while accum < sec_dur:
            shot_len = round(random.gauss(avg_shot_len, avg_shot_len * 0.25), 2)
            shot_len = max(0.8, min(shot_len, 4.5))
            if accum + shot_len > sec_dur and accum > 0:
                shot_len = round(sec_dur - accum, 2)
                if shot_len < 0.6:
                    break

            cand = pick_next_candidate()
            cin = cand["in"]
            # Ensure clip has enough duration
            if cand["max_dur"] > shot_len:
                max_offset = cand["max_dur"] - shot_len
                cin += round(random.uniform(0, max_offset), 2)
            cout = round(cin + shot_len, 2)

            t_type = random.choices(trans_types, weights=trans_weights)[0]
            m_type = random.choices(motion_types, weights=motion_weights)[0]

            item = {
                "src": cand["src"],
                "in": cin,
                "out": cout,
                "start": round(current_time, 2),
                "duration": shot_len,
                "speed": 1.0,
                "crop": "center",
                "motion": {
                    "type": m_type,
                    "from": 1.0,
                    "to": 1.06 if m_type == "push-in" else 1.0
                },
                "transition_in": {
                    "type": t_type if current_time > 0 else "cut",
                    "duration_ms": 300
                },
                "role": role
            }
            video_track.append(item)
            current_time += shot_len
            accum += shot_len

    # Audio track
    audio_track = []
    if bgm_file:
        audio_track.append({
            "src": str(Path(bgm_file).resolve()),
            "start": 0.0,
            "in": 0.0,
            "out": round(current_time, 2),
            "gain_db": style.get("audio", {}).get("bgm_gain_db", -16.0),
            "duck": False,
            "role": "bgm"
        })

    timeline = {
        "template": f"{style.get('id', 'custom')}@v{style.get('version', 1)}",
        "seed": seed,
        "canvas": canvas,
        "duration": round(current_time, 2),
        "tracks": {
            "video": video_track,
            "audio": audio_track,
            "captions": [],
            "overlays": []
        }
    }
    return timeline
