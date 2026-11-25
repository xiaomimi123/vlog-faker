import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional
from ..schemas.validator import validate_data

TEMPLATE_BASE_DIR = Path("library/templates")

def save_template(
    style_data: Dict[str, Any],
    template_name: str = None,
    version: int = 1,
    base_dir: str | Path = TEMPLATE_BASE_DIR
) -> Path:
    name = template_name or style_data.get("id", "default")
    is_valid, errors = validate_data(style_data, "style")
    if not is_valid:
        raise ValueError(f"Invalid style data: {errors}")

    tpl_dir = Path(base_dir) / name / f"v{version}"
    tpl_dir.mkdir(parents=True, exist_ok=True)

    style_file = tpl_dir / "style.json"
    with open(style_file, "w", encoding="utf-8") as f:
        json.dump(style_data, f, ensure_ascii=False, indent=2)

    return tpl_dir

def list_templates(base_dir: str | Path = TEMPLATE_BASE_DIR) -> List[Dict[str, Any]]:
    p = Path(base_dir)
    templates = []
    if not p.is_dir():
        return templates

    for tpl_dir in sorted(p.iterdir()):
        if tpl_dir.is_dir():
            for v_dir in sorted(tpl_dir.iterdir()):
                s_file = v_dir / "style.json"
                if s_file.is_file():
                    try:
                        with open(s_file, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            templates.append({
                                "name": tpl_dir.name,
                                "version": v_dir.name,
                                "id": data.get("id"),
                                "description": data.get("description"),
                                "aspect": data.get("canvas", {}).get("aspect"),
                                "path": str(s_file)
                            })
                    except Exception:
                        pass
    return templates

def get_template(name_or_id: str, version: Optional[str] = None, base_dir: str | Path = TEMPLATE_BASE_DIR) -> Dict[str, Any]:
    all_tpls = list_templates(base_dir)
    matches = [t for t in all_tpls if t["name"] == name_or_id or t["id"] == name_or_id]
    if not matches:
        raise FileNotFoundError(f"Template not found: {name_or_id}")

    if version:
        target = next((m for m in matches if m["version"] == version or m["version"] == f"v{version}"), None)
        if not target:
            raise FileNotFoundError(f"Template {name_or_id} with version {version} not found")
    else:
        # Latest
        target = matches[-1]

    with open(target["path"], "r", encoding="utf-8") as f:
        return json.load(f)
