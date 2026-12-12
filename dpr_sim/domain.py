"""Pydantic domain models for the DPR simulation."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from .config import MAX_AGENDA_CHARS

Coalition = Literal["Pemerintah", "Oposisi"]
Priority = Literal["Tinggi", "Sedang", "Rendah"]
Relevance = Literal["Tinggi", "Sedang", "Rendah"]
Stance = Literal["Mendukung", "Mengkritisi", "Menolak", "Netral"]
Consensus = Literal["Bulat", "Mayoritas", "Terbelah", "Deadlock"]
StatementKind = Literal["Pernyataan", "Sanggahan", "Dukungan", "Klarifikasi", "Pertanyaan"]
SessionStatus = Literal["draft", "running", "complete", "error"]
Role = Literal["Ketua", "Wakil Ketua", "Sekretaris", "Anggota"]
EventType = Literal[
    "session_started",
    "stage_started",
    "stage_completed",
    "member_absorbed",
    "statement",
    "session_completed",
    "error",
]

FOLLOWUP_DISCLAIMER = "Estimasi indikatif, bukan angka resmi."


class Faction(BaseModel):
    """A 2024 DPR faction and its coalition status."""

    id: str
    name: str
    seats: int = Field(ge=0)
    coalition: Coalition
    ideology: str
    color: str


class Commission(BaseModel):
    """A DPR commission and its policy scope."""

    id: str
    name: str
    scope: list[str] = Field(min_length=1)
    partners: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)


class Dapil(BaseModel):
    """An electoral district within a province."""

    name: str
    seats: int = Field(gt=0)


class Province(BaseModel):
    """A province with its DPR seat and dapil allocation."""

    name: str
    seats: int = Field(gt=0)
    dapil_count: int = Field(gt=0)
    dapils: list[Dapil] = Field(default_factory=list)


class Member(BaseModel):
    """A fictional DPR member persona."""

    id: int = Field(gt=0)
    name: str
    gender: Literal["L", "P"]
    age: int = Field(ge=25, le=80)
    faction: str
    coalition: Coalition
    commission: str
    role: Role
    dapil: str
    province: str
    education: str
    prior_career: str
    expertise: list[str] = Field(min_length=2)
    communication_style: str
    signature_issue: str


class Agenda(BaseModel):
    """A citizen aspiration submitted to BAM."""

    content: str = Field(min_length=20, max_length=MAX_AGENDA_CHARS)
    category: str = Field(min_length=1)
    province: str = Field(min_length=1)
    priority: Priority = "Tinggi"

    @property
    def title(self) -> str:
        for line in self.content.splitlines():
            cleaned = line.strip()
            if cleaned:
                return cleaned[:80]
        return "Aspirasi tanpa judul"


class Routing(BaseModel):
    """BAM's mapping from an agenda to the relevant commissions."""

    primary_commission: str
    secondary_commission: str | None = None
    rationale: str


class Participant(BaseModel):
    """A selected committee participant."""

    member_id: int = Field(gt=0)
    is_chair: bool = False
    selection_reason: str


class Committee(BaseModel):
    """The committee selected for one agenda."""

    participants: list[Participant] = Field(min_length=2)
    rationale: str

    @property
    def chair_id(self) -> int:
        for participant in self.participants:
            if participant.is_chair:
                return participant.member_id
        raise ValueError("Committee has no chair")

    @property
    def member_ids(self) -> list[int]:
        return [p.member_id for p in self.participants if not p.is_chair]


class CallUsage(BaseModel):
    """Token, call, and duration accounting for one or more model calls."""

    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    duration_ms: int = 0

    def merged(self, other: "CallUsage") -> "CallUsage":
        return CallUsage(
            calls=self.calls + other.calls,
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
            total_tokens=self.total_tokens + other.total_tokens,
            duration_ms=self.duration_ms + other.duration_ms,
        )


class StageMetrics(BaseModel):
    """Usage and errors for one pipeline stage."""

    stage: str
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    duration_ms: int = 0
    errors: list[str] = Field(default_factory=list)


class SessionMetrics(BaseModel):
    """Aggregate usage for a completed session."""

    stages: list[StageMetrics] = Field(default_factory=list)
    total_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    duration_ms: int = 0
    estimated_cost_usd: float | None = None

    def add_stage(self, stage: StageMetrics) -> None:
        self.stages.append(stage)
        self.total_calls += stage.calls
        self.prompt_tokens += stage.prompt_tokens
        self.completion_tokens += stage.completion_tokens
        self.total_tokens += stage.total_tokens
        self.duration_ms += stage.duration_ms


class AbsorptionDraft(BaseModel):
    """The model-authored part of a member's pre-meeting analysis."""

    relevance: Relevance
    stance: Stance
    constituency_impact: str
    key_points: list[str] = Field(min_length=2, max_length=4)
    critical_question: str
    internal_notes: str
    opening_statement: str


class Absorption(AbsorptionDraft):
    """A member's pre-meeting analysis plus bookkeeping."""

    member_id: int = Field(gt=0)
    error: str | None = None
    usage: CallUsage = Field(default_factory=CallUsage)


class Briefing(BaseModel):
    """The secretariat's synthesis of all member analyses."""

    themes: list[str]
    tensions: list[str]
    unanswered_questions: list[str]
    suggested_focus: str


class ChairOpening(BaseModel):
    """The chair's opening remarks."""

    remarks: str


class StatementDraft(BaseModel):
    """A spoken intervention before member-name resolution."""

    kind: StatementKind
    responds_to_name: str
    text: str


class Statement(BaseModel):
    """A spoken intervention in the transcript."""

    member_id: int = Field(gt=0)
    round: int = Field(ge=1, le=2)
    kind: StatementKind
    responds_to: int | None = None
    text: str
    usage: CallUsage = Field(default_factory=CallUsage)


class ChairClosing(BaseModel):
    """The chair's closing summary."""

    summary: str
    points_of_agreement: list[str]
    points_of_disagreement: list[str]
    instructions: str


class FactionPosition(BaseModel):
    """One faction's position, strict-schema friendly."""

    faction: str
    position: str


class DecisionDraft(BaseModel):
    """The model-authored decision, strict-schema friendly."""

    consensus: Consensus
    consensus_basis: str = Field(min_length=1)
    summary: str
    agreed_points: list[str]
    unresolved_issues: list[str]
    minority_notes: str
    faction_positions: list[FactionPosition]


class Decision(BaseModel):
    """The committee's formal formulation."""

    consensus: Consensus
    consensus_basis: str = Field(min_length=1)
    summary: str
    agreed_points: list[str]
    unresolved_issues: list[str]
    minority_notes: str
    faction_positions: dict[str, str] = Field(default_factory=dict)


class FollowUpDraft(BaseModel):
    """The model-authored part of the follow-up plan."""

    mechanism: str
    steps: list[str]
    timeline: str
    success_indicators: list[str]
    budget_range: str
    budget_assumptions: list[str]
    funding_sources: list[str]
    stakeholders: list[str]
    risks: list[str]


class FollowUp(FollowUpDraft):
    """The follow-up plan plus the fixed disclaimer."""

    disclaimer: str = FOLLOWUP_DISCLAIMER


class Verification(BaseModel):
    """An audit with separate decision-fact and follow-up axes."""

    decision_grounded: bool
    follow_up_appropriate: bool
    confidence: float = Field(ge=0, le=1)
    unsupported_claims: list[str]
    issues: list[str]
    notes: str


class CouncilSession(BaseModel):
    """The complete, self-contained record of one simulated hearing."""

    id: str
    agenda: Agenda
    routing: Routing
    committee: Committee
    members: list[Member]
    absorptions: list[Absorption] = Field(default_factory=list)
    briefing: Briefing | None = None
    chair_opening: ChairOpening | None = None
    statements: list[Statement] = Field(default_factory=list)
    chair_closing: ChairClosing | None = None
    decision: Decision | None = None
    follow_up: FollowUp | None = None
    verification: Verification | None = None
    metrics: SessionMetrics = Field(default_factory=SessionMetrics)
    created_at: datetime = Field(default_factory=datetime.now)
    status: SessionStatus = "draft"
    error: str | None = None

    @field_validator("members")
    @classmethod
    def _members_not_empty(cls, value: list[Member]) -> list[Member]:
        if not value:
            raise ValueError("A session must contain at least one member snapshot")
        return value


class PipelineEvent(BaseModel):
    """One streamed event from the simulation pipeline."""

    type: EventType
    stage: str = ""
    message: str = ""
    data: dict[str, Any] = Field(default_factory=dict)
