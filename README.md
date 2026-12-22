# Vibe Knowledge Base Skills

Turn what your AI agent learns during development into shared, versioned project knowledge. Keep drafts in the business checkout, publish reviewed updates to a private GitHub repository, and browse them through a Wiki generated from the same commit.

Use the portable [Agent Skills](https://agentskills.io/) with Codex, Grok Build, Claude Code, or any agent that can read `SKILL.md` and run the required tools.

[Install the skills](#install-the-skills) · [Connect your private repository](#connect-a-business-project-to-a-private-knowledge-repository) · [Set up PR automation](#publish-automatically-when-a-business-pr-is-merged)

## How it works

![Workflow from a local draft through a knowledge development branch to published documents and Wiki on main](docs/knowledge-flow.png)

Use `vibe-read` to read published knowledge at a pinned commit. Use `vibe-merge-draft` to bring it into your workspace after reviewing the changes. For an update that needs to go out before a business PR merges, `vibe-publish-main` previews and publishes the selected documents and Wiki index together.

## Install the skills

Use Git and Python 3.10 or newer. For remote operations, sign in to [GitHub CLI](https://cli.github.com/) with an account that has access to your business and private knowledge repositories. Use macOS, Linux, or WSL for the draft merge helper, which relies on POSIX file locking.

Run this once in Bash to link all skills from one checkout. The default destinations are `~/.agents/skills` for Codex and Grok Build and `~/.claude/skills` for Claude Code. Edit `skill_roots` for the agents you use. The installer can be rerun. It stops if it finds an existing skill with the same name from a different install. Keep the skill directories together because the publish and merge helpers import code from sibling skills. [Codex skill locations](https://developers.openai.com/codex/skills) · [Grok Build skill locations](https://docs.grok.com/build/agents-window/skills) · [Claude Code skill locations](https://code.claude.com/docs/en/skills#choose-where-skills-load)

<details>
<summary>Copy the one-time installation script</summary>

```bash
set -euo pipefail
bundle="$HOME/src/coding-agent-knowledge-base-skills"
bundle_url=https://github.com/HarveyGG/coding-agent-knowledge-base-skills.git
skill_roots=("$HOME/.agents/skills" "$HOME/.claude/skills")
mkdir -p "$(dirname "$bundle")" "${skill_roots[@]}"
if [ ! -e "$bundle" ]; then
  git clone "$bundle_url" "$bundle"
elif [ "$(git -C "$bundle" remote get-url origin)" != "$bundle_url" ]; then
  printf 'Bundle path already points to another repository: %s\n' "$bundle" >&2
  exit 1
fi

skills=(vibe-init vibe-module vibe-read vibe-merge-draft vibe-archive vibe-publish-main vibe-update-wiki vibe-grill define-product-contract archive-after-merge)
for name in "${skills[@]}"; do
  test -f "$bundle/skills/$name/SKILL.md"
  for root in "${skill_roots[@]}"; do
    target="$root/$name"
    if [ -e "$target" ] || [ -L "$target" ]; then
      if [ ! -L "$target" ] || [ "$(readlink "$target")" != "$bundle/skills/$name" ]; then
        printf 'Skill destination already exists: %s\n' "$target" >&2
        exit 1
      fi
    fi
  done
done
for root in "${skill_roots[@]}"; do
  for name in "${skills[@]}"; do
    if [ ! -L "$root/$name" ]; then
      ln -s "$bundle/skills/$name" "$root/$name"
    fi
  done
done
```

</details>

Open a fresh session from your business project. Try `$vibe-read` in Codex, select `vibe-read` from the Grok Build skill picker, or run `/vibe-read` in Claude Code. If your agent has no built-in skill loader, point it to the relevant `SKILL.md` in the cloned bundle and ask it to follow that workflow.

To update the bundle, run `git -C "$HOME/src/coding-agent-knowledge-base-skills" pull --ff-only` and start a fresh session. Remote agents need the bundle, the required tools, and authorized access to the private repository in their own runtime.

| Skill | When to use it |
| --- | --- |
| [`vibe-init`](skills/vibe-init/SKILL.md) | Create or validate the local knowledge workspace. |
| [`vibe-module`](skills/vibe-module/SKILL.md) | Register a module and locate its documents and ticket drafts. |
| [`vibe-read`](skills/vibe-read/SKILL.md) | Read published knowledge at a verified commit. |
| [`vibe-merge-draft`](skills/vibe-merge-draft/SKILL.md) | Import selected documents or merge into existing drafts with per-file diffs and remote deletion protection. |
| [`vibe-archive`](skills/vibe-archive/SKILL.md) | Save findings locally and submit the selected files to the mapped knowledge development branch. |
| [`vibe-publish-main`](skills/vibe-publish-main/SKILL.md) | Preview and approve direct publication to knowledge `main`, including an updated Wiki index. |
| [`vibe-update-wiki`](skills/vibe-update-wiki/SKILL.md) | Refresh the Wiki homepage from published documents. An unchanged index reuses the current commit. |
| [`vibe-grill`](skills/vibe-grill/SKILL.md) | Resolve dependent design choices and draft project knowledge. |
| [`define-product-contract`](skills/define-product-contract/SKILL.md) | Establish observable product outcomes and acceptance in the shared project contract. |
| [`archive-after-merge`](skills/archive-after-merge/SKILL.md) | Reconcile verified merged behavior, archive absorbed material and publish the final Wiki. |

## Module knowledge and project drafts

Use bounded contexts to assign module ownership. Keep system-wide knowledge in `system-wide` and deployed environment details in `infra` when applicable. Each module keeps `PRODUCT_CONTRACT.md`, `GLOSSARY.md` and `ARCHITECTURE.md` under `.docs/`. Read the relevant published pages before deciding product behavior, architecture or deployment. Keep design drafts, ADRs, prototypes and experiments under `.spec/<project>/`. Use the ticket and a short slug for new ticket directories.

## Connect a business project to a private knowledge repository

1. Create a separate **private GitHub repository** for knowledge and initialize its default `main` branch, for example with a README. Grant team members the appropriate read or write access.
2. Open a checkout of the business GitHub repository and run `vibe-init`. The Skill creates `.vibe-kb/vibe-kb-config.json` and excludes the workspace using local Git metadata. Linked worktrees share the primary checkout's knowledge workspace.
3. Set the project ID and the knowledge repository in that config. Preserve any existing entries in `skills`. Use a distinct project ID if several projects publish to the same knowledge repository.

```json
{
  "project": "billing-api",
  "version": "2.0.0",
  "skills": {
    "workflow": {},
    "domain": {}
  },
  "knowledge": {
    "repository": "your-org/engineering-knowledge",
    "access": "github-cli",
    "publish_branch": "main"
  }
}
```

4. Run `gh auth status --hostname github.com` to check your local GitHub identity. Use `vibe-module` to register a module, then `vibe-merge-draft` to import selected documents. Approving a first import records the source commit for later three-way merges. Existing drafts with an unknown base require their actual starting commit.

The config stores repository identifiers and access settings. Store authentication material in the GitHub CLI credential store or the automation secret store. Archive from a named business development branch with a commit and an `origin` pointing to the business repository. Use `vibe-read` for published reference material and keep working edits in local `.vibe-kb/` drafts.

## Review draft merges and remote deletions

Use [`vibe-merge-draft`](skills/vibe-merge-draft/SKILL.md) to bring selected published documents into your local workspace. Review the proposed changes before approving. After application, the skill reports each file that was added, modified, or removed, with the actual before-and-after diff. It also identifies local edits that were retained and drafts that stayed unchanged.

A verified remote deletion gets its own notice with the affected path. The existing local draft stays in place by default. The agent may offer a choice to keep or remove it, depending on the host. Choosing removal opens a separate preview. Only explicit approval moves the local original into a private backup. To update other documents while keeping a blocked draft, start a new preview without that path.

## Reconcile knowledge after a business PR merges

Run [`archive-after-merge`](skills/archive-after-merge/SKILL.md) against the verified merge. Fold accepted changes into the canonical documents, move absorbed evidence into the project archive and publish the reconciled snapshot and Wiki together. The optional Actions workflow below can publish a previously staged branch. If it runs, wait for it to finish and reconcile against the resulting knowledge main.

## Publish automatically when a business PR is merged

The example runs on same-repository PRs merged into the business repository's default `main` branch. It locates the archived knowledge by business branch and development round. For a different business base branch, update the PR branch filter, the manual dispatch ref check, and `VIBE_BUSINESS_BASE` together. Keep the private knowledge repository's publication branch on `main`.

### 1. Add the workflow and its helper

From the business checkout root, copy the three files from the same bundle revision. The workflow checks out the trusted workflow revision and runs the committed helper with its copy of the shared Wiki renderer.

```bash
bundle="$HOME/src/coding-agent-knowledge-base-skills"
mkdir -p .github/workflows scripts skills/vibe-publish-main
cp "$bundle/examples/github-actions/vibe-release.yml" .github/workflows/vibe-release.yml
cp "$bundle/examples/github-actions/vibe_release.py" scripts/vibe_release.py
cp "$bundle/skills/vibe-publish-main/wiki_index.py" skills/vibe-publish-main/wiki_index.py
```

Review the [workflow template](examples/github-actions/vibe-release.yml) and [publisher helper](examples/github-actions/vibe_release.py), then bring the files into the business default branch through your team's normal review process. Keep the workflow checkout on `github.workflow_sha` so the job with the deploy key executes code from the trusted workflow revision. [GitHub's guidance for pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target)

### 2. Configure the workflow identity

In the **business repository**, open **Settings → Secrets and variables → Actions** and create these repository variables.

| Variable | Example | Must match |
| --- | --- | --- |
| `VIBE_KNOWLEDGE_REPO` | `your-org/engineering-knowledge` | `knowledge.repository` in the local config |
| `VIBE_PROJECT` | `billing-api` | `project` in the local config |

Create a dedicated SSH key pair for this integration. Add the **public key** as a deploy key in the **private knowledge repository** under **Settings → Deploy keys**, with write access. Store the **private key** as the `VIBE_KNOWLEDGE_SSH_KEY` Actions secret in the **business repository**. The workflow uses the business repository's read-only `GITHUB_TOKEN` to verify the PR and the deploy key to write to the knowledge repository. Knowledge-repository rules must permit that identity to update `main` and create seal tags. [GitHub deploy keys](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys)

### 3. Verify the first release

1. On a business development branch, run `vibe-archive` for one selected document. Record its knowledge branch and archive SHA from the receipt.
2. Open and merge a same-repository PR into business `main` through your normal review process. In the business repository's **Actions** tab, verify the **Vibe knowledge release** run succeeded.
3. Check that the knowledge repository has a `vibe-sealed/<business-repo-id>/<pr-number>` tag pointing to the archived SHA. Open the resulting knowledge `main` commit from the run summary. The selected document and regenerated `README.md` are published together when both change.
4. Open the knowledge repository homepage and follow the new index link. Re-run the same workflow and confirm that the knowledge `main` SHA stays the same when the documents and index are already current.

If the release reports a conflict, the previous published version stays current and the sealed archive remains available for review. Fix the conflict through your normal knowledge review process, then rerun the workflow. A PR closed without merging does not publish knowledge. [GitHub Actions merge triggers](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#running-your-pull_request_target-workflow-when-a-pull-request-merges)

## Refresh the Wiki manually

Run `vibe-update-wiki`, or dispatch **Vibe knowledge release** from the business default branch. The Wiki lives at the root `README.md` of knowledge `main` and links to documents in that version of the repository. A manual refresh commits only a changed README. If the generated text is identical, the run reports the existing SHA.

```bash
business_repo=your-org/billing-api
request_id=$(python3 -c 'from uuid import uuid4; print(f"wiki-{uuid4()}")')
gh workflow run vibe-release.yml --repo "$business_repo" --ref main -f "request_id=$request_id"
gh run list --repo "$business_repo" --workflow vibe-release.yml --event workflow_dispatch \
  --json displayTitle,conclusion,url --jq ".[] | select(.displayTitle == \"Vibe release $request_id\")"
```

## License

This project is available under the [MIT License](LICENSE).
