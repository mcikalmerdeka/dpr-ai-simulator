"""Structured-output agent calls for every pipeline stage."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Generic, TypeVar

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel

from . import prompts
from .domain import (
    FOLLOWUP_DISCLAIMER,
    Absorption,
    AbsorptionDraft,
    Agenda,
    Briefing,
    CallUsage,
    ChairClosing,
    ChairOpening,
    Commission,
    Committee,
    Decision,
    DecisionDraft,
    FollowUp,
    FollowUpDraft,
    Member,
    Routing,
    Statement,
    StatementDraft,
    Verification,
)

T = TypeVar("T", bound=BaseModel)

@dataclass
class StageResult(Generic[T]):
    """A parsed stage value plus usage and an optional error."""

    value: T | None
    usage: CallUsage
    error: str | None = None


def _is_transient(exc: Exception) -> bool:
    status = getattr(exc, "status_code", None)
    if status in {429, 500, 502, 503, 504}:
        return True
    text = str(exc).casefold()
    return any(
        token in text
        for token in ("rate limit", "timeout", "temporarily", "overloaded", "connection")
    )


def _usage_from_raw(raw: object, duration_ms: int) -> CallUsage:
    prompt_tokens = 0
    completion_tokens = 0
    total_tokens = 0
    usage = getattr(raw, "usage_metadata", None)
    if isinstance(usage, dict):
        prompt_tokens = int(usage.get("input_tokens") or 0)
        completion_tokens = int(usage.get("output_tokens") or 0)
        total_tokens = int(usage.get("total_tokens") or 0)
    if total_tokens == 0:
        metadata = getattr(raw, "response_metadata", {}) or {}
        token_usage = metadata.get("token_usage", {}) if isinstance(metadata, dict) else {}
        prompt_tokens = int(token_usage.get("prompt_tokens") or prompt_tokens)
        completion_tokens = int(token_usage.get("completion_tokens") or completion_tokens)
        total_tokens = int(
            token_usage.get("total_tokens") or (prompt_tokens + completion_tokens)
        )
    return CallUsage(
        calls=1,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        duration_ms=duration_ms,
    )


def _parse_result(result: object) -> tuple[object | None, object | None]:
    if isinstance(result, dict):
        return result.get("parsed"), result.get("parsing_error")
    return result, None


async def invoke_structured_async(
    llm,
    messages: list[BaseMessage],
    schema: type[T],
    *,
    max_retries: int = 1,
) -> StageResult[T]:
    """Invoke a structured-output model with one repair retry and transient retries."""
    try:
        structured = llm.with_structured_output(schema, include_raw=True)
    except Exception as exc:  # noqa: BLE001 - provider/schema setup failure
        return StageResult(
            value=None,
            usage=CallUsage(),
            error=f"Structured output setup failed: {type(exc).__name__}: {exc}",
        )
    total = CallUsage()
    parse_attempts = 0
    transient_attempts = 0
    current_messages = list(messages)

    while True:
        started = time.perf_counter()
        try:
            result = await structured.ainvoke(current_messages)
        except Exception as exc:  # noqa: BLE001 - converted into a stage error
            duration_ms = int((time.perf_counter() - started) * 1000)
            total = total.merged(CallUsage(calls=1, duration_ms=duration_ms))
            if _is_transient(exc) and transient_attempts < 2:
                transient_attempts += 1
                await asyncio.sleep(2**transient_attempts)
                continue
            return StageResult(
                value=None,
                usage=total,
                error=f"{type(exc).__name__}: {exc}",
            )

        duration_ms = int((time.perf_counter() - started) * 1000)
        raw = result.get("raw") if isinstance(result, dict) else None
        try:
            total = total.merged(_usage_from_raw(raw, duration_ms))
            parsed, parsing_error = _parse_result(result)
        except Exception as exc:  # noqa: BLE001 - malformed provider payload
            total = total.merged(CallUsage(calls=1, duration_ms=duration_ms))
            return StageResult(
                value=None,
                usage=total,
                error=f"Structured output payload failed: {type(exc).__name__}: {exc}",
            )

        if parsed is not None and parsing_error is None:
            return StageResult(value=parsed, usage=total)

        parse_attempts += 1
        if parse_attempts <= max_retries:
            current_messages = [
                *current_messages,
                HumanMessage(
                    content=(
                        "Respons sebelumnya tidak valid. Kembalikan hanya struktur yang "
                        "diminta, tanpa teks tambahan atau pagar kode."
                    )
                ),
            ]
            continue

        return StageResult(
            value=None,
            usage=total,
            error=f"Structured output parse failed: {parsing_error}",
        )


def _messages(system: str, human: str) -> list[BaseMessage]:
    return [SystemMessage(content=system), HumanMessage(content=human)]


async def absorb_member(
    llm,
    member: Member,
    agenda: Agenda,
    routing: Routing,
    commission: Commission | None,
) -> StageResult[Absorption]:
    """Run one member's pre-meeting analysis."""
    result = await invoke_structured_async(
        llm,
        _messages(
            prompts.SYSTEM_ABSORB,
            prompts.absorb_prompt(member, agenda, routing, commission),
        ),
        AbsorptionDraft,
    )
    if result.value is None:
        absorption = Absorption(
            member_id=member.id,
            relevance="Rendah",
            stance="Netral",
            constituency_impact="Data tidak tersedia.",
            key_points=["Data tidak tersedia.", "Perlu klarifikasi."],
            critical_question="",
            internal_notes="",
            opening_statement="",
            error=result.error,
            usage=result.usage,
        )
        return StageResult(value=absorption, usage=result.usage, error=result.error)

    absorption = Absorption(
        member_id=member.id,
        **result.value.model_dump(),
        usage=result.usage,
    )
    return StageResult(value=absorption, usage=result.usage)


async def compile_briefing(
    llm,
    agenda: Agenda,
    routing: Routing,
    absorptions: list[Absorption],
    committee: Committee,
    members: list[Member],
) -> StageResult[Briefing]:
    """Synthesise the member analyses into a secretariat briefing."""
    return await invoke_structured_async(
        llm,
        _messages(
            prompts.SYSTEM_COMPILE,
            prompts.compile_prompt(agenda, routing, absorptions, committee, members),
        ),
        Briefing,
    )


async def chair_open(
    llm,
    chair: Member,
    agenda: Agenda,
    routing: Routing,
    briefing: Briefing,
    committee: Committee,
    members: list[Member],
) -> StageResult[ChairOpening]:
    """Generate the chair's opening remarks."""
    return await invoke_structured_async(
        llm,
        _messages(
            prompts.SYSTEM_CHAIR,
            prompts.chair_open_prompt(chair, agenda, routing, briefing, committee, members),
        ),
        ChairOpening,
    )


def _resolve_member_id(name: str, prior_members: list[Member]) -> int | None:
    """Resolve only against prior speakers and only when the match is unique."""
    needle = str(name).casefold().strip()
    if not needle:
        return None

    exact = [member for member in prior_members if needle == member.name.casefold()]
    if len(exact) == 1:
        return exact[0].id

    last = needle.split()[-1]
    last_matches = [
        member for member in prior_members if member.name.casefold().split()[-1] == last
    ]
    if len(last_matches) == 1:
        return last_matches[0].id

    first_matches = [
        member for member in prior_members if member.name.casefold().split()[0] == needle
    ]
    if len(first_matches) == 1:
        return first_matches[0].id

    contains = [member for member in prior_members if needle in member.name.casefold()]
    if len(contains) == 1:
        return contains[0].id

    return None


async def debate_turn(
    llm,
    speaker: Member,
    agenda: Agenda,
    briefing: Briefing,
    transcript: list[Statement],
    round_no: int,
    members: list[Member],
) -> StageResult[Statement]:
    """Generate one sequential rebuttal that can see the prior transcript."""
    result = await invoke_structured_async(
        llm,
        _messages(
            prompts.SYSTEM_DEBATE,
            prompts.debate_prompt(
                speaker, agenda, briefing, transcript, round_no, members
            ),
        ),
        StatementDraft,
    )
    if result.value is None:
        return StageResult(value=None, usage=result.usage, error=result.error)

    prior_ids = {statement.member_id for statement in transcript}
    prior_members = [
        member for member in members if member.id in prior_ids and member.id != speaker.id
    ]
    statement = Statement(
        member_id=speaker.id,
        round=round_no,
        kind=result.value.kind,
        responds_to=_resolve_member_id(result.value.responds_to_name, prior_members),
        text=result.value.text,
        usage=result.usage,
    )
    return StageResult(value=statement, usage=result.usage)


async def chair_close(
    llm,
    chair: Member,
    agenda: Agenda,
    transcript: list[Statement],
    members: list[Member],
    absent_names: list[str] | None = None,
) -> StageResult[ChairClosing]:
    """Generate the chair's closing summary, including any absences."""
    return await invoke_structured_async(
        llm,
        _messages(
            prompts.SYSTEM_CHAIR,
            prompts.chair_close_prompt(
                chair, agenda, transcript, members, absent_names
            ),
        ),
        ChairClosing,
    )


async def decide(
    llm,
    chair: Member,
    agenda: Agenda,
    briefing: Briefing,
    transcript: list[Statement],
    members: list[Member],
) -> StageResult[Decision]:
    """Formulate the committee's decision."""
    result = await invoke_structured_async(
        llm,
        _messages(
            prompts.SYSTEM_DECISION,
            prompts.decision_prompt(chair, agenda, briefing, transcript, members),
        ),
        DecisionDraft,
    )
    if result.value is None:
        return StageResult(value=None, usage=result.usage, error=result.error)
    payload = result.value.model_dump()
    payload["faction_positions"] = {
        item["faction"]: item["position"] for item in payload["faction_positions"]
    }
    return StageResult(
        value=Decision(**payload),
        usage=result.usage,
        error=result.error,
    )


async def follow_up(
    llm,
    chair: Member,
    agenda: Agenda,
    decision: Decision,
    transcript: list[Statement],
    members: list[Member],
) -> StageResult[FollowUp]:
    """Generate the follow-up plan and enforce the disclaimer."""
    result = await invoke_structured_async(
        llm,
        _messages(
            prompts.SYSTEM_FOLLOWUP,
            prompts.followup_prompt(chair, agenda, decision, transcript, members),
        ),
        FollowUpDraft,
    )
    if result.value is None:
        return StageResult(value=None, usage=result.usage, error=result.error)
    payload = result.value.model_dump()
    payload["disclaimer"] = FOLLOWUP_DISCLAIMER
    return StageResult(
        value=FollowUp(**payload),
        usage=result.usage,
        error=result.error,
    )


async def verify(
    llm,
    agenda: Agenda,
    decision: Decision | None,
    follow_up_value: FollowUp | None,
    transcript: list[Statement],
    members: list[Member],
) -> StageResult[Verification]:
    """Audit the decision and follow-up against the transcript."""
    return await invoke_structured_async(
        llm,
        _messages(
            prompts.SYSTEM_VERIFY,
            prompts.verify_prompt(
                agenda, decision, follow_up_value, transcript, members
            ),
        ),
        Verification,
    )
