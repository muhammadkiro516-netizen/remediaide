import Link from "next/link";
import { Award, BookOpen, Brain, ChevronRight, Github, LayoutDashboard, ShieldCheck } from "lucide-react";

// Every number on this page comes from ml/reports (test set opened once, 19 Nov 2026) or a cited public source.
const REPO = "https://github.com/muhammadkiro516-netizen/remediaide";

const problemStats = [
  { value: "17%", label: "siswa Indonesia mencapai minimal Level 2 matematika di PISA 2025 (rata-rata OECD 65%)",
    href: "https://www.oecd.org/en/publications/pisa-2025-results-volume-i-country-notes_2d4ff9ea-en/indonesia_9c880f8a-en.html", source: "OECD" },
  { value: "45,1%", label: "kasus salah dikelompokkan oleh aturan CRI 2×2 pada 773 siswa uji", href: "/metodologi", source: "hasil uji" },
  { value: "27,8%", label: "siswa yang dinilai \"Paham\" oleh aturan itu ternyata belum tuntas di soal berikutnya", href: "/metodologi", source: "hasil uji" },
];

const layers = [
  { t: "Lapis 1 · Pelacak Penguasaan",
    d: "Transformer kecil (CO-KT) membaca riwayat jawaban, keyakinan, dan opsi yang dipilih, lalu memprediksi kondisi siswa di soal berikutnya pada konsep yang sama. Salah kelompok turun dari 45,1% ke 34,7% pada siswa uji." },
  { t: "Lapis 2 · Pembaca Alasan",
    d: "Membaca alasan satu kalimat dan menamai miskonsepsinya dalam Bahasa Indonesia, termasuk pada sebagian siswa yang menjawab benar dengan nalar keliru. Untuk alasan berbahasa Indonesia (terjemahan mesin) MAP@3-nya 0,913 di validasi silang." },
  { t: "Lapis 3 · Menandai Kasus Ragu",
    d: "Sekitar 20% kasus paling meragukan masuk panel \"Perlu dicek guru\"; salah kelompok pada sisanya 28,3%. Himpunan prediksi conformal mencapai cakupan 90,0%, sesuai target. Keputusan akhir tetap di guru." },
];

export default function Home() {
  return (
    <div className="min-h-screen bg-white text-slate-900 antialiased">
      <nav className="sticky top-0 z-50 border-b border-slate-200 bg-white/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-blue-600 to-indigo-700">
              <Brain className="h-4 w-4 text-white" />
            </div>
            <span className="text-lg font-bold tracking-tight">Remedi<span className="text-blue-600">Aide</span></span>
          </div>
          <div className="flex items-center gap-4 text-sm font-medium text-slate-600">
            <Link href="/metodologi" className="hidden hover:text-blue-600 sm:inline">Metodologi</Link>
            <a href={REPO} className="hidden hover:text-blue-600 sm:inline">Kode &amp; data</a>
            <Link href="/login" className="rounded-lg bg-blue-600 px-4 py-1.5 text-white hover:bg-blue-700">Coba sebagai juri</Link>
          </div>
        </div>
      </nav>

      {/* HERO: problem, what we built, proof, how to try */}
      <section className="bg-gradient-to-b from-slate-50 to-white px-5 pb-16 pt-14">
        <div className="mx-auto max-w-4xl text-center">
          <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-blue-200 bg-blue-50 px-4 py-1.5 text-sm font-medium text-blue-700">
            <Award className="h-4 w-4" />
            CAC Machine Learning Solution Challenge 2026
          </div>
          <h1 className="text-3xl font-extrabold leading-tight tracking-tight sm:text-5xl">
            Siapa yang perlu remedial, <span className="text-blue-700">dan kenapa?</span>
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
            Banyak guru memilih siswa remedial dengan aturan keyakinan 2×2 (CRI). Kami mengujinya pada 773 siswa yang datanya
            dikunci sejak awal, dan aturan itu salah mengelompokkan hampir separuh kasus. RemediAide 2.0 menggantinya dengan tiga
            lapis machine learning yang membaca riwayat jawaban serta alasan siswa, lalu menyerahkan kasus yang meragukan ke guru.
          </p>

          <div className="mx-auto mt-8 flex max-w-xl items-center justify-center gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:gap-8">
            <div>
              <div className="text-4xl font-extrabold text-red-600 sm:text-5xl">45,1%</div>
              <div className="mt-1 text-xs text-slate-500 sm:text-sm">salah kelompok, aturan CRI v1</div>
            </div>
            <ChevronRight className="h-8 w-8 flex-shrink-0 text-slate-400" />
            <div>
              <div className="text-4xl font-extrabold text-emerald-600 sm:text-5xl">34,7%</div>
              <div className="mt-1 text-xs text-slate-500 sm:text-sm">salah kelompok, RemediAide 2.0</div>
            </div>
          </div>
          <p className="mt-2 text-xs text-slate-500">
            Data uji Eedi, dibuka satu kali pada 19 November 2026.{" "}
            <Link href="/metodologi" className="text-blue-600 underline">Sumber dan selang kepercayaan</Link>
          </p>

          <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <Link href="/login" className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-700 px-7 py-3 text-base font-semibold text-white shadow-lg shadow-blue-200 hover:-translate-y-0.5">
              <LayoutDashboard className="h-5 w-5" /> Coba sebagai juri
            </Link>
            <Link href="/student/join" className="flex items-center gap-2 rounded-xl border-2 border-slate-300 bg-white px-7 py-3 text-base font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700">
              <BookOpen className="h-5 w-5" /> Coba sebagai siswa (PIN 826730)
            </Link>
          </div>
          <p className="mt-3 text-xs text-slate-500">
            Akun juri hanya-baca (email <span className="font-mono">juri@remediaide.id</span>, password di formulir submisi). Kelas demo berisi data sintetis.
          </p>
        </div>
      </section>

      {/* PROBLEM */}
      <section id="why" className="bg-white px-5 py-14">
        <div className="mx-auto max-w-6xl">
          <h2 className="text-center text-2xl font-bold sm:text-3xl">Kenapa ini penting</h2>
          <p className="mx-auto mt-3 max-w-2xl text-center text-slate-600">
            Nilai ujian hanya memberi tahu siapa yang salah. Siswa yang belum tahu dan siswa yang yakin dengan konsep keliru
            butuh remediasi berbeda, tapi aturan 2×2 sering menukar keduanya.
          </p>
          <div className="mt-8 grid gap-5 sm:grid-cols-3">
            {problemStats.map(({ value, label, href, source }) => (
              <div key={value} className="rounded-2xl border border-slate-200 bg-slate-50 p-6 text-center">
                <div className="text-4xl font-extrabold text-red-600">{value}</div>
                <p className="mt-2 text-sm text-slate-700">{label}</p>
                {href.startsWith("http") ? (
                  <a href={href} target="_blank" rel="noopener noreferrer" className="mt-2 inline-block text-xs text-blue-600 underline">Sumber: {source}</a>
                ) : (
                  <Link href={href} className="mt-2 inline-block text-xs text-blue-600 underline">Sumber: {source}</Link>
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* THREE LAYERS */}
      <section id="mesin-ai" className="bg-slate-50 px-5 py-14">
        <div className="mx-auto max-w-6xl">
          <p className="mb-2 text-center text-sm font-semibold uppercase tracking-widest text-violet-600">RemediAide 2.0</p>
          <h2 className="text-center text-2xl font-bold sm:text-3xl">Mesin AI 3 Lapis</h2>
          <div className="mt-8 grid gap-5 md:grid-cols-3">
            {layers.map(({ t, d }) => (
              <div key={t} className="rounded-2xl border border-violet-200 bg-white p-6">
                <h3 className="mb-2 font-bold">{t}</h3>
                <p className="text-sm leading-relaxed text-slate-700">{d}</p>
              </div>
            ))}
          </div>
          <div className="mt-8 rounded-2xl border border-emerald-200 bg-emerald-50 p-6 text-sm leading-relaxed text-slate-700">
            <p className="font-bold text-slate-900">Jalan tanpa server GPU</p>
            <p className="mt-1">
              Sesi baru didiagnosis oleh ketiga lapis langsung di dalam aplikasi web. Di produksi, pembuatan kelompok remedial
              (aturan v1 + tiga lapis + simpan) selesai dalam 0,51 detik; modelnya hanya 8,91 MB dan 1,11 MB. Tidak ada server
              ML terpisah, jadi biaya server ML-nya Rp0, dan aturan v1 tetap menjadi cadangan kalau model gagal dimuat.
            </p>
          </div>
          <p className="mt-6 text-center text-sm text-slate-600">
            Angka, cara uji, dan bagian &quot;Yang belum berhasil&quot; ada di{" "}
            <Link href="/metodologi" className="font-semibold text-violet-700 underline">halaman metodologi</Link>.
          </p>
        </div>
      </section>

      <footer className="border-t border-slate-200 bg-white px-5 py-10">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 text-sm text-slate-600 sm:flex-row sm:items-start sm:justify-between">
          <div className="max-w-sm">
            <p className="font-bold text-slate-900">RemediAide 2.0</p>
            <p className="mt-1">Tim: Muhammad Salman Al Farisi, Lubna Maryam, Muhammad Farel Rizky · Universitas Pancasila.</p>
            <p className="mt-1">Hasil AI membantu guru merencanakan remediasi, bukan nilai rapor.</p>
          </div>
          <ul className="space-y-2">
            <li><Link href="/login" className="hover:text-blue-600">Portal guru dan juri</Link></li>
            <li><Link href="/student/join" className="hover:text-blue-600">Portal siswa (PIN)</Link></li>
            <li><Link href="/metodologi" className="hover:text-blue-600">Metodologi</Link></li>
            <li><Link href="/metodologi#privasi" className="flex items-center gap-1 hover:text-blue-600"><ShieldCheck className="h-3.5 w-3.5" />Privasi (UU PDP)</Link></li>
            <li><a href={REPO} className="flex items-center gap-1 hover:text-blue-600"><Github className="h-3.5 w-3.5" />Kode, data, dan laporan (MIT)</a></li>
          </ul>
        </div>
      </footer>
    </div>
  );
}
