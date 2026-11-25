import json
import shutil
from pathlib import Path
from typing import Dict, List, Optional
from .probe import probe_file

def import_reference_video(
    src_video: str | Path,
    blogger_id: str,
    library_dir: str | Path = "library/references",
    video_id: Optional[str] = None
) -> Dict:
    src_path = Path(src_video).resolve()
    if not src_path.is_file():
        raise FileNotFoundError(f"Source video not found: {src_path}")

    vid = video_id or src_path.stem
    target_dir = Path(library_dir) / blogger_id / vid
    target_dir.mkdir(parents=True, exist_ok=True)

    dest_video = target_dir / f"video{src_path.suffix}"
    if not dest_video.exists():
        # Create a hardlink or copy
        try:
            dest_video.hardlink_to(src_path)
        except Exception:
            shutil.copy2(src_path, dest_video)

    meta = probe_file(dest_video)
    meta["blogger"] = blogger_id
    meta["video_id"] = vid
    meta["original_path"] = str(src_path)

    meta_file = target_dir / "meta.json"
    with open(meta_file, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    return meta

def batch_import_directory(
    dir_path: str | Path,
    blogger_id: str,
    library_dir: str | Path = "library/references"
) -> List[Dict]:
    p = Path(dir_path).resolve()
    results = []
    video_extensions = {".mp4", ".mov", ".mkv", ".flv"}
    for item in sorted(p.glob("*")):
        if item.is_file() and item.suffix.lower() in video_extensions:
            meta = import_reference_video(item, blogger_id, library_dir=library_dir)
            results.append(meta)
    return results
