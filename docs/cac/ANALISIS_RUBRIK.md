# Analisis terhadap rubrik penyisihan — 28 Nov 2026

Rubrik (slide TM, `CEK_RULEBOOK.md` #14): perumusan masalah 15%, data 20%, implementasi ML 25%, evaluasi 20%,
inovasi dan dampak 20%. Skor adalah perkiraan jujur tim (0–100), bukan nilai juri. Kolom "sesudah" diisi di
bagian akhir dokumen setelah putaran 28 Nov selesai.

## A. Kondisi awal (cek 28 Nov, 12:00–12:30 WIB)

| Cek | Hasil |
| --- | --- |
| CI GitHub Actions, commit `09d4d18` | hijau (3 job) |
| `make test` (ML) | 95 lulus |
| `npm test` (web) | 600 lulus, 50 berkas |
| `npm run build` | lulus |
| `check_numbers.py` | 0 angka tanpa sumber |
| Produksi `/`, `/metodologi`, `/login`, `/student/join` | 200, teks kunci ada |
| PIN `826730` | diterima, daftar 32 siswa demo tampil |
| Login akun guru tes (`gurutes@remediaide.id`, dibuat hari ini, sekolah seed, bukan akun juri) | berhasil; kelas demo juri tidak terlihat (isolasi sekolah benar, 404) |
| Login juri | **tidak bisa dicek**: berkas `~/Desktop/RAHASIA_password_juri.txt` tidak ada lagi di laptop |

**Jalur siswa baru (A3), dicek dari kode produksi** (`src/lib/ml/pipeline.ts`, `src/components/teacher/MlModePanel.tsx`):
`ML_SERVICE_URL` kosong → `runMlDiagnosis` langsung kembali tanpa hasil → guru hanya melihat **aturan v1**, plus tombol
opsional "Hitung di perangkat (L1 saja)" (LightGBM ONNX di browser). Tidak ada Lapis 2, Lapis 3, himpunan conformal,
atau antrean "Perlu dicek guru". Tiga lapis hanya terlihat di kelas demo yang dihitung sebelumnya (D-28).

## B. Skor per kriteria (sebelum putaran ini)

| Kriteria (bobot) | Skor | Bukti terkuat | Kelemahan yang akan diserang juri |
| --- | --- | --- | --- |
| Perumusan masalah (15%) | 80 | `ml/REPORT.md` §1: aturan CRI v1 diuji pada data nyata dan gagal (salah kelompok 45,1% test, `ml/reports/tables/headline.json`); SDG 4.1/10.2 | Data Eedi dari Inggris, bukan Indonesia (serangan e). Label "kuadran masa depan" adalah proxy (c) |
| Data (20%) | 75 | Split per siswa dan per soal dikunci (D-04, D-06), tes leakage, `ml/DATA_CARD.md`, dataset MAP-ID publik di HF + Kaggle, QA 100 sampel (`translation_qa.csv`) | Terjemahan mesin: 20/100 kesalahan berat (e). Belum ada skor kualitas per baris. Eedi tidak bisa dibagikan ulang (ND) |
| Implementasi ML (25%) | 72 | CO-KT 5 seed, mDeBERTa, L3 conformal + defer, layanan FastAPI teruji, notebook Colab | **Tiga lapis tidak live** (a): juri yang mencoba web hanya melihat aturan v1 + L1 browser. SHAP menjelaskan LightGBM, bukan CO-KT (f) |
| Evaluasi (20%) | 82 | Test disegel satu kali (`TEST_OPENED.json`), CI bootstrap per siswa, pembanding kuat B1b, E1–E8, analisis error, angka negatif dilaporkan | Recall Miskonsepsi test lebih rendah dari aturan v1, 36,8% vs 40,0% (b). Fairness: kuartil 1 vs 4 = 0,457 vs 0,201 (CV, `E6_fairness_final_cv.csv`), belum dibandingkan dengan selisih aturan v1 di CV (d). Defer 20% hanya menurunkan 18,5% (< target 25%) |
| Inovasi dan dampak (20%) | 70 | Keyakinan + opsi + jeda dalam satu transformer (CO-KT); deteksi "benar tapi nalarnya keliru" yang mustahil bagi aturan v1; antrean guru | Dampak belum terbukti di kelas: pilot belum jalan (c). Produk live belum menunjukkan inovasinya (a) |
| **Total tertimbang** | **75,4** | | |

Perhitungan total: 0,15·80 + 0,20·75 + 0,25·72 + 0,20·82 + 0,20·70 = 75,4.

## C. Daftar serangan juri dan rencana hari ini

| # | Serangan | Bisa ditutup hari ini? | Lewat |
| --- | --- | --- | --- |
| a | Layanan ML tidak live; juri hanya melihat aturan v1 + L1 browser | **Ya, target utama** | C (P0): jalur edge tanpa server berbayar: L1 CO-KT ONNX + L2 TF-IDF dwibahasa + L3 di TypeScript |
| b | Recall Miskonsepsi test < aturan v1 (36,8% vs 40,0%) | Sebagian | D1: toggle guru "Utamakan menangkap miskonsepsi" (w_M = 1,5 dari D-26, CV). Angka test tetap apa adanya; opsi ini belum diuji di test |
| c | Label kuadran masa depan = proxy, belum ada validasi guru | Sebagian (narasi + analisis murah) | D3: konsistensi pola distraktor di CV (D-31). Validasi guru tetap menunggu pilot → "Yang belum berhasil" |
| d | Fairness kuartil 1 vs 4; apakah ML memperkecil atau memperbesar kesenjangan dibanding aturan v1 | Ya (analisis), sebagian (perbaikan) | D2: salah kelompok B0 vs CO-KT per kelompok + Mondrian conformal per kuartil (D-30, CV) |
| e | Data Eedi berbahasa Inggris dan dari Inggris; relevansi Indonesia hanya lewat terjemahan | Sebagian | C2 (L2 dilatih EN + ID). E1 skor terjemahan balik per baris (jika sempat). Sisanya narasi jujur: pilot Indonesia |
| f | SHAP menjelaskan LightGBM, bukan CO-KT | Tidak | Narasi jujur: penjelas terpisah sudah diungkap (D-18); jawaban tanya-jawab: kesesuaian keputusan kedua model |
| g | (tambahan) Bobot CO-KT turunan Eedi tidak bisa diperiksa publik; L1 ONNX di `public/models` justru bisa diunduh siapa saja | Ya | C4: pindahkan bobot ke penyimpanan privat, sajikan lewat rute yang mewajibkan login guru |
| h | (tambahan) Model edge berbeda dari model yang dievaluasi di test | Narasi + uji paritas | C1/C3: paritas ONNX vs PyTorch dan TS vs Python; label versi `rmd2-edge-…` di UI |
| i | (tambahan) Pertanyaan orisinalitas: aplikasi v1 pernah ikut lomba lain | Tidak (urusan panitia) | Sudah ditulis terbuka di README "Riwayat" dan `CEK_RULEBOOK.md` #9 |

Yang hanya bisa dijawab dengan narasi jujur: c (validasi guru), e (data Indonesia asli), f (penjelas terpisah), i.

## D. Sesudah putaran 28 Nov (diisi setelah C–E)

| Kriteria (bobot) | Sebelum | Sesudah | Apa yang berubah (bukti) |
| --- | --- | --- | --- |
| Perumusan masalah (15%) | 80 | 81 | Narasi biaya dan konektivitas sekolah Indonesia didukung angka terukur jalur edge (`E7_edge_latency_local.json`) |
| Data (20%) | 75 | 79 | Skor kualitas terjemahan per baris + flag `low_quality` di MAP-ID (D-33, `E1_map_id_backtranslation_qa.json`), L2 dilatih pada data Indonesia (D-29b) |
| Implementasi ML (25%) | 72 | 84 | Tiga lapis live di produksi tanpa server berbayar (D-29): CO-KT ONNX (paritas |Δp| < 1e-4), L2 dwibahasa di TypeScript (top-3 identik 500/500 kalimat), L3 TS (himpunan & defer identik 100%), e2e preview lulus; bobot Eedi di penyimpanan privat terenkripsi |
| Evaluasi (20%) | 82 | 86 | Fairness relatif aturan v1 dengan CI (D-30), Mondrian conformal per kuartil (hasil negatif dilaporkan), validitas proxy (D-31), L2 dwibahasa dievaluasi di lipatan yang tidak dipakai memilih |
| Inovasi dan dampak (20%) | 70 | 78 | Juri bisa mencoba tiga lapis sendiri; opsi guru "Utamakan menangkap miskonsepsi" (D-32); Colab 1 menit untuk alasan berbahasa Indonesia |
| **Total tertimbang** | **75,4** | **81,8** | 0,15·81 + 0,20·79 + 0,25·84 + 0,20·86 + 0,20·78 |

Serangan yang masih terbuka: c (label guru, menunggu pilot), e (data siswa Indonesia asli), f (SHAP menjelaskan
LightGBM; di jalur edge tidak ada alasan SHAP sama sekali), dan kesenjangan antar-kuartil yang tidak menyempit (D-30).

## E. Bukti yang bisa diklik per kriteria (28 Nov malam, v1.1.2)

| Kriteria | Bukti di README (bagian) | Berkas |
| --- | --- | --- |
| Perumusan masalah | "Masalahnya" di layar pertama, "Yang kami temukan" | [`headline.json`](../../ml/reports/tables/headline.json), [REPORT §1](../../ml/REPORT.md) |
| Data | tabel "Data", dataset MAP-ID v2 | [DATA_CARD](../../ml/DATA_CARD.md), [`E1_map_id_backtranslation_qa.json`](../../ml/reports/tables/E1_map_id_backtranslation_qa.json), [Hugging Face](https://huggingface.co/datasets/avlfarizii/remediaide-map-id) |
| Implementasi ML | "Cara kerjanya" (jalur edge), "Coba dalam 2 menit" | [`src/lib/ml/edge.ts`](../../src/lib/ml/edge.ts), [`edge.parity.test.ts`](../../src/lib/ml/__tests__/edge.parity.test.ts), [MODEL_CARD](../../ml/MODEL_CARD.md) |
| Evaluasi | "Yang kami temukan", "Yang belum berhasil", "Analisis tambahan setelah test disegel" | [RESULTS](../../ml/reports/RESULTS.md), [`E6_fairness_vs_b0_cv.csv`](../../ml/reports/tables/E6_fairness_vs_b0_cv.csv), [`TEST_OPENED.json`](../../ml/reports/TEST_OPENED.json) |
| Inovasi dan dampak | "Cara kerjanya" (Rp0 server ML, 0,51 detik), opsi guru | [`E7_edge_latency_vercel.json`](../../ml/reports/tables/E7_edge_latency_vercel.json), [REPORT §5](../../ml/REPORT.md) |

Perubahan v1.1.2 tidak mengubah skor perkiraan (81,8); yang berubah adalah kemudahan juri menemukan bukti: README kini
menjawab masalah, solusi, bukti, dan cara mencoba di layar pertama, dan landing page memuat 45,1% → 34,7% serta tombol
"Coba sebagai juri".
