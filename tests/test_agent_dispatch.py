import http.server
import json
import os
import stat
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_ui_workbench import _invoke_handler
from vlogcraft.ui.studio_service import (
    add_review_note,
    create_project,
    dispatch_project_reviews_to_agent,
    get_project_agent_dispatch_status,
    update_review_note,
)


class _MockLSHandler(http.server.BaseHTTPRequestHandler):
    state_store = {"run_state": "RUN_STATE_RUNNING", "summary": "正在裁剪切口并重渲 720p 预览..."}

    def log_message(self, format, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        if self.path.endswith("/GetSidecars"):
            resp = {
                "sidecars": [
                    {
                        "sidecarId": "vlogcraft-studio",
                        "userConfig": {"enabled": False},
                        "status": "SIDECAR_STATUS_STOPPED",
                    }
                ]
            }
        elif self.path.endswith("/CreateConversation"):
            resp = {
                "conversation": {
                    "id": "11111111-2222-3333-4444-555555555555",
                    "annotations": {"title": body.get("title", "")},
                    "state": {"runState": "RUN_STATE_RUNNING", "summary": ""},
                }
            }
        elif self.path.endswith("/GetConversation"):
            resp = {
                "conversation": {
                    "id": body.get("conversationId", ""),
                    "state": {
                        "runState": self.state_store["run_state"],
                        "summary": self.state_store["summary"],
                    },
                }
            }
        else:
            resp = {"conversations": []}
        raw = json.dumps(resp).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


class TestAgentDispatch(unittest.TestCase):
    def _make_sandbox(self, tmp: Path) -> Path:
        (tmp / "library" / "templates").mkdir(parents=True, exist_ok=True)
        (tmp / "library" / "bgm").mkdir(parents=True, exist_ok=True)
        (tmp / "output").mkdir(parents=True, exist_ok=True)
        create_project(tmp, "proj_rev", "batch_a", title="测试智能体派单")
        return tmp

    def test_sidecar_agentapi_new_and_multiturn_send_message(self):
        with tempfile.TemporaryDirectory() as tmp_str:
            ws = self._make_sandbox(Path(tmp_str))
            bin_dir = ws / "mock_bin"
            bin_dir.mkdir()
            calls_log = bin_dir / "calls.jsonl"
            fake_agentapi = bin_dir / "agentapi"
            fake_agentapi.write_text(
                f"#!/usr/bin/env python3\n"
                f"import json, sys\n"
                f"with open({str(calls_log)!r}, 'a', encoding='utf-8') as f:\n"
                f"    f.write(json.dumps(sys.argv[1:], ensure_ascii=False) + '\\n')\n"
                f"if sys.argv[1] == 'new-conversation':\n"
                f"    print(json.dumps({{'conversationId': 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee'}}))\n"
                f"else:\n"
                f"    print('ok')\n",
                encoding="utf-8",
            )
            fake_agentapi.chmod(fake_agentapi.stat().st_mode | stat.S_IEXEC)

            r1 = add_review_note(
                ws,
                "proj_rev",
                {
                    "scope": "clip",
                    "time_s": 12.4,
                    "beat_no": 3,
                    "src": "IMG_001.MOV",
                    "category": "剪辑切口",
                    "comment": "开头吸气声剪掉 0.4 秒",
                    "replace_effect": {"engine_type": "bh1Viewfinder", "name": "人物大头聚焦"},
                },
            )
            nid1 = r1["note"]["id"]

            env_patch = {
                "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
                "VLOGCRAFT_SIDECAR_MANAGED": "1",
            }
            with patch.dict(os.environ, env_patch):
                # Round 1: spawns new-conversation via agentapi
                d1 = dispatch_project_reviews_to_agent(ws, "proj_rev", {"model": "pro", "reuse_conversation": True})
                self.assertEqual(d1["driver"], "agentapi")
                self.assertEqual(d1["invoke_mode"], "new-conversation")
                self.assertEqual(d1["conversation_id"], "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
                self.assertEqual(d1["status"], "running")

                # Simulate agent finishing Round 1
                update_review_note(ws, "proj_rev", nid1, {"status": "resolved"})
                dfile = ws / "output" / "proj_rev" / "agent_dispatch.json"
                d_cur = json.loads(dfile.read_text(encoding="utf-8"))
                d_cur["status"] = "completed"
                dfile.write_text(json.dumps(d_cur), encoding="utf-8")

                # Round 2: adds another note and reuses the SAME conversation via `agentapi send-message`
                add_review_note(
                    ws,
                    "proj_rev",
                    {"scope": "global", "category": "声音BGM", "comment": "BGM 再压低 2dB"},
                )
                d2 = dispatch_project_reviews_to_agent(ws, "proj_rev", {"model": "pro", "reuse_conversation": True})
                self.assertEqual(d2["driver"], "agentapi")
                self.assertEqual(d2["invoke_mode"], "send-message")
                self.assertEqual(d2["conversation_id"], "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")

            logged = [json.loads(ln) for ln in calls_log.read_text(encoding="utf-8").splitlines() if ln.strip()]
            self.assertEqual(logged[0][0], "new-conversation")
            self.assertIn("bh1Viewfinder", logged[0][-1])
            self.assertEqual(logged[1][0], "send-message")
            self.assertIn("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee", logged[1])

    def test_conversation_service_rpc_fallback_and_http_routes(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockLSHandler)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            with tempfile.TemporaryDirectory() as tmp_str:
                ws = self._make_sandbox(Path(tmp_str))
                add_review_note(ws, "proj_rev", {"scope": "clip", "time_s": 5.0, "comment": "右下角手机号打码"})

                _MockLSHandler.state_store = {
                    "run_state": "RUN_STATE_RUNNING",
                    "summary": "正在抽帧量取马赛克坐标...",
                }
                clean_path = "/usr/bin:/bin"
                env_patch = {
                    "PATH": clean_path,
                    "ANTIGRAVITY_LS_ADDRESS": f"127.0.0.1:{port}",
                    "ANTIGRAVITY_CSRF_TOKEN": "test_csrf_token",
                    "ANTIGRAVITY_PROJECT_ID": "proj_test_123",
                }
                with patch.dict(os.environ, env_patch, clear=False):
                    os.environ.pop("VLOGCRAFT_SIDECAR_MANAGED", None)

                    code, _, body = _invoke_handler(ws, "GET", "/agent_dispatch_ui.js")
                    self.assertEqual(code, 200)
                    self.assertGreater(len(body), 100)

                    code, _, body = _invoke_handler(ws, "GET", "/api/agent-bridge?force=1")
                    self.assertEqual(code, 200)
                    br = json.loads(body.decode("utf-8"))
                    self.assertTrue(br["ready"])
                    self.assertEqual(br["driver"], "conversation_service")

                    code, _, body = _invoke_handler(
                        ws,
                        "POST",
                        "/api/projects/proj_rev/reviews/dispatch",
                        {"model": "pro"},
                    )
                    self.assertEqual(code, 200)
                    disp = json.loads(body.decode("utf-8"))
                    self.assertEqual(disp["status"], "running")
                    self.assertEqual(disp["conversation_id"], "11111111-2222-3333-4444-555555555555")

                    # Backdate dispatched_ts by 4s and transition mock LS to IDLE
                    dfile = ws / "output" / "proj_rev" / "agent_dispatch.json"
                    d_obj = json.loads(dfile.read_text(encoding="utf-8"))
                    d_obj["dispatched_ts"] = time.time() - 5.0
                    dfile.write_text(json.dumps(d_obj), encoding="utf-8")
                    _MockLSHandler.state_store = {
                        "run_state": "RUN_STATE_IDLE",
                        "summary": "已完成右下角手机号打码并输出 v2 预览片",
                    }

                    code, _, body = _invoke_handler(ws, "GET", "/api/projects/proj_rev/reviews/agent-status")
                    self.assertEqual(code, 200)
                    st = json.loads(body.decode("utf-8"))
                    self.assertEqual(st["status"], "completed")
                    self.assertTrue(st["just_completed"])
                    self.assertIn("打码", st["last_summary"])
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
