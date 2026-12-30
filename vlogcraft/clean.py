"""Safe intermediate render-cache cleaner for VlogCraft workspaces."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

INTERMEDIATE_CACHE_DIRS = {
    "clips",
    "h2_clips",
    "comp_cache",
    "chunks",
    "overlay_cache",
    "overlays_cache",
    "overlays_cache_luxe_v3",
    "overlays",
    "sub1_chunks",
    "_tmp",
    "tmp",
}

PRESERVED_SHOWCASE_DIRS = {
    "motion_v2_showcase",
    "2026-11-27_motion_lab",
    "2026-11-30_spotlight_lab",
    "jianying_drafts",
}

PRESERVED_SUBDIRS = {
    "style_lab",
    "style_lab_5styles",
    "style_upgrade_tu",
    "assets",
    "sheets",
    "qa",
    "qa_master",
    "qa_audio",
    "review_shots",
}


def _collect_protected_rels(root: Path) -> Set[str]:
    protected: Set[str] = set()
    reg_path = root / "library" / "motion_templates" / "registry.json"
    if reg_path.is_file():
        try:
            reg = json.loads(reg_path.read_text(encoding="utf-8"))
            for item in reg.get("templates", []) or []:
                if not isinstance(item, dict):
                    continue
                for key in (
                    "verified_sample",
                    "verified_sheet",
                    "compare_video",
                    "illustrations_sheet",
                    "reference_code",
                ):
                    val = item.get(key)
                    vals = val if isinstance(val, list) else ([val] if val else [])
                    for v in vals:
                        s = str(v or "").strip()
                        if s:
                            protected.add(s)
        except Exception:
            pass
    return protected


def _project_has_1080p_master(proj_dir: Path) -> bool:
    for mp4 in proj_dir.rglob("*.mp4"):
        if not mp4.is_file():
            continue
        nm = mp4.name.lower()
        if "_base" in nm or "preview" in nm or nm.startswith(("_", "qa_", "tu_", "outro_")):
            continue
        if "1080p" in nm or "master" in nm or "master_1080p" in mp4.as_posix():
            try:
                if mp4.stat().st_size >= 20 * 1024 * 1024:
                    return True
            except OSError:
                continue
    return False


def _is_base_intermediate_video(path: Path) -> bool:
    nm = path.name.lower()
    if path.suffix.lower() not in (".mov", ".mp4"):
        return False
    return bool(
        re.search(r"(^|_)base(_|\.|$)", nm)
        or nm.startswith("_v3_base")
        or nm.startswith("_v4_base")
    )


def clean_workspace_caches(
    root: Optional[Path | str] = None,
    keep_recent: int = 3,
    dry_run: bool = True,
) -> Dict[str, Any]:
    """
    Scan `output/` for regenerable intermediate caches (per-shot clips, 30s chunks,
    QTRLE/ProRes alpha overlay caches, and uncompressed base videos on finalized projects),
    preserving the `keep_recent` newest active projects and 100% of deliverables, covers,
    scripts, metadata JSONs, Markdown docs, and registry-referenced showcase files.
    """
    base = Path(root or Path.cwd()).resolve()
    out_dir = base / "output"
    if not out_dir.is_dir():
        return {
            "dry_run": dry_run,
            "keep_recent": keep_recent,
            "kept_recent_projects": [],
            "reclaimed_bytes": 0,
            "reclaimed_gb": 0.0,
            "file_count": 0,
            "by_project": [],
        }

    protected_rels = _collect_protected_rels(base)

    # Rank dated project folders newest-first by directory name & latest deliverable/state mtime
    proj_dirs: List[Tuple[str, float, Path]] = []
    for d in out_dir.iterdir():
        if not d.is_dir() or d.name.startswith(".") or d.name in PRESERVED_SHOWCASE_DIRS:
            continue
        mtime = d.stat().st_mtime
        for cand in (d / "workbench_state.json",):
            if cand.is_file():
                mtime = max(mtime, cand.stat().st_mtime)
        m_date = re.match(r"^(\d{4}-\d{2}-\d{2})", d.name)
        date_key = m_date.group(1) if m_date else "0000-00-00"
        proj_dirs.append((date_key, mtime, d))

    proj_dirs.sort(key=lambda x: (x[0], x[1], x[2].name), reverse=True)
    kept_recent_names = [x[2].name for x in proj_dirs[: max(0, int(keep_recent))]]
    kept_recent_set = set(kept_recent_names)

    total_bytes = 0
    total_files = 0
    by_project: List[Dict[str, Any]] = []

    for _, _, pdir in proj_dirs:
        if pdir.name in kept_recent_set:
            continue
        has_master = _project_has_1080p_master(pdir)
        if not has_master:
            # Keep active 720p-preview-only projects intact for instant workbench remuxing
            continue
        proj_bytes = 0
        proj_files = 0

        for f in sorted(pdir.rglob("*")):
            if not f.is_file():
                continue
            rel_root = f.relative_to(base).as_posix()
            if rel_root in protected_rels:
                continue
            rel_proj = f.relative_to(pdir)
            parent_parts = set(rel_proj.parts[:-1])
            if parent_parts & PRESERVED_SUBDIRS:
                continue
            if "jianying_draft" in rel_proj.as_posix():
                continue

            ext = f.suffix.lower()
            # Never touch metadata, scripts, code, docs, subtitles, or static cover/sheet images
            if ext in (".json", ".md", ".docx", ".py", ".mjs", ".js", ".ass", ".srt", ".txt"):
                continue

            removable = False
            if parent_parts & INTERMEDIATE_CACHE_DIRS:
                if ext in (".mov", ".mp4", ".m4a", ".wav", ".png", ".sig", ".raw"):
                    removable = True
            elif has_master and _is_base_intermediate_video(f):
                removable = True

            if not removable:
                continue

            try:
                sz = f.stat().st_size
            except OSError:
                continue

            proj_bytes += sz
            proj_files += 1
            total_bytes += sz
            total_files += 1

            if not dry_run:
                try:
                    f.unlink()
                except OSError:
                    pass

        if not dry_run and proj_files > 0:
            # Remove emptied intermediate cache directories
            for sub in sorted(pdir.rglob("*"), key=lambda p: len(p.parts), reverse=True):
                if sub.is_dir() and sub.name in INTERMEDIATE_CACHE_DIRS:
                    try:
                        if not any(sub.iterdir()):
                            sub.rmdir()
                    except OSError:
                        pass

        if proj_files > 0:
            by_project.append({
                "project": pdir.name,
                "files": proj_files,
                "size_gb": round(proj_bytes / (1024 ** 3), 2),
                "size_mb": round(proj_bytes / (1024 ** 2), 1),
            })

    by_project.sort(key=lambda x: x["size_mb"], reverse=True)
    return {
        "dry_run": dry_run,
        "keep_recent": keep_recent,
        "kept_recent_projects": kept_recent_names,
        "reclaimed_bytes": total_bytes,
        "reclaimed_gb": round(total_bytes / (1024 ** 3), 2),
        "file_count": total_files,
        "by_project": by_project,
    }
