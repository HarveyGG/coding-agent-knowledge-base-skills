---
name: vibe-grill
description: Use when the user requests a plan interview or several dependent design decisions remain unresolved. Stress-test them in rounds and draft Vibe project knowledge when applicable.
---

# Vibe Grill

For a standalone idea, run the interview in conversation. For Vibe project design, resolve the module and project via vibe-module and apply its decision-time reads before the first round. Use published product promises, vocabulary and architecture to constrain recommendations. Look up code and runtime facts where they settle a question; surface contradictions and probe concrete edge cases. Do not ask the user for discoverable facts.

Build a design tree of dependencies. In each round number all questions with settled prerequisites and give a recommended answer for each. Phrase questions so yes accepts the recommendation where natural. Wait for responses, record settled decisions, and recalculate the next round. Investigate independent factual gaps without blocking unrelated questions. Confirm shared understanding before implementation or other external effects.

For product semantics, user outcomes, acceptance or authorization, invoke [define-product-contract](../define-product-contract/SKILL.md). Both skills use the same project .spec/<project>/PRODUCT_CONTRACT.md. Let that skill own the readiness verdict; continue independent questions while choices remain unresolved.

Keep confirmed design outputs in the resolved project directory. Draft PRODUCT_CONTRACT.md, GLOSSARY.md and ARCHITECTURE.md as applicable using the corresponding canonical .docs pages as the baseline. Record pending choices separately. Use precise domain terms with short definitions and avoided synonyms; test relationships against concrete scenarios and code. Record consequential architectural trade-offs only when the decision is hard to reverse, its reason is non-obvious and meaningful alternatives existed. Use the [ADR format](references/ADR-FORMAT.md) in .spec/<project>/adr/. Use the [glossary format](references/GLOSSARY-FORMAT.md) for project glossary drafts. Use vibe-archive when explicitly saving and publishing knowledge; use archive-after-merge for the approved merged state.
