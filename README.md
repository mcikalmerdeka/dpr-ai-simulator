# Ruang Sidang AI

![Ruang Sidang AI](assets/project_header.png)

**A 580-seat AI parliament that deliberates citizen aspirations.**

Ruang Sidang AI is a Streamlit simulation of Indonesia's DPR. A citizen aspiration is routed by a fictional Badan Aspirasi Masyarakat (BAM) to the relevant commission, a balanced nine-person committee is selected from a 580-member roster, and the committee deliberates it turn by turn. You can click any seat in the hemicycle to inspect that member, follow the live debate, read the decision and follow-up plan, audit the result, and download the full dossier.

> **Synthetic simulation.** All names, personas, and party dynamics are fictional. This is not DPR RI, and its output has no legal force. Budget figures are indicative ranges with assumptions, not official numbers.

## Why this rebuild

The previous version was a Gradio prototype that generated up to 575 generic members and simulated the entire council debate in **one LLM call**. The result read like a template and the UI could not show a real chamber. This rebuild:

- replaces Gradio with Streamlit and native theming;
- replaces the generic member list with the **real 2024 DPR composition** (580 seats, 8 factions, 13 commissions, 38 provinces, 84 dapil);
- activates only the relevant **N-1 members + 1 committee chair** per agenda (default 8 + 1);
- runs the debate **turn by turn**, so later speakers see and answer earlier speakers;
- uses **GPT-6 Luna** with reasoning effort `None / Low / Medium / High`;
- replaces hand-written JSON parsing with Pydantic structured outputs;
- adds a transparent audit, token/call metrics, and a Markdown dossier.

## Features

- **580-seat hemicycle** with party-proportional seating, active-participant rings, speaker pulse, and click-to-inspect profiles.
- **BAM routing** from category to primary and secondary commissions.
- **Balanced committee selection**: government/opposition quotas, two women, two expertise matches, two affected-province members, secondary-commission representation when relevant, and a visible selection reason for every member.
- **Turn-by-turn deliberation**: eight parallel openings, a secretariat briefing, a two-round debate with named rebuttals, and a chair who opens and closes the hearing.
- **Decision, follow-up, and verification**: consensus level, faction positions, minority notes, mechanism, timeline, success indicators, budget range + assumptions, stakeholders, risks, and a groundedness audit.
- **Transparency**: per-stage calls, tokens, duration, estimated USD cost using GPT-6 Luna standard rates, and an editable illustrative human baseline.
- **Dossier export**: one Markdown file with agenda, participants, transcript, decision, follow-up, audit, and metrics.
- **Session-only archive** with reopen and download.
- **Native light/dark theme**: parchment, navy, and brass; Fraunces, Plus Jakarta Sans, and IBM Plex Mono.

## Quickstart

Requirements: Python 3.14+, [uv](https://github.com/astral-sh/uv), and an OpenAI API key.

```bash
uv sync
```

Create `.env` in the project root:

```dotenv
OPENAI_API_KEY=sk-...
# Optional overrides. Defaults are GPT-6 Luna standard rates:
# OPENAI_PRICE_INPUT_PER_1M=0.10
# OPENAI_PRICE_OUTPUT_PER_1M=0.50
```

Run:

```bash
uv run streamlit run streamlit_app.py
```

Open `http://localhost:8501`.

The app boots without a key: the chamber, roster, archive, and methodology stay browsable, but the run button is blocked with setup guidance.

## How a session works

| Stage | Actor | Calls |
|---|---|---|
| BAM routing | deterministic | 0 |
| Committee selection | deterministic | 0 |
| Menyerap (absorb) | N-1 members in batches of 4 (default 8) | N-1 |
| Menghimpun (compile) | secretariat | 1 |
| Pembukaan | committee chair | 1 |
| Deliberasi putaran 1 | 8 opening statements | 0 extra |
| Deliberasi putaran 2 | up to 6 sequential rebuttals | 5–6 |
| Penutupan | committee chair | 1 |
| Rumusan | chair/rapporteur | 1 |
| Tindak lanjut | chair/rapporteur | 1 |
| Verifikasi | secretariat | 1 |

Default: **9 participants, 2 rounds, 20 model calls**. With 1 round: 14 calls. With 12 participants and 2 rounds: 23 calls.

The UI estimates calls before you run. Absorb calls run in parallel batches; debate turns run sequentially so each speaker sees the transcript so far.

## Model and effort

- Model: `gpt-6-luna` only, no temperature, `max_completion_tokens=8192`.
- Effort: `None`, `Low`, `Medium`, `High`; default `Medium`.
- Administrative stages (compile, verify) use `None`/`Low`.
- Deliberation, decision, and follow-up use your selected effort.
- The key is read from `.env` or Streamlit secrets and is never logged or rendered.
- Cost defaults to OpenAI’s standard GPT-6 Luna rates: **$0.10 / 1M input** and **$0.50 / 1M output** (verified 2026-12-12, below 272K context). Override with the two env vars above. Source: <https://developers.openai.com/api/docs/models/gpt-6-luna>.

## Project structure

```
streamlit_app.py              # page config, sidebar, header, navigation
app_pages/                    # thin page wrappers
dpr_sim/
  config.py                   # paths, constants, secret lookup
  models.py                   # GPT-6 Luna factory and effort policy
  domain.py                   # Pydantic models
  commissions.py              # commission data and category routing
  roster.py                   # deterministic 580-member roster
  selection.py                # BAM routing, committee, debate speakers
  prompts.py                  # all prompt text
  agents.py                   # structured-output stage functions
  pipeline.py                 # event-yielding orchestration
  metrics.py                  # tokens, duration, cost, human baseline
  dossier.py                  # Markdown export
  session.py                  # Streamlit session state
  runtime.py                  # cached roster/data/model accessors
  ui.py                       # shared presentation helpers
  chamber.py                  # 580-seat layout + CCv2 component
  views/                      # chamber, archive, members, method
data/
  factions.json               # 8 factions, seats, coalition, color
  commissions.json            # 13 commissions + category routes
  provinces.json              # 38 provinces, 84 dapil, real seat totals
  examples.json               # example aspirations
  name_bank.json              # fictional name components
tests/                        # unit, integration, AppTest smoke
.streamlit/config.toml        # Senayan theme
```

## Testing

```bash
uv run pytest
uv run ruff check .
```

The suite covers the exact 580-seat roster, a **4,256-case committee property test** across every category/province/size, structured-output retries, pipeline event order and failure paths (including interrupted runs and absorb exceptions), session state, dossier rendering, chamber layout, and AppTest flows for profiles, errors, and boundaries.

## Limitations

- Single-browser sessions; no authentication or database. Use the dossier download to keep a record.
- All personas are fictional; no real politician is impersonated.
- Model output can vary. The verifier flags unsupported claims but cannot guarantee correctness.
- Budget figures are indicative ranges with assumptions.
- No token streaming; stage and statement progress stream instead.
- The app is a simulation, not a legislative drafting tool.

## Reference

The Streamlit engineering patterns (composition root, package + views split, native theming, AppTest coverage, runtime/session separation) follow the `reference_revamp_3/` workbench. The visual identity, domain model, and agent pipeline are specific to Ruang Sidang AI.
