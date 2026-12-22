# Product contract and acceptance matrix

Separate product rules from implementation constraints. A constraint imposed by current technology is a fact to assess, not automatically a requirement.

## PRODUCT_CONTRACT.md template

## Shared artifact fields (v1)

| Field | Value |
|---|---|
| scope | Repos, modules, entry points, environment and artifact revision |
| facts and evidence | Fact IDs -> exact code/test/trace/document sources; mark inference separately |
| assumptions | Unverified claims, consequence if false, validation owner |
| decisions | Decision, authority, date, exact approved revision; pending if not confirmed |
| invariants | Stable system properties or explicitly not yet established |
| non-goals | Excluded behaviors and work |
| acceptance criteria | Observable outcomes and required evidence |
| validation evidence | Commands/results/raw artifact paths, runtime identity; not run where absent |
| open questions | Materiality, owner, and blocking phase |
| readiness | Verdict + reasons + applicable phase/revision |
| owner / next action | Accountable person/agent and concrete next step |

Use explicit `unknown`, `pending`, or `not applicable` with a reason. Never fill missing facts with product assumptions. References must be durable paths/artifact IDs, not chat messages.

## Scope authorization map

Before turning repository reachability into an implementation closure matrix, classify each behavioral delta:

| Delta | Source language / evidence | Authorization | Reason and consequence if omitted | Confirming authority |
|---|---|---|---|---|
| | | explicit / required consistency / pending adjacent choice / out of scope | | |

- `explicit`: directly requested behavior.
- `required consistency`: the smallest additional change without which the explicit outcome remains reachable through the same user job or becomes observably contradictory.
- `pending adjacent choice`: a plausible cleanup or interpretation that changes another independently usable action, interface, automation, notification, or historical behavior. Ask once or defer it; do not turn it into an engineering default.
- `out of scope`: discovered impact that must be preserved or separately owned.

Words such as “related,” “associated,” “as needed,” or “can adjust” grant room to maintain the approved outcome; they do not by themselves require deleting every reachable capability. Likewise, renaming or moving a surface does not automatically retire its API, tool, background job, notification, storage, or history. Impact analysis must find those surfaces, but only an explicit outcome or a true required-consistency link authorizes changing them.

## User and observable contract

- User / entry point / job:
- Inputs and preconditions:
- Outputs, delivery channel and user-visible result:
- Evidence/provenance requirements and how unavailable evidence is labelled:
- Minimum latency / cost / stability / data-quality requirements (measurement and window; pending if undecided):

## Hard / soft constraint table

| Constraint | Hard or soft | Reason | Missing/violated consequence | Confirming authority |
|---|---|---|---|---|
| | | | | |

Hard constraints gate safety or promised deliverables. Soft criteria guide research quality, qualification or ranking. Never silently weaken a hard constraint or make every soft missing datum a task failure.

## Terminal outcome definitions

| Outcome | Definition to specialize for this product | Visible result / action boundary |
|---|---|---|
| success | All required deliverables and hard constraints met | Deliver under declared action authorization |
| partial success | Useful subset delivered with explicit omissions | Label coverage and uncertainty |
| near miss | Useful adjacent candidate/result misses a soft preference | Explain mismatch; do not claim exact success |
| incomplete | Required obligation remains, e.g. inaccessible dependency | Name what remains and next action |
| hard failure | Safety/integrity/authorization or non-negotiable contract violated | Block affected delivery/action; explain safely |

These outcomes are definitions to confirm, not permission to downgrade a user's exact requirement. Distinguish task-level and per-result outcomes.

## Scenario / acceptance matrix

| ID | Query/use case / input conditions | Required observable result | Hard/soft constraints | Outcome | Evidence needed | Acceptance owner |
|---|---|---|---|---|---|---|
| | | | | | | |

Include normal, missing/partial data, ambiguous identity, unavailable provider and unauthorized external-action cases when relevant. Example: a market research brief may present a launch date as `could not verify`, but may not bind the brief to a guessed recipient.

## External action boundary

For email/CRM/publication or other irreversible effects, specify actor, action, target/identity, payload, environment, consent/approval scope, time/freshness and revocation conditions. Research or draft permission does not imply sending. Identify required independent safety evidence and acceptance authority; do not prescribe tool sequence here.

## Demo scope and non-goals

| Dimension | Demo contract | Production/commercial contract | Evidence still missing |
|---|---|---|---|
| Coverage/data/accounts | | | |
| Reliability/latency/cost | | | |
| Safety/operations/support | | | |

## Unresolved product decisions and readiness

| Decision | Options / consequences | Human authority | Confirmation source / exact revision | Blocks |
|---|---|---|---|---|
| | | | | |

End with `PRODUCT CONTRACT READY` or `PRODUCT DECISION REQUIRED`. Record scoped accepted risk explicitly; CI or implementation feasibility is not product acceptance.
