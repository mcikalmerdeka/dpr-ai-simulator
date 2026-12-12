"""Shared domain factories for tests."""

from __future__ import annotations

from datetime import datetime

from dpr_sim.domain import (
    Absorption,
    Agenda,
    Briefing,
    ChairClosing,
    ChairOpening,
    Committee,
    CouncilSession,
    Decision,
    FollowUp,
    Member,
    Participant,
    Routing,
    SessionMetrics,
    StageMetrics,
    Statement,
    Verification,
)


def fake_member(member_id: int = 1, name: str = "Raka Pradana", is_chair: bool = False) -> Member:
    return Member(
        id=member_id,
        name=name,
        gender="L",
        age=44,
        faction="Gerindra",
        coalition="Pemerintah",
        commission="Komisi V",
        role="Ketua" if is_chair else "Anggota",
        dapil="Jawa Barat I",
        province="Jawa Barat",
        education="S1 Teknik Sipil",
        prior_career="Konsultan infrastruktur",
        expertise=["Infrastruktur", "Lingkungan"],
        communication_style="tegas dan berbasis data",
        signature_issue="infrastruktur pesisir",
    )


def fake_council_session() -> CouncilSession:
    chair = fake_member(1, "Raka Pradana", is_chair=True)
    member = fake_member(2, "Sari Setiawan")
    agenda = Agenda(
        content="Banjir rob di Penjaringan Jakarta Utara sudah permanen selama tiga tahun.",
        category="Infrastruktur",
        province="DKI Jakarta",
    )
    committee = Committee(
        participants=[
            Participant(member_id=1, is_chair=True, selection_reason="Ketua Komisi V"),
            Participant(member_id=2, is_chair=False, selection_reason="Komisi V · DKI Jakarta"),
        ],
        rationale="Komite dua orang.",
    )
    return CouncilSession(
        id="session-1",
        agenda=agenda,
        routing=Routing(
            primary_commission="Komisi V",
            rationale="BAM memetakan Infrastruktur ke Komisi V.",
        ),
        committee=committee,
        members=[chair, member],
        absorptions=[
            Absorption(
                member_id=2,
                relevance="Tinggi",
                stance="Menolak",
                constituency_impact="Warga terdampak.",
                key_points=["drainase", "pompa"],
                critical_question="Apa status pompa?",
                internal_notes="n",
                opening_statement="Saya menolak karena pompa tidak berfungsi.",
            )
        ],
        briefing=Briefing(
            themes=["infrastruktur"],
            tensions=["anggaran"],
            unanswered_questions=["status pompa"],
            suggested_focus="audit pompa",
        ),
        chair_opening=ChairOpening(remarks="Sidang dibuka."),
        statements=[
            Statement(
                member_id=2,
                round=1,
                kind="Pernyataan",
                text="Saya menolak karena pompa tidak berfungsi.",
            )
        ],
        chair_closing=ChairClosing(
            summary="Sidang ditutup.",
            points_of_agreement=["audit"],
            points_of_disagreement=["anggaran"],
            instructions="draft",
        ),
        decision=Decision(
            consensus="Mayoritas",
            consensus_basis="Satu anggota mendukung audit, satu meminta anggaran.",
            summary="Audit pompa.",
            agreed_points=["audit"],
            unresolved_issues=["anggaran"],
            minority_notes="",
            faction_positions={"Gerindra": "Setuju"},
        ),
        follow_up=FollowUp(
            mechanism="RDP",
            steps=["Panggil PUPR"],
            timeline="3 bulan",
            success_indicators=["pompa berfungsi"],
            budget_range="Rp 1-2 miliar",
            budget_assumptions=["harga pasar"],
            funding_sources=["APBN"],
            stakeholders=["PUPR"],
            risks=["cuaca"],
        ),
        verification=Verification(
            decision_grounded=True,
            follow_up_appropriate=True,
            confidence=0.8,
            unsupported_claims=[],
            issues=[],
            notes="ok",
        ),
        metrics=SessionMetrics(
            stages=[
                StageMetrics(
                    stage="absorb",
                    calls=1,
                    prompt_tokens=10,
                    completion_tokens=5,
                    total_tokens=15,
                    duration_ms=100,
                )
            ],
            total_calls=1,
            prompt_tokens=10,
            completion_tokens=5,
            total_tokens=15,
            duration_ms=100,
        ),
        created_at=datetime(2026, 12, 11, 10, 0),
        status="complete",
    )
