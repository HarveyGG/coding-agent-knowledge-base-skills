---
name: vibe-merge-draft
description: Import selected published Vibe documents into .vibe-kb or preview a three-way merge into existing drafts. Use to bring shared module documents into a local workspace while preserving unarchived edits.
---

# Vibe Merge Draft

Use the active business checkout and select one module and the specific Markdown files the user wants to update. Paths are relative to the module, such as `.docs/architecture.md` or `.spec/<ticket>/findings.md`. Use the published knowledge repository configured in the primary checkout. Use `vibe-read` when the user only needs to reference shared knowledge.

When a selected document and its base record are both absent, preview it as a first import from the pinned knowledge `main`. Approval creates the local module and document directories as needed and records that SHA per file. Later runs use the recorded base automatically. If a file is missing but has a recorded base, treat it as a local deletion and evaluate it in the three-way merge.

For an existing draft without a recorded base, supply `--base` only when its actual starting version is known. A recent release or archive receipt alone does not establish where the draft started. If the base is unknown, show a read-only comparison and ask for the actual starting version. Use separate previews when selected documents require different initial bases.

```sh
python3 -B <skill-dir>/vibe_merge_draft.py --checkout <business-checkout> \
  --module <module> --file .docs/<name>.md
```

Repeat `--file` to select multiple documents. Show which files will be imported, their published source SHA, and the base, local and remote changes, proposed local diff, and conflict details for each existing draft. A conflicted batch leaves all drafts unchanged. If the user chooses a conflict resolution, prepare the complete resolved Markdown in a temporary file outside the knowledge workspace and preview again with `--resolve '<module-relative-path>=<candidate-file>'`. Published removals require separate review.

Only after the user confirms the complete clean or resolved preview, repeat the command with `--approve <approval_token>`. The preview is checked again against the remote and local versions. Show a fresh preview whenever the inputs changed. In the result, list modified local files, the adopted knowledge SHA, and any backup directory. Replacements preserve the original drafts in a private local backup. If the operation reports partial application, report the paths written and re-preview the remaining work. The Skill never pushes knowledge to the remote.
