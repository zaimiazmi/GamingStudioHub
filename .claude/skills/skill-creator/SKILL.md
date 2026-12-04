---
name: skill-creator
description: Create or improve a local GamingStudioHub skill (a SKILL.md in /.claude/skills/<name>/). Use when asked to turn a repeated editing/publishing routine into a reusable skill, or to tighten an existing one.
---

# Skill creator (self-written, offline)

1. Ask for the routine in one sentence: trigger, inputs, expected output. Check `/.claude/skills/` first — extend an existing skill instead of duplicating.
2. Create `/.claude/skills/<kebab-name>/SKILL.md` with frontmatter `name` + `description` (what it does AND when to use it, one line, ≤300 chars).
3. Body: numbered steps, exact paths (`/exports`, `/data`, `/backups`), hard rules (CapCut drafts backed up first, Trash-only deletes, -14 LUFS), and a done-check. Keep under ~60 lines; put long reference material in a sibling file.
4. Only use offline tools already installed (FFmpeg, faster-whisper, OpenCV, EasyOCR). Never run third-party installers; ask the user.
5. Add it to `app/routes/arsenal.py` (item with a trigger prompt) only if the user wants it in the Arsenal, and note it in `/data/CHANGELOG.md`.
