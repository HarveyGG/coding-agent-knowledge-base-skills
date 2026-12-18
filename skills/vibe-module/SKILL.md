---
name: vibe-module
description: Resolve the active business module, its primary .vibe-kb workspace and ordinary ticket directory.
---

# Vibe Module

Announce that you are using `vibe-module` to identify the target module.

1. Call `vibe-init` in the active checkout to resolve the primary clone and validate `.vibe-kb/vibe-kb-config.json` and repository-local exclude before any module creation. Preserve the actual checkout path and full branch name for later archiving.
2. Read `skills.domain` from that registry. Resolve in order from explicit module, current file path, active branch, then ticket context. If ambiguous, present candidates and wait. Ask before creating an unregistered module unless the current request explicitly creates it.
3. Register confirmed new modules under `skills.domain`, preserving existing mappings and other fields. A cloud-backed module can use `kb:<project>/<module>`. Keep existing `skill:` mappings as compatibility references. Create ordinary `.docs/`, `.scripts/`, `.lessons/`, and `.spec/` under `<primary>/.vibe-kb/<module>/`. You can create a requested ticket directory under `.spec/<ticket>/`. Reuse an existing matching ticket directory.
4. Report module, workspace, ticket path when applicable, and active source branch. Use the new project paths in downstream work. A legacy helper that still assumes `.vibe` or global specs requires separate migration before it can operate on this workspace.

Use published knowledge for shared policies and local files for the current ticket. Mark an explicit remote development preview separately. Module creation does not upload files.
