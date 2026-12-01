# Claude Skills — Setup Guide

Skills live at `~/.claude/skills/`. This directory is a git repo synced to GitHub.
A `SessionStart` hook pulls the latest on every Claude Code session automatically.

## First Machine (initialise the repo)

```powershell
cd "$env:USERPROFILE\.claude\skills"
git init
git remote add origin https://github.com/<your-username>/claude-skills.git
git add .
git commit -m "initial skills"
git push -u origin main
```

## Every Subsequent Machine (clone)

```powershell
git clone https://github.com/<your-username>/claude-skills "$env:USERPROFILE\.claude\skills"
```

If the folder already exists and isn't empty (for example, Claude Code has created `synced/` there), `git clone` fails. Connect it in place instead:

```powershell
cd "$env:USERPROFILE\.claude\skills"
git init -b main
git remote add origin https://github.com/<your-username>/claude-skills.git
git fetch origin
git checkout -t origin/main
```

## SessionStart Hook

Add this block to `~/.claude/settings.json` (merge into existing JSON, do not replace the file):

```json
{
  "hooks": {
    "SessionStart": [
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "git -C \"$HOME/.claude/skills\" pull --ff-only --quiet"
          }
        ]
      }
    ]
  }
}
```

On Windows, Claude Code runs hook commands through Git Bash, so PowerShell syntax such as `$env:USERPROFILE` or `2>$null` fails there. `git -C "$HOME/..."` works in Bash and PowerShell alike.

`--ff-only` never creates a merge: if you have local commits that diverge from GitHub, the pull is refused. Git also refuses a pull that would overwrite uncommitted edits, so your local work is never lost.

## Day-to-Day Workflow

| Action | Command |
|---|---|
| After editing a skill | `git add . && git commit -m "..." && git push` |
| New machine setup | `git clone ...` (once only) |
| Check sync status | `git status` inside `~/.claude/skills/` |
