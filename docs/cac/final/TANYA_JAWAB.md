# Tanya jawab final: 28 pertanyaan tersulit

Setiap jawaban 2–3 kalimat dengan berkas sumbernya. Angka test berasal dari data uji yang dibuka satu kali
(`ml/reports/TEST_OPENED.json`); angka berlabel CV dihitung setelah segel.

**1. Di data uji, model kalian malah lebih jarang menangkap miskonsepsi dibanding aturan lama. Kenapa tetap lebih baik?**
Benar, recall Miskonsepsi 36,8% vs 40,0% (`E1_recall_per_class_test.csv`). Penurunan salah kelompok dari 45,1% ke 34,7%
datang terutama dari kelas Paham dan Tidak paham, dan di validasi silang urutannya terbalik (44,5% vs 42,3%). Guru yang
ingin mengutamakan miskonsepsi bisa menyalakan opsi prioritas: di CV recall-nya 61,2%, dengan salah kelompok 36,2%.

**2. Labelnya "kondisi tiga soal berikutnya". Bagaimana kalian tahu itu sama dengan miskonsepsi menurut guru?**
Kami belum tahu, dan itu kami tulis di README. Bukti tidak langsung: siswa yang diprediksi Miskonsepsi lebih sering
memilih distraktor terpopuler di jawaban salah berikutnya, 48,6% vs 44,9% (`D31_proxy_validity_cv.csv`). Validasi dengan
label guru adalah langkah pilot berikutnya; instrumen dan formulir persetujuannya sudah siap (`docs/cac/pilot/`).

**3. Data Eedi dari Inggris. Apa relevansinya untuk siswa Indonesia?**
Lapis 1 memang dilatih pada siswa Inggris, jadi kami tidak mengklaim akurasinya sama di Indonesia sebelum pilot. Lapis 2
kami latih juga pada 36.696 alasan yang diterjemahkan ke Bahasa Indonesia: MAP@3 untuk alasan Indonesia 0,913 di CV
(`L2_tfidf_bilingual_cv.csv`). Terjemahan itu buatan mesin; 20 dari 100 sampel punya kesalahan berat.

**4. Apa bedanya dengan menambahkan beberapa aturan if-else ke CRI?**
Kami menguji pembanding sederhana: regresi logistik dengan kesulitan soal dan riwayat konsep mendapat 40,1%, sedangkan
model kami 34,7%, selisih 5,3 poin [4,8–5,9] (`headline.json`). Aturan tetap tidak bisa membaca alasan siswa, dan tidak
punya ukuran ragu untuk menyerahkan kasus ke guru.

**5. Apakah model ini adil untuk siswa yang lemah?**
Salah kelompok di kuartil kemampuan terbawah turun dari 56,5% ke 45,7%, di kuartil teratas dari 30,0% ke 20,1%
(`E6_fairness_vs_b0_cv.csv`). Penurunannya sama besar, jadi kesenjangan tidak melebar, tapi juga belum menyempit. Cakupan
himpunan ragu di kuartil terbawah 0,863, di bawah target 0,90; kalibrasi per kuartil belum cukup memperbaikinya.

**6. Kenapa test hanya dibuka sekali, dan bagaimana kami bisa memercayainya?**
Split, metrik, dan ambang dikunci di `docs/cac/DECISIONS.md` sebelum training, dan git mencatat tanggalnya. Test dibuka
pada 19 November dengan skrip yang di-commit sebelumnya (`TEST_OPENED.json`). Semua analisis sesudahnya memakai validasi
silang dan diberi label "pasca-segel".

**7. Model yang berjalan di web sama dengan yang dievaluasi?**
Bobot CO-KT-nya sama; versi ONNX berbeda dari PyTorch kurang dari 0,0001 dalam peluang (`onnx_parity_cokt.csv`). Lapis 2 di
web memakai TF-IDF dwibahasa, bukan mDeBERTa, dan Lapis 3 di TypeScript diuji identik dengan Python
(`src/lib/ml/__tests__/edge.parity.test.ts`). Satu perbedaan nyata: ID soal di web tidak dikenal model, sehingga salah
kelompok di jendela kalibrasi naik dari 0,369 ke 0,416.

**8. Kenapa penjelasan SHAP diambil dari LightGBM, bukan dari model utama?**
Karena SHAP untuk transformer di CPU terlalu lambat untuk dasbor, kami memakai LightGBM sebagai penjelas terpisah dan
menyatakannya di kartu model (D-18). Di jalur edge alasan SHAP tidak ditampilkan sama sekali. Ini keterbatasan yang kami
akui, bukan penjelasan langsung atas keputusan CO-KT.

**9. Kalian bilang biaya server ML Rp0. Apa yang dibayar?**
Tidak ada server ML atau GPU terpisah; ketiga lapis berjalan di fungsi aplikasi web yang sama, dan pembuatan kelompok di
produksi selesai dalam 0,51 detik (`E7_edge_latency_vercel.json`). Yang tetap ada adalah hosting aplikasi web dan
database, yang juga dibutuhkan aplikasi tanpa ML. Panggilan pertama setelah lama tidak dipakai butuh sekitar 3 detik.

**10. Bagaimana dengan privasi siswa?**
Siswa tidak membuat akun; ID-nya di-hash sebelum masuk pipeline ML dan teks alasan tidak disimpan di hasil ML. Ekspor
data riset hanya terbuka setelah guru mencatat persetujuan orang tua (UU PDP Pasal 25). Data pilot tidak pernah masuk repo.

**11. Lisensi Eedi melarang berbagi turunan. Bagaimana kalian membagikan model?**
Bobot turunan Eedi tidak dipublikasikan: di produksi disimpan terenkripsi di penyimpanan privat, tidak ada di repo
maupun zip. Bobot tersedia untuk verifikasi panitia atas permintaan. Dataset yang kami buka hanya MAP-ID (MIT).

**12. Antrean "Perlu dicek guru" menambah beban guru?**
Di simulasi pada data uji, sekitar 20,6% kasus diserahkan ke guru, yaitu sekitar 99 dari 480 jawaban satu kelas 32 siswa
× 15 soal (`headline.json`). Sebagai gantinya salah kelompok pada sisanya turun ke 28,3%. Target awal kami (turun 25%)
tidak tercapai; hasilnya 18,5%.

**13. Bagaimana kalau siswa asal menulis alasan atau menyalin teman?**
Alasan kosong atau tidak cocok dengan soal biasanya dibaca sebagai "bukan miskonsepsi", sehingga keputusan kembali ke
Lapis 1. Aturan waktu baca minimum dari v1 tetap menandai jawaban yang terlalu cepat sebagai tidak valid. Deteksi tebakan
cepat yang lebih canggih baru diuji dengan simulasi dan menunggu data pilot.

**14. Kalau internet sekolah lemah, apakah aplikasi tetap jalan?**
Siswa hanya mengirim jawaban singkat. Progres kuis disimpan di browser (sessionStorage), dan kalau pengiriman gagal
aplikasi mencoba ulang otomatis dengan jeda yang makin panjang (`src/app/student/quiz/[sessionId]/page.tsx`). Perhitungan
dilakukan di server saat guru membuat kelompok; kalau model gagal dimuat, aplikasi kembali ke aturan v1, jadi guru
selalu mendapat hasil. Mode offline penuh belum ada.

**15. Apa yang akan kalian kerjakan berikutnya?**
Pilot dengan dua guru di SMA mitra untuk mendapatkan label guru, lalu menguji kesepakatan model–guru (E9). Setelah itu
melatih ulang pembaca alasan pada tulisan asli siswa Indonesia. Kode, data MAP-ID, dan notebook sudah terbuka untuk
dicoba siapa saja.

## Tambahan untuk final (30 Nov)

**16. Kenapa tidak pakai ChatGPT atau LLM saja?**
Data jawaban siswa tidak perlu keluar dari sekolah, biayanya Rp0 per diagnosis, hasilnya keluar dalam setengah detik, dan
himpunan conformal kami mencapai cakupan 0,900 di data uji, sesuai target 90%. LLM tidak memberi angka ragu yang
terkalibrasi, dan biayanya naik per siswa.

**17. Apa barunya dibanding knowledge tracing yang sudah ada (DKT, SAKT)?**
Model-model itu memprediksi benar atau salah berikutnya. CO-KT memakai keyakinan siswa dan opsi yang dipilih sebagai
input, memprediksi kondisi remedial, dan dipasangkan dengan pembaca alasan serta lapis ragu. Kebaruannya ada di
gabungan ketiganya untuk keputusan guru.

**18. Ini proyek lomba lain yang didaur ulang?**
Aplikasi v1 dengan aturan CRI kami buat sebelumnya, dan panitia sudah mengizinkan konsepnya dipakai. Semua komponen ML
dibuat baru untuk lomba ini, dan riwayat git mencatat tanggalnya. Aturan v1 justru menjadi pembanding yang kami kalahkan.

**19. Bagaimana kalau siswa asal mengisi keyakinan?**
Kalau keyakinan dihapus dari input, macro-F1 turun 0,158, jadi keyakinan tetap informatif walaupun tidak sempurna. Model
membaca pola keyakinan sepanjang riwayat, bukan satu angka.

**20. Ada kebocoran data antara latih dan uji?**
Pembagian per siswa: 773 siswa uji tidak pernah muncul di data latih. Validasi silang juga dikelompokkan per siswa
(GroupKFold), dan label diambil dari percobaan sesudahnya, bukan sebelumnya.

**21. Kenapa transformer, kalau LightGBM hampir sama (36,2% vs 34,7%)?**
Selisihnya 1,5 poin, dan CO-KT dipilih dari validasi silang sebelum test dibuka (D-18). LightGBM tetap dipakai untuk
alasan SHAP dan sebagai cadangan. Kami tidak mengklaim transformer jauh lebih unggul.

**22. Apakah selisihnya signifikan?**
Selang kepercayaan 95% (bootstrap per siswa) untuk selisih dengan aturan v1 adalah −10,9 sampai −9,7 poin, tidak menyentuh
nol. Terhadap regresi logistik terkuat, 4,8 sampai 5,9 poin.

**23. Kenapa ukurannya "salah kelompok", bukan akurasi?**
Keputusan guru adalah memasukkan siswa ke kelompok remedial yang mana. Salah kelompok langsung menghitung berapa siswa
yang masuk kelompok keliru.

**24. Bisa dipakai untuk mata pelajaran lain?**
Lapis 1 dan 3 hanya butuh soal pilihan ganda, keyakinan, dan riwayat. Lapis 2 butuh contoh alasan berlabel per mata
pelajaran. Bukti kami saat ini baru dari matematika.

**25. Soal buatan guru belum pernah dilihat model. Apa yang terjadi?**
Salah kelompok di jendela kalibrasi naik dari 0,369 ke 0,416, masih lebih baik dari aturan v1. Kami sudah mencoba
menebak subjek soal baru lalu memakai soal tetangga dari subjek itu (D-37, dikunci sebelum dihitung). Hasilnya 0,412,
belum lolos ambang turun 1 poin, dan kalau subjeknya salah tebak justru 0,434. Jadi fitur itu tidak kami pasang dan kami
laporkan sebagai hasil negatif (`E12_coldstart.json`). Yang menjanjikan adalah memberi subjek saja (0,393), tetapi itu
harus dikunci ulang dan diuji dengan soal guru yang subjeknya diberi label. Sementara itu, koreksi guru (D-36) yang
menyesuaikan ambang tunda.

**26. Bagaimana guru bisa percaya keputusan model?**
Guru melihat keputusan aturan v1 di samping keputusan AI, ada alasan per siswa, kasus ragu tidak diputuskan model, dan
guru selalu bisa mengubah label. Studi penilaian guru (D-35) mengukur seberapa sering guru setuju dengan model.

**27. Siapa yang membayar kalau dipakai banyak sekolah?**
Tidak ada server ML; yang dibayar hanya hosting aplikasi web dan database. Angka per bulan diambil dari tagihan Vercel dan
Neon (isi sebelum final: Rp…/bulan).

**28. Bagaimana kalau model salah?**
Guru bisa mengoreksi labelnya langsung di Mode AI ("Koreksi label" per siswa per soal, dengan catatan singkat). Koreksi
dicatat bersama keluaran model saat itu, tanpa data pribadi tambahan. Koreksi itu dipakai ulang dengan aturan D-36 yang
kami kunci sebelum ada data: setelah minimal 30 koreksi, ambang tunda dan bobot Miskonsepsi digeser ke arah penilaian guru,
lalu efeknya dicek di validasi silang. Di bawah 30 koreksi kami hanya melaporkan seberapa sering guru setuju, tanpa
mengubah model. Model inti tidak dilatih ulang diam-diam; setiap perubahan parameter lewat entri DECISIONS baru.
