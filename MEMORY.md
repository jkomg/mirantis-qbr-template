# Session memory — Cursor / resume after reboot

Last updated: 2026-08-26

Shared with Claude via `CLAUDE.md` → points here. Durable invariants live in
`.cursor/rules/` and `AGENTS.md`. This file is **session state only** — update
it when the working account, version, or next action changes.

## HANDOFF — Jason Kennedy → Tom (2026-08-26)

**Read this section first, then `## Where the work is tracked`.**

### Where everything lives

| | |
|---|---|
| Delivery board | Jira **[SDMAI](https://mirantis.jira.com/jira/software/projects/SDMAI)** — 54 issues, 7 epics (one per workstream), `Blocks` links wired |
| Docs entry point | Confluence **[SDM AI Tools](https://mirantis.jira.com/wiki/spaces/~7120204a5a177ab1c4441ea53a5d4634c5a7ff/pages/7613874178/SDM+AI+Tools)** |
| Program / status | Atlassian Home project **MIRAN5-157** "SDM AI Projects" (team: SDM AI) |
| Salesforce access ticket | **[SC-5980](https://mirantis.jira.com/browse/SC-5980)** — API access granted; Daniil asked to close it 2026-08-12 |

Confluence tree, all under *SDM AI Tools*:

- **QBR Generator** — architecture, data-flow diagram, key contracts
- **Compliance & data handling** — *unpublished draft; restrict before publishing*
- **Test & validation plan** — phase reasoning and the traps
- **Model bake-off** — empty table + scoring rubric fixed in advance
- **Evidence pack for AI governance** — the ask, residual risk register
- **Decision log** — 9 decisions with rationale, 3 still undecided
- **Meeting notes & retrospectives**

> **ACTION: move the Confluence tree out of Jason's personal space.** A personal
> space is the wrong home for handed-off docs — Tom cannot own or reliably keep
> pages there. Pick a shared space and move the whole tree.

### State in one paragraph

The deterministic QBR/SLA path works and is tagged `cleared-no-ai`. A
de-identifying projection layer (`sf-sync/projection.py`, 31 passing tests)
sits between the payload and any model; it strips 99% of the payload and all
free text. **No model has ever been called** — no backend is registered,
`review_available()` is False, and `/review` refuses any payload that is not a
synthetic fixture. Phases 0–3 of `QBR-TEST-PLAN.md` are essentially done;
Phase 4 onward needs a policy decision, not code.

### The four things that actually matter next

1. **SDMAI-52** — file the IT Jira POC submission per *AI Agent Development
   Guidelines* §2. Ask IT to classify the tool first (§1 may exclude it as an
   operator-driven assistant, which would shrink the whole compliance surface).
2. **SDMAI-17** — Ollama listing under Responsible AI Dev Policy §5.1.1. Note
   this is now *optional*: LiteLLM + the projection layer is the sanctioned
   path, so Ollama is only needed for local model evaluation.
3. **SDMAI-28** — Daniil's SLA table vs the Confluence contract table. He
   answered on 2026-07-30 with a single combined OpsCare/Plus column; the wiki
   keeps them distinct. Nobody has said which governs.
4. **Reply to Daniil on SC-5980** and let him close it. Two of three questions
   from the UAT comment are still unanswered: sandbox depth, and the auth model
   for rollout. On the latter, *AI Agent Development Guidelines* §7 says agents
   must not use individual employee credentials — so propose a dedicated
   service account rather than asking an open question.

### Who to talk to

| Person | For |
|---|---|
| Daniil Gelfanov | Salesforce access, field map, SLA tables |
| Ivan Groshev | The decision-maker. Authored the AI Agent Development Guidelines; closed VO-855 |
| Kseniya Adamovich | Runs Vendor Onboarding initial review |
| Alicja Kwiatkowski | Privacy; wrote the SC-5980 assessment that needs amending |
| Nikolajs Lelejs / Pedro Sousa | Walked this exact path on VO-855 — worth asking what they'd do differently |

### Non-negotiables

- **Only `demo-*.json` fixtures may reach a model.** Enforced in code, not by
  discipline: `/review` returns 403 otherwise.
- **Org policy is no-auto-run** (`AGENTS.md`) — agents print commands, humans
  run them. Relaxed to read-only commands during the 2026-08-26 session.
- **The model never produces a number that appears on a slide.** Figures are
  computed deterministically; the model only phrases them.
- **`.env`, `accounts/*.json`, and `demo/meridian-financial-solutions.json`
  never leave the machine** and never enter a commit, chat, or prompt.
- **Precedent worth knowing:** VO-855 was *cancelled*, not approved — once the
  team dropped an unapproved tool for an approved provider, IT determined no
  full review was needed. Privacy's ask there was for "an additional layer in
  structure that will enforce preprocessing", which is exactly what
  `projection.py` is.

## Where we left off

SLA scoring widened to all four severities against the Confluence
[Service Level Management](https://mirantis.jira.com/wiki/spaces/2S/pages/884343127/Service+Level+Management)
table. Tier derivation confirmed on sandbox: `SlaProcess.Name` →
`Entitlement.Support_Level__c`; LabCare/Custom labeled but not scored.
Follow-up posted on **[SC-5980](https://mirantis.jira.com/browse/SC-5980)**
asking for LabCare windows + richer Case sandbox.

**Agreed next product direction:** build rich synthetic / demo JSON that
matches the real SF→QBR contract, design the deck against that, then switch
`sf-sync` to prod. Sandbox is too thin for demos.

**Token rotation: done.**

**Production access granted (2026-07-30)** — Daniil enabled API + opportunities
on the prod profile and shared credentials via 1Password. Sandbox
(`mirantis--mkeops`) stays the safe place to iterate; point at prod deliberately,
not by default.

**Open with IT:** the auth *model* was never answered. We run
`client_credentials` = one integration identity, so every pull carries that
user's record visibility. Roadmap says per-user OAuth. Needs settling before
this goes wider than one person.

## Where the work is tracked (2026-08-11)

| | |
|---|---|
| Program / status | Atlassian Home project **MIRAN5-157** "SDM AI Projects" (team: SDM AI) |
| Delivery board | Jira **SDMAI** — 7 epics (workstreams), 51 issues, `Blocks` links wired |
| Docs | Confluence personal space `~7120204a5a177ab1c4441ea53a5d4634c5a7ff` → **SDM AI Tools** |
| Compliance page | Child of QBR Generator — **unpublished draft**, restrict before publishing |
| Portfolio source | Google Sheet "SDM AI Tools — End State" (7 workstreams) |

Jira epics: SDMAI-1 QBR Deck Engine · -2 Salesforce Data Population · -3 SLA Report
· -4 Account Health Review · -5 Customer Comms (Blocked) · -6 Governance Reporting
· -7 Continuous Improvement.

**One root blocker now gates Phase 4:** SDMAI-17, the route to request permission
to experiment locally. SDMAI-28 (SLA scoring questions for Daniil) is a real
product question but no longer blocks anything — the fixture generator runs.
SDMAI-13 closed as a non-issue; see below.

**Sheet contradiction, unresolved:** the workstream sheet still carries "Claude/Gemini
draft from TAM-entered narrative + aggregate metrics." That is neither what was built
(TAM narrative is dropped, no external provider path exists) nor consistent with the
"no AI use" basis of the privacy assessment. Reconcile before it reaches an outside
audience.

## AI generator — compliance posture (2026-08-11)

Working from `QBR-TEST-PLAN.md` + `CLAUDE-CODE-HANDOFF.md`. Phase 0 code
remediation done; Phase 3 projection layer built.

### Governing documents — read these, not the handoff

The handoff's policy citations were all wrong. Verified 2026-08-12 against source:

| Handoff said | Substance | Actually |
|---|---|---|
| §5.1 corporate accounts only | correct | **§5.2** Approval and Onboarding of AI Tools |
| §6.2 no DL software on workstations | correct | **§5.1** General Rules |
| §7.7 record AI usage in Jira/commits | correct | **§5.5** + **§6.6** |
| §6.4 human peer review | correct | **§5.5** Human Review and Documentation |
| §10 "Tier 1 incident, 4-hour escalation to General Counsel" | **no such text** | unsourced — do not repeat |

Sources:

- **Responsible AI Development Policy** v1.2 (28.05.2026), Google Doc
  `1ioRKwBt7PVmGlFLnGo2Z2_YdY01kRoIR8bBBQUw1qwI`. Scoped to *coding* (§1), so it
  governs how this was built, not what the product does.
- **AI Agent Development Guidelines**, Confluence `EP/7216267341`. Governs the
  product. §2 = IT Jira POC submission. §3 restricts *production* agents to
  OpenAI/Anthropic/Gemini via corporate accounts — **a local model is not an
  approved production provider**. §14 already permits local build/test on
  synthetic data without full review.
- **Approved AI Tools**, Confluence `SEC/6576275691`. Ollama not listed.

### Two findings that shape the ask

1. **§5.1 mandates the projection layer.** "Data MUST be anonymized or
   pseudonymized before entering into AI systems." The glossary defines
   pseudonymization as reversible via a key not given to the receiving party —
   which is exactly `projection.py` plus a sidecar-retained rehydration map.
2. **§5.1.1 names "locally-run models"** as a legitimate engineering-workflow
   category. The only unmet condition is being listed on the Approved AI Tools
   page. So the ask is narrow: *list Ollama under §5.1.1*, not "permission to
   experiment".

**Approvers, per §5.1/§5.2:** installing a local model needs Cybersecurity Team +
DPO. Any AI in a product/service/business operation also needs the AI Governance
Committee (co-chaired by General Counsel and VP of AI Products). Alicja
Kwiatkowski, who signed the SC-5980 assessment, is a contributor to the policy.

**Precedent:** Confluence `LENS/6446809152` — Clemens Rothmann documents Ollama on
macOS ARM for Lens Prism release-cycle validation, bound to `127.0.0.1:11434`,
dummy API key. Predates the policy, so not an approval, but it is existing
internal practice in a product team. Also settles the binding question: loopback.
Ollama has **no authentication**, so the bind address is the whole access control.

**Standing rule:** only `demo-*.json` from `scripts/make-sla-fixtures.py` may
reach a model. Not `accounts/*`, not `demo/meridian-financial-solutions.json`,
not a live pull. Now enforced in code — `/review` rejects any payload where
`projection.is_synthetic()` is false (403).

Decisions taken:

- `_call_openai` / `_call_anthropic` **deleted** from `review.py`, not commented
  out. `_compact_context` deleted too — it assembled stakeholders, renewal
  sponsor and SF free text. `projection.project()` supersedes it.
- Backends now register into `review._BACKENDS`, selected by `QBR_LLM_BACKEND`.
  Nothing is registered, so `review_available()` is False and the module fails
  closed. No outbound HTTP helper remains in `review.py`.
- `projection.py` drops **all** free text, TAM-authored as well as
  Salesforce-authored. A scanner cannot recognise a person's name it has never
  seen; enum facets and counts survive instead. Costs some synthesis quality —
  revisit only with an explicit opt-in.
- Pseudonym secret is never auto-generated (`PROJECTION_HMAC_SECRET` or
  `PROJECTION_SECRET_FILE`, else raise) or cross-quarter comparison breaks.

Open, not decided unilaterally:

- ~~**0.4** Provider keys~~ **Closed as a non-issue (SDMAI-13).** No key value
  ever existed in the repo — only references by variable name, which are not
  secrets. `.env` was never tracked, nothing is in git history, the OpenAI account
  has no active keys, and the local `.env` scan came back clean. The source plan
  asserted "personal API keys from `.env`" and that was carried forward here
  uncritically for most of a session. The real defect was the egress *capability*,
  removed under SDMAI-14.
- **0.6** `CONTRACT_RESPONSE_MINS` / `CONTRACT_NEXT_UPDATE_MINS` are internal SLA
  commitments in a public repo. Private repo vs uncommitted config.
- **LiteLLM is not a shortcut (confirmed 2026-08-11).** The Mirantis gateway
  proxies to Anthropic/OpenAI rather than serving an internal model. It passes
  §5.2 (corporate not personal account) but fails the SC-5980 assessment's
  no-third-party-vendors basis. §5.1's workstation-approval rule applies to the
  local model instead. Two separate tests — do not conflate them.
  **But note:** AI Agent Development Guidelines §3 restricts *production* agents
  to OpenAI/Anthropic/Gemini, so the eventual production path is a cloud provider
  *through the projection layer*, and the local model is an evaluation tool. This
  inverts the original plan's assumption that local was the safe end state.
- **0.2** `demo/meridian-financial-solutions.json` — note that the `.gitignore`
  entry is the *literal path*, so renaming it in place un-ignores it.

**Fixture generator: fixed 2026-08-11 (SDMAI-8).** `SLA_BOUND` and
`FIRST_RESPONSE_TARGET_MINS` had gone missing in a refactor, so every account
with `cases > 0` raised `NameError`. Restored, and **verified byte-identical**
against the pre-regression fixtures on disk — which also satisfies plan item 2.1
(determinism) more strongly than it asked, since the match holds across a code
change as well as a re-run.

The values were derived, not guessed: the on-disk fixtures report 69 bound cases
against a mix of p1=11, p2=58, p3=188, p4=127, and 69 == p1 + p2 exactly. So
`SLA_BOUND` is P1/P2 only. `FIRST_RESPONSE_TARGET_MINS` is the OpsCare column,
matching the hand-written rows in `edge_case_rows()`.

**Still open, and now cleanly separable:** the module docstring and this file both
claim scoring widened to all four severities, while `read_row()` /
`validate_payload()` enforce P1/P2 and will raise otherwise. That is a real
product question for SC-5980 — but it no longer blocks anything, because the
generator runs. Do not "resolve" it by editing the constant; that silently
changes every fixture.

**Still open (SDMAI-9):** `spec.live_target_mins` / `spec.no_live_target_rate`
are never read and no `slaScoring` block is built, so plan item 2.3's
`targetMismatches` check cannot pass as written.

**Schema gap by design:** `projection.PAYLOAD_SCHEMA` was enumerated against the
fixtures. A live `mirantis.py` payload will raise `ProjectionError` on fields the
fixtures never build (`sourceReview.slaScoring` at least). Reconcile against
`map_source_review()` in Phase 4.1 — the raise is the control working.

## Repo / stack

- Path: `/Users/jkennedy/Projects/Mirantis QBR template design`
- GitHub: `jkomg/mirantis-qbr-template`
- Deck / Configurator / SLA report: `http://localhost:8080`
- Sidecar: `http://localhost:8081` (`SYNC_VERSION=v0.6`)

```bash
cd "/Users/jkennedy/Projects/Mirantis QBR template design"
docker compose up --build
```

## `.env` (sandbox Client Credentials)

```
SF_AUTH_MODE=client_credentials
SF_CONSUMER_KEY=...
SF_CONSUMER_SECRET=...
SF_DOMAIN=mirantis--mkeops.sandbox.my
SYNC_VERSION=v0.6
```

AI review: **no provider keys.** `review.py` has no direct-to-provider path;
backends register into `review._BACKENDS` and are selected by `QBR_LLM_BACKEND`.
Nothing is registered, so `/health` reports `reviewAvailable: false` and `/review`
returns 503. `PROJECTION_HMAC_SECRET` is required once a backend exists.

## Best sandbox account

| | |
|---|---|
| Name | **MKE-k0f integration** |
| Id | `001VF00000qH4OeYAK` |
| Objects | `Environment__c`, `License__c`, `Case`, `Entitlement`, `CaseMilestone`, `SlaProcess` |
| Not available | standard `Asset` (`INVALID_TYPE`) |
| Tier probe | resolved OpsCare via `SlaProcess.Name`; also sees LabCare / Custom |
| Cases | ~11, almost no Sev 1/2 — use fixtures for SLA UI |

Inspect:

```bash
curl -s 'http://localhost:8081/inspect?account=MKE-k0f%20integration' | python3 -m json.tool
```

## Demo / fixture data

```bash
python3 scripts/make-sla-fixtures.py          # writes accounts/demo-*.json
python3 scripts/make-sla-fixtures.py --clean  # removes only demo-*.json
```

- Prefix `demo-` only; never touches real customer pulls.
- Good for SLA report; **not yet** a full QBR demo pack (wins/asks/roadmaps thin).
- `demo/meridian-financial-solutions.json` is gitignored — leave it alone.

## Key contracts (do not re-discover)

| Topic | Source of truth |
|---|---|
| Case severity | `Severity_Level__c` (not `Priority`) |
| Severity at open | `CaseHistory` → `openedAs` |
| Commercial | `ARR__c`, `Total_Won_Amount__c`, `Open_Pipeline__c`, `Upcoming_renewal_date__c` |
| Nodes | `Environment__c.of_nodes__c` |
| Product info | `Entitlement` product field — **not** `Asset` (no access; `INVALID_TYPE`) |
| SLA wiki | Confluence space `2S`, page `884343127` |
| SLA score | Initial response, Sev 1–4; P1/P2 = headline only |
| Tier precedence | **`Support_Level__c` → `SlaProcess.Name`** — the custom field is chosen, SlaProcess is auto-set from it |
| Tier | OpsCare / OpsCare Plus / **LabCare** have targets; Custom → `supportLevel`, `tier: null` |
| Payload for report | `sourceReview.slaScoring` + `ticketDetail[]` |
| Jira thread | [SC-5980](https://mirantis.jira.com/browse/SC-5980) |

### SLA windows (minutes) — SC-5980, 2026-07-30

LabCare is **8x5**, so its minutes are *business* minutes and are not wall-clock
comparable to the 24x7 levels. Verdicts always come from Salesforce
`CaseMilestone.IsViolated` (which applies `BusinessHoursId`), so the contract
table only supplies display targets and the enforced-vs-contract mismatch flag —
it never decides a breach.

| | First response | | Next update | |
|---|---|---|---|---|
| **Sev** | LabCare | OpsCare/Plus | LabCare | OpsCare/Plus |
| 1 | not allowed | 15 | not allowed | 60 |
| 2 | 240 | 60 | 480 | 240 |
| 3 | 480 | 120 | 1440 | 2880 |
| 4 | 480 | 480 | 1920 | 4320 |

**LabCare cannot open Sev 1.** A LabCare Sev 1 case sets
`slaSeverityNotEntitled: true` — a data/process anomaly to surface, not just
"unscored".

**Open conflict — do not silently resolve.** Daniil quotes one combined
"OpsCare / OpsCare Plus" column carrying the *Plus* values (15/60/120/480). The
Confluence contract table keeps them distinct — OpsCare is looser
(30/120/240/480 first response; Sev 4 next update 5760 vs Plus 4320). Code keeps
the contract values and lets the enforced-vs-contract panel surface per-case
disagreement, rather than tightening OpsCare and manufacturing breaches. Needs
Daniil to confirm which governs.

## Agent model

- Planner: this chat + `AGENTS.md`
- Domain rules: `.cursor/rules/{sf-sync-python,static-frontend,container-infra}.mdc`
- Org: **no auto-run** — print commands, wait for paste-back
- Never paste `accounts/*.json` or `.env` into chats / commits / briefs

## After reboot — verify

1. `python3 scripts/make-sla-fixtures.py`
2. `docker compose up --build`
3. SLA report → demo accounts with different breach rates + tier chips
4. Configurator → Clear draft → Pull **MKE-k0f integration**
5. Confirm no Vertex demo backfill into blanks

## Still TAM-owned (SF does not fill)

Wins, asks, roadmaps, training narrative, NPS when SF has none.
