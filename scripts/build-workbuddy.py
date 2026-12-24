"""Build independent WorkBuddy marketplace submissions from the business plugin."""
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/lingmind"
OUT = ROOT / "dist/workbuddy"
NAME = "lingmind-inspection"


def skill_files(version):
    header = (ROOT / "workbuddy/skill-frontmatter.yml").read_text()
    header = header.replace("{version}", version)
    body = (PLUGIN / "references/inspection-review.md").read_text()
    body = body.replace("](project-context.md)", "](references/project-context.md)")
    files = {"SKILL.md": f"---\n{header}---\n\n{body}".encode()}
    reference = "references/project-context.md"
    files[reference] = (PLUGIN / reference).read_bytes()
    return files


def build_expert():
    meta = json.loads((ROOT / "workbuddy/expert.json").read_text())
    name = meta["name"]
    agent = meta["agentName"]
    meta["plugin"] = name
    meta["agents"] = [f"./agents/{agent}.md"]
    meta["defaultInitPrompt"] = meta["quickPrompts"][0]
    front = {"name": agent, "description": meta["description"]}
    for key in ("displayName", "profession"):
        front[key] = meta[key]
    header = "\n".join(
        f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in front.items()
    )
    review = (PLUGIN / "references/inspection-review.md").read_text()
    review = review.replace("[项目选择规则](project-context.md)", "文末的项目选择规则")
    project = (PLUGIN / "references/project-context.md").read_text()
    persona = (
        (ROOT / "workbuddy/expert-intro.md")
        .read_text()
        .strip()
        .replace("{displayName}", meta["displayName"]["zh"])
    )
    content = f"---\n{header}\n---\n\n{persona}\n\n{review}\n{project}"
    with ZipFile(OUT / "expert.zip", "w", ZIP_DEFLATED) as archive:
        archive.writestr(
            f"{name}/.codebuddy-plugin/plugin.json",
            json.dumps(meta, ensure_ascii=False),
        )
        archive.writestr(f"{name}/agents/{agent}.md", content)
        archive.write(OUT / "logo.png", f"{name}/{meta['avatar']}")
        archive.writestr(
            f"{name}/README.md",
            f"# {meta['displayName']['zh']} · {meta['profession']['zh']}\n\n"
            + meta["displayDescription"]["zh"]
            + "\n\n提供脱敏巡检记录或连接已授权的 LingMind 项目后使用。",
        )


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    build_expert()
    plugin = json.loads((ROOT / "plugins/apps/lingmind/plugin.json").read_text())
    app = ROOT / "workbuddy/app"
    template = json.loads((app / "industry-config.json").read_text())["templateId"]
    with ZipFile(OUT / "app.zip", "w", ZIP_DEFLATED) as archive:
        for name in ("industry-config.json", "market.json"):
            archive.write(app / name, f"{template}/{name}")

    console = json.loads((ROOT / "workbuddy/console.json").read_text())
    with ZipFile(OUT / "skill.zip", "w", ZIP_DEFLATED) as archive:
        for path, data in skill_files(console["skill"]["version"]).items():
            archive.writestr(f"{NAME}/{path}", data)
    interface = plugin["extensions"]["com.openai"]["interface"]
    meta = json.loads((ROOT / "workbuddy/connector-meta.json").read_text())
    meta["name"] = meta["name_en"] = meta["name_zh"] = interface["displayName"]
    meta["source"] = plugin["name"]
    meta["description"] = meta["description_en"]
    url = meta["server_auth"]["data"]["mcp_oauth"]["server_url"]
    server = {"type": "streamableHttp", "url": url}
    with ZipFile(OUT / "connector.zip", "w", ZIP_DEFLATED) as archive:
        archive.writestr("connector-meta.json", json.dumps(meta, ensure_ascii=False))
        archive.writestr(
            "mcp.json", json.dumps({"mcpServers": {plugin["name"]: server}})
        )
        archive.write(PLUGIN / interface["logo"], "icon.png")
        for path, data in skill_files(
            console["connector"]["embeddedSkillVersion"]
        ).items():
            archive.writestr(f"skills/{NAME}/{path}", data)


if __name__ == "__main__":
    build()
