import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCHEMA_DIR = Path(__file__).resolve().parent

def load_schema(name: str) -> Dict[str, Any]:
    path = SCHEMA_DIR / f"{name}.schema.json"
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def validate_data(data: Dict[str, Any], schema_name: str) -> Tuple[bool, List[str]]:
    """
    Validates data against a schema.
    Uses jsonschema if available, falls back to lightweight structural verification.
    """
    errors = []
    try:
        import jsonschema
        schema = load_schema(schema_name)
        v = jsonschema.Draft7Validator(schema)
        for err in v.iter_errors(data):
            errors.append(f"[{'/'.join(map(str, err.path))}] {err.message}")
        return len(errors) == 0, errors
    except ImportError:
        pass

    # Built-in fallback validation
    if schema_name == "style":
        required = ["id", "version", "canvas", "structure", "rhythm", "transitions", "motion", "audio"]
        for req in required:
            if req not in data:
                errors.append(f"Missing required field: {req}")
        if "canvas" in data:
            c = data["canvas"]
            for f in ["aspect", "width", "height", "fps"]:
                if f not in c:
                    errors.append(f"canvas missing: {f}")
    elif schema_name == "timeline":
        required = ["template", "canvas", "tracks"]
        for req in required:
            if req not in data:
                errors.append(f"Missing required field: {req}")
        if "tracks" in data and "video" not in data["tracks"]:
            errors.append("tracks missing 'video' array")

    return len(errors) == 0, errors
