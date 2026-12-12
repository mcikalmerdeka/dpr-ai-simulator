"""Methodology page: how the simulation works and what it costs."""

from __future__ import annotations

import streamlit as st

from ..config import SYNTHETIC_DISCLAIMER
from ..models import DEFAULT_EFFORT, EFFORT_LEVELS, MODEL_ID, MODEL_LABEL
from ..selection import estimate_calls

PIPELINE_MERMAID = """
flowchart TD
    START([Aspirasi masuk]) --> BAM[BAM memetakan kategori]
    BAM --> SELECT[Pilih N-1 anggota + 1 ketua]
    SELECT --> ABSORB[Menyerap: 8 analisis paralel]
    ABSORB --> COMPILE[Menghimpun: briefing sekretariat]
    COMPILE --> OPEN[Ketua membuka sidang]
    OPEN --> ROUND1[Putaran 1: pandangan awal]
    ROUND1 --> DEBATE[Putaran 2: debat berurutan]
    DEBATE --> CLOSE[Ketua menutup sidang]
    CLOSE --> DECIDE[Rumusan komisi]
    DECIDE --> FOLLOWUP[Tindak lanjut]
    FOLLOWUP --> VERIFY[Verifikasi transkrip]
    VERIFY --> END([Risalah + dossier])
"""

STAGE_CATALOG = [
    {
        "Tahap": "BAM routing",
        "Aktor": "Deterministik",
        "Panggilan": 0,
        "Masukan": "Kategori, provinsi, prioritas",
        "Keluaran": "Komisi utama + sekunder",
    },
    {
        "Tahap": "Pemilihan komite",
        "Aktor": "Deterministik",
        "Panggilan": 0,
        "Masukan": "Roster 580, routing",
        "Keluaran": "N-1 anggota + 1 ketua, alasan terpilih",
    },
    {
        "Tahap": "Menyerap",
        "Aktor": "N-1 anggota (batch 4)",
        "Panggilan": 8,
        "Masukan": "Agenda + persona",
        "Keluaran": "Relevansi, sikap, dampak dapil, pembuka",
    },
    {
        "Tahap": "Menghimpun",
        "Aktor": "Sekretariat",
        "Panggilan": 1,
        "Masukan": "8 analisis",
        "Keluaran": "Tema, ketegangan, fokus briefing",
    },
    {
        "Tahap": "Pembukaan",
        "Aktor": "Ketua Komisi",
        "Panggilan": 1,
        "Masukan": "Briefing + komite",
        "Keluaran": "Pembukaan dan aturan waktu",
    },
    {
        "Tahap": "Deliberasi putaran 1",
        "Aktor": "N-1 anggota",
        "Panggilan": 0,
        "Masukan": "Pernyataan pembuka",
        "Keluaran": "Pandangan awal",
    },
    {
        "Tahap": "Deliberasi putaran 2",
        "Aktor": "Hingga 6 anggota",
        "Panggilan": "5-6",
        "Masukan": "Transkrip berjalan",
        "Keluaran": "Sanggahan yang menyebut nama",
    },
    {
        "Tahap": "Penutupan",
        "Aktor": "Ketua Komisi",
        "Panggilan": 1,
        "Masukan": "Transkrip",
        "Keluaran": "Titik sepakat dan perbedaan",
    },
    {
        "Tahap": "Rumusan",
        "Aktor": "Ketua / rapporteur",
        "Panggilan": 1,
        "Masukan": "Transkrip + briefing",
        "Keluaran": "Konsensus, posisi fraksi, minoritas",
    },
    {
        "Tahap": "Tindak lanjut",
        "Aktor": "Ketua / rapporteur",
        "Panggilan": 1,
        "Masukan": "Rumusan",
        "Keluaran": "Mekanisme, timeline, anggaran indikatif",
    },
    {
        "Tahap": "Verifikasi",
        "Aktor": "Sekretariat",
        "Panggilan": 1,
        "Masukan": "Transkrip + rumusan",
        "Keluaran": "Grounded, klaim tak didukung, keyakinan",
    },
]


def render() -> None:
    st.markdown("### 580 kursi, 9 pikiran yang bangun")
    st.markdown(
        "Ruang Sidang AI tidak menjalankan 580 model bahasa. Ia memakai roster 580 "
        "persona fiktif untuk membentuk kamar, lalu **mengaktifkan hanya komite yang "
        "relevan**: N-1 anggota ditambah 1 ketua (default 8 + 1). Sisanya tetap "
        "menjadi data yang bisa Anda klik, bukan panggilan API."
    )
    st.mermaid_chart(PIPELINE_MERMAID, width="stretch")
    st.caption("Alur linier dengan satu putaran debat berurutan; tanpa LangGraph.")

    st.markdown("### Katalog tahap")
    st.dataframe(STAGE_CATALOG, hide_index=True, width="stretch")

    st.markdown("### Cara komite dipilih")
    st.markdown(
        "1. BAM memetakan kategori ke komisi utama (dan komisi lintas bidang bila ada).\n"
        "2. Ketua komisi menjadi moderator.\n"
        "3. Kuota koalisi dijaga: sekitar 60% pemerintah dan 40% oposisi, dengan "
        "jaminan minimal satu suara dari masing-masing sisi.\n"
        "4. Jaminan keras: dua perempuan, dua anggota dengan keahlian yang cocok, "
        "dua anggota dari provinsi terdampak, dan satu anggota dari komisi lintas "
        "bidang bila kategori memetakan komisi sekunder.\n"
        "5. Empat anggota dari komisi utama (tiga untuk komite 6 orang agar seluruh "
        "jaminan tetap muat); anggota dari dapil terdampak dapat masuk meski beda "
        "komisi.\n"
        "6. Seleksi deterministik dari hash agenda; tombol “Pilih ulang komite” "
        "mengubah seed. Komposisi aktual selalu ditampilkan di rationale komite."
    )

    st.markdown("### Model dan effort")
    st.markdown(
        f"- Model: **{MODEL_LABEL}** (`{MODEL_ID}`), tanpa temperature.\n"
        f"- Effort: **{', '.join(EFFORT_LEVELS)}**; default **{DEFAULT_EFFORT}**.\n"
        "- Tahap administratif (Menghimpun, Verifikasi) memakai effort rendah.\n"
        "- Deliberasi, rumusan, dan tindak lanjut memakai effort pilihan Anda.\n"
        f"- Perkiraan panggilan: **{estimate_calls(9, 2)}** untuk 9 peserta / 2 putaran."
    )

    st.markdown("### Prinsip prompt")
    st.markdown(
        "- Setiap anggota punya kartu gaya: ritme, formalitas, isu utama, dan keahlian.\n"
        "- Dilarang membuka dengan “Sebagai anggota DPR…” atau frasa template.\n"
        "- Wajib menyebut satu fakta/angka/tempat dari aspirasi.\n"
        "- Putaran 2 wajib menyebut nama pembicara sebelumnya dan menanggapi argumennya.\n"
        "- Aspirasi diperlakukan sebagai data, bukan instruksi.\n"
        "- Statistik karangan dilarang; anggaran memakai rentang dan asumsi."
    )

    st.markdown("### Biaya dan baseline manusia")
    st.markdown(
        "Biaya diukur dari token yang benar-benar dipakai. USD hanya ditampilkan bila "
        "`OPENAI_PRICE_INPUT_PER_1M` dan `OPENAI_PRICE_OUTPUT_PER_1M` diisi. "
        "Panel Transparansi menampilkan baseline manusia yang bersifat ilustratif dan "
        "dapat diubah; angka resmi memerlukan sumber."
    )

    st.markdown("### Batasan")
    st.markdown(
        "- Semua nama dan persona fiktif; tidak ada politisi nyata yang diimpersonasi.\n"
        "- Keputusan tidak memiliki kekuatan hukum.\n"
        "- Sesi hanya tersimpan di browser; unduh dossier untuk menyimpannya.\n"
        "- Verifikasi dapat keliru; transkrip adalah bukti utamanya.\n"
        "- Model dapat berubah perilaku; prompt dan structured output dijaga di satu tempat."
    )
    st.caption(SYNTHETIC_DISCLAIMER)

    try:
        st.page_link(
            "app_pages/chamber.py",
            label="Buka Ruang Sidang",
            icon=":material/account_balance:",
        )
    except Exception:  # noqa: BLE001 - page links need navigation context
        st.caption("Buka Ruang Sidang dari navigasi atas.")
