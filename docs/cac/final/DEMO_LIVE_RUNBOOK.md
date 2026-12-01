# Runbook demo live 3 menit (babak final, 2–3 Des 2026)

## Pagi hari tampil
- Buat sesi baru di akun guru tes, catat PIN-nya, lalu klik "Generate Kelompok Remedial" sekali supaya model sudah dimuat.
- Cek login akun juri dan PIN `826730` dari HP. Sesi coba PIN ini sejak 1 Des tidak punya batas waktu (sebelumnya kedaluwarsa
  20 Nov); kalau muncul "Waktu sesi telah habis", pakai PIN sesi baru dari akun guru tes.
- Hotspot HP sebagai cadangan Wi-Fi; video dan PDF deck tersimpan offline di desktop dan flashdisk.

## Sebelum masuk ruangan (H-30 menit)
- Laptop dicas penuh, mode pesawat untuk notifikasi pribadi (Wi-Fi tetap nyala), Do Not Disturb aktif, semua tab lain ditutup.
- Buka di Chrome, masing-masing di tab sendiri dan sudah login:
  1. https://remediaide.vercel.app (landing)
  2. akun juri `juri@remediaide.id` → Sesi → hasil kelas demo → Mode AI sudah terbuka
  3. akun guru tes `gurutes@remediaide.id` → sesi kelas "Kelas 8B Rekaman" → hasil
  4. HP kedua: https://remediaide.vercel.app/student/join dengan PIN sesi baru (buat sesi baru di akun guru tes pagi itu)
- Panaskan server: klik "Generate Kelompok Remedial" sekali di tab 3 (panggilan pertama ±3 detik karena model dimuat;
  berikutnya ±0,5 detik).
- Siapkan cadangan offline di desktop: `Unpunch_RemediAide-2.0_VideoDemo.mp4`, screenshot `~/Desktop/FINAL_CAC/screenshots/` (01–09), dan notebook
  Colab yang sudah dijalankan (simpan output sebagai PDF).

## Urutan 3 menit
| Waktu | Yang ditunjukkan | Kalimat kunci |
| --- | --- | --- |
| 0:00–0:20 | Landing: 45,1% → 34,7% | "Aturan keyakinan 2×2 salah mengelompokkan 45,1% siswa uji; model kami 34,7%." |
| 0:20–0:50 | HP: masuk PIN, jawab satu soal, geser keyakinan, tulis alasan | "Siswa tidak perlu akun; cukup PIN." |
| 0:50–1:30 | Tab 3: Generate → Mode AI: versi `rmd2-edge…`, nama miskonsepsi, "ragu:", antrean | "Tiga lapis dihitung langsung di aplikasi, setengah detik, tanpa server GPU." |
| 1:30–2:20 | Tab 2 (kelas demo, data sintetis): DEMO-11 soal 12 (v1 Paham, AI Miskonsepsi), lalu toggle | "Mesinnya tahu kapan harus bertanya ke guru." |
| 2:20–3:00 | `/metodologi`: "Yang belum berhasil" | "Recall miskonsepsi di data uji 36,8% vs 40,0%; kami tulis terbuka." |

## Kalau ada yang gagal
| Masalah | Tindakan |
| --- | --- |
| Internet mati | Pindah ke hotspot HP; kalau tetap gagal, putar `Unpunch_RemediAide-2.0_VideoDemo.mp4` dari desktop (3:13), lalu tunjukkan screenshot untuk tanya jawab |
| Vercel lambat (> 5 detik) | Pakai tab kelas demo yang hasilnya sudah tersimpan; jelaskan bahwa panggilan pertama memuat model |
| Jalur edge gagal | Aplikasi otomatis kembali ke aturan v1 (dirancang begitu); tunjukkan kelas demo dan video |
| Login juri gagal | Pakai akun guru tes; password ada di `~/Desktop/RAHASIA_password_*.txt` (jangan ditampilkan di layar) |
| HP tidak bisa membuka web | Jalankan alur siswa di jendela Chrome dengan ukuran HP (DevTools → 390×844) |
| Juri bertanya "kalau model salah?" | Tunjukkan screenshot `09_koreksi_guru` / `09b` (fitur koreksi guru, D-36; hanya di preview, mati di produksi) dan Q&A no. 28 |
| Mode AI menampilkan error layanan | Tunjukkan screenshot `08_fallback_v1_kalau_model_gagal`: hasil aturan v1 tetap dipakai, L1 bisa dihitung di perangkat |

## Akun
- Juri (hanya-baca): `juri@remediaide.id`, password di formulir submisi.
- Guru tes (bisa membuat sesi): `gurutes@remediaide.id`, password di `~/Desktop/RAHASIA_password_gurutes.txt`.
- Siswa demo: PIN `826730` (kelas demo, data sintetis).
