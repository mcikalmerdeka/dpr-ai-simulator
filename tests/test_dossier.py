"""Markdown dossier tests."""

from __future__ import annotations

from dpr_sim.dossier import dossier_filename, render_dossier
from tests.factories import fake_council_session


def test_dossier_contains_all_sections():
    text = render_dossier(fake_council_session())
    for needle in [
        "Risalah",
        "Agenda",
        "Peserta",
        "Transkrip",
        "Keputusan",
        "Tindak Lanjut",
        "Verifikasi",
        "fiktif",
    ]:
        assert needle.lower() in text.lower()


def test_dossier_filename():
    name = dossier_filename(fake_council_session())
    assert name.startswith("risalah-2026-12-11-")
    assert name.endswith(".md")


def test_dossier_includes_errors_and_human_baseline():
    session = fake_council_session()
    session.error = "boom"
    session.metrics.stages[0].errors = ["stage boom"]
    text = render_dossier(session)
    assert "Catatan & error" in text
    assert "boom" in text
    assert "Baseline manusia ilustratif" in text
