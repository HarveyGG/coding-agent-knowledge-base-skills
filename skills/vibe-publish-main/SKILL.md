---
name: vibe-publish-main
description: Preview and directly publish selected Vibe Markdown documents and the generated Wiki homepage to private knowledge main after user approval.
---

# Vibe Publish Main

1. Announce that you are using `vibe-publish-main`. Identify the intended business checkout and explicit Markdown files under the primary clone's `.vibe-kb`. Check that the drafts belong to the current development branch and are approved for sharing. Stop if their provenance is unclear.
2. Preview without writing. Keep .spec/<project>/archived/ local by default. Only when explicitly requested, use --include-archived with the exact archived files in both preview and approval. Pass one `--file` per selected path relative to `.vibe-kb`.

```sh
python3 -B <this-skill-directory>/vibe_publish_main.py --checkout <business-checkout> \
  --file <module>/.docs/<document>.md
```

3. Show the target private repository and branch, current `main` SHA, GitHub identity, source repository, source branch and source commit. List each selected local file, its remote path and change type. Include the generated `README.md` and show its preview diff, or say its bytes are unchanged. Ask the user to explicitly approve the full preview. Wait for approval. An initial request to prepare direct publication authorizes the preview.
4. After approval, repeat the exact command with `--approve <approval_token from this preview>`. The token binds the selected document bytes, the generated README, target, identity, source and main baseline. Changes to this approved set require a fresh preview and approval. GitHub commits changed files together.
5. Report the verified SHA and fixed links. If the result is unchanged, report that main already contains the selected contents and up-to-date index. On failure, show the reason. For an unverified result, check main and the commit receipt before retrying.

Use the GitHub CLI identity authorized for the business and knowledge repositories. The installed sibling `vibe-archive` supplies the shared path validation and GitHub adapter.

Verified business merge reconciliation uses the separate [merge archive workflow](../archive-after-merge/SKILL.md). The publisher verifies merged PR provenance and binds that preview to the current knowledge main and mapped development revision. Ordinary direct publication still requires explicit preview approval.
