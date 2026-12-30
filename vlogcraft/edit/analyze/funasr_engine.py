from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_FUNASR_MODELSCOPE_MAP: Dict[str, str] = {
    "paraformer-zh": "iic/speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch",
    "fsmn-vad": "iic/speech_fsmn_vad_zh-cn-16k-common-pytorch",
    "ct-punc": "iic/punc_ct-transformer_cn-en-common-vocab471067-large",
}


def _resolve_local_model_dir(model_id: str) -> str:
    """Resolve a FunASR alias to its cached local ModelScope snapshot dir to skip network checks."""
    repo_id = _FUNASR_MODELSCOPE_MAP.get(model_id, model_id)
    if "/" not in repo_id:
        return model_id
    org, name = repo_id.split("/", 1)
    ms_root = Path.home() / ".cache" / "modelscope"
    candidates = [
        ms_root / "models" / f"{org}--{name}" / "snapshots" / "master",
        ms_root / "hub" / "models" / org / name,
        ms_root / "hub" / org / name,
    ]
    for cand in candidates:
        if (cand / "model.pt").is_file() or (cand / "model.onnx").is_file():
            return str(cand)
    return model_id


PUNCT_CHARS = set("，,。？！?!；;、﹐：:\"'“”‘’（）()《》<>[]【】…—-")

DEFAULT_PROTECTED_WORDS: Tuple[str, ...] = tuple(
    sorted(
        {
            "酒心巧克力", "厌氧日晒", "红酒日晒", "云南桂花", "桂花风味", "红蜜处理",
            "浅中烘焙", "中深烘焙", "中度烘焙", "单一产地", "破渣捞渣", "产区风味",
            "表情管理", "甜而不腻", "深海鱼丸", "包心鱼丸", "小米Ultra", "馡季铁板烧",
            "三顿半", "星巴克", "耶加雪菲", "埃塞俄比亚", "哥伦比亚", "肯尼亚",
            "蜜处理", "发酵味", "桂花香", "茉莉花", "话梅糖", "辨识度", "咖啡豆",
            "电子秤", "护手霜", "白衬衫", "卡蒂姆", "开卷考", "闭卷考", "评论区",
            "老板娘", "姐妹们", "铁板烧", "爵士舞", "浅中烘", "中深烘", "冰美式",
            "冻干粉", "手冲壶", "磨豆机", "水洗", "日晒", "红蜜", "厌氧", "湿刨",
            "浅烘", "中烘", "深烘", "烘焙", "盲测", "横评", "杯测", "空镜", "口播",
            "柑橘", "花香", "果酸", "回甘", "醇厚", "顺滑", "通透", "干净", "冠军",
            "周总", "阮总", "沫沫",
        },
        key=len,
        reverse=True,
    )
)


def _merge_protected_word_units(
    clause_units: List[Dict[str, Any]],
    protected_words: Tuple[str, ...] = DEFAULT_PROTECTED_WORDS,
) -> List[Dict[str, Any]]:
    """Merge contiguous single-character units matching protected domain words into atomic timed tokens."""
    if not clause_units or not protected_words:
        return list(clause_units)
    merged: List[Dict[str, Any]] = []
    n = len(clause_units)
    i = 0
    while i < n:
        u0 = clause_units[i]
        if len(u0["tok"]) > 1:
            merged.append(u0)
            i += 1
            continue
        matched_len = 0
        # Build lookahead string up to 8 units (stopping before internal clause breaks)
        max_look = min(n - i, 8)
        look_str = "".join(clause_units[i + k]["tok"] for k in range(max_look))
        for pw in protected_words:
            if len(pw) >= 2 and look_str.startswith(pw):
                # Find how many units compose `pw`
                acc = ""
                cnt = 0
                for k in range(max_look):
                    acc += clause_units[i + k]["tok"]
                    cnt += 1
                    if acc == pw:
                        matched_len = cnt
                        break
                    if len(acc) > len(pw):
                        break
                if matched_len >= 2:
                    break
        if matched_len >= 2:
            span_units = clause_units[i : i + matched_len]
            merged.append({
                "tok": "".join(x["tok"] for x in span_units),
                "s": span_units[0]["s"],
                "e": span_units[-1]["e"],
                "punct_after": span_units[-1].get("punct_after", ""),
            })
            i += matched_len
        else:
            merged.append(u0)
            i += 1
    return merged


def _dp_wrap_word_units(
    word_units: List[Dict[str, Any]],
    max_chars: int = 12,
) -> List[List[Dict[str, Any]]]:
    """Wrap atomic word units into balanced lines <= max_chars via dynamic programming (zero mid-word splits)."""
    if not word_units:
        return []
    total_chars = sum(len(u["tok"]) for u in word_units)
    if total_chars <= max_chars:
        return [word_units]

    n = len(word_units)
    num_lines_est = max(2, (total_chars + max_chars - 1) // max_chars)
    ideal = total_chars / num_lines_est
    INF = 1e12
    dp = [INF] * (n + 1)
    nxt = [n] * (n + 1)
    dp[n] = 0.0

    for i in range(n - 1, -1, -1):
        line_len = 0
        for j in range(i, n):
            w_len = len(word_units[j]["tok"])
            if j > i and line_len + w_len > max_chars:
                break
            line_len += w_len
            is_last = (j + 1 == n)
            diff_cost = (ideal - line_len) ** 2
            orphan_penalty = 80.0 if (line_len <= 2 and total_chars >= 6) else 0.0
            line_count_cost = 18.0
            cand = line_count_cost + diff_cost + orphan_penalty + (0.0 if is_last else dp[j + 1])
            if cand < dp[i]:
                dp[i] = cand
                nxt[i] = j + 1

    groups: List[List[Dict[str, Any]]] = []
    cur = 0
    while cur < n:
        step = nxt[cur] if nxt[cur] > cur else cur + 1
        groups.append(word_units[cur:step])
        cur = step
    return groups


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
    protected_words: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Split FunASR text + millisecond character timestamps into <= max_chars subtitle cues
    whose start/end strictly track real spoken onset/offset without padding silent gaps,
    using protected-word merging + DP balanced wrapping to prevent mid-word line splits.
    """
    units = _tokenize_with_timestamps(text, timestamps_ms)
    if not units:
        return []

    spd = max(0.25, float(speed))
    extra_global_pw: Tuple[str, ...] = ()
    try:
        lex_file = Path(__file__).resolve().parents[3] / "library" / "lexicon.json"
        if lex_file.is_file():
            lex_data = json.loads(lex_file.read_text(encoding="utf-8"))
            if isinstance(lex_data.get("protected_words"), list):
                extra_global_pw = tuple(
                    str(w).strip() for w in lex_data["protected_words"] if len(str(w).strip()) >= 2
                )
    except Exception:
        extra_global_pw = ()
    all_pw = set(DEFAULT_PROTECTED_WORDS) | set(extra_global_pw) | set(protected_words or ())
    pw_tuple = tuple(sorted(all_pw, key=len, reverse=True))

    # 1. Group units into natural clauses at punctuation or long acoustic pauses
    clauses: List[List[Dict[str, Any]]] = []
    cur: List[Dict[str, Any]] = []
    for u in units:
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

    # 2. Apply homophone corrections at clause level (preserving unit count when length matches),
    #    merge protected multi-character domain words, and DP-wrap into balanced <=max_chars lines.
    out: List[Dict[str, Any]] = []
    for cl in clauses:
        if corrections:
            raw_cl = "".join(x["tok"] for x in cl)
            fixed_cl = raw_cl
            for src_k, dst_v in corrections:
                if src_k in fixed_cl and len(src_k) == len(dst_v) and all(len(x["tok"]) == 1 for x in cl):
                    fixed_cl = fixed_cl.replace(src_k, dst_v)
            if fixed_cl != raw_cl and len(fixed_cl) == len(cl):
                cl = [{**u, "tok": ch} for u, ch in zip(cl, fixed_cl)]

        word_units = _merge_protected_word_units(cl, pw_tuple)
        sub_groups = _dp_wrap_word_units(word_units, max_chars=max_chars)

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
asr_model = payload.get("asr_model", "paraformer-zh")
punc_model = payload.get("punc_model", "ct-punc")
vad_model = payload.get("vad_model", "fsmn-vad")
kwargs = dict(model=asr_model, punc_model=punc_model, device="cpu", disable_update=True, log_level="ERROR")
if use_vad:
    kwargs["vad_model"] = vad_model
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


def _clip_asr_cache_key(spec: Dict[str, Any], use_vad: bool, loudnorm_audio: bool) -> str:
    src = Path(spec["src"]).resolve()
    try:
        st = src.stat()
        mtime_ns, size = int(st.st_mtime_ns), int(st.st_size)
    except OSError:
        mtime_ns, size = 0, 0
    key_obj = {
        "v": "funasr_v1",
        "src": str(src),
        "mtime_ns": mtime_ns,
        "size": size,
        "in": spec.get("in"),
        "out": spec.get("out"),
        "use_vad": bool(use_vad),
        "loudnorm": bool(loudnorm_audio),
    }
    return hashlib.sha1(json.dumps(key_obj, sort_keys=True).encode("utf-8")).hexdigest()


def transcribe_clips_with_funasr(
    clip_specs: List[Dict[str, Any]],
    max_chars: int = 12,
    loudnorm_audio: bool = True,
    use_vad: bool = True,
    corrections: Optional[List[Tuple[str, str]]] = None,
    python_bin: Optional[str | Path] = None,
    cache_path: Optional[str | Path | bool] = None,
) -> List[List[Dict[str, Any]]]:
    """
    Batch-transcribe multiple clip slices with a single FunASR Paraformer model load.
    Supports persistent clip-level JSON cache and parallel WAV extraction.
    Each clip_spec supports {"src": path, "in": float|None, "out": float|None, "speed": float}.
    Returns one list of timestamped <=max_chars subtitle cues per input clip.
    """
    if not clip_specs:
        return []

    use_cache = (cache_path is not False) and (os.environ.get("VLOGCRAFT_DISABLE_ASR_CACHE") != "1")
    resolved_cache: Optional[Path] = None
    cache_data: Dict[str, Dict[str, Any]] = {}
    if use_cache:
        resolved_cache = (
            Path(cache_path).expanduser().resolve()
            if isinstance(cache_path, (str, Path))
            else Path.home() / ".cache" / "vlogcraft" / "funasr_clip_cache.json"
        )
        if resolved_cache.is_file():
            try:
                loaded = json.loads(resolved_cache.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    cache_data = loaded
            except Exception:
                cache_data = {}

    raw_results: List[Optional[Dict[str, Any]]] = [None] * len(clip_specs)
    keys: List[str] = [_clip_asr_cache_key(sp, use_vad, loudnorm_audio) for sp in clip_specs]
    miss_indices: List[int] = []
    for idx, k in enumerate(keys):
        if use_cache and k in cache_data:
            raw_results[idx] = cache_data[k]
        else:
            miss_indices.append(idx)

    if miss_indices:
        py = _find_funasr_python(python_bin)
        with tempfile.TemporaryDirectory(prefix="vlogcraft_funasr_") as tmp:
            tmp_p = Path(tmp)

            def _extract_wav(idx: int) -> str:
                spec = clip_specs[idx]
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
                return str(wav)

            with ThreadPoolExecutor(max_workers=min(8, max(1, len(miss_indices)))) as ex:
                wav_paths = list(ex.map(_extract_wav, miss_indices))

            runner_payload = {
                "wavs": wav_paths,
                "use_vad": use_vad,
                "asr_model": _resolve_local_model_dir("paraformer-zh"),
                "vad_model": _resolve_local_model_dir("fsmn-vad"),
                "punc_model": _resolve_local_model_dir("ct-punc"),
            }
            proc = subprocess.run(
                [str(py), "-c", _BATCH_RUNNER, json.dumps(runner_payload)],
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
            fresh_results = json.loads(raw_line[len("__FUNASR_JSON__"):])

        for idx, raw in zip(miss_indices, fresh_results):
            raw_results[idx] = raw
            if use_cache:
                cache_data[keys[idx]] = raw

        if use_cache and resolved_cache is not None:
            resolved_cache.parent.mkdir(parents=True, exist_ok=True)
            if len(cache_data) > 4000:
                # Keep newest 3000 entries
                keep_keys = list(cache_data.keys())[-3000:]
                cache_data = {k: cache_data[k] for k in keep_keys}
            tmp_cache = resolved_cache.with_suffix(".tmp")
            tmp_cache.write_text(json.dumps(cache_data, ensure_ascii=False), encoding="utf-8")
            tmp_cache.replace(resolved_cache)

    all_cues: List[List[Dict[str, Any]]] = []
    for spec, raw in zip(clip_specs, raw_results):
        raw_d = raw or {}
        spd = float(spec.get("speed", 1.0))
        cues = split_timestamped_text(
            raw_d.get("text", ""),
            raw_d.get("timestamp", []),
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
