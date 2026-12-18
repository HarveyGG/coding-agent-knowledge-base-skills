---
name: vibe-init
description: Initialize or validate the repository-local Vibe knowledge workspace and Git exclude.
---

# Vibe Init

Announce that you are using `vibe-init` to initialize Vibe knowledge. Read [workspace conventions](references/conventions.md).

1. Resolve the intended business checkout. For linked worktrees, use the primary clone for knowledge paths and keep the active checkout for branch identity.
2. Run `python3 <this-skill-directory>/vibe_local.py --checkout <active-checkout>`. It configures the repository's `info/exclude` before creating `.vibe-kb/vibe-kb-config.json`. It can import a legacy registry without removing the original. Report Git exclude as pending in non-Git projects.
3. If the helper reports a legacy `.vibe/` workspace, inspect only the affected module. Preview conflicts and preserve user files. Copy selected legacy artifacts into `.vibe-kb/<module>/` after verifying their source. For a legacy `.spec` symlink, inspect and copy selected files into a real directory, retaining the existing link and its target as migration history. Resolve any collision before copying. An existing symlink in the new tree requires an explicit migration.
4. Report the primary workspace, config path, Git exclude state and any migration remaining. For a project with cloud access, use the approved organization binding and credential method from [workspace conventions](references/conventions.md). The config can omit remote settings while working locally.
