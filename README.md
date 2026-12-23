# Vibe Knowledge Base Skills

Keep project drafts in the business checkout, publish reviewed knowledge to a private GitHub repository, and update its Wiki index when a business PR merges.

![Vibe workflow from project drafts through the development branch to published knowledge and Wiki](docs/vibe-knowledge-lifecycle.svg)

Project ADRs stay under `.spec/`. After a verified merge, the publisher updates the canonical knowledge and Wiki in one commit.

## Install

Requirements are Git, Python 3.10+, Bash, and an authenticated GitHub CLI. Use a macOS, Linux, or WSL shell. Run this in Bash:

<details>
<summary>Show the installation script</summary>

```bash
set -euo pipefail
bundle="$HOME/src/coding-agent-knowledge-base-skills"
url="https://github.com/HarveyGG/coding-agent-knowledge-base-skills.git"
mkdir -p "$(dirname "$bundle")"
if [ -d "$bundle/.git" ]; then
  [[ "$(git -C "$bundle" remote get-url origin)" == "$url" ]]
  [[ "$(git -C "$bundle" branch --show-current)" == main ]]
  git -C "$bundle" pull --ff-only origin main
else
  git clone --branch main "$url" "$bundle"
fi

# Use ~/.agents/skills for Codex and Grok Build, ~/.cursor/skills for
# Cursor, ~/.claude/skills for Claude Code, or ~/.gemini/config/skills
# for Antigravity. Repeat for each host you use.
skill_root="$HOME/.agents/skills"
mkdir -p "$skill_root"
for file in "$bundle"/skills/*/SKILL.md; do
  dir="$(dirname "$file")"
  target="$skill_root/$(basename "$dir")"
  if [ -L "$target" ] && [ "$(readlink "$target")" = "$dir" ]; then
    continue
  fi
  if [ -e "$target" ] || [ -L "$target" ]; then
    printf 'Existing skill at %s. Choose which installation to use before replacing it.\n' "$target" >&2
    exit 1
  fi
  ln -s "$dir" "$target"
done
```

</details>

Open a new agent session in your business checkout. Ask it to use `vibe-init` and `vibe-module`, or point it directly at their `SKILL.md` files. Keep the bundle together because the publishers import sibling modules.

## Document layout

```text
<primary business checkout>/.vibe-kb/
├── vibe-kb-config.json
├── system-wide/
│   └── .docs/
│       ├── PRODUCT_CONTRACT.md
│       ├── GLOSSARY.md
│       └── ARCHITECTURE.md
├── infra/                                 # when deployed environments exist
│   └── .docs/                             # includes the same three canonical pages
│       ├── dev_deployment.md
│       └── prod_deployment.md
└── orders/                                # one module per bounded context
    ├── .docs/
    │   ├── PRODUCT_CONTRACT.md
    │   ├── GLOSSARY.md
    │   └── ARCHITECTURE.md
    └── .spec/ORD-42-partial-cancellation/
        ├── PRODUCT_CONTRACT.md             # project draft
        ├── design.md
        ├── adr/0001-use-order-lines.md
        └── archived/adr/0001-use-order-lines.md  # destination once absorbed
```

Use one project directory per ticket or short project slug. Keep PRDs, prototypes, ADRs, experiments and validation artifacts there. Read the published canonical pages before deciding product behavior, architecture, or deployment. The publisher rejects ADRs under `.docs/`. Fold accepted decisions into `ARCHITECTURE.md` and move the source ADR to the project archive.

## Run the workflow

1. **Connect the repositories.** Create a separate private GitHub knowledge repository initialized on `main`. Run `gh auth status --hostname github.com` with an account that can read the business repository and push to the knowledge repository. From the business repository, run the following or ask the agent to use `vibe-init`.

   ```bash
   bundle="$HOME/src/coding-agent-knowledge-base-skills"
   python3 -B "$bundle/skills/vibe-init/vibe_local.py" --checkout "$PWD"
   ```

   Edit `.vibe-kb/vibe-kb-config.json` in the primary checkout. Preserve existing fields except for these values, replacing the examples with your project and repository. Use `vibe-module` to register `system-wide` and the owning context and create their directories. Keep credentials in the GitHub CLI credential store.

   ```json
   {
     "project": "billing-api",
     "knowledge": {
       "repository": "your-org/engineering-knowledge",
       "access": "github-cli",
       "publish_branch": "main"
     }
   }
   ```

2. **Design and publish a draft.** Work on a committed, named business development branch pushed to the same GitHub repository. Ask the agent to use `vibe-read` for existing published knowledge, `vibe-grill` for design, and `define-product-contract` for acceptance. Save a draft such as `orders/.spec/ORD-42-partial-cancellation/design.md` under `.vibe-kb`. Run `vibe-archive` or publish the explicit file as follows:

   ```bash
   python3 -B "$bundle/skills/vibe-archive/vibe_publish.py" --checkout "$PWD" \
     --file orders/.spec/ORD-42-partial-cancellation/design.md
   ```

   Open the file link from the receipt and check that it points to the mapped knowledge development branch's commit.

3. **Merge and reconcile.** Merge the business PR into its default branch through GitHub. Ask the agent to run `archive-after-merge` for that PR. It checks the actual merge commit, integrates accepted changes into the canonical documents, and moves absorbed project artifacts under `archived/`. For manual publication, run the command below from a checkout at the exact business merge SHA. The publisher reads files from the primary checkout, even when invoked from a detached worktree. Replace `42` with the actual PR number and select every affected file.

   ```bash
   python3 -B "$bundle/skills/vibe-publish-main/vibe_publish_main.py" \
     --checkout "$PWD" --merged-pr 42 \
     --file orders/.docs/PRODUCT_CONTRACT.md \
        --archive-from orders/.spec/ORD-42-partial-cancellation/design.md
   ```

   Review the preview and repeat the exact command with `--approve <approval_token>`. Verify the resulting knowledge `main` SHA, the archived file and the Wiki link from the receipt. Archived spec files stay local by default. A whole-file move removes the old path from knowledge `main` if present. A partial move publishes the active remainder. To publish an archived copy on request, add `--include-archived` and explicitly select it with `--file` in both preview and approval.

Use [vibe-merge-draft](skills/vibe-merge-draft/SKILL.md) to import published pages into local drafts with a reviewed diff. Use [vibe-publish-main](skills/vibe-publish-main/SKILL.md) for an explicitly approved direct publication, or [vibe-update-wiki](skills/vibe-update-wiki/SKILL.md) for an index-only refresh. The [optional Actions example](examples/github-actions/vibe-release.yml) promotes a staged knowledge branch. If it contains archived spec changes, use `archive-after-merge` to reconcile and publish the allowed paths. If it is enabled, wait for it before reconciling the final documents.

[MIT License](LICENSE)
