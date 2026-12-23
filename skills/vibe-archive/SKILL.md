---
name: vibe-archive
description: Summarize current findings into local .vibe-kb documents, then publish selected changes to the mapped knowledge development branch.
---

# Vibe Archive

Announce that you are using `vibe-archive` to save current findings. Read [classification guide](references/classification-guide.md).

Use this workflow for day-to-day archives to the mapped development branch. After a verified business PR merge follow [archive-after-merge](../archive-after-merge/SKILL.md) and its knowledge-main mode.

1. Resolve the actual development checkout. Run `vibe-init` and `vibe-module` as needed, preserving the active checkout for branch identity. Keep persistent files in the primary clone. Confirm an ambiguous module or ticket before writing.
2. Review the current conversation, actual test results and existing target documents. Summarize new findings, decisions and verification evidence. Separate confirmed facts from unresolved items. Read the applicable canonical pages and their published baseline via vibe-module/vibe-read. Fold confirmed product, terminology and architecture knowledge into the corresponding canonical pages as coherent current-state text, including affected examples and constraints. Preserve unrelated valid material. Keep proposed behavior and project evidence under the project .spec. Record which files changed in this invocation.
3. Review the changed files for shareability and source-branch provenance. Keep .spec/<project>/archived/ local by default. Only when explicitly asked to publish archived spec files, select those exact files and pass --include-archived. Select only this invocation's authorized files, omitting credentials, raw sensitive logs and unrelated edits. When a target file also contains unrelated or unapproved existing material, resolve that boundary before uploading the whole file. A retry uses the same reviewed files and source branch. If any of those files changed since the failed attempt, re-review before retrying.
4. After local writes succeed, run the installed publisher with one `--file` per selected file. Paths are relative to `.vibe-kb`, and `--checkout` is the active development checkout.

```sh
python3 <this-skill-directory>/vibe_publish.py --checkout <active-checkout> \
  --file <module>/.spec/<ticket>/findings.md
```

The publisher reads `.vibe-kb/vibe-kb-config.json`, verifies the private repository and source branch, and checks the configured publication branch. If the repository has no branches and its GitHub default matches the configured publication branch (normally `main`), it initializes that branch through the GitHub API with a fixed `README.md` containing no project data. It then creates or updates the mapped development branch with the selected files. A missing publication branch in a non-empty repository needs an explicit configuration or repository fix. The configured access method is `github-cli`. If credentials, identity, remote config or initialization permissions are missing, preserve local changes and report the sync failure. The remote result is the publisher's JSON output.

| Result | Reply in the conversation |
|---|---|
| `published` | Say the summary was pushed to the remote knowledge repository. Give a brief findings summary, local paths, repository, full branch, SHA and file links. |
| `failed` | Say the local documents were updated and the remote sync failed. Include local paths, any known remote target, safe reason and retry guidance. |
| `unverified` | Say the remote commit awaits verification. Give the local paths and known target. Verify before claiming success. |
| Local write failed | Name the affected file or conflict. Do not start remote sync. |

Retry the publisher for already saved and reviewed files. Avoid re-summarizing solely because of a transport failure. A later business PR merge can publish only versions already committed to the knowledge branch.
