# Vibe knowledge workspace

`<primary-clone>/.vibe-kb/vibe-kb-config.json` stores the project name, `skills.workflow` and `skills.domain`. Modules live in `.vibe-kb/<module>/{.docs,.scripts,.lessons,.spec}/`. A ticket is an ordinary directory under `.spec/`.

`/.vibe-kb/` belongs in the Git repository's `info/exclude`. Keep `.gitignore`, tracked files and the index untouched. Linked worktrees share this exclude and the primary clone's knowledge workspace.

To enable the GitHub publishing adapter, add an approved private knowledge repository and access method to the local config:

```json
{
  "project": "example-project",
  "version": "2.0.0",
  "skills": { "workflow": {}, "domain": {} },
  "knowledge": {
    "repository": "example-org/engineering-knowledge",
    "access": "github-cli",
    "publish_branch": "main"
  }
}
```

The example names are illustrative. The GitHub CLI uses the user's existing authorization. For Uni-Express-Inc repositories the publisher uses the installed work-account helper. Source and destination authorizations are still verified by GitHub. Keep credentials out of the config. Standard usage uses a private organization knowledge repository separate from business source.
