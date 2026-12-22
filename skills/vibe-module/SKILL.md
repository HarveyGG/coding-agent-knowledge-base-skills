---
name: vibe-module
description: Resolve Vibe bounded contexts, canonical knowledge and project directories in the primary .vibe-kb workspace.
---

# Vibe Module

Announce use of vibe-module. Read [knowledge layout](references/knowledge-layout.md) for module ownership, canonical files, project placement and decision-time reads.

1. Use vibe-init to resolve the primary clone, registry and exclusions. Preserve the active checkout and full source branch. For read-only routing inspect the existing config without bootstrapping or writing; report missing setup.
2. Resolve skills.domain in order from explicit module, ownership of the current file or behavior, active branch and ticket. List only plausible candidates if unresolved. Confirm creation of a new business context unless already authorized. On write-enabled setup register system-wide and eligible infra as specified in the layout.
3. Preserve existing mappings, use kb:<project>/<module> for cloud-backed modules and retain compatibility mappings until migrated. Initialize ordinary .docs, .spec, .scripts and .lessons directories and missing canonical files for each module initialized or being written. Never overwrite an existing document during initialization.
4. Reuse the existing project directory for the ticket or confirmed project, or create the canonical path when requested. Record module, primary workspace, project path, source checkout and branch. Related contexts keep ownership of their own canonical pages.
