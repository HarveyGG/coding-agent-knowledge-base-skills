---
name: define-product-contract
description: Turn an ambiguous workflow, feature request, or demo goal into observable user outcomes and acceptance criteria, including partial outcomes and action permissions. Use when product meaning or trade-offs are unresolved; not internal architecture design, implementation, or ordinary code review.
---

# Define Product Contract

Define what users must receive, without prescribing internal tool order. Announce use of this skill. Consume a current-state dossier or establish the smallest equivalent factual baseline; Investigate missing material current-state facts before deciding.

Read [references/product-contract.md](references/product-contract.md) and persist `PRODUCT_CONTRACT.md` with scenarios and the shared artifact fields. For selection systems, define membership, admission, retention, coverage and validation effects. For stochastic acceptance, specify sampling, variance, causal comparison and the affected release gate.

1. Specify user, entry point, job, inputs, visible outputs, hard constraints, soft research criteria and evidence/provenance requirements.
2. Define success, partial success, near miss, incomplete and hard failure. Soft missing evidence can be labelled `unverified` or `could not verify`; unsafe identity/source binding or unauthorized action must block the affected result/action.
3. Classify every acceptance measure as a deterministic contract or stochastic quality metric. For stochastic metrics define population/data, sampling and variance rule, threshold, and whether the gate blocks merge, enablement or deployment. A historical baseline alone never establishes candidate causation.
4. Bound demo scope separately from commercial/production expectations, non-goals, latency, cost, stability and data quality minima. Define exactly what authorizes an external action.
5. Expose meaningful product choices with options and consequences. Record existing human authorization with its source and exact scope; do not ask again for already confirmed choices. Agents may resolve routine drafting, never invent consequential product priorities or risk acceptance.
6. For terse rename, move, consolidation, cleanup, or removal requests, apply the scope-authorization test in the reference: classify each inferred delta as explicit, required consistency, pending adjacent choice, or out of scope. A consequence is required only when omitting it would leave the explicitly removed or moved behavior reachable or make the named user journey contradictory. If a plausible interpretation would also retire or alter an independently usable action, interface, automation, notification, or historical behavior, ask one consolidated product question or defer that slice. Continue a reversible common core only when it is choice-neutral.

## Readiness gate

Emit `PRODUCT DECISION REQUIRED` when a material product trade-off or behavioral reach lacks human confirmation; persist the concrete decision, alternatives, owner and blocked downstream phases. Continue only independent factual work and any explicitly choice-neutral common slice. Use `PRODUCT CONTRACT READY` when acceptance scenarios are observable, scope authorization and safety/outcome semantics are explicit, and required human decisions are confirmed for the current revision.

Do not modify code, restrict requirements to today's implementation, equate an internal receipt with user success, or dictate the next tool. Standalone output must be sufficient for design without chat history.

## Vibe knowledge inputs

Before framing outcomes, resolve the module and project through vibe-module. Read its canonical PRODUCT_CONTRACT.md and GLOSSARY.md and the applicable system-wide/architecture constraints before deciding. Persist the shared draft at the resolved project PRODUCT_CONTRACT.md; reuse that file when invoked by vibe-grill. Follow [decision-time reads](../vibe-module/references/knowledge-layout.md#read-before-deciding).
