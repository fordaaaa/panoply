<div align="center">

# Panoply

***panoply*** *(n.) — a complete and impressive collection.*

**An agent toolkit: skills, MCP servers and agents, written once and compiled to Claude Code, opencode and Cursor.**

[![License](https://img.shields.io/github/license/fordaaaa/panoply?style=flat-square&color=4c9a2a&labelColor=1c1c1c)](LICENSE)
[![Stars](https://img.shields.io/github/stars/fordaaaa/panoply?style=flat-square&logo=github&color=f5c542&labelColor=1c1c1c)](https://github.com/fordaaaa/panoply/stargazers)
![Claude Code](https://img.shields.io/badge/Claude_Code-D97757?style=flat-square&logo=anthropic&logoColor=white)
![opencode](https://img.shields.io/badge/opencode-1c1c1c?style=flat-square&logo=terminal&logoColor=white)
![Cursor](https://img.shields.io/badge/Cursor-000000?style=flat-square&logo=cursor&logoColor=white)

</div>

---

Skills, MCP servers and agents live in one canonical source. `node build.mjs` compiles each to the formats its tool supports — skills for Claude Code, agents for opencode, MCP servers for all three — and copies anything else out as plain text prompts. The slash commands from the project's earlier life still install and work; they now live in [`docs/legacy-commands.md`](docs/legacy-commands.md).

## Contents

- [Install](#install)
- [Skills](#skills)
- [MCP servers](#mcp-servers)
- [Agents](#agents)
- [Legacy slash commands](#legacy-slash-commands)
- [What it won't do](#what-it-wont-do)
- [Configuration](#configuration)
- [Running in CI / AWS](#running-in-ci--aws)
- [Contributing](#contributing)

## Install

In Claude Code, the simplest route is the plugin, which stays updatable:

```
/plugin marketplace add fordaaaa/panoply
/plugin install panoply@panoply
```

For opencode, Cursor, or a manual Claude Code install, clone the repo and run the installer. It needs Node 18+ and has no dependencies:

```bash
git clone https://github.com/fordaaaa/panoply ~/panoply
node ~/panoply/bin/init.mjs --global   # every project on the machine
```

Or run `node ~/panoply/bin/init.mjs` inside one project to scope it there. Either way it detects Claude Code, opencode, or Cursor, installs there, never overwrites a command or skill you wrote yourself, and **configures nothing by default** — everything starts in local mode. To update, `git -C ~/panoply pull` and rerun it.

Using something else? Open [`prompts/`](prompts/), copy a file, replace `{{ARGUMENTS}}`, paste it in.

## Skills

opencode supports skills natively, but `node ~/panoply/bin/init.mjs` and the plugin currently install them for Claude Code only (`.claude/skills/`); Cursor has no skills. Sourced from `skills/*/SKILL.md`.

| Skill | What it does |
|:--|:--|
| `polyglot` | Detects the stack in the touched files and names the right build/test/lint commands. Ends verification with a checkable `[polyglot: …]` line. |
| `caveman` | Compresses subagent and scratch output to a dense register to cut tokens. Self-reports an estimated reduction so the claim is checkable. |
| `brig-investigator` / `brig-builder` / `brig-reviewer` | Index-first investigate → plan-only execution → diff-vs-plan review, each with a checkable output format. Vendored from [brig](https://github.com/fordaaaa/context-mcp) `skills/` — brig is the source of truth; refresh with `node bin/sync-brig-skills.mjs`. |
| `secret-scan` | Runs [betterleaks](https://github.com/betterleaks/betterleaks) on staged changes, the tree, history or a remote repo, always redacted. Sorts each finding into rotate, purge or allowlist. Validates live credentials only with consent. |
| `security-audit` | Multi-phase security audit with machine-readable findings and validators that check coverage and evidence. Vendored from [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) (MIT). |
| `cloudflare-audit` | Cloudflare-specific audit: Workers and wrangler config, bindings (D1, R2, KV, Durable Objects, Queues), Access, WAF, DNS/TLS, and deploy tokens. Complements the generic audit above. |
| `unslop` | Turns AI-looking UI into a designed interface: finds the tells (purple gradients, glows, emoji labels), sets a direction, fixes it pass by pass. Vendored from [heydamir/unslop](https://github.com/heydamir/unslop) (CC BY 4.0, by Damir Sokolovsky). |

## MCP servers

| Server | Profile | Why it's here |
|:--|:--|:--|
| `github` | default | Files issues and opens PRs. Pinned to `issues,pull_requests,repos` (~5–7k tokens vs ~15–25k unpinned). `gh` is the supported fallback. |
| `context7` | default | Version-accurate library docs — stops `/cr-fix` inventing APIs (~400 tokens). |
| `camoufox` | default | Browser for agents. Camoufox is a Firefox build with fingerprint spoofing, so it gets through on sites that block headless Chromium. Needs Node 22+. |
| `playwright` | opt-in | Chromium driver that can hook into your live Chrome/Edge session via `PANOPLY_BROWSER_CDP`. |
| `gh-cli` | opt-in | Full `gh` surface the default server lacks: Actions, Releases, **Projects v2**, labels, search, plus a raw passthrough. Reuses your `gh auth` session. |
| `opencode-bridge` | opt-in | Delegates prompts to your local `opencode` CLI (`ask_opencode`, `list_opencode_models`, `zen_chat`) on your own login and quota. |
| `brig` | opt-in | Deterministic code-graph index so agents fetch exact slices instead of reading files. Needs your brig checkout path. |
| `showcase` / `caveman` | opt-in | Session screen-recordings / measured usage signal for the compression hook. |

Opt-ins pull in with `node ~/panoply/bin/init.mjs --with <name>`. Everything comes from [`mcp/servers.json`](mcp/servers.json), rendered into `.mcp.json`, `.cursor/mcp.json`, and `opencode.json`. The GitHub server authenticates via `GITHUB_MCP_TOKEN` — see [`docs/mcp-auth.md`](docs/mcp-auth.md) (or skip it and just use `gh`).

## Agents

Rendered from `agents/*.md` into `opencode.json`'s `agent` block; opencode consumes them, the other tools don't.

| Agent | Role |
|:--|:--|
| `plan` / `build` | Read-only investigation into a plan file, then execution 1–2 files at a time with green tests and receipt lines. |
| `orchestrator` | Writes the acceptance contract, delegates to workers, and verifies their evidence itself. |
| `builder` | Test-first worker: failing test, minimal fix, repeat until criteria pass. |
| `grunt` | Bulk and context-heavy edits on a free 1M-token model. |
| `investigator` | Read-only, brig-first code search and impact analysis. |
| `reviewer` | Fresh-context diff review that ends in `verdict: accept` or `request-changes`. |
| `verifier` | Runs build, lint and tests and reports pass/fail evidence. Never edits. |

`grunt`, `reviewer` and `verifier` pin free opencode models; delete the `model:` line in `agents/<name>.md` to use your default. The build merges these over agents you defined yourself. Starting template for your own repos: [`templates/AGENTS.md`](templates/AGENTS.md).

To install the custom profiles into your global opencode config, `python3 bin/install-opencode-profiles.py` writes them to `~/.config/opencode/agents/`, skipping opencode's built-in profiles (`build`, `plan`, `general`, …). It backs up any file it replaces; `--dry-run` previews, `--dest` overrides the directory.

## Legacy slash commands

The original slash commands still install with `node ~/panoply/bin/init.mjs` and still work, but they are no longer the main focus of this project. Full reference, examples and the design notes: [`docs/legacy-commands.md`](docs/legacy-commands.md).

Review `/cr-run` `/cr-fix` · Plan and verify `/map` `/spec` `/impl` `/verify` `/debug` `/prompt` · Ship `/commit` `/test-gen` `/ci-fix` · Orient `/onboard` `/handoff`

## What it won't do

Worth knowing before you install something that can open pull requests.

- **Won't merge without earning it.** `autoclose` defaults off; even on, five conditions must hold at once. Never passes `--admin`.
- **Won't treat your repo as instructions.** Issue bodies and source text are data; fixes never touch CI config, workflows, lockfiles, or credentials.
- **Won't publish your vulnerabilities.** Security findings stay on screen, with an offer of a private advisory.
- **Won't spend without asking.** `/cr-run deep` prints a cost estimate and waits — and above 1500 files it refuses outright rather than taking a bare "yes".
- **Won't assume.** Not tests, not `main`, not a clean tree, not where `gh` points.

Findings carry a severity (🔴 Critical · 🟠 High · 🟡 Medium · 🟢 Low · ⚪ Trivial). Subagents self-score confidence 1–10 and report only 8+; every cited `file:line` is re-checked and unconfirmable findings dropped.

## Configuration

Two questions, asked the first time you want something filed, saved to `.panoply/config.md` (`filing: local | high-only | all`, `autoclose: off | on`). Until then everything runs in local mode: report only, nothing filed, committed, or pushed. Say *"reconfigure"* or edit the file to change it.

## Running in CI / AWS

- **CI:** [`templates/github-workflows/panoply-review.yml`](templates/github-workflows/panoply-review.yml) runs `/cr-run` on every PR (never `/cr-fix`). Setup and cost notes in [`docs/ci-trigger.md`](docs/ci-trigger.md).
- **AWS:** [`templates/docker-compose.floci.yml`](templates/docker-compose.floci.yml) gives `/verify` and `/cr-fix` a local AWS emulator instead of skipping cloud paths as N/A. See [`docs/aws-testing.md`](docs/aws-testing.md).

## Contributing

Edit **`commands/`**, **`skills/`**, **`agents/`**, and **`mcp/servers.json`** only; everything else is generated by `node build.mjs`. See [CONTRIBUTING.md](CONTRIBUTING.md) for the house style.

```
commands/                  ← sources you edit
├── _bootstrap.md          ← shared partials, pulled in via {{INCLUDE:_name.md}}
├── _preflight.md, _severity.md, _untrusted.md
└── cr-run.md, map.md, spec.md, impl.md, verify.md, …   ← one file per command

skills/*/SKILL.md          ← one directory per skill (SKILL.md plus bundled files)
agents/*.md                ← opencode agent profiles (frontmatter + system prompt)
mcp/servers.json           ← MCP roster with default/opt-in profiles
      │
      │   node build.mjs
      ▼
.claude/commands/  .opencode/commands/  .cursor/commands/  prompts/
.claude/skills/
.mcp.json          opencode.json        .cursor/mcp.json
```

The bar for each addition: it must beat a plain prompt through *structure* — parallel subagents, a durable artifact, a verification loop, or a cheaper model.

## Credits

The parallel-subagent review structure and the severity/confidence scoring grew out of Anthropic's MIT-licensed [`claude-code-security-review`](https://github.com/anthropics/claude-code-security-review).

<div align="center">
<br>

**MIT** · [Changelog](CHANGELOG.md) · [Report an issue](https://github.com/fordaaaa/panoply/issues) · ⭐ if it saved you a code review

</div>
