# Classify archive findings

Use the [Vibe knowledge layout](../../vibe-module/references/knowledge-layout.md). Resolve owning context and project, compare existing canonical pages and pinned published knowledge, and record material discrepancies before writing.

| Content | Path within the owning module |
|---|---|
| Confirmed product boundaries, promises and rules | .docs/PRODUCT_CONTRACT.md |
| Confirmed business language | .docs/GLOSSARY.md |
| Confirmed architecture, model, constraints and invariants | .docs/ARCHITECTURE.md |
| Deployed environment topology and safe configuration | infra module .docs/<environment>_deployment.md |
| PRD, prototype, design drafts, ADRs, evidence, verification/benchmark scripts and outputs | .spec/<project>/ |
| Project material already incorporated after merge | .spec/<project>/archived/ (local unless explicitly selected with --include-archived) |
| Reusable lessons or durable helper scripts | .lessons/ or .scripts/ |

Rewrite affected canonical sections in present-state language. Preserve confirmed unrelated facts. Leave unapproved drafts, unresolved decisions, raw data, large logs and secrets out of shared publication. Local project files may exceed publication eligibility; summarize safely and keep such originals local.

The publisher rejects ADRs under .docs based on ADR directory names, ADR names or titles, and the numbered ADR filename format (for example 0001-event-sourcing.md). Publish project ADRs from .spec/<project>/adr/ or .spec/<project>/archived/adr/.
