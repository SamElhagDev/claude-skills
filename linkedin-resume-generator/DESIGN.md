# LinkedIn Resume Generator Skill: Design Spec

**Date:** 2026-11-12
**Status:** Approved by the user, 2026-11-12

---

## 1. Intent

The user wants to turn their LinkedIn data into a resume aimed at a specific job, without retyping anything, and come away with a file that both gets through applicant-tracking systems (ATS) and looks good to a human.

The workflow is a conversation, not a one-shot generator. The user hands Claude their LinkedIn data export plus a job description. The skill drafts a tailored resume, then the user and Claude iterate on content and styling ("tighten this bullet", "drop that job", "bigger name") until it's right, then export. Once the user likes a look, it becomes their saved template, so the next job only needs the content re-tailored.

**Why the data export:** LinkedIn profile pages sit behind a login wall, so scraping a URL is unreliable. The official export (Settings → Data privacy → Get a copy of your data) gives structured CSVs.

## 2. Goals

1. **Input:** a LinkedIn data export, as the `.zip` or the unzipped folder, plus a job description (pasted text, a file, or a URL that can be fetched).
2. **Two versions from one source of content:**
   - **ATS version.** Built to be parsed by machines. Single column, standard section headings, plain system font, all text as real text.
   - **Styled version.** Built for a human reader. It starts from the **Classic** direction the user chose: serif typeface, centered name in spaced capitals, section headings ruled above and below, company and dates on one line with the title in italics beneath.
3. **Tailoring to the job description.** Rewrite the summary toward the role. Order and select experience and bullets by relevance. Surface skills that match the posting's keywords. Report which posting keywords were matched and which are missing.
4. **Iteration.** Every requested change re-renders both versions, and the user sees the result before the next round. A content change shows up in both versions; a styling change affects only the styled one.
5. **Export:** PDF by default. Word (.docx) on request. Other formats on request: Markdown, plain text, and the content model itself as JSON.
6. **Saved template.** When the user is happy with the styled look, save it as their template. Later sessions start from it when the user says something like "use my template".
7. **Lives in the user's skills repo** at `~/.claude/skills/linkedin-resume-generator/`, which is synced to GitHub (`SamElhagDev/claude-skills`).

## 3. Non-goals

- No scraping LinkedIn or logging into LinkedIn.
- No sending applications, or uploading anywhere.
- No cover letters (could be a later skill).
- No GUI. The conversation is the interface.
- Generic for any LinkedIn export: nothing hardcoded about this user.

## 4. Anti-goals (failure even if it "works")

- **Inventing content.** Never add a job, title, date, degree, certification, metric, or skill that isn't in the export or stated by the user in the conversation. A posting keyword that's missing from the export gets flagged to the user ("the posting asks for Terraform; add it only if true"), never inserted. Rewording and condensing existing content is fine.
- **ATS tricks.** No hidden or white text, no keyword stuffing, no keyword-only sections padded to game scanners.
- **ATS-hostile layout in the ATS version.** No tables, columns, text boxes, icons, images, or contact details in the page header or footer. Text must be selectable, not an image.
- **Personal data in the GitHub repo.** Generated resumes, the export, and the job descriptions must never be written inside the skills repo. Only the template (styling) is saved there.

## 5. Constraints and decided "how"

Decided with the user:

- **Rendering:** each version is an HTML file with print CSS, for fast iteration. Previews stay local on the user's machine (the rendered PDF opened locally). Nothing is published to claude.ai or anywhere else.
- **PDF:** made from HTML via headless Edge or Chrome (`--headless --print-to-pdf`), both of which are installed. The PDF must keep real, selectable text.
- **Word:** generated with Python plus `python-docx`. The skill installs `python-docx` the first time Word output is requested (`pip install python-docx`). It is not installed today.
- **Parsing the export:** plain Python (3.10 is available), standard library `csv` and `zipfile`.
- **Location:** the skill folder above. The saved template lives inside the skill folder so it syncs. Generated output goes in the user's current working directory or a folder they name, never the skills repo.

Environment facts: Windows 11, Python 3.10.11, Node 24, Edge and Chrome installed, no pandoc and no LibreOffice.

## 5a. Remembered facts (decided by the user)

The user wants the skill to remember things they state that aren't in the export, across sessions. Examples: "yes, I know Terraform", a current phone number, "never include my 2015 internship", preferred wording for a role.

- **Where:** a local file outside the skills repo, `%USERPROFILE%\.linkedin-resume\facts.json` (Claude's call on the exact path). It must never be inside the repo, which is public.
- **What counts:** only things the user said explicitly. Each fact records what it is (skill, contact, exclusion, wording, other), the user's words, and the date. Claude's own rewrites are not stored as facts.
- **Reuse (Claude's call):** at the start of each session the skill loads the facts and shows a short summary ("Using 6 remembered facts: …"). It then applies them without asking again. The user can say "forget X" or "update X" at any time, and the skill edits the file and confirms.
- **The no-inventing rule still holds:** a remembered fact counts as user-stated content, the same as something said in the current conversation.

## 6. My calls (Claude's, not confirmed by the user)

- **Content model:** an intermediate `resume.json` in the [JSON Resume](https://jsonresume.org/schema) schema. It's the "standard, AI-ready" format: one source of truth that both renderers read, editable between iterations, exportable as-is.
- **Session folder:** `./resumes/<company>-<role>-<YYYY-MM-DD>/` under the working directory, holding `resume.json`, `ats.html`, `styled.html`, the exported files, and `match-report.md`.
- **Previews between rounds:** re-render to PDF, open it for the user, and also have Claude read the PDF to check page count, overflow, and awkward breaks before handing it over.
- **Length:** aim for 1 page, with 2 as the maximum. Ask the user when trimming would mean dropping a role.
- **Word output for the styled version:** an approximation of Classic (serif, centered name, ruled headings) is acceptable. The ATS version is the primary Word deliverable.
- **Missing contact info:** the export often lacks a phone number or has outdated contact details. Ask the first time, store the answer as a remembered fact (§5a), and show it in the session-start summary after that.
- **Saved template format:** Classic ships as a neutral built-in at `templates/classic/`. User-saved looks go to `templates/user/<name>/`, each holding the CSS and a small settings file (fonts, sizes, accent color, section order). "Use my template" picks the most recently saved user template, falling back to Classic. The ATS template is fixed and not user-editable beyond section order.
- **The skills repo is public** (verified: `SamElhagDev/claude-skills`). A template may contain only styling and settings, never names, contact details, or resume text. The saving step must check for this before writing.
- **No git from the skill:** the skill writes the template to disk and tells the user. Committing and pushing stays the user's normal manual workflow (per the repo's `SETUP.md`).
- **Guard rail:** a `.gitignore` in the skill folder excluding `resumes/`, `*.zip`, and `*.csv`, as belt-and-braces against personal data landing in the repo.

## 7. LinkedIn export notes (for the builder)

The export is a zip of CSVs. Files relevant here include `Profile.csv`, `Positions.csv`, `Education.csv`, `Skills.csv`, `Certifications.csv`, `Projects.csv`, `Languages.csv`, `Honors.csv`, `Courses.csv`, `Publications.csv`, `Volunteering.csv`, `Email Addresses.csv`, `PhoneNumbers.csv`, and `Recommendations_Received.csv`. Column names and which files are present vary by export version and by what the user selected. LinkedIn also offers a quick partial export and a fuller one that arrives later. The parser must tolerate missing files and columns, and should say what it couldn't find rather than fail. Dates usually look like `Mar 2021` or a bare year. An empty "Finished On" means a current role.

## 8. Left to the builder

- Skill structure (`SKILL.md` plus scripts, references, and templates) and the wording of the trigger description.
- Script breakdown: parse → model → render → export.
- How keyword matching works (simple term extraction from the posting is fine).
- Testing approach for the skill, following `superpowers:writing-skills`.
- The exact Classic CSS, which should match the mockup the user picked: Georgia/Times serif, letter-spaced centered name, ruled section headings, italic titles.
