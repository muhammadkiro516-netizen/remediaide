# RemediAide 2.0: mulai di sini

Submisi CAC Machine Learning Solution Challenge 2026. Tim: Muhammad Salman Al Farisi (ketua), Lubna Maryam,
Muhammad Farel Rizky, Universitas Pancasila.

## Ringkasan

Banyak guru memilih siswa remedial dengan aturan keyakinan 2×2 (CRI). Pada 773 siswa uji yang kami kunci sejak awal,
aturan itu salah mengelompokkan 45,1% kasus. RemediAide 2.0 menggantinya dengan tiga lapis machine learning yang membaca
riwayat jawaban dan alasan siswa, lalu menyerahkan kasus ragu ke guru; salah kelompoknya 34,7%, dan 28,3% pada kasus yang
tidak diserahkan ke guru. Ketiga lapis berjalan langsung di aplikasi web tanpa server GPU, jadi biaya server ML-nya Rp0.

## Coba dalam 2 menit

| Cara | Langkah |
| --- | --- |
| Web sebagai juri (hanya-baca) | https://remediaide.vercel.app → "Coba sebagai juri" → email `juri@remediaide.id`, password ada di formulir submisi → Sesi → hasil kelas demo → Mode AI |
| Web sebagai siswa | https://remediaide.vercel.app/student/join, PIN `826730` |
| Notebook tanpa login | https://colab.research.google.com/github/muhammadkiro516-netizen/remediaide/blob/main/ml/notebooks/00_demo_cepat.ipynb (Run all, kurang dari satu menit) |
| Video demo | [ISI: URL video] |

Kelas demo berisi data sintetis.

## Isi folder Drive ini

| Berkas | Isi |
| --- | --- |
| `00_MULAI_DI_SINI.docx` | dokumen ini |
| `01_FORMULIR_SUBMISI_teks.md` | teks yang kami isikan ke formulir submisi |
| `02_kode_remediaide-cac-penyisihan-v1.1.2.zip` | kode pada tag rilis, tanpa data Eedi dan tanpa bobot turunannya |
| `06_PitchDeck_RemediAide.pdf` | pitch deck |
| `_screenshots_deck/` | 6 tangkapan layar aplikasi produksi (1920×1080) |
| Video demo | [ISI: URL video] |

## Bukti per kriteria penilaian

| Kriteria | Bukti |
| --- | --- |
| Perumusan masalah (15%) | Aturan CRI diuji pada data nyata: salah kelompok 45,1% (`ml/reports/tables/headline.json`); laporan §1 `ml/REPORT.md` |
| Data (20%) | Kartu data `ml/DATA_CARD.md`; dataset terjemahan Indonesia MAP-ID v2 dengan skor kualitas per baris: https://huggingface.co/datasets/avlfarizii/remediaide-map-id |
| Implementasi ML (25%) | CO-KT + pembaca alasan + conformal; jalur edge di web `src/lib/ml/edge.ts` dengan uji kesetaraan terhadap Python `src/lib/ml/__tests__/edge.parity.test.ts`; kartu model `ml/MODEL_CARD.md` |
| Evaluasi (20%) | Data uji dikunci dan dibuka sekali (`ml/reports/TEST_OPENED.json`); semua hasil dengan selang kepercayaan di `ml/reports/RESULTS.md`; fairness dibanding aturan v1 `ml/reports/tables/E6_fairness_vs_b0_cv.csv` |
| Inovasi dan dampak (20%) | Diagnosis tiga lapis di web tanpa server GPU, 0,51 detik per pembuatan kelompok di produksi (`ml/reports/tables/E7_edge_latency_vercel.json`); opsi guru "Utamakan menangkap miskonsepsi" |

Semua berkas di atas ada di https://github.com/muhammadkiro516-netizen/remediaide (tag `v1.1.2-cac-penyisihan`).
Zip kode: https://github.com/muhammadkiro516-netizen/remediaide/releases/tag/v1.1.2-cac-penyisihan

## Yang belum berhasil

- Di data uji, model lebih jarang menangkap miskonsepsi dibanding aturan v1 (36,8% vs 40,0%).
- Label "kondisi tiga soal berikutnya" adalah pendekatan; pilot dengan guru sudah disiapkan tetapi belum dijalankan.
- Alasan berbahasa Indonesia masih terjemahan mesin; 20 dari 100 sampel yang kami periksa punya kesalahan berat.

## Data dan lisensi

Eedi NeurIPS 2020 (CC BY-NC-ND 4.0) tidak dibagikan ulang, termasuk bobot model turunannya; repo berisi skrip unduh dan
sha256. MAP dan terjemahan Indonesia kami berlisensi MIT. Kode berlisensi MIT. Bobot model turunan data Eedi (CC BY-NC-ND) tidak dipublikasikan, tetapi tersedia untuk verifikasi panitia atas permintaan (hubungi ketua tim).
