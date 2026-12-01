# Claude Skills

My personal [Claude Code skills](https://docs.claude.com/en/docs/claude-code/skills), kept in git so every machine runs the same set. This repo *is* `~/.claude/skills/`: Claude Code loads each folder with a `SKILL.md` as a skill, and a `SessionStart` hook pulls the latest version whenever a session starts.

## Skills

| Skill | What it does | Ask for it with |
|---|---|---|
| [code-health-audit](code-health-audit/SKILL.md) | Audits Python and .NET repos across 8 modules (bugs, error handling, concurrency, performance, duplication, dead code, dependencies, comments). It runs the project's own lint, build and tests as a baseline, scores each finding 0 to 10 by impact, likelihood and reach, then offers fixes one at a time. Nothing is staged or committed. | "run a code audit", "code health check" |
| [commit-message](commit-message/SKILL.md) | Reads the staged diff (or every change, if nothing is staged) and writes a ready-to-run `git commit` command in my style: an -ing summary of 72 characters or less, and an optional one-line body. It only reads; you run the commit. | "write a commit message" |
| [linkedin-resume-generator](linkedin-resume-generator/SKILL.md) | Turns a LinkedIn data export plus a job description into a tailored resume: an ATS-safe version and a styled version, exported to PDF, Word, Markdown, text or JSON. It remembers facts between sessions, flags missing keywords instead of inventing them, and refuses to write personal data into this repo. | "make a resume from my LinkedIn export for this job" |
| [network-audit](network-audit/SKILL.md) | Security audit of the local Windows machine across 6 domains (network, authentication, services, remote access, persistence, patching). Findings are scored with CVSS v3.1 and sorted by severity, and each remediation command asks for confirmation first. | "run a network audit", "security posture check" |
| [reverse-engineer-anything](reverse-engineer-anything/SKILL.md) | Instructions for [REA](https://github.com/morluto/rea), an MCP server for reverse engineering native, managed, Electron/JavaScript, Android, firmware and browser targets: decompiling, comparing versions and gathering runtime evidence. The skill doesn't install REA; it covers connecting to it and recovering when it's unavailable. | "reverse engineer this binary", "decompile this app" |
| [trim-comments](trim-comments/SKILL.md) | Cuts comments and docstrings down to what a careful human would write. It keeps the *why*, removes restatements and history, and reports comments that are wrong. By default it covers only uncommitted changes; ask for the whole repo to go wider. Code is never touched. | "trim the comments", "make the comments less AI-generated" |

### In design

- **readme-sync**: brings a Python or .NET repo's `README.md` back in line with its code, using one drift list and one approval. It has only a [design spec](readme-sync/DESIGN.md) and [implementation plan](readme-sync/PLAN.md) so far, with no `SKILL.md`, so Claude Code doesn't load it yet.

## Setup

See **[SETUP.md](SETUP.md)** for:

- initialising the repo on the first machine, or cloning (or connecting in place) on later ones
- the `SessionStart` hook for `~/.claude/settings.json` that runs `git pull --ff-only` at the start of each session

After you edit a skill, push the change so other machines get it:

```bash
cd ~/.claude/skills
git add . && git commit -m "..." && git push
```

## Requirements

Most skills need only Claude Code and git. The exceptions:

| Skill | Needs |
|---|---|
| code-health-audit | Python and/or the .NET SDK for the stack being audited. If a tool such as `flake8` is missing, the report lists that check under "Not checked". |
| linkedin-resume-generator | Python 3, `pip install -r linkedin-resume-generator/requirements.txt` for Word export, and Edge or Chrome for PDF export |
| network-audit | Windows; it audits only the machine Claude Code runs on |
| reverse-engineer-anything | The REA MCP server (`npx rea-agents`) and its analysis engines, registered with Claude Code |

## Layout

```
<skill>/
  SKILL.md        # entry point: frontmatter (name, description, allowed-tools) + instructions
  modules/        # per-domain checks the skill reads on demand (audits)
  remediation/    # matching fix recipes (audits)
  references/     # longer guidance loaded only when needed
  scripts/        # helper scripts the skill runs
  DESIGN.md       # design spec, where one exists
  PLAN.md         # implementation plan, where one exists
```

`synced/` is Claude's cache of skills synced from claude.ai. Git ignores it.

## Conventions

- **Nothing happens without asking.** Skills that change code or system settings show a report first, then ask before each fix. None of them stage, commit or push.
- **Tight `description`s.** The frontmatter `description` decides when Claude loads a skill, so each one names the phrasings that should trigger it.
- **Personal data stays out.** Generated resumes are written outside this repo, and the resume scripts refuse output paths inside it.
