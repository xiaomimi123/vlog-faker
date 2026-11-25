import http.server
import json
import mimetypes
import os
import socketserver
import urllib.parse
from pathlib import Path
from typing import Any, Dict

from ..templates.manager import list_templates, get_template
from ..edit.plan.planner import plan_timeline
from ..edit.render.ffmpeg_renderer import render_timeline
from ..edit.export.jianying_exporter import export_to_jianying_draft
from ..eval.fidelity import evaluate_fidelity

STATIC_DIR = Path(__file__).resolve().parent / "static"

class VlogCraftHandler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        # Serve static files from STATIC_DIR
        clean_path = path.split('?')[0].split('#')[0]
        if clean_path == "/" or clean_path == "/index.html":
            return str(STATIC_DIR / "index.html")
        return str(STATIC_DIR / clean_path.lstrip("/"))

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        if url.path == "/api/templates":
            self.send_json(self.handle_get_templates())
        elif url.path == "/api/materials":
            self.send_json(self.handle_get_materials())
        elif url.path == "/api/video":
            self.handle_stream_video(url.query)
        else:
            super().do_GET()

    def do_POST(self):
        url = urllib.parse.urlparse(self.path)
        content_len = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_len).decode('utf-8') if content_len > 0 else "{}"
        try:
            req_data = json.loads(body)
        except Exception:
            req_data = {}

        if url.path == "/api/plan":
            self.send_json(self.handle_plan(req_data))
        elif url.path == "/api/render":
            self.send_json(self.handle_render(req_data))
        elif url.path == "/api/eval":
            self.send_json(self.handle_eval(req_data))
        elif url.path == "/api/export-jianying":
            self.send_json(self.handle_export_jianying(req_data))
        else:
            self.send_error(404, "API route not found")

    def send_json(self, data: Any, status: int = 200):
        content = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(content)

    def handle_get_templates(self):
        tpls = list_templates()
        res = []
        for t in tpls:
            try:
                full = get_template(t["id"])
                sec = full.get("structure", {}).get("sections", [])
                hook_s = next((s for s in sec if s["role"] == "hook"), {})
                body_s = next((s for s in sec if s["role"] == "body"), {})
                t["hook_p50"] = f"{hook_s.get('shot_len_s', {}).get('p50', 1.2)}s"
                t["body_p50"] = f"{body_s.get('shot_len_s', {}).get('p50', 2.0)}s"
            except Exception:
                pass
            res.append(t)
        return res

    def handle_get_materials(self):
        mat_dir = Path("library/materials")
        if not mat_dir.exists():
            return ["batch_demo"]
        batches = [p.name for p in mat_dir.iterdir() if p.is_dir() and not p.name.startswith(".")]
        return batches if batches else ["batch_demo"]

    def handle_plan(self, data: Dict[str, Any]):
        tpl_id = data.get("template", "xusiying-vlog")
        batch = data.get("batch", "batch_demo")
        duration = float(data.get("duration", 15.0))
        title = data.get("title", "")

        batch_dir = Path("library/materials") / batch
        analysis_file = batch_dir / "analysis.json"
        if not analysis_file.is_file():
            from ..edit.analyze.material_analyzer import analyze_materials
            analyze_materials(batch_dir, output_file=analysis_file)

        tpl_data = get_template(tpl_id)
        timeline = plan_timeline(tpl_data, analysis_file, target_duration=duration)
        if title:
            timeline["tracks"]["overlays"] = [{"type": "title_card", "text": title}]

        out_dir = Path("output") / f"project_{batch}"
        out_dir.mkdir(parents=True, exist_ok=True)
        with open(out_dir / "timeline.json", "w", encoding="utf-8") as f:
            json.dump(timeline, f, ensure_ascii=False, indent=2)

        return {"timeline": timeline, "file": str(out_dir / "timeline.json")}

    def handle_render(self, data: Dict[str, Any]):
        timeline = data.get("timeline")
        title = data.get("title")
        out_path = Path("output/web_render") / f"render_{int(os.times().elapsed * 100)}.mp4"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        
        res = render_timeline(timeline, out_path, preview=False, title=title)
        return res

    def handle_eval(self, data: Dict[str, Any]):
        video_p = data.get("video")
        tpl_id = data.get("template")
        tpl = get_template(tpl_id)
        res = evaluate_fidelity(video_p, tpl)
        return res

    def handle_export_jianying(self, data: Dict[str, Any]):
        timeline = data.get("timeline")
        draft_dir = export_to_jianying_draft(timeline)
        return {"draft_dir": str(draft_dir)}

    def handle_stream_video(self, query_str: str):
        params = urllib.parse.parse_qs(query_str)
        vpath = params.get("path", [""])[0]
        p = Path(vpath)
        if not p.is_file():
            self.send_error(404, "Video file not found")
            return

        file_size = p.stat().st_size
        self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Length", str(file_size))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()

        with open(p, "rb") as f:
            while chunk := f.read(64 * 1024):
                self.wfile.write(chunk)

def run_server(port: int = 8765):
    with socketserver.TCPServer(("", port), VlogCraftHandler) as httpd:
        print(f"==================================================")
        print(f"🚀 VlogCraft Web UI is running at:")
        print(f"👉 http://127.0.0.1:{port}")
        print(f"==================================================")
        httpd.serve_forever()
