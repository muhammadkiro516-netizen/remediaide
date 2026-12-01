# RemediAide 2.0

![RemediAide 2.0: diagnosis miskonsepsi siswa yang tahu kapan harus bertanya ke guru](docs/assets/readme/banner.png)

[![Web live](https://img.shields.io/badge/web-live-2ea44f)](https://remediaide.vercel.app) [![Dataset Hugging Face](https://img.shields.io/badge/dataset-Hugging%20Face-ffcc4d)](https://huggingface.co/datasets/avlfarizii/remediaide-map-id) [![Lisensi MIT](https://img.shields.io/badge/lisensi-MIT-blue)](LICENSE) [![Tes 95+623 lulus](https://img.shields.io/badge/tes-95%2B623%20lulus-2ea44f)](https://github.com/muhammadkiro516-netizen/remediaide/actions/workflows/ci.yml)

| Salah kelompok: aturan v1 → RemediAide | Setelah kasus ragu ke guru | Kasus ke guru | MAP@3 alasan Indonesia (CV) |
| --- | --- | --- | --- |
| **45,1% → 34,7%** | **28,3%** | **20,6%** ke guru | **0,913** |

773 siswa uji, 20% siswa dikunci per siswa sejak awal, dibuka sekali.

**Masalahnya.** Banyak guru memilih siswa remedial dengan aturan keyakinan 2×2 (CRI). Pada 773 siswa uji yang kami kunci,
aturan itu salah mengelompokkan 45,1% kasus, dan 27,8% siswa yang ia nyatakan "Paham" ternyata belum tuntas.

**Yang kami buat.** Tiga lapis machine learning: transformer kecil yang membaca riwayat jawaban dan keyakinan, pembaca
alasan satu kalimat yang menamai miskonsepsi dalam Bahasa Indonesia, dan lapis keputusan yang menyerahkan kasus ragu ke
guru. Ketiganya berjalan langsung di aplikasi web, tanpa server GPU, jadi biaya server ML-nya Rp0.

**Buktinya.** Salah kelompok turun dari 45,1% ke **34,7%** [33,0–36,6] pada data uji yang dibuka satu kali, dan ke 28,3%
pada kasus yang tersisa setelah 20,6% kasus paling ragu diserahkan ke guru. Terhadap pembanding sederhana terkuat (40,1%), model kami 5,3 poin lebih baik.

**Coba dalam 2 menit.** Buka https://remediaide.vercel.app → "Coba sebagai juri" (`juri@remediaide.id`, password ada di
formulir) → Sesi → hasil kelas demo → **Mode AI**. Tanpa login: PIN siswa `826730`, atau
[notebook Colab](https://colab.research.google.com/github/muhammadkiro516-netizen/remediaide/blob/main/ml/notebooks/00_demo_cepat.ipynb)
yang selesai kurang dari satu menit.

![Demo: guru membuka kelas demo (data sintetis), panel "Perlu dicek guru", nama miskonsepsi, dan opsi prioritas miskonsepsi](docs/media/demo.gif)

[![CI](https://github.com/muhammadkiro516-netizen/remediaide/actions/workflows/ci.yml/badge.svg)](https://github.com/muhammadkiro516-netizen/remediaide/actions/workflows/ci.yml) [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/muhammadkiro516-netizen/remediaide/blob/main/ml/notebooks/00_demo_cepat.ipynb)
Submisi CAC Machine Learning Solution Challenge 2026 · SDG 4.1 (hasil belajar) dan SDG 10.2 (akses yang setara) ·
Tim: Muhammad Salman Al Farisi (ketua), Lubna Maryam, Muhammad Farel Rizky · Universitas Pancasila

| Coba sendiri | |
| --- | --- |
| Web (akun juri, hanya-baca) | https://remediaide.vercel.app · email `juri@remediaide.id` · password ada di formulir submisi |
| Kelas demo sebagai siswa | buka https://remediaide.vercel.app/student/join, PIN `826730` |
| Tiga lapis pada sesi baru | sesi baru didiagnosis langsung oleh aplikasi (CO-KT + pembaca alasan dwibahasa + antrean guru), tanpa server GPU ([D-29](docs/cac/DECISIONS.md)); kelas demo juri memakai hasil model server penuh yang disimpan |
| Opsi guru | "Utamakan menangkap miskonsepsi" di Mode AI, mati secara bawaan ([D-32](docs/cac/DECISIONS.md)) |
| Fairness dibanding aturan v1 | salah kelompok turun sekitar 10 poin di setiap kuartil kemampuan ([bagian di bawah](#analisis-tambahan-setelah-test-disegel-validasi-silang-28-november)) |
| Notebook 5 menit di Colab | [buka di Colab](https://colab.research.google.com/github/muhammadkiro516-netizen/remediaide/blob/main/ml/notebooks/00_demo_cepat.ipynb), tanpa GPU dan tanpa login |
| Video demo | [folder Google Drive](https://drive.google.com/drive/folders/1-Zug023ezGYF_8ur-35wXOp3bzCZxZdY?usp=drive_link) |
| Dataset terjemahan Indonesia | [Hugging Face: remediaide-map-id](https://huggingface.co/datasets/avlfarizii/remediaide-map-id) (publik, MIT; cermin [Kaggle](https://www.kaggle.com/datasets/avlsalmoon/remediaide-map-id)) |

**Isi:** [Masalahnya](#masalahnya) · [Yang kami temukan](#yang-kami-temukan) · [Cara kerjanya](#cara-kerjanya) · [Hasil per lapis](#hasil-per-lapis) · [Yang belum berhasil](#yang-belum-berhasil) · [Analisis tambahan (CV)](#analisis-tambahan-setelah-test-disegel-validasi-silang-28-november) · [Kenapa angkanya bisa dipercaya](#kenapa-angkanya-bisa-dipercaya) · [Menjalankan sendiri](#menjalankan-sendiri) · [Data](#data) · [Privasi siswa](#privasi-siswa) · [Riwayat](#riwayat)

![Salah kelompok pada 773 siswa uji: aturan v1, dua regresi logistik, dan RemediAide 2.0](docs/assets/readme/hasil_uji.png)

## Masalahnya

Di PISA 2025 hanya 17% siswa Indonesia yang mencapai Level 2 matematika, sedangkan rata-rata OECD 65%
([OECD, 2026](https://www.oecd.org/en/publications/pisa-2025-results-volume-i-country-notes_2d4ff9ea-en/indonesia_9c880f8a-en.html)).
Nilai ujian memberi tahu siapa yang salah, tetapi tidak membedakan siswa yang belum tahu dari siswa yang yakin dengan
konsep keliru. Keduanya butuh remediasi yang berbeda.

Banyak sekolah memakai Certainty of Response Index (CRI): siswa menjawab, lalu menilai seberapa yakin dia. Jawaban
benar dan yakin dianggap paham; salah tapi yakin dianggap miskonsepsi. Aturan 2×2 ini kami pakai di RemediAide v1. Saat
kami mengujinya pada data nyata, hasilnya buruk.

## Yang kami temukan

Kami menguji aturan v1 pada 773 siswa Eedi yang kami kunci sejak hari pertama dan tidak pernah dipakai untuk melatih
atau memilih model (58.963 kasus). "Salah kelompok" berarti siswa dimasukkan ke kelompok remediasi yang tidak sesuai
dengan kondisinya tiga soal berikutnya.

| Pendekatan | Salah kelompok (lebih kecil lebih baik) |
| --- | --- |
| Aturan CRI v1 | 45,1% [43,1–46,9] |
| Regresi logistik, hanya melihat kesulitan soal | 42,9% [40,3–45,8] |
| Regresi logistik, kesulitan soal + riwayat konsep | 40,1% [38,0–42,2] |
| **RemediAide 2.0** | **34,7% [33,0–36,6]** |
| RemediAide 2.0, setelah 20,6% kasus paling ragu diserahkan ke guru | **28,3%** pada kasus yang tersisa (aturan v1 di kasus yang sama: 39,2%) |

Terhadap pembanding sederhana yang paling kuat (40,1%), model kami masih lebih baik 5,3 poin [4,8–5,9]. Aturan v1
bahkan kalah dari model yang cuma melihat kesulitan soal, walaupun model itu hampir selalu menebak "Paham". Lebih dari seperempat siswa yang dia
nyatakan "Paham" (27,8%) justru belum tuntas di soal berikutnya, jadi mereka tidak pernah mendapat remediasi.

Sumber: [`ml/reports/tables/headline.json`](ml/reports/tables/headline.json), [`L1_test.csv`](ml/reports/tables/L1_test.csv),
[`E1_b0_test.csv`](ml/reports/tables/E1_b0_test.csv). Angka dalam kurung adalah selang kepercayaan 95% dari bootstrap per siswa.

## Cara kerjanya

![Tiga lapis ML, lalu guru](docs/assets/readme/arsitektur.png)

Siswa menjawab soal pilihan ganda di HP, menggeser tingkat keyakinan 0–5, dan pada beberapa soal menulis alasan satu
kalimat. Dari situ ada tiga lapis model:

- **Lapis 1 membaca riwayat.** Transformer kecil (CO-KT) memprediksi kondisi siswa di soal berikutnya pada konsep yang
  sama. Ia membaca urutan jawaban, keyakinan, opsi yang dipilih, dan jeda waktu, tidak hanya satu jawaban terakhir.
- **Lapis 2 membaca alasan siswa** dan menamai miskonsepsinya, misalnya "angka yang lebih panjang dianggap lebih besar".
  Lapis ini juga menangkap siswa yang menjawab benar dengan nalar keliru, kasus yang mustahil ditangkap aturan v1.
- **Lapis 3 memutuskan kapan model harus diam.** Kasus yang terlalu meragukan tidak ditebak; kasus itu masuk panel
  "Perlu dicek guru".

Kalau model gagal dimuat, aplikasi tetap jalan dengan aturan v1. Di https://remediaide.vercel.app tidak ada server ML
terpisah. Sejak 28 November, ketiga lapis berjalan di dalam aplikasi web itu sendiri (jalur edge, [D-29](docs/cac/DECISIONS.md)):
CO-KT diekspor ke ONNX dan hasilnya sama dengan PyTorch (selisih peluang maksimum di bawah 0,0001), Lapis 2 memakai TF-IDF
yang dilatih pada alasan Inggris dan terjemahan Indonesianya, dan Lapis 3 ditulis ulang di TypeScript dengan keputusan
yang identik dengan Python. Ukuran model 8,91 MB (CO-KT) dan 1,11 MB (Lapis 2). Satu kelas 32 siswa × 15 soal selesai
dalam 61 ms di CPU laptop ([`E7_edge_latency_local.json`](ml/reports/tables/E7_edge_latency_local.json)). Di produksi (remediaide.vercel.app), tombol "Generate Kelompok Remedial" (aturan v1 + tiga lapis + simpan ke database) selesai dalam 0,51 detik
(p50; p95 0,57 detik), atau 3,4 detik pada panggilan pertama saat model dimuat; di uji preview Vercel 0,72 detik (p95 0,80 detik) ([`E7_edge_latency_vercel.json`](ml/reports/tables/E7_edge_latency_vercel.json)). Tidak perlu GPU
atau server tambahan, sehingga bisa dipakai sekolah dengan biaya dan internet terbatas. Kelas demo juri tetap memakai
hasil model server penuh (CO-KT + mDeBERTa) yang dihitung sekali lalu disimpan; dasbor guru menyebut model mana yang dipakai.

## Hasil per lapis

**Lapis 1**, pada siswa test. AUC untuk "butuh remediasi atau tidak" naik dari 0,631 (aturan v1) menjadi 0,801. Kalau
keyakinan siswa dihapus dari input, macro-F1 turun 0,158, sedangkan menghapus opsi jawaban hampir tidak berpengaruh.
Keyakinan siswa tetap berguna; yang salah selama ini adalah cara memakainya sebagai ambang tetap.

**Lapis 2**, pada 36.696 alasan siswa (dataset MAP, 15 soal). Aturan v1 menangkap 0% siswa "benar tapi nalarnya
keliru", karena desainnya menganggap benar + yakin = paham. Model kami menangkap 37,5%, dan antrean guru menangkap
separuh kasus seperti itu sambil hanya menandai 1,4–1,7% jawaban benar.

**Bahasa Indonesia.** Kami menerjemahkan alasan siswa ke Bahasa Indonesia dengan mesin, lalu menguji ulang. TF-IDF
jatuh dari 0,916 ke 0,766 (MAP@3), sedangkan mDeBERTa multibahasa hanya turun dari 0,911 ke 0,895. Versi kecilnya
(118 MB, 7,8 ms per alasan di CPU laptop) masih mendapat 0,834.

Rincian semua angka: [`ml/reports/RESULTS.md`](ml/reports/RESULTS.md).

## Yang belum berhasil

Bagian ini kami tulis karena juri berhak tahu sebelum menemukannya sendiri.

- **Di data test, model lebih jarang menangkap miskonsepsi dibanding aturan v1.**

  | Kondisi siswa di soal berikutnya | Aturan v1 | RemediAide 2.0 |
  | --- | --- | --- |
  | Paham | 71,3% | 88,6% |
  | Tebakan beruntung | 14,1% | 5,0% |
  | Miskonsepsi | 40,0% | 36,8% |
  | Tidak paham | 27,4% | 45,2% |

  Penurunan salah kelompok paling banyak datang dari kelas Paham dan Tidak paham. Anehnya, di validasi silang
  hasilnya terbalik (Miskonsepsi 44,5% vs 42,3%), jadi kami belum tahu apakah celah ini nyata atau kebetulan di
  773 siswa test. Setelah test disegel, kami cek dua penambal di validasi silang saja. Antrean guru menangkap
  24,8% kasus Miskonsepsi yang terlewat model, sehingga 58,1% kasus seperti itu tertangkap atau sampai ke guru
  (aturan v1: 42,0%). Kalau bobot kelas Miskonsepsi dinaikkan ke 1,5, recall-nya naik ke 61,2% sementara salah
  kelompok hanya naik dari 35,1% ke 36,2%. Bobot itu belum pernah diuji di test, jadi di produk ia hanya tersedia
  sebagai pilihan guru "Utamakan menangkap miskonsepsi" yang mati secara bawaan ([D-26](docs/cac/DECISIONS.md),
  [D-32](docs/cac/DECISIONS.md)).
- **Model lebih sering salah untuk siswa yang lemah.** Salah kelompok 50,9% pada kuartil kemampuan terbawah,
  dibanding 19,5% pada kuartil teratas. Aturan v1 juga timpang di kelompok yang sama; model kami lebih akurat di
  setiap kelompok, tapi kesenjangannya belum hilang. Di validasi silang, model menurunkan salah kelompok sekitar 10 poin
  di setiap kuartil, jadi kesenjangan tidak melebar tetapi juga tidak menyempit (lihat bagian di bawah).
- **Labelnya bukan label guru.** "Kondisi tiga soal berikutnya" adalah pendekatan. Pilot dengan dua guru di
  SMA Advent Tanjung Barat sudah disiapkan ([panduan sesi](docs/cac/pilot/PANDUAN_SESI.md)), tetapi belum dijalankan.
- **Alasan berbahasa Indonesia masih hasil terjemahan mesin.** Dari 100 sampel yang kami periksa, 20 punya kesalahan besar.
  Skor terjemahan balik per baris yang kami tambahkan ke dataset (versi 2) hanya sinyal lemah untuk menemukan kesalahan
  itu (AUC 0,645 pada 100 sampel tersebut), jadi pemeriksaan manusia tetap perlu.
- **Menyerahkan 20% kasus ke guru menurunkan salah kelompok 18,5%**, di bawah target 25% yang kami tetapkan sebelum
  melihat hasil.

## Analisis tambahan setelah test disegel (validasi silang, 28 November)

Angka di bagian ini **bukan** angka test. Semuanya dihitung di validasi silang setelah test disegel, dengan aturan yang
kami kunci dulu di [DECISIONS](docs/cac/DECISIONS.md) (D-29 s.d. D-32). Angka utama di atas tidak berubah.

- **Alasan berbahasa Indonesia.** TF-IDF yang dilatih pada alasan Inggris dan terjemahan Indonesianya mendapat MAP@3
  0,913 untuk alasan Indonesia, dibanding 0,774 kalau hanya dilatih dengan bahasa Inggris (selisih 0,139
  [0,135–0,142]). Untuk soal yang belum pernah dilihat, keunggulannya lebih kecil (macro-F1 0,434 vs 0,352).
  Sumber: [`L2_tfidf_bilingual_cv.csv`](ml/reports/tables/L2_tfidf_bilingual_cv.csv), [`L2_tfidf_bilingual_pq_cv.csv`](ml/reports/tables/L2_tfidf_bilingual_pq_cv.csv).
- **Apakah ML membantu siswa yang lemah sama besarnya?** Salah kelompok di kuartil kemampuan terbawah turun dari 56,5%
  (aturan v1) ke 45,7%, dan di kuartil teratas dari 30,0% ke 20,1%. Selisih penurunannya −0,9 poin [−2,1; +0,3]: siswa
  terlemah mendapat perbaikan yang sama besar, tetapi jaraknya ke siswa terkuat tetap.
  Sumber: [`E6_fairness_vs_b0_cv.csv`](ml/reports/tables/E6_fairness_vs_b0_cv.csv), [gambar](ml/reports/figures/E6_vs_b0.png).
- **Cakupan "himpunan ragu" per kelompok.** Rata-rata cakupannya 0,899, tetapi di kuartil terbawah hanya 0,863.
  Kalibrasi terpisah per kuartil akurasi berjalan menaikkannya ke 0,877, masih di bawah target 0,90, jadi belum kami pakai.
  Sumber: [`E5_mondrian_cv.csv`](ml/reports/tables/E5_mondrian_cv.csv).
- **Apakah "Miskonsepsi" benar-benar miskonsepsi?** Siswa yang diprediksi Miskonsepsi, saat salah lagi di konsep yang
  sama, memilih distraktor terpopuler 48,6% kali, dibanding 44,9% untuk prediksi Tidak paham (selisih 3,7 poin
  [2,3; 5,1]). Arahnya sesuai, tetapi bedanya kecil. Validasi sebenarnya tetap menunggu label guru dari pilot.
  Sumber: [`D31_proxy_validity_cv.csv`](ml/reports/tables/D31_proxy_validity_cv.csv).

- **Kalau model salah, guru bisa mengoreksinya, dan koreksi itu dipakai ulang (pasca-segel, D-36).** Di Mode AI ada
  tombol "Koreksi label" per siswa per soal (saat ini hanya di versi preview, belum di produksi). Setiap koreksi disimpan
  bersama keluaran model saat itu, lalu `teacher_correction_recal.py` memakainya untuk menggeser ambang tunda dan bobot
  Miskonsepsi dengan aturan yang kami kunci sebelum ada data. Di bawah 30 koreksi, aturan itu hanya melaporkan seberapa
  sering guru setuju, tanpa mengubah model. Efeknya dinilai di validasi silang, bukan di test. Data guru asli belum masuk,
  jadi belum ada angka hasil.

- **Soal buatan guru: cara menebak subjek yang kami coba belum lolos (pasca-segel, D-37).** Di web, soal baru tidak dikenal
  model, sehingga salah kelompok di jendela kalibrasi 0,416, dibanding 0,369 dengan ID soal Eedi. Kami mencoba memberi soal
  baru subjek dan "soal tetangga" dari subjek yang sama. Hasilnya hanya 0,412, dan kalau subjeknya salah tebak justru naik
  ke 0,434. Ambang yang kami kunci tidak tercapai, jadi fitur ini tidak dipasang di web.
  Sumber: `ml/reports/tables/E12_coldstart.json`.

## Kenapa angkanya bisa dipercaya

Semua keputusan penting (cara membagi data, metrik, ambang) kami kunci di [`DECISIONS.md`](docs/cac/DECISIONS.md)
sebelum hasil keluar, dan git mencatat tanggal tiap keputusan itu. Data test dibuka satu kali pada 19 November 2026; segelnya ada
di [`TEST_OPENED.json`](ml/reports/TEST_OPENED.json). Aturan v1 dipakai apa adanya sebagai pembanding: versi Python-nya
lolos 27 tes kesetaraan terhadap kode TypeScript aslinya. [CI di GitHub Actions](.github/workflows/ci.yml) menjalankan seluruh tes
ML dan web, mengeksekusi notebook demo, mengecek tidak ada token di riwayat git, dan memeriksa bahwa setiap angka di README
ada di file sumbernya.

## Menjalankan sendiri

Cepat: buka [`00_demo_cepat.ipynb` di Colab](https://colab.research.google.com/github/muhammadkiro516-netizen/remediaide/blob/main/ml/notebooks/00_demo_cepat.ipynb) lalu *Run all*. Di CPU biasa selesai kurang dari satu menit setelah paket terpasang.

Penuh (sekitar 4 jam di laptop, bagian GPU memakai output kernel Kaggle yang tersimpan):
```bash
cd ml
make setup        # Python 3.12, dependensi terkunci
make data-raw     # unduh Eedi dan MAP, cek sha256
make test
make all          # data, Lapis 1–3, evaluasi
make check-repro  # bandingkan dengan tabel di repo (toleransi ±0,005)
```

Aplikasi web (Node.js 20, PostgreSQL 15): lihat [`docs/DEVELOPER.md`](docs/DEVELOPER.md), [`ml/README.md`](ml/README.md), dan [`.env.example`](.env.example).

## Data

| Dataset | Isi | Lisensi | Di repo |
| --- | --- | --- | --- |
| [Eedi NeurIPS 2020](https://arxiv.org/abs/2007.12061), Task 3 & 4 | 1.382.727 jawaban, 4.918 siswa, 948 soal, keyakinan siswa | CC BY-NC-ND 4.0 | Tidak. Lisensinya melarang membagikan versi olahan, jadi kami sertakan skrip unduh dan sha256 |
| MAP, Charting Student Math Misunderstandings | 36.696 alasan siswa, 15 soal, 35 label miskonsepsi | MIT | Terjemahan Indonesia: [Hugging Face](https://huggingface.co/datasets/avlfarizii/remediaide-map-id) · [Kaggle](https://www.kaggle.com/datasets/avlsalmoon/remediaide-map-id). Hasil QA 100 sampel: [`translation_qa.csv`](ml/reports/tables/translation_qa.csv) |
| Kamus miskonsepsi Indonesia | 39 pasangan (soal, miskonsepsi) dari Tabel 1 Rittle-Johnson dkk., dengan deskripsi Bahasa Indonesia | MIT | [`map_misconception_dictionary.csv`](ml/reports/tables/map_misconception_dictionary.csv) |

Bobot model turunan data Eedi (CC BY-NC-ND) tidak dipublikasikan, tetapi tersedia untuk verifikasi panitia atas permintaan (hubungi ketua tim).

Kartu data: [`ml/DATA_CARD.md`](ml/DATA_CARD.md). Kartu model: [`ml/MODEL_CARD.md`](ml/MODEL_CARD.md).
Laporan teknis lengkap, dengan bab yang mengikuti lima kriteria penilaian: [`ml/REPORT.md`](ml/REPORT.md).

## Privasi siswa

Layanan ML tidak menyimpan data siswa dan tidak mencatat isi alasan. ID siswa di-hash. Data pilot hanya boleh
diekspor setelah orang tua menandatangani persetujuan, sesuai Pasal 25 UU Pelindungan Data Pribadi, dan tidak pernah
masuk repo.

## Riwayat

RemediAide v1 adalah versi awal yang kami buat sebelumnya: aplikasi web dengan aturan CRI, tanpa ML. Semua komponen ML, data olahan,
eksperimen, dan hasil di repo ini dibuat baru untuk CAC MLSC 2026, mulai 18 November 2026.

Kode ML: MIT ([`ml/LICENSE`](ml/LICENSE)). Lisensi kode web: MIT ([`LICENSE`](LICENSE)). Cara mengutip: [`CITATION.cff`](CITATION.cff).
