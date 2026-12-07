#!/usr/bin/env python3
"""Install panoply's custom opencode agent profiles.

Reads `agents/*.md` from this repo and writes each one as an opencode agent
markdown file in opencode's agents directory (default:
`~/.config/opencode/agents/`, or `$XDG_CONFIG_HOME/opencode/agents/`).

opencode's own profiles (`build`, `plan`, `general`, ...) are skipped: writing
them here would shadow the defaults the user already configured.

The repo frontmatter is flat `key: value` with inline JSON for object fields;
opencode's markdown agents use real YAML. This script converts between the two
without any third-party dependency (JSON is valid YAML, so object fields are
re-emitted as YAML blocks).

Examples:
    python3 bin/install-opencode-profiles.py --dry-run
    python3 bin/install-opencode-profiles.py
    python3 bin/install-opencode-profiles.py --dest .opencode/agents
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
AGENTS_SRC = REPO_ROOT / "agents"

# Names opencode already ships or that are configured as defaults on this
# machine. Installing over them would shadow the user's own setup.
DEFAULT_PROFILES = frozenset(
    {"build", "plan", "general", "explore", "explorer", "custom-agent"}
)


def die(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(1)


def split_frontmatter(text: str, path: Path) -> tuple[dict[str, str], str]:
    """Return (flat frontmatter attrs, body) for a panoply agent file."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        die(f"{path}: missing YAML frontmatter")
    try:
        close = lines.index("---", 1)
    except ValueError:
        die(f"{path}: frontmatter is not closed")

    attrs: dict[str, str] = {}
    for line in lines[1:close]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            die(f"{path}: frontmatter line is not `key: value`: {line!r}")
        attrs[key.strip()] = value.strip()

    body = "\n".join(lines[close + 1 :]).strip("\n")
    if not body:
        die(f"{path}: body is empty")
    return attrs, body


def decode(value: str) -> object:
    """Inline JSON frontmatter fields become objects; everything else is text."""
    value = value.strip()
    if value[:1] in "{[":
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            pass
    return value


def yaml_scalar(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "null"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    # Quote anything a YAML plain scalar cannot hold verbatim.
    needs_quotes = (
        text == ""
        or text[0] in "-?:,[]{}#&*!|>'\"%@`"
        or ": " in text
        or " #" in text
        or text != text.strip()
    )
    return json.dumps(text) if needs_quotes else text


def emit_yaml(value: object, indent: int = 0) -> list[str]:
    pad = "  " * indent
    lines: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, (dict, list)):
                lines.append(f"{pad}{key}:")
                lines.extend(emit_yaml(item, indent + 1))
            else:
                lines.append(f"{pad}{key}: {yaml_scalar(item)}")
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, (dict, list)):
                lines.append(f"{pad}-")
                lines.extend(emit_yaml(item, indent + 1))
            else:
                lines.append(f"{pad}- {yaml_scalar(item)}")
    else:
        lines.append(f"{pad}{yaml_scalar(value)}")
    return lines


# Order opencode shows in its docs; `name` is dropped because the filename is
# the agent name for markdown agents.
FIELD_ORDER = [
    "description",
    "mode",
    "model",
    "variant",
    "temperature",
    "tools",
    "permission",
]


def render(attrs: dict[str, str], body: str) -> str:
    front: list[str] = []
    for key in FIELD_ORDER:
        if key not in attrs:
            continue
        value = decode(attrs[key])
        if isinstance(value, (dict, list)):
            front.append(f"{key}:")
            front.extend(emit_yaml(value, 1))
        else:
            front.append(f"{key}: {yaml_scalar(value)}")

    for key in attrs:
        if key in FIELD_ORDER or key == "name":
            continue
        front.append(f"{key}: {yaml_scalar(decode(attrs[key]))}")

    return "---\n" + "\n".join(front) + "\n---\n\n" + body + "\n"


def target_dir(dest: str | None) -> Path:
    if dest:
        return Path(dest).expanduser().resolve()
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "opencode" / "agents"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Install panoply's custom opencode agent profiles, skipping opencode's defaults."
    )
    parser.add_argument(
        "--dest",
        help="agents directory to write into (default: $XDG_CONFIG_HOME/opencode/agents or ~/.config/opencode/agents)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print what would change without writing anything",
    )
    parser.add_argument(
        "--include-defaults",
        action="store_true",
        help="also install profiles that shadow opencode's defaults (build, plan, general, ...)",
    )
    args = parser.parse_args()

    if not AGENTS_SRC.is_dir():
        die(f"agents/ not found at {AGENTS_SRC}")

    dest = target_dir(args.dest)
    sources = sorted(AGENTS_SRC.glob("*.md"))
    if not sources:
        die(f"no agent files in {AGENTS_SRC}")

    if not args.dry_run:
        dest.mkdir(parents=True, exist_ok=True)

    counts = {"installed": 0, "updated": 0, "unchanged": 0, "skipped": 0}
    for source in sources:
        name = source.stem
        if name.startswith("_"):
            continue
        if name in DEFAULT_PROFILES and not args.include_defaults:
            print(f"skip     {name:<14} opencode default")
            counts["skipped"] += 1
            continue

        attrs, body = split_frontmatter(source.read_text(encoding="utf-8"), source)
        if attrs.get("name", name) != name:
            die(f"{source}: frontmatter name does not match the filename")
        rendered = render(attrs, body)
        out = dest / f"{name}.md"

        if out.exists():
            current = out.read_text(encoding="utf-8")
            if current == rendered:
                print(f"current  {name:<14} {out}")
                counts["unchanged"] += 1
                continue
            if args.dry_run:
                print(f"update   {name:<14} {out} (would back up and overwrite)")
                counts["updated"] += 1
                continue
            backup = out.with_name(
                f"{out.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}"
            )
            out.rename(backup)
            print(f"backup   {name:<14} {backup.name}")

        if args.dry_run:
            print(f"install  {name:<14} {out}")
            counts["installed" if not out.exists() else "updated"] += 1
            continue

        out.write_text(rendered, encoding="utf-8")
        print(f"install  {name:<14} {out}")
        counts["installed" if not out.exists() else "updated"] += 1

    summary = ", ".join(f"{v} {k}" for k, v in counts.items() if v)
    print(f"\n{summary or 'nothing to do'} -> {dest}")


if __name__ == "__main__":
    main()
