import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


PUNCT_CHARS = set("，,。？！?!；;、﹐：:\"'“”‘’（）()《》<>[]【】…—-")


def _find_funasr_python(python_bin: Optional[str | Path] = None) -> Path:
    if python_bin:
        p = Path(python_bin).expanduser().resolve()
        if p.is_file():
            return p
        raise FileNotFoundError(f"FunASR python not found: {p}")
    root = Path(__file__).resolve().parents[3]
    for cand in [
        root / ".venv_asr" / "bin" / "python",
        root / ".venv" / "bin" / "python",
        Path(sys.executable),
    ]:
        if cand.is_file():
            res = subprocess.run(
                [str(cand), "-c", "import funasr"],
                capture_output=True,
                text=True,
            )
            if res.returncode == 0:
                return cand
    raise RuntimeError("No Python environment with 'funasr' installed was found")


def _tokenize_with_timestamps(
    text: str,
    timestamps_ms: List[List[int]],
) -> List[Dict[str, Any]]:
    """
    Pair each spoken unit in `text` (CJK char or ASCII word) with its [start_ms, end_ms]
    from FunASR Paraformer, while preserving punctuation markers for phrase splitting.
    """
    units: List[Dict[str, Any]] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch in PUNCT_CHARS:
            if units:
                units[-1]["punct_after"] = ch
            i += 1
            continue
        if ch.isascii() and ch.isalnum():
            j = i
            while j < n and text[j].isascii() and (text[j].isalnum() or text[j] in ".-"):
                j += 1
            units.append({"tok": text[i:j], "punct_after": ""})
            i = j
        else:
            units.append({"tok": ch, "punct_after": ""})
            i += 1

    if not units:
        return []

    if len(timestamps_ms) == len(units):
        for u, ts in zip(units, timestamps_ms):
            u["s"] = int(ts[0])
            u["e"] = int(ts[1])
    elif timestamps_ms:
        t_min = int(timestamps_ms[0][0])
        t_max = max(t_min + 100, int(timestamps_ms[-1][1]))
        total = len(units)
        for idx, u in enumerate(units):
            u["s"] = int(round(t_min + (t_max - t_min) * (idx / total)))
            u["e"] = int(round(t_min + (t_max - t_min) * ((idx + 1) / total)))
    else:
        return []
    return units


def split_timestamped_text(
    text: str,
    timestamps_ms: List[List[int]],
    speed: float = 1.0,
    max_chars: int = 12,
    pause_split_ms: int = 550,
    corrections: Optional[List[Tuple[str, str]]] = None,
) -> List[Dict[str, Any]]:
    """
    Split FunASR text + millisecond character timestamps into <= max_chars subtitle cues
    whose start/end strictly track real spoken onset/offset without padding silent gaps.
    """
    units = _tokenize_with_timestamps(text, timestamps_ms)
    if not units:
        return []

    spd = max(0.25, float(speed))

    # 1. Group units into natural clauses at punctuation or long acoustic pauses
    clauses: List[List[Dict[str, Any]]] = []
    cur: List[Dict[str, Any]] = []
    for idx, u in enumerate(units):
        if cur:
            gap = u["s"] - cur[-1]["e"]
            if gap >= pause_split_ms:
                clauses.append(cur)
                cur = []
        cur.append(u)
        if u["punct_after"] in {"，", ",", "。", "？", "！", "?", "!", "；", ";", "：", ":"}:
            clauses.append(cur)
            cur = []
    if cur:
        clauses.append(cur)

    # 2. Wrap clauses exceeding max_chars without splitting words, keeping exact token spans
    out: List[Dict[str, Any]] = []
    for cl in clauses:
        sub_groups: List[List[Dict[str, Any]]] = []
        buf: List[Dict[str, Any]] = []
        buf_len = 0
        for u in cl:
            t_len = len(u["tok"])
            if buf and buf_len + t_len > max_chars:
                sub_groups.append(buf)
                buf = [u]
                buf_len = t_len
            else:
                buf.append(u)
                buf_len += t_len
        if buf:
            sub_groups.append(buf)

        # Avoid ugly 1-char orphan tail if previous sub_group can balance cleanly
        if len(sub_groups) >= 2 and len("".join(x["tok"] for x in sub_groups[-1])) == 1 and len(sub_groups[-2]) >= 4:
            moved = sub_groups[-2].pop()
            sub_groups[-1].insert(0, moved)

        for grp in sub_groups:
            phrase = "".join(x["tok"] for x in grp).strip()
            if not phrase:
                continue
            if corrections:
                for src_k, dst_v in corrections:
                    phrase = phrase.replace(src_k, dst_v)
                phrase = phrase.strip(" ,，.。、;；:：")
                if not phrase:
                    continue
            st = round((grp[0]["s"] / 1000.0) / spd, 2)
            en = round((grp[-1]["e"] / 1000.0) / spd, 2)
            if en <= st + 0.08:
                en = round(st + 0.25, 2)
            out.append({"start": st, "end": en, "text": phrase})

    return out


_BATCH_RUNNER = """
import json, sys
from funasr import AutoModel

payload = json.loads(sys.argv[1])
items = payload["wavs"]
use_vad = payload.get("use_vad", True)
kwargs = dict(model="paraformer-zh", punc_model="ct-punc", disable_update=True)
if use_vad:
    kwargs["vad_model"] = "fsmn-vad"
model = AutoModel(**kwargs)
results = []
for wav in items:
    res = model.generate(input=wav, batch_size_s=300)
    if res and isinstance(res, list):
        r0 = res[0]
        results.append({
            "text": r0.get("text", ""),
            "timestamp": r0.get("timestamp", []),
        })
    else:
        results.append({"text": "", "timestamp": []})
print("__FUNASR_JSON__" + json.dumps(results, ensure_ascii=False))
"""


def transcribe_clips_with_funasr(
    clip_specs: List[Dict[str, Any]],
    max_chars: int = 12,
    loudnorm_audio: bool = True,
    use_vad: bool = True,
    corrections: Optional[List[Tuple[str, str]]] = None,
    python_bin: Optional[str | Path] = None,
) -> List[List[Dict[str, Any]]]:
    """
    Batch-transcribe multiple clip slices with a single FunASR Paraformer model load.
    Each clip_spec supports {"src": path, "in": float|None, "out": float|None, "speed": float}.
    Returns one list of timestamped <=max_chars subtitle cues per input clip.
    """
    if not clip_specs:
        return []
    py = _find_funasr_python(python_bin)

    with tempfile.TemporaryDirectory(prefix="vlogcraft_funasr_") as tmp:
        tmp_p = Path(tmp)
        wav_paths: List[str] = []
        for idx, spec in enumerate(clip_specs):
            src = Path(spec["src"]).resolve()
            wav = tmp_p / f"clip_{idx:03d}.wav"
            cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
            c_in = spec.get("in")
            c_out = spec.get("out")
            if c_in is not None:
                cmd.extend(["-ss", str(float(c_in))])
            if c_out is not None and c_in is not None:
                cmd.extend(["-t", str(max(0.1, float(c_out) - float(c_in)))])
            elif c_out is not None:
                cmd.extend(["-t", str(float(c_out))])
            cmd.extend(["-i", str(src), "-vn", "-ac", "1", "-ar", "16000"])
            if loudnorm_audio:
                cmd.extend(["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"])
            cmd.extend(["-c:a", "pcm_s16le", str(wav)])
            subprocess.run(cmd, check=True)
            wav_paths.append(str(wav))

        proc = subprocess.run(
            [str(py), "-c", _BATCH_RUNNER, json.dumps({"wavs": wav_paths, "use_vad": use_vad})],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"FunASR batch failed: {proc.stderr or proc.stdout}")

        raw_line = next(
            (ln for ln in reversed(proc.stdout.splitlines()) if ln.startswith("__FUNASR_JSON__")),
            None,
        )
        if not raw_line:
            raise RuntimeError(f"FunASR output missing JSON marker: {proc.stdout[-400:]}")
        raw_results = json.loads(raw_line[len("__FUNASR_JSON__"):])

    all_cues: List[List[Dict[str, Any]]] = []
    for spec, raw in zip(clip_specs, raw_results):
        spd = float(spec.get("speed", 1.0))
        cues = split_timestamped_text(
            raw.get("text", ""),
            raw.get("timestamp", []),
            speed=spd,
            max_chars=max_chars,
            corrections=corrections,
        )
        all_cues.append(cues)
    return all_cues


def transcribe_with_funasr(
    media_path: str | Path,
    c_in: Optional[float] = None,
    c_out: Optional[float] = None,
    speed: float = 1.0,
    max_chars: int = 12,
    loudnorm_audio: bool = True,
    corrections: Optional[List[Tuple[str, str]]] = None,
    python_bin: Optional[str | Path] = None,
) -> List[Dict[str, Any]]:
    """Transcribe a single media file or slice using FunASR Paraformer with millisecond cues."""
    res = transcribe_clips_with_funasr(
        [{"src": media_path, "in": c_in, "out": c_out, "speed": speed}],
        max_chars=max_chars,
        loudnorm_audio=loudnorm_audio,
        corrections=corrections,
        python_bin=python_bin,
    )
    return res[0] if res else []
