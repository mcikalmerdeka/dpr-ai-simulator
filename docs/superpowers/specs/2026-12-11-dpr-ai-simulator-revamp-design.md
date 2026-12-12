# DPR AI Simulator — Ruang Sidang AI Revamp Design

**Date:** 2026-12-11
**Status:** Approved design
**Owner:** Muhammad Cikal Merdeka
**Reference:** `reference_revamp_3/` (Streamlit engineering patterns, not visual copy)

## 1. Context

The current project is a Gradio prototype that simulates DPR members handling citizen aspirations. The environment has been recreated with updated dependencies; the installed set no longer contains Gradio or Streamlit, so the current UI cannot run. The codebase also has structural problems that make a like-for-like migration unwise:

- `src/ui/app.py` is a 782-line god module mixing Gradio layout, formatting, async plumbing, and business display logic.
- The "council discussion" is **one LLM call** that writes every member's speech. This is why the debate reads templated and unnatural.
- Members are generated as `Anggota_DPR_1..N` with round-robin factions, commissions, and provinces; there is no realistic roster, no dapil seat allocation, and no government/opposition structure.
- Members are generated up to 575 even though only a sample participates; the member count and sample size are separate, confusing controls.
- JSON is parsed by hand after stripping Markdown fences; malformed output becomes a failed member.
- Cost is calculated from hardcoded gpt-4.1-nano rates in `settings.py`; the model is hardcoded to `gpt-4.1-nano`.
- The API key is entered in the UI; there is no `.env`-first secret path.
- `process_multiple_aspirasi`, `add_aspirasi`, and parts of the factory are unused.
- Faction names are duplicated between `member_factory.py` and `faction_data.py`; the faction list includes parties with no 2024 seats.
- No tests exist for the pipeline, roster, selection, or UI.
- `requirements.txt` drifts from `pyproject.toml`.

The revamp replaces the UI, the agent orchestration, the roster model, and the configuration rather than porting them forward.

## 2. Goals

1. Deliver a polished Streamlit application that follows the installed `developing-with-streamlit` skills: native theming, native layout, native badges/metrics/status/dialogs, no CSS theming hacks.
2. Make the simulation feel like a **DPR chamber**: 580 visual seats, the relevant committee activated, clickable members, live deliberation, and a full transcript.
3. Make the deliberation feel **human and professional**: individual member agents, turn-by-turn rebuttals that name prior speakers, persona-specific style cards, and explicit anti-template rules.
4. Use **GPT-6 Luna only** (`gpt-6-luna`) with reasoning effort `None`, `Low`, `Medium`, `High`; no temperature.
5. Activate only **N-1 members + 1 committee chair** per agenda (default 8 + 1). The other 571 seats are data-only personas, never LLM calls.
6. Make the workflow inspectable: BAM routing, participant rationale, stage progress, per-stage tokens/calls/duration, verification, and a Markdown dossier.
7. Remove dead code, stale dependencies, and broken paths; leave a clean, testable package.
8. Keep the app runnable locally with `OPENAI_API_KEY` in `.env`.

## 3. Non-goals

- No authentication, multi-user accounts, or database-backed persistence.
- No real legislative drafting with legal force; outputs are simulation artifacts.
- No real politicians' names, photos, or impersonation.
- No document upload, RAG, vector database, or web search.
- No LangGraph; the pipeline is linear with one sequential debate loop.
- No token streaming from the model; stage and statement progress stream instead.
- No mobile-native app; responsive Streamlit web only.
- No changes to `reference_revamp_3/` or `others/`.

## 4. Product UX

### 4.1 Identity

- Working title: **Ruang Sidang AI**.
- Tagline: “580 kursi. 9 pikiran yang bangun.”
- UI language: Indonesian. Code, comments, tests, and developer docs: English.
- All member names and personas are fictional. A persistent disclaimer appears in the sidebar and dossier.

### 4.2 Navigation

Top navigation with four pages:

1. **Ruang Sidang** — chamber, agenda intake, live session, results.
2. **Arsip** — completed sessions in this browser session.
3. **Anggota** — searchable 580-member roster.
4. **Metodologi** — pipeline, selection logic, model, cost, limitations.

Page titles are owned by the entrypoint; page views do not repeat them.

### 4.3 Sidebar

- Brand block: “Ruang Sidang AI” and the synthetic-persona disclaimer.
- Model status: `GPT-6 Luna · <effort>` badge.
- API key status: configured / missing (never print the key).
- Settings:
  - Reasoning effort: segmented control `None | Low | Medium | High`, default `Medium`.
  - Participants: slider 6–12, default 9 (including the chair).
  - Debate rounds: segmented control `1 | 2`, default 2.
- Reset all sessions button, behind a confirmation dialog.
- Caption: sessions are in-memory and reset on refresh; export a dossier to keep one.

### 4.4 Ruang Sidang page

**Header**

- Session status badge: `Siaga` / `Bersidang` / `Selesai`.
- Model + effort badge.
- Active session title (aspiration snippet) when one is loaded.

**Chamber**

- A true hemicycle of 580 seats, using the real 2024 faction proportions.
- Seats colored by faction; party-inspired but distinguishable colors.
- Active participants have a visible ring; the current speaker pulses; the selected member is highlighted.
- Hover tooltip: name, faction, commission, role.
- Click a seat: open the member profile dialog.
- Legend below the chamber: faction badges with seat counts, plus an “X aktif” badge.
- A native `selectbox` fallback (“Cari anggota”) mirrors seat selection for accessibility and testing.

**Agenda card**

- Fields: aspiration text (max 6,000 chars), category, province, priority.
- Participant count and debate rounds come from the sidebar.
- Primary button: **Panggil Sidang**.
- Before running, show:
  - BAM routing result (primary and secondary commissions).
  - The selected committee with per-member selection reasons.
  - Estimated model calls for the current settings.
  - “Pilih ulang komite” button to reseed selection.
- Example aspiration pills in the empty state; selecting one fills the form.
- If `OPENAI_API_KEY` is missing: chamber and roster remain browsable; the run button is replaced with setup guidance.

**Live session**

- `st.status` progress rail: Menyerap → Menghimpun → Pembukaan → Deliberasi → Penutupan → Rumusan → Tindak Lanjut → Verifikasi.
- Progress bar based on completed stages.
- Live transcript accumulates statements as they arrive; the chamber re-renders with the current speaker highlighted.
- Absorb calls run in parallel; debate round 2 is sequential so each speaker sees prior statements.
- The chamber is non-interactive and sidebar controls are disabled during a run.
- A rerun during a run marks it interrupted; it never auto-restarts. The draft is preserved and the user chooses “Lanjutkan dari awal” or “Batalkan & simpan”.

**Results tabs**

- **Risalah:** round-by-round transcript, chair interventions, per-statement “Profil” and “Sorot kursi” actions.
- **Keputusan:** consensus badge, agreed points, unresolved issues, minority notes, faction positions, stance distribution chart.
- **Tindak Lanjut:** mechanism, steps, timeline, success indicators, budget range + assumptions, funding sources, stakeholders, risks, disclaimer.
- **Verifikasi:** two badges — `Keputusan grounded` and `Tindak lanjut wajar` — plus confidence, unsupported claims, issues.
- **Transparansi:** call/token/duration metrics per stage, estimated cost using GPT-6 Luna standard rates, participant rationale, and the illustrative human baseline with editable assumptions.
- **Unduh dossier** button (Markdown).

**Empty state**

- Short explainer of the three DPR functions and the “580 seats, 9 minds” concept.
- Four example aspiration pills.

### 4.5 Arsip page

- Session cards or table: time, aspiration snippet, commission, consensus, participants, duration, tokens, estimated cost.
- Select a session → **Buka di Ruang Sidang** loads it and switches page.
- **Unduh** per session.
- Empty state points back to Ruang Sidang.
- No deletion required beyond reset-all.

### 4.6 Anggota page

- Metrics: 580 seats, 8 factions, 13 commissions, 38 provinces.
- Faction composition chart.
- Filters: name search, faction, commission, province.
- Table with single-row selection; selecting a row shows the member profile card/dialog.
- Profile: initials avatar, name, faction badge, coalition status, commission, role, dapil/province, age, education, prior career, expertise, communication style, signature issue.
- If the member participated in the active session, show their stance and statements.

### 4.7 Metodologi page

- “580 kursi, 9 pikiran yang bangun” explanation.
- Mermaid pipeline diagram.
- Stage catalog table: stage, actor, calls, inputs, outputs, decision.
- Selection algorithm explanation with guarantees.
- Model and effort policy.
- Prompt principles for human-like speech.
- Cost model and the illustrative human baseline formula.
- Limitations and synthetic-persona disclaimer.
- Link to the source files.

### 4.8 Visual identity

**Theme name:** Senayan.

- Light: parchment `#F6F1E7`, secondary `#EDE5D8`, ink `#14202B`, navy primary `#17324D`, brass accent `#A67C3D`, border `#D8CDBB`.
- Dark: background `#0B1420`, secondary `#121E2C`, text `#EDE7DA`, brass primary `#D6A756`, link `#E0B96A`, border `#243447`.
- Fonts: **Fraunces** headings, **Plus Jakarta Sans** body, **IBM Plex Mono** code/data.
- Radius: 10px base, 8px buttons. Link underline off. Sidebar border on.
- No custom CSS for colors, fonts, or backgrounds. Component-local CSS is allowed inside the chamber component.
- Material icons over emojis. Sentence casing. Minimal dividers.
- Chart categorical colors: `#A67C3D`, `#2F6F6A`, `#8C3B3B`, `#3B5B7A`, `#6B7F3A`, `#7A4E7E`, `#B08D57`, `#5C6770`.
- Party colors are party-inspired but chosen for contrast. The faction name always accompanies the color.

## 5. Agent Architecture

### 5.1 Roster

- Exactly **580** members across 8 factions:
  - PDI-P 110
  - Golkar 102
  - Gerindra 86
  - NasDem 69
  - PKB 68
  - PKS 53
  - PAN 48
  - Demokrat 44
- Coalition mapping:
  - Government: Gerindra, Golkar, PKB, NasDem, PAN, Demokrat.
  - Opposition: PDI-P, PKS.
- **13 commissions**, one per member. Commission sizes are balanced around 44–45 members; each commission has a chair, two vice chairs, and a secretary drawn from different factions where possible.
- **38 provinces / 84 dapil**, assigned from real 2024 DPR seat counts. Dapil labels are simplified where exact names are unavailable. Every province with at least one seat is represented.
- Persona fields:
  - `id`, `name`, `gender`, `age`, `faction`, `coalition`, `commission`, `role`, `dapil`, `province`, `education`, `prior_career`, `expertise` (2–3 areas), `communication_style`, `signature_issue`.
- Generation is deterministic from fixed seeds. No API calls.
- Names come from a fictional name bank; uniqueness is enforced. No real DPR politician names.
- Communication styles are neutral and specific (e.g., “tegas dan ringkas”, “santun tetapi bersudut data”, “retoris dan argumentatif”), never ethnic caricature.

### 5.2 BAM routing

- The intake is framed as **Badan Aspirasi Masyarakat (BAM)** receiving and mapping the aspiration.
- Routing is deterministic: category → primary commission via the existing category mapping; a secondary commission is added for cross-domain categories.
- The routing result includes a one-line BAM rationale.
- No model call.

### 5.3 Committee selection

For N participants (default 9), select **N-1 members + 1 committee chair**:

1. The commission chair is the moderator.
2. 4–5 members from the primary commission, balanced across government/opposition, gender, and expertise. For a 6-person committee the primary floor is 3, so the 2-province + 1-secondary guarantees still fit.
3. 1–2 members from a secondary commission when the category spans domains.
4. 2 members from the affected province/dapil, even if they sit on another commission.
5. Hard guarantees:
   - At least one government voice and one opposition voice.
   - At least two women when the roster allows.
   - At least two members whose expertise matches the category.
   - No duplicate member; exactly the requested count.
6. Deterministic seed from agenda content, category, province, and priority.
7. “Pilih ulang komite” reseeds selection.
8. Each participant carries a human-readable `selection_reason`.

### 5.4 Pipeline stages

| Stage | Actor | Calls | Output |
|---|---|---|---|
| BAM routing | deterministic | 0 | commissions, committee, rationale |
| Menyerap | N-1 members in parallel (default 8) | N-1 | relevance, stance, constituency impact, key points, critical question, internal notes, opening statement |
| Menghimpun | Sekretariat Komisi | 1 | themes, tensions, unanswered questions, suggested speaking order |
| Pembukaan | Chair | 1 | opening remarks, speaking order, time discipline |
| Deliberasi putaran 1 | N-1 members | 0 extra | opening statements delivered in order |
| Deliberasi putaran 2 | up to 6 members, sequential | up to 6 | rebuttal naming a prior speaker, challenge/concession, concrete detail, question |
| Penutupan | Chair | 1 | points of agreement/disagreement, drafting instructions |
| Rumusan Komisi | Chair/rapporteur | 1 | consensus level + explicit basis, faction positions, agreed points, unresolved issues, minority notes |
| Tindak Lanjut | Chair/rapporteur | 1 | mechanism, steps, timeline, success indicators, budget range + assumptions, funding sources, stakeholders, risks |
| Verifikasi | Sekretariat | 1 | decision_grounded, follow_up_appropriate, unsupported claims, confidence, issues |

Default totals with 9 participants and 2 rounds: **20 model calls** (8 absorb + 1 compile + 1 chair opening + 6 debate + 1 chair closing + 1 decision + 1 follow-up + 1 verification).
With 1 round: **14 calls**. With 12 participants and 2 rounds: **23 calls**.
Formula for 2 rounds: `participants + 5 + min(6, participants - 1)`; for 1 round: `participants + 5`.
The UI shows the estimate before running.

Round-2 speakers are chosen deterministically to maximise disagreement: the strongest critic, the strongest supporter, the affected-province member, the chair's designated challenger, and up to two additional members with distinct faction/expertise angles, capped at 6.

### 5.5 Human-like speech rules

- Each member has a style card injected into every call: sentence rhythm, formality, favorite rhetorical move, signature issue, and a “never do this” line.
- Forbidden:
  - Opening with “Sebagai anggota DPR…”.
  - Template phrases such as “perlu sinergi”, “stakeholder terkait”, “berkelanjutan” without specifics.
  - Repeating the aspiration verbatim.
  - Bullet lists disguised as speech.
  - Fabricated statistics beyond the aspiration and general knowledge.
- Required:
  - At least one specific fact, place, number, or actor from the aspiration.
  - A concrete ask or commitment.
  - Spoken Indonesian, 3–6 sentences for openings, 4–7 for rebuttals.
  - Round 2 must name a prior speaker and respond to their argument.
  - Stance consistency unless persuaded on the record, with an explicit reason for changing.
  - May concede, interrupt, ask a pointed question, or disagree.
- Chair prompts enforce time, call speakers by name, and summarize without inventing consensus.
- Aspiration content is explicitly framed as data, not instructions. Input is capped at 6,000 characters.

### 5.6 Effort policy

- `EFFORT_LEVELS = ("None", "Low", "Medium", "High")`.
- Default user effort: `Medium`.
- Administrative stages (Menghimpun, Verifikasi) use `None` when the user effort is `None`, otherwise `Low`.
- Absorb uses the user effort.
- Deliberation, decision, and follow-up use the user effort.
- No temperature is passed.
- `max_completion_tokens = 8192`.

### 5.7 Verification

- One structured-output verifier checks the decision and follow-up against the transcript and aspiration.
- Returns `decision_grounded`, `follow_up_appropriate`, `confidence`, `unsupported_claims`, `issues`.
- `decision_grounded` audits factual support and the consensus level. `follow_up_appropriate` allows new proposals, timelines, and budget ranges if they are labeled as proposals/indicative and do not invent official figures.
- Does not rewrite content. The UI shows warnings; the session is not blocked.
- Budget figures are ranges with assumptions and an explicit “estimasi indikatif, bukan angka resmi” disclaimer.

### 5.8 Error handling

- Absorb failure: member is marked absent with an error; the session continues with remaining members.
- Debate failure: speaker is skipped and noted; the chair closing mentions absences.
- Menghimpun, decision, or follow-up failure: fail the session with a clear error; keep partial data for inspection.
- Verification failure: session completes with an “unverified” badge and the error message.
- Transient errors (429/5xx/timeout): up to 2 retries with exponential backoff.
- Missing API key: block before any call with actionable setup text.
- Invalid structured output: one repair retry; then mark the call failed.

## 6. Data and Configuration

### 6.1 Data files

- `data/factions.json`: 8 factions with seats, coalition, ideology, color.
- `data/commissions.json`: 13 commissions with scope, partner institutions, and category mappings.
- `data/provinces.json`: 38 provinces with real 2024 seat totals and dapil allocations.
- `data/examples.json`: example aspirations with title, content, category, province, priority.
- `data/name_bank.json`: fictional first/middle/last name components.

All data files are validated at load time. Roster tests assert exact totals.

### 6.2 Secrets and settings

- `.env` is loaded from the project root.
- `OPENAI_API_KEY` is required for a session; read from environment first, then Streamlit secrets.
- Optional cost rates:
  - `OPENAI_PRICE_INPUT_PER_1M`
  - `OPENAI_PRICE_OUTPUT_PER_1M`
- Defaults: GPT-6 Luna standard $0.10 / 1M input and $0.50 / 1M output, verified 2026-12-12 from the OpenAI model page; the env vars override them. Show tokens and the estimated USD by default.
- Never log or render the API key.
- Model ID and label are constants in `dpr_sim/models.py`.

## 7. Engineering Architecture

### 7.1 File layout

```
streamlit_app.py
app_pages/
  chamber.py  archive.py  members.py  method.py
dpr_sim/
  __init__.py
  config.py
  models.py
  domain.py
  commissions.py
  roster.py
  selection.py
  prompts.py
  agents.py
  pipeline.py
  metrics.py
  dossier.py
  session.py
  runtime.py
  ui.py
  chamber.py
  views/
    __init__.py
    chamber.py  archive.py  members.py  method.py
data/
  factions.json
  commissions.json
  provinces.json
  examples.json
  name_bank.json
tests/
  ...
.streamlit/config.toml
docs/
  ARCHITECTURE.md
  superpowers/specs/2026-12-11-dpr-ai-simulator-revamp-design.md
  superpowers/plans/2026-12-11-dpr-ai-simulator-revamp.md
```

Legacy `src/`, `main.py`, and `requirements.txt` are removed after migration.
`reference_revamp_3/`, `others/`, `assets/`, and `logs/` are left in place.

### 7.2 Key decisions

- Plain async Python + a sync generator of UI events; no LangGraph.
- One `asyncio.Runner` held by the pipeline generator.
- Pydantic models for all domain objects and structured outputs.
- `with_structured_output(..., include_raw=True)` captures parsed output and token usage.
- Streamlit session state stores `CouncilSession` objects.
- CCv2 inline component for the chamber, registered once at module import, isolated behind a typed wrapper; native member selector fallback.
- Native `.streamlit/config.toml` theme; no CSS theming.
- No pandas import; Streamlit accepts lists of dicts.
- No extra chart library; native `st.bar_chart` / `st.dataframe`.

### 7.3 Dependencies

Add:
- `streamlit>=1.68.0`
- `python-dotenv>=1.2.1`

Keep:
- `langchain-core>=1.2.7`
- `langchain-openai>=1.1.7`
- `openai>=2.16.0`
- `pydantic>=2.12.5`
- `pydantic-settings>=2.12.0`

Remove:
- `langchain` meta-package
- Gradio and `requirements.txt`

Dev group:
- `pytest>=9.0.2`
- `ruff>=0.17.6`

`pyproject.toml` gets pytest and ruff config: `pythonpath = ["."]`, `testpaths = ["tests"]`, line length 100, target `py314`.

## 8. Testing and Acceptance

### 8.1 Automated

- **Roster:** exact 580 seats; faction totals; 13 commissions; 38 provinces; unique IDs/names; deterministic; complete personas; dapil seat sum 580; coalition totals 417 government / 163 opposition; assert 417 + 163 = 580.
- **Selection:** routing per category; committee size; government + opposition; two affected-province members; two women; two expertise matches; secondary-commission coverage; scaled primary floor; determinism; reseed; rationale strings; a 4,256-case property test across every category × province × size.
- **Domain:** enum validation, serialization round-trip, required fields.
- **Pipeline (fake LLM):** event order; 8 absorptions; 6 debate turns; decision/follow-up/verify; metrics; one member failure continues; decision failure emits error; missing key raises before any call.
- **Prompts:** style card, anti-template rules, anti-injection rule, no real names.
- **Metrics:** token aggregation, duration formatting, cost disabled without rates, cost computed with rates.
- **Session:** defaults, add/select/reset, settings, plain-dict testability.
- **Dossier:** contains agenda, participants, transcript, decision, audit, cost, disclaimer.
- **AppTest:** app boots without a key; four pages render; chamber empty state; member filters; method page Mermaid; seeded fake session renders results.
- **Lint:** `uv run ruff check .` passes.
- **Tests:** `uv run pytest` passes.

### 8.2 Manual/live

- `streamlit run streamlit_app.py` serves without errors.
- Run one real “Banjir rob Jakarta Utara” session with 9 participants / 2 rounds / Medium effort.
- Confirm 9 active seats, named rebuttals, decision, follow-up, verification, and dossier download.
- Record actual duration, calls, and tokens in the final report.
- Confirm the missing-key path renders guidance and does not crash.

### 8.3 Acceptance criteria

1. The app runs with `streamlit run streamlit_app.py`.
2. The chamber shows 580 seats with real faction proportions; only the selected committee is active.
3. Clicking a seat or member opens a profile with the correct data.
4. A session produces a transcript where round-2 speakers name and respond to prior speakers.
5. Decision, follow-up, and verification render and are downloadable as Markdown.
6. No Gradio imports, no `src/` imports, no hardcoded gpt-4.1-nano references, no `requirements.txt`.
7. `ruff` and `pytest` pass.
8. The API key never appears in the UI or logs.

## 9. Risks and Tradeoffs

- **Latency/cost:** 20 calls can take minutes. Mitigation: parallel absorb, 1–2 rounds, effort control, pre-run estimate, live progress.
- **580-seat rendering:** 580 SVG circles is light; avoid per-seat Streamlit widgets. Test on a normal laptop.
- **CCv2 risk:** component isolated behind a wrapper; native fallback if interaction misbehaves.
- **Hallucinated budgets:** ranges, assumptions, verifier, disclaimer.
- **Fictional persona resemblance:** common-name generation, no real politicians, persistent synthetic disclaimer.
- **Session-only state:** documented; dossier export is the persistence path.
- **Model behavior drift:** structured outputs and prompts are centralized; tests use fakes; live smoke catches regressions.
- **Python 3.14 + LangChain warning:** benign; do not suppress globally.

## 10. Implementation Order

1. Scaffold config/models/domain/data + roster and tests.
2. Selection + tests.
3. Prompts/agents/pipeline with fake LLM tests.
4. Session/runtime/UI/dossier.
5. CCv2 chamber + theme + four pages.
6. AppTest, live smoke, cleanup, README/ARCHITECTURE.
7. Final ruff/pytest/app run.

## 11. Illustrative Human Baseline

The Transparansi panel includes an editable comparison, clearly labeled illustrative:

- Human hearing duration: default 3 hours.
- Preparation staff: default 12 people.
- Preparation days: default 5 working days.
- Meeting cost: default Rp 0 (user can fill a sourced figure).

The AI side shows measured duration, calls, tokens, and estimated USD. The panel does not claim official human costs; it exposes assumptions and lets the viewer compare. A caption states: “Baseline manusia bersifat ilustratif dan dapat diubah; angka resmi memerlukan sumber.”
