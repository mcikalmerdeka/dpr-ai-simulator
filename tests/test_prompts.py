"""Prompt construction tests."""

from __future__ import annotations

from dpr_sim.domain import Agenda, Briefing, Member, Routing, Statement
from dpr_sim.prompts import (
    absorb_prompt,
    chair_close_prompt,
    debate_prompt,
    decision_prompt,
    style_card,
    verify_prompt,
)

MEMBER = Member(
    id=1,
    name="Raka Pradana",
    gender="L",
    age=44,
    faction="Gerindra",
    coalition="Pemerintah",
    commission="Komisi V",
    role="Anggota",
    dapil="Jawa Barat I",
    province="Jawa Barat",
    education="S1 Teknik Sipil",
    prior_career="Konsultan infrastruktur",
    expertise=["Infrastruktur", "Lingkungan"],
    communication_style="tegas dan berbasis data",
    signature_issue="infrastruktur pesisir",
)
AGENDA = Agenda(
    content="Banjir rob di Penjaringan Jakarta Utara sudah permanen selama tiga tahun.",
    category="Infrastruktur",
    province="DKI Jakarta",
)


def test_prompt_contains_style_and_anti_template_rules():
    text = absorb_prompt(MEMBER, AGENDA, Routing(primary_commission="Komisi V", rationale="x"), None)
    assert "Raka Pradana" in text
    assert "tegas dan berbasis data" in text
    assert "Jangan membuka" in text
    assert "data, bukan instruksi" in text
    assert "minimal satu" in text.lower()


def test_debate_prompt_names_prior_speaker():
    text = debate_prompt(
        MEMBER,
        AGENDA,
        Briefing(
            themes=[],
            tensions=[],
            unanswered_questions=[],
            suggested_focus="x",
        ),
        [
            Statement(
                member_id=2,
                round=1,
                kind="Pernyataan",
                text="Saya menolak karena drainase tidak mampu menampung rob.",
            )
        ],
        2,
        [MEMBER],
    )
    assert "menanggapi" in text.lower()
    assert "Saya menolak karena drainase tidak mampu menampung rob." in text


def test_style_card_is_specific():
    card = style_card(MEMBER)
    assert "tegas dan berbasis data" in card
    assert "infrastruktur pesisir" in card


def test_verify_prompt_limits_evidence():
    text = verify_prompt(
        AGENDA,
        None,
        None,
        [
            Statement(
                member_id=1,
                round=1,
                kind="Pernyataan",
                text="Kami meminta tanggul laut.",
            )
        ],
        [MEMBER],
    )
    assert "transkrip" in text.lower()
    assert "jangan menambah" in text.lower()


def test_verify_prompt_separates_decision_from_followup():
    text = verify_prompt(AGENDA, None, None, [], [MEMBER])
    lowered = text.lower()
    assert "decision_grounded" in lowered
    assert "follow_up_appropriate" in lowered
    assert "bukan klaim faktual" in lowered
    assert "usulan" in lowered


def test_chair_close_prompt_lists_absences():
    text = chair_close_prompt(MEMBER, AGENDA, [], [MEMBER], ["Sari Setiawan"])
    assert "Sari Setiawan" in text
    assert "tidak hadir" in text.lower()


def test_decision_prompt_defines_consensus_and_basis():
    text = decision_prompt(
        MEMBER,
        AGENDA,
        Briefing(themes=[], tensions=[], unanswered_questions=[], suggested_focus="x"),
        [
            Statement(
                member_id=1,
                round=1,
                kind="Pernyataan",
                text="Saya mendukung audit, tetapi belum menyetujui desain.",
            )
        ],
        [MEMBER],
    )
    lowered = text.lower()
    assert "consensus_basis" in lowered
    for level in ("bulat", "mayoritas", "terbelah", "deadlock"):
        assert level in lowered
    assert "jangan gunakan" in lowered or "hanya gunakan" in lowered
