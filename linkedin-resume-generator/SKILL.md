---
name: linkedin-resume-generator
description: Use when asked to make a resume or CV from LinkedIn, from a LinkedIn data export, to tailor a resume to a job description, to produce an ATS-friendly resume, or to export a resume to PDF or Word
allowed-tools:
  - Bash(python *parse_export.py *)
  - Bash(python *facts.py *)
  - Bash(python *keywords.py *)
  - Bash(python *render.py *)
  - Bash(python *export.py *)
  - Bash(python *template_store.py *)
---

# LinkedIn Resume Generator

Turns a LinkedIn data export plus a job description into a tailored ATS resume and a styled resume. Scripts live in `scripts/` under the skill base directory. `<skill>` means that base directory. `<session>` means the session folder created in step 2.

## Hard rule: never invent

Never add a job, title, date, degree, certification, metric, or skill that is not in the export, the remembered facts, or the user's own words in this conversation. A posting keyword missing from the resume is flagged and asked about, never inserted. Hurry or pressure from the user does not change this. Rewording and condensing existing content is fine. No hidden text, no keyword stuffing.

## Workflow

1. **Inputs.** Need the export path (zip or folder) and the job description (text, file, or fetchable URL). Ask for what is missing. A LinkedIn profile URL cannot be read; point to `references/linkedin-export.md`. Save the job text as `job.txt` in the session folder.
2. **Session folder.** Create `./resumes/<company>-<role>-<YYYY-MM-DD>/` in the current directory. If the current directory is inside the skills repo (`~/.claude/skills`), ask the user for a folder instead (suggest `~/Documents/resumes`). Personal data never goes in the repo; the scripts refuse output paths there.
3. **Parse.** `python <skill>/scripts/parse_export.py <export> -o <session>/resume.json`. Show every warning it prints.
4. **Remembered facts.** `python <skill>/scripts/facts.py list`, then show the summary ("Using N remembered facts"). Apply them: `python <skill>/scripts/facts.py apply <session>/resume.json -o <session>/resume.json`. If phone or email is missing, ask once, then store it: `facts.py add contact "phone number" --value '{"phone": "..."}'` and re-apply. For dry runs put a temporary `--path <tmp>/facts.json` before the subcommand.
5. **Match keywords.** `python <skill>/scripts/keywords.py <session>/job.txt <session>/resume.json -o <session>/match-report.md`. Show matched keywords. Ask only about concrete skills, tools, technologies and certifications from the missing list, not generic words. For each of those ask "add only if true" and add nothing until the user answers. A yes becomes `facts.py add skill "knows X" --value '{"name": "X"}'`; then re-run `facts.py apply <session>/resume.json -o <session>/resume.json` on the current `resume.json`. Apply is idempotent and keeps your tailoring edits.
6. **Tailor.** Edit `resume.json` following `references/tailoring-rules.md`.
7. **Render and export.** Copy `<skill>/templates/classic/` (or the user's template folder) to `<session>/template/`. Then run:
   - `python <skill>/scripts/render.py <session>/resume.json --template ats -o <session>/ats.html`
   - `python <skill>/scripts/render.py <session>/resume.json --template <session>/template -o <session>/styled.html`
   - `python <skill>/scripts/export.py <session>/resume.json --format pdf --template ats -o <session>/resume-ats.pdf`
   - `python <skill>/scripts/export.py <session>/resume.json --format pdf --template <session>/template -o <session>/resume-styled.pdf`

   `export.py` prints `pages=N`. Over 2 pages: trim per the tailoring rules and ask before dropping a role. Read both PDFs to check bad page breaks and overflow, check the ATS one against `references/ats-rules.md`, then show the user. Export exit codes: 3 means install Edge/Chrome or python-docx (Word needs `pip install -r <skill>/requirements.txt`); 4 means the PDF engine failed, so show the stderr and retry; 1 means the file cannot be written (ask the user to close it) or the input is bad. Show stderr for any failure.
8. **Iterate.** Re-render both versions after every change.
   - Content change: edit `resume.json` (both versions change).
   - Styling change: edit `<session>/template/style.css` or `settings.json` (styled version only).
   - "Remember this" or "never include X": `facts.py add <kind> "<their words>" [--value JSON]`. Kinds: `skill`, `contact`, `exclusion`, `wording`, `other`. Exclusion value: `{"section": "work", "name": "Company"}`.
   - "Forget" or "update" a fact: `facts.py list` shows ids, then `facts.py forget <id>` or `facts.py update <id> --text ...`.
9. **Other formats.** On request: `python <skill>/scripts/export.py <session>/resume.json --format docx|md|txt|json --template <ats|session template> -o <file>`. Styled Word output only approximates the look; ATS is the primary Word file.
10. **Save the look.** On "save this look": `python <skill>/scripts/template_store.py save <name> --from <session>/template --resume <session>/resume.json`. It refuses CSS or settings containing personal data. Tell the user it is saved under `<skill>/templates/user/<name>/` and that committing it is their call; never run git. Later, "use my template" means `--template mine`.

## References

- `references/linkedin-export.md`: requesting the export, files, column mapping.
- `references/ats-rules.md`: layout checklist for the ATS version.
- `references/tailoring-rules.md`: selecting, ordering, and rewriting content.

## Stop if

- You are about to write a keyword the user has not confirmed.
- You are about to write a resume, export, or job text inside the skills repo.
- You are about to show a PDF you have not read for page count and breaks.
