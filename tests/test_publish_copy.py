import tempfile
import unittest
from pathlib import Path

from vlogcraft.ui.publish_copy import (
    CURATED_PUBLISH_PACKS,
    PLATFORM_ORDER,
    format_tags,
    get_publish_copy_for_deliverable,
    reset_deliverable_publish_copy,
    save_deliverable_publish_copy,
    validate_platform_copy,
)
from vlogcraft.ui.studio_service import list_deliverables


class TestPublishCopy(unittest.TestCase):
    def test_all_curated_packs_pass_strict_rules(self) -> None:
        self.assertGreaterEqual(len(CURATED_PUBLISH_PACKS), 12)
        for key, pack in CURATED_PUBLISH_PACKS.items():
            for plat in PLATFORM_ORDER:
                self.assertIn(plat, pack, f"{key} missing {plat}")
                res = validate_platform_copy(plat, pack[plat])
                self.assertEqual(
                    res["status"],
                    "ok",
                    f"{key} [{plat}] failed validation: {res}",
                )

    def test_validator_catches_platform_violations(self) -> None:
        # Shipinhao forbids comma, hash, and >16 chars
        sph_bad = validate_platform_copy("shipinhao", {
            "title": "标题超长，而且带#号和逗号测试超长字数限制",
            "desc": "正常描述",
            "tags": ["a", "b", "c", "d"],
        })
        self.assertEqual(sph_bad["status"], "error")
        msgs = " ".join(i["msg"] for i in sph_bad["issues"])
        self.assertIn("超长", msgs)
        self.assertIn("逗号", msgs)
        self.assertIn("#", msgs)
        self.assertIn("1–3", msgs)

        # Xiaohongshu hard limit 20 chars + forbidden term warning
        xhs_bad = validate_platform_copy("xiaohongshu", {
            "title": "这是一个绝对超过二十个字的小红书测试标题哦",
            "desc": "加微信领取",
            "tags": ["咖啡"],
        })
        self.assertEqual(xhs_bad["status"], "error")
        xmsgs = " ".join(i["msg"] for i in xhs_bad["issues"])
        self.assertIn("20", xmsgs)
        self.assertIn("加微信", xmsgs)

    def test_tag_format_matches_platform(self) -> None:
        self.assertEqual(format_tags("douyin", ["咖啡", "#盲测"]), "#咖啡 #盲测")
        self.assertEqual(format_tags("shipinhao", ["咖啡", "#盲测#"]), "#咖啡# #盲测#")

    def test_save_and_reset_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rel = "output/2026-12-24_coffee_koubo/coffee_1224_v4_std_1080p_final.mp4"
            saved = save_deliverable_publish_copy(
                root,
                rel,
                platform="shipinhao",
                title="自定义云南豆盲测短标题",
                desc="自定义视频号描述",
                tags=["云南咖啡", "盲测"],
            )
            self.assertTrue(saved["customized"])
            self.assertEqual(saved["shipinhao"]["title"], "自定义云南豆盲测短标题")
            self.assertEqual(saved["shipinhao"]["tags_text"], "#云南咖啡# #盲测#")

            restored = reset_deliverable_publish_copy(root, rel)
            self.assertFalse(restored["customized"])
            self.assertEqual(restored["source"], "curated")

    def test_list_deliverables_attaches_publish_copy_and_rules(self) -> None:
        res = list_deliverables(Path("."))
        self.assertIn("platform_rules", res)
        self.assertEqual(set(res["platform_rules"].keys()), {"douyin", "xiaohongshu", "shipinhao"})
        self.assertGreater(len(res["items"]), 0)
        top = res["items"][0]
        self.assertIn("publish_copy", top)
        for plat in PLATFORM_ORDER:
            self.assertIn(plat, top["publish_copy"])
            self.assertIn("validation", top["publish_copy"][plat])


if __name__ == "__main__":
    unittest.main()
