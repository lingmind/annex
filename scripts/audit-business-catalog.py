#!/usr/bin/env python3
"""Compare a Connect client's publication with the Phoenix business catalog."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "cn.lingmind/tool-domain"
CORE = "cn.lingmind/core-tool"
PROFILE_TOOL = "connection_profile_get"


def read(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def build_report(catalog: list[dict], selectors: list[str], navigation: dict) -> dict:
    workflows = [(name, domains) for group in navigation.values() for name, domains in group.items()]
    configured = Counter(domain for _, domains in workflows for domain in domains)
    available = {tool["_meta"][DOMAIN] for tool in catalog}
    repeated = sorted(domain for domain, count in configured.items() if count != 1)
    unmapped = sorted(available - configured.keys())
    retired = sorted(configured.keys() - available)
    unknown = sorted(set(selectors) - available - {"core"})
    if repeated or unmapped or retired or unknown:
        raise ValueError(
            f"Repeated workflow mapping: {repeated}; unmapped catalog domains: {unmapped}; "
            f"retired mappings: {retired}; unknown client selectors: {unknown}"
        )

    published = {PROFILE_TOOL}
    outside = set()
    per_workflow = []
    for skill, domains in workflows:
        if not (ROOT / "plugins" / "lingmind" / "skills" / skill / "SKILL.md").is_file():
            raise ValueError(f"Missing workflow skill: {skill}")
        totals = {domain: {"published": [], "outside": []} for domain in domains}
        for tool in catalog:
            meta = tool["_meta"]
            domain = meta[DOMAIN]
            if domain not in totals:
                continue
            visible = not selectors or domain in selectors or ("core" in selectors and meta.get(CORE) is True)
            state = "published" if visible else "outside"
            totals[domain][state].append(tool["name"])
            (published if visible else outside).add(tool["name"])
        per_workflow.append({
            "skill": skill,
            "domains": {
                domain: {state: sorted(names) for state, names in counts.items()}
                for domain, counts in totals.items()
            },
        })

    if len(published | outside) != len(catalog) + 1 or published & outside:
        raise ValueError("Tool names must be unique and omit the Connect profile tool")
    return {
        "phoenix_count": len(catalog),
        "connect_count": len(published),
        "outside_connect_count": len(outside),
        "connect_only": PROFILE_TOOL,
        "workflows": per_workflow,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path, help="Phoenix generated internal/connect/catalog.json")
    parser.add_argument("connect_config", type=Path, help="Connect configuration or Apex Connect values")
    parser.add_argument("--client", default="lingmind-cloud")
    args = parser.parse_args()
    clients = read(args.connect_config)["clients"]
    client = next((entry for entry in clients if entry["id"] == args.client), None)
    if client is None:
        parser.error(f"No client named {args.client!r}")
    try:
        report = build_report(
            json.loads(args.catalog.read_text(encoding="utf-8")),
            client.get("catalog_domains", []),
            read(ROOT / "docs" / "business-workflows.yaml"),
        )
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
