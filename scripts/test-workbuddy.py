"""Verify the WorkBuddy console import and three marketplace submissions."""
import json
from pathlib import Path
import re
import struct
import unittest
from zipfile import ZipFile

OUT = Path(__file__).resolve().parents[1] / "dist/workbuddy"


CONSOLE = json.loads((OUT.parents[1] / "workbuddy/console.json").read_text())


class Packages(unittest.TestCase):
    def test_marketplace(self):
        with ZipFile(OUT / "connector.zip") as conn, ZipFile(
            OUT / "skill.zip"
        ) as skill:
            meta = json.loads(conn.read("connector-meta.json"))
            server = json.loads(conn.read("mcp.json"))["mcpServers"][meta["source"]]
            self.assertEqual(
                server["url"], meta["server_auth"]["data"]["mcp_oauth"]["server_url"]
            )
            self.assertEqual(server["type"], "streamableHttp")
            self.assertRegex(meta["version"], r"^[0-9]+[.][0-9]+[.][0-9]+$")
            self.assertEqual(
                set(conn.namelist()),
                {"icon.png", "mcp.json", "connector-meta.json"}
                | {"skills/" + path for path in skill.namelist()},
            )
            self.assertEqual(
                set(skill.namelist()),
                {
                    "lingmind-inspection/SKILL.md",
                    "lingmind-inspection/references/project-context.md",
                },
            )
            main = skill.read("lingmind-inspection/SKILL.md").decode()
            self.assertRegex(main, r'(?m)^version: "[0-9]+[.][0-9]+[.][0-9]+"$')
            for field in (
                "display_name",
                "display_name_en",
                "description_zh",
                "description_en",
            ):
                self.assertIn(f"\n{field}: ", main)
            for path in skill.namelist():
                data = skill.read(path)
                embedded = conn.read("skills/" + path)
                if path.endswith("/SKILL.md"):
                    version = CONSOLE["skill"]["version"]
                    bundled = CONSOLE["connector"]["embeddedSkillVersion"]
                    self.assertIn(f'version: "{version}"', main)
                    self.assertRegex(bundled, r"^[0-9]+[.][0-9]+[.][0-9]+$")
                    self.assertEqual(
                        embedded.decode(),
                        main.replace(
                            f'version: "{version}"', f'version: "{bundled}"', 1
                        ),
                    )
                else:
                    self.assertEqual(embedded, data)
                self.assertNotRegex(
                    data.decode(),
                    r"(?i)\bskills?\b|技能|\.json\b|flight_execute|data_write",
                )
                for link in re.findall(r"\]\(([^)]+)\)", data.decode()):
                    self.assertIn(str(Path(path).parent / link), skill.namelist())

    def test_expert(self):
        with ZipFile(OUT / "expert.zip") as archive:
            root = "lingmind-inspection-expert/"
            meta = json.loads(archive.read(root + ".codebuddy-plugin/plugin.json"))
            self.assertTrue(40 <= len(meta["displayDescription"]["zh"]) <= 50)
            self.assertEqual(meta["defaultInitPrompt"], meta["quickPrompts"][0])
            for key in ("quickPrompts", "tags"):
                self.assertEqual(len(meta[key]), 3)
            self.assertEqual(
                archive.read(root + meta["avatar"]), (OUT / "logo.png").read_bytes()
            )
            agent = archive.read(root + meta["agents"][0].removeprefix("./")).decode()
            self.assertIn(meta["agentName"], agent)
            self.assertNotIn("](project-context.md)", agent)
            source = (
                OUT.parents[1]
                / "plugins/lingmind/skills"
                / meta["agentName"]
                / "agents/openai.yaml"
            )
            self.assertIn(
                f'display_name: "{meta["displayName"]["zh"]}"', source.read_text()
            )

    def test_brand_assets(self):
        png = (OUT / "logo.png").read_bytes()
        self.assertEqual(struct.unpack(">II", png[16:24]), (512, 512))
        self.assertLessEqual(len(png), 500 * 1024)

    def test_app(self):
        with ZipFile(OUT / "app.zip") as app:
            files = {
                Path(name).name: json.loads(app.read(name)) for name in app.namelist()
            }
            config, market = files["industry-config.json"], files["market.json"]
            self.assertEqual(
                set(app.namelist()),
                {f"{config['templateId']}/{name}" for name in files},
            )
            self.assertEqual(config["templateId"], market["templateId"])
            for field in ("name", "description"):
                self.assertEqual(market["body"][field], CONSOLE["app"][field])
            connector = config["jointAuth"]["connectorName"]
            self.assertEqual(connector, "lingmind")
            self.assertFalse(config["authConfig"]["skipJump"])
            self.assertTrue(config["authConfig"]["capabilityDescription"].strip())
            domain = next(
                d for d in market["body"]["children"] if d["subType"] == "connector"
            )
            self.assertEqual(
                [
                    item["id"]
                    for group in domain["children"]
                    for item in group["children"]
                ],
                [connector],
            )
            modes = config["ui"]["nav"]["items"][0]["config"]["modes"]
            self.assertIn(
                modes["defaultSelected"], [m["modeId"] for m in modes["items"]]
            )
            self.assertTrue(3 <= len(modes["items"]) <= 5)
            scene_ids = set()
            for mode in modes["items"]:
                self.assertEqual(mode["iconFileName"], "lingmind-line.svg")
                self.assertTrue(mode["systemPromptAppend"].strip())
                self.assertGreaterEqual(len(mode["scenes"]), 3)
                for scene in mode["scenes"]:
                    self.assertNotIn(scene["id"], scene_ids)
                    scene_ids.add(scene["id"])
                    self.assertEqual(scene["icon"], mode["icon"])
                    self.assertEqual(scene["iconFileName"], "lingmind-line.svg")
                    self.assertTrue(4 <= len(scene["templates"]) <= 10)
                    for locale in ("zh-CN", "en"):
                        strings = config["i18n"]["source"][locale]
                        for template in scene["templates"]:
                            for key in ("title", "prompt"):
                                self.assertTrue(strings[template[key]].strip())


if __name__ == "__main__":
    unittest.main()
