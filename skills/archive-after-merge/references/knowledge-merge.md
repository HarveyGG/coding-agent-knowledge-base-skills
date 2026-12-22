# Merge knowledge reconciliation and publication

1. Verify the business PR and exact merge commit. Use the primary clone for Vibe files and a checkout at the verified merge commit for the publisher (a disposable detached worktree is suitable). Check for an existing business merge release workflow. Allow an already-running release to settle and verify its receipt, then refresh knowledge main; it may have copied the old development snapshot before reconciliation.
2. Compare the mapped development branch against its merge base with knowledge main; the publisher preview reports uncovered remote paths and pins that branch revision. Review and reconcile every changed path in this delivery against current main and the merged behavior. Preserve compatible concurrent changes. Resolve divergent content before applying. Include final versions explicitly even when a previous release already copied them. Retain approved artifacts that have not been absorbed.
3. Move each fully absorbed project artifact to .spec/<project>/archived/<original-relative-path>. For a mixed artifact move only the absorbed material into an archive file and retain the active remainder. Rewrite affected references, preserve ADR rationale and evidence, and avoid collisions or duplicate copies on retry. Keep local-only files local. For published whole-file moves select the destination with --file and the original path with --archive-from; for partial moves select both updated files without deleting the active path.
4. Preview via the installed publisher, passing each selected path relative to .vibe-kb. The merge PR must belong to and target the same business repository's default branch. An approved merge archive authorizes applying this verified snapshot as part of the workflow. The preview token binds the selected bytes, deletions, Wiki index, identity, business merge, mapped development revision and knowledge main baseline. A merge archive can select up to 300 artifacts across earlier daily batches. The encoded file payload is still limited to 1 MiB, and a potentially truncated GitHub comparison still blocks publication. Ordinary direct main publication outside this workflow still follows vibe-publish-main approval.

```sh
python3 -B <skills>/vibe-publish-main/vibe_publish_main.py \
  --checkout <exact-merge-checkout> --merged-pr <number> \
  --file <module>/.docs/PRODUCT_CONTRACT.md \
  --file <module>/.spec/<project>/archived/design.md \
  --archive-from <module>/.spec/<project>/design.md
```

Repeat the exact selection with --approve <preview-token>. A changed preview requires re-reading and reconciling affected paths before retrying. Do not replay stale bytes after a failed or uncertain write; check the current main and saved receipt first.

5. Verify the reported main SHA, selected bytes, absence of archived source paths and generated Wiki README at that revision. The publisher commits these atomically; no separate Wiki dispatch is necessary for that revision. If a delivery has no publishable changes, verify the existing main contents and Wiki; report unavailable access or workflow as a concrete blocker. Record PR, merge SHA, mapped knowledge branch and revision, main SHA, Wiki link and archive paths before marking complete or removing worktrees.
