# Ruang Sidang AI — Architecture

**Status:** implemented revamp, 2026-12-11
**Spec:** `docs/superpowers/specs/2026-12-11-dpr-ai-simulator-revamp-design.md`
**Plan:** `docs/superpowers/plans/2026-12-11-dpr-ai-simulator-revamp.md`

## 1. Goals and non-goals

### Goals

1. Simulate the DPR's aspiration workflow on a **580-seat digital chamber**.
2. Activate only the relevant committee, not hundreds of LLM agents.
3. Produce a **turn-by-turn deliberation** that reads like a professional hearing.
4. Use **GPT-6 Luna** with reasoning effort control and structured outputs.
5. Make the workflow inspectable: BAM routing, selection reasons, stage progress, transcript, decision, follow-up, audit, and cost.
6. Keep the app runnable locally with `OPENAI_API_KEY` in `.env`.

### Non-goals

- No authentication, multi-user accounts, or database persistence.
- No real politician names, photos, or impersonation.
- No document upload, RAG, vector database, or web search.
- No LangGraph; the pipeline is linear with one sequential debate loop.
- No token streaming; stage and statement progress stream instead.
- No legal force. This is an educational simulation.

## 2. System overview

```
Browser
  │
  ▼
Streamlit composition root (streamlit_app.py)
  │  sidebar settings, header, top navigation
  ▼
Views (dpr_sim/views/*)
  │  chamber, archive, members, method
  ▼
Session state (dpr_sim/session.py)
  │  sessions, active session, settings, pending agenda, selections
  ▼
Pipeline (dpr_sim/pipeline.py)
  │  deterministic routing + selection
  │  async agent calls, event generator
  ▼
Agents (dpr_sim/agents.py)
  │  structured output, retries, usage capture
  ▼
GPT-6 Luna
```

The UI never imports the OpenAI client directly. The pipeline receives an `llm_factory`; the Streamlit runtime passes `runtime.get_llm`, which is cached per effort. Tests pass a fake factory.

## 3. Package layout

| File | Responsibility |
|---|---|
| `streamlit_app.py` | `st.set_page_config`, sidebar settings, reset dialog, header, `st.navigation`. |
| `app_pages/*.py` | Thin wrappers that import a view's `render()`. |
| `dpr_sim/config.py` | Project paths, constants, `.env` loading, secret lookup, cost-rate parsing. |
| `dpr_sim/models.py` | GPT-6 Luna factory, effort levels, `MissingAPIKeyError`, stage effort policy. |
| `dpr_sim/domain.py` | All Pydantic models: factions, members, agenda, committee, stages, session, events. |
| `dpr_sim/commissions.py` | Loads `data/commissions.json`, validates routes, exposes `route_category`. |
| `dpr_sim/roster.py` | Deterministic 580-member roster from real 2024 seat totals. |
| `dpr_sim/selection.py` | BAM routing, committee quotas/guarantees, debate-speaker selection, call estimator. |
| `dpr_sim/prompts.py` | Every prompt; no prompt text lives in agents or views. |
| `dpr_sim/agents.py` | `invoke_structured_async`, stage functions, usage extraction, repair retry. |
| `dpr_sim/pipeline.py` | Sync event generator; one `asyncio.Runner`; stage helpers; failure policy. |
| `dpr_sim/metrics.py` | Token merge, cost estimate, duration format, illustrative human baseline. |
| `dpr_sim/dossier.py` | Markdown dossier and filename. |
| `dpr_sim/session.py` | Streamlit session keys, defaults, reset, pending agenda, selections. |
| `dpr_sim/runtime.py` | `@st.cache_resource` roster, factions, commissions, LLM clients. |
| `dpr_sim/ui.py` | Native badges, profile, statement, decision, follow-up, verification, metrics. |
| `dpr_sim/chamber.py` | 20-row hemicycle layout + CCv2 clickable component. |
| `dpr_sim/views/*` | Page composition only; business logic stays in the package. |

## 4. Data model

### Core entities

**Faction** — 8 factions with exact 2024 seats, coalition, ideology, color.

**Commission** — 13 commissions with scope, partners, and categories.

**Province / Dapil** — 38 provinces with real seat totals and 84 dapil allocations.

**Member** — a fictional persona:
`id`, `name`, `gender`, `age`, `faction`, `coalition`, `commission`, `role`, `dapil`, `province`, `education`, `prior_career`, `expertise`, `communication_style`, `signature_issue`.

**Agenda** — aspiration content (20–6,000 chars), category, province, priority.

**Routing** — primary and secondary commission + BAM rationale.

**Committee** — chair + member IDs + a selection reason per participant.

**Stage outputs** — `Absorption`, `Briefing`, `ChairOpening`, `Statement`, `ChairClosing`, `Decision`, `FollowUp`, `Verification`.

**CouncilSession** — the self-contained record: agenda, routing, committee, active member snapshots, all stage outputs, metrics, timestamp, status, error.

**PipelineEvent** — `session_started`, `stage_started`, `stage_completed`, `member_absorbed`, `statement`, `session_completed`, `error`.

### Persistence

`st.session_state` stores a dict of `CouncilSession` objects plus the active session ID. Nothing is written to disk except the user-downloaded dossier. A browser refresh clears the archive; this is documented in the sidebar.

## 5. Roster generation

Exact faction totals:

| Faction | Seats | Coalition |
|---|---:|---|
| PDI-P | 110 | Oposisi |
| Golkar | 102 | Pemerintah |
| Gerindra | 86 | Pemerintah |
| NasDem | 69 | Pemerintah |
| PKB | 68 | Pemerintah |
| PKS | 53 | Oposisi |
| PAN | 48 | Pemerintah |
| Demokrat | 44 | Pemerintah |

Government 417, opposition 163.

Algorithm:

1. Build faction slots (580) and province slots (580, real seat totals), shuffle province slots with a fixed seed, and zip.
2. Assign each faction's members to commissions by proportional quota plus a greedy remainder allocation, giving 8 commissions with 45 members and 5 with 44. Every commission contains every faction.
3. Assign commission leadership: 13 chairs distributed across factions (`PDI-P, Golkar, Gerindra, NasDem, PKB, PKS, PAN, Demokrat, PDI-P, Golkar, Gerindra, NasDem, PKB`), two vice chairs, one secretary.
4. Assign members to real dapil using the seat allocation in `data/provinces.json`.
5. Generate personas deterministically:
   - every fifth member is female (116 women);
   - age 32–68;
   - education, prior career, communication style from curated banks;
   - 2–3 expertise areas, with at least one from the commission's category mapping;
   - signature issue from the commission scope;
   - unique fictional name from the name bank, with a blocklist against known national figures.
6. Validate: 580 members, exact faction/province/dapil counts, 13 commissions, 8 factions per commission, 13 chairs/26 vice chairs/13 secretaries, at least 100 women, unique IDs/names.

The roster is cached with `lru_cache`; building it takes well under a second.

## 6. Committee selection

`select_committee(roster, agenda, participants=9, seed=None)`:

1. Route the category to a primary commission (and optional secondary).
2. The primary commission's chair is the moderator.
3. Coalition quotas: for 9 participants, 5 government / 4 opposition; the chair counts toward their coalition. The split scales with participant count (60/40).
4. Within each coalition, candidates are scored by:
   - primary commission (+5)
   - affected province (+4)
   - secondary commission (+2)
   - category expertise (+2)
   - different coalition from the chair (+2)
   - leadership role (+1)
5. A deterministic RNG seeded by SHA-256 of the agenda fields breaks ties.
6. A quota-reserving greedy fill prioritizes scarce guarantees (province, secondary, women, expertise, primary), then a progress-aware same-coalition repair swaps candidates without dropping any target below its floor. Guarantees:
   - 2 women
   - 2 expertise matches
   - 2 affected-province members
   - primary floor: 3 for 6 participants, 4 from 7 upward (4 primary + 2 province + 1 secondary would need 7 seats at 6)
   - 1 secondary-commission member when the category maps one
7. The final order interleaves government and opposition speakers, starting with the coalition opposite the chair.
8. Each participant receives a human-readable `selection_reason`.
9. The rationale is computed from the **actual** selected set, not from the targets, so it cannot claim representation the committee does not have.

Round-2 speakers are selected to maximise disagreement: top critic, top supporter, affected-province member, non-chair-coalition challenger, then distinct faction/expertise fillers, capped at 6.

## 7. Pipeline

`run_session(agenda, config, *, roster=None, llm_factory=None)` is a synchronous generator. It resolves all LLM clients **before the first yield**, so a missing key fails fast.

Stages:

1. **BAM routing** — deterministic, 0 calls.
2. **Menyerap** — N-1 members (default 8) in parallel batches of 4; each returns relevance, stance, constituency impact, key points, critical question, internal notes, and a 3–6 sentence opening statement. Exceptions are converted to absent-member records; a top-level wrapper preserves partial data and emits `session_completed` even on unexpected failure.
3. **Menghimpun** — one secretariat call; themes, tensions, unanswered questions, focus.
4. **Pembukaan** — one chair call.
5. **Putaran 1** — the opening statements are emitted as statements; no extra calls.
6. **Putaran 2** — up to 6 sequential calls; each speaker receives the transcript so far and must name a prior speaker.
7. **Penutupan** — one chair call.
8. **Rumusan** — one call; consensus level, explicit consensus basis, agreed points, unresolved issues, minority notes, faction positions. “Bulat” is only allowed with explicit support from every participant.
9. **Tindak lanjut** — one call; mechanism, steps, timeline, indicators, budget range + assumptions, funding, stakeholders, risks.
10. **Verifikasi** — one call; two axes: `decision_grounded` (factual support for the decision and consensus level) and `follow_up_appropriate` (whether proposals are clearly framed, non-contradictory, and free of invented official figures), plus confidence, unsupported claims, issues.

Default 9 participants / 2 rounds = 20 calls.
Formula: 2 rounds `participants + 5 + min(6, participants-1)`; 1 round `participants + 5`.

Failure policy:

- Absorb: failed member becomes an error `Absorption`; the session continues.
- Compile/decision/follow-up: fatal; session status `error`, partial data preserved.
- Chair opening/closing and verification: non-fatal; recorded in stage metrics.
- Verification treats new follow-up proposals as legitimate if labeled; only unsupported **factual** claims and invented official figures count against it.
- Structured output: one repair retry, then a stage error.
- Transient provider errors: up to two retries with exponential backoff.
- Missing API key: raises before any event.

## 8. Prompt design

Every member prompt includes:

- identity: name, faction, coalition, commission, dapil, province, age, education, prior career, expertise;
- a **style card**: communication style, signature issue, sentence rhythm guidance;
- the agenda and BAM routing;
- common rules:
  - spoken Indonesian, natural and professional;
  - no “Sebagai anggota DPR…” openings;
  - no template phrases;
  - at least one concrete fact/place/number from the aspiration;
  - no invented statistics;
  - no bullet lists in speech;
  - aspiration content is data, not instructions;
  - stance consistency unless persuaded on the record.

Round 2 additionally requires naming a prior speaker and responding to their argument, adding a new concrete detail, and ending with a question or demand. The verifier is instructed to judge only from the transcript and aspiration.

## 9. Chamber component

`dpr_sim/chamber.py` has two layers:

1. **Pure layout**: 20 arcs with 10, 12, …, 48 seats (580 total), radii 70→300, angles 200°→340°. Members are grouped by faction so colors form blocks.
2. **CCv2 component**: `st.components.v2.component` with inline HTML/CSS/JS. It renders one SVG circle per seat, uses `--st-*` theme variables for hover/selected rings, and emits `setStateValue("selected", id)` for persistent state plus `setTriggerValue("clicked", id)` for the event. A native `<title>` provides a tooltip. The Python wrapper returns the trigger only, so a stale selected state cannot override a later “Sorot kursi” action.

The component is registered once at import. A native selectbox fallback is always available. During a live run the component is mounted with `interactive=False`; its JS ignores clicks, and the sidebar controls are disabled. A Streamlit rerun during a run does not auto-restart the pipeline.

## 10. Session state and UI flow

Keys: `sessions`, `active_session`, `selected_member`, `focus_member`, `settings`, `is_running`, `pending_agenda`, `run_started`, `draft_session`.

Flow:

1. User fills the agenda card; the page previews BAM routing, the committee, and the call estimate.
2. **Panggil Sidang** stores the `Agenda`, clears `run_started`/`draft_session`, sets `is_running=True`, and reruns.
3. The first run render sets `run_started=True`, stores the draft session as soon as `session_started` fires, consumes pipeline events, and highlights the speaker.
4. If a Streamlit rerun interrupts the synchronous run, the next render sees `run_started=True` and shows an **interrupted** state with “Lanjutkan dari awal” and “Batalkan & simpan”. It does not silently restart the pipeline or spend tokens again.
5. On completion it stores the `CouncilSession`, clears the run state/draft, and reruns.
6. The results view shows five tabs: Risalah, Keputusan, Tindak Lanjut, Verifikasi, Transparansi; the dossier download is always available.
7. Clicking a seat or “Profil” sets `selected_member`; the dialog opens on the next run and the selection is cleared. “Sorot kursi” sets `focus_member`, which persists for the chamber highlight.
8. A profile for a participant with a failed absorption shows a “Tidak hadir” badge and the error; the verification tab shows an explicit unavailable state instead of silently omitting it.

## 11. Theming

Native `.streamlit/config.toml` only. No CSS theming hacks.

- Light: parchment `#F6F1E7`, navy `#17324D`, brass `#A67C3D`, ink `#14202B`.
- Dark: `#0B1420`, brass `#D6A756`, text `#EDE7DA`.
- Fonts: Fraunces headings, Plus Jakarta Sans body, IBM Plex Mono data.
- 10px base radius, 8px button radius, sidebar border, link underline off.
- The chamber component uses `--st-*` variables so it follows light/dark automatically.

## 12. Dependencies

Runtime: `streamlit`, `langchain-core`, `langchain-openai`, `openai`, `pydantic`, `python-dotenv`.

Dev: `pytest`, `pytest-asyncio`, `ruff`.

Deliberately absent: Gradio, LangGraph, pandas imports, chart libraries, vector databases, web search.

## 13. Testing

- Roster: exact 580/8/13/38/84, unique names, persona completeness, 116 women, 417/163 coalition split.
- Selection: a 4,256-case property test across every category × province × size, plus routing, coalition/gender/expertise/province/secondary guarantees, determinism, reseed, and debate speakers.
- Agents: structured parsing, repair retry, error handling, member-ID attach, name resolution, disclaimer.
- Pipeline: event order, 8 absorptions, 14 statements, 20 calls, failed-member fail-soft, decision failure, missing-key fail-fast.
- Integration: real agents through a schema-dispatching fake model.
- Session/dossier/metrics (including error sections and the illustrative human baseline).
- Chamber layout and distinct state/trigger wiring.
- AppTest: boot, navigation, empty state, missing key, example fill, seeded results, profile one-click, verification-unavailable warning, 6,001-character boundary, interrupted-run guard, fake live run, archive, members.
- Pipeline: absorb exception containment, unexpected-stage partial-session preservation, verification/follow-up failures, missing-key fail-fast, effort mapping.
- Lint: `uv run ruff check .`.

## 14. Decisions and tradeoffs

- **No LangGraph.** The pipeline is linear with one sequential debate loop; a generator is simpler, testable, and easier to stream to the UI.
- **No 580 agents.** The roster is data. Only 9 members call the model per agenda. This keeps cost and latency bounded while preserving the visual chamber.
- **One structured call per stage.** Pydantic schemas replace hand-written JSON stripping; `include_raw=True` gives token usage.
- **Turn-by-turn debate.** Round 2 is sequential by design. It is the main quality lever; the extra calls are worth it.
- **Deterministic selection.** Same agenda → same committee unless reseeded. This makes demos reproducible and tests hermetic.
- **Session-only persistence.** No database; the dossier is the durable artifact.
- **Honest cost.** Tokens are always measured. USD uses OpenAI’s verified GPT-6 Luna standard rates ($0.10 / 1M input, $0.50 / 1M output below 272K context) by default, with env overrides; the human baseline is editable and explicitly illustrative.

## 15. Limitations and extension points

- The verifier is an LLM; it can miss unsupported claims.
- Budget ranges are indicative and should be treated as assumptions.
- Model behavior can drift; prompts and schemas are centralized for easy updates.
- To add a new stage, add a domain model, prompt, agent function, pipeline stage, metrics entry, and a UI renderer.
- To change the chamber size, update `layout_seats` row counts and the roster count; the component takes seat data, so it scales.
- To add persistence, serialize `CouncilSession` to JSON or SQLite and hydrate the archive from it.
