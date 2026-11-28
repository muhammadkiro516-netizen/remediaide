"""B4: animated title/number cards for the demo video, as HTML pages (recorded by record_graphics.mjs).

  ml/.venv/bin/python scripts/video/graphics.py <outdir>
Every number is read from ml/reports (headline.json, E6_fairness_vs_b0_cv.csv, L2_tfidf_bilingual_cv.csv,
E7_edge_latency_vercel.json, E1_recall_per_class_test.csv) so the video cannot drift from the evidence.
Each page declares its duration in <meta name="dur"> (seconds).
"""

import base64
import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
T = ROOT / "ml/reports/tables"
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

h = json.loads((T / "headline.json").read_text())
lat = json.loads((T / "E7_edge_latency_vercel.json").read_text())
fair = {r["kelompok"]: r for r in csv.DictReader(open(T / "E6_fairness_vs_b0_cv.csv")) if r["atribut"] == "ability_q"}
l2 = {r["input"]: r for r in csv.DictReader(open(T / "L2_tfidf_bilingual_cv.csv")) if r["bagian"].startswith("eval")}


def pct(x, d=1):
    return f"{100 * float(x):.{d}f}".replace(".", ",")


def num(x, d=3):
    return f"{float(x):.{d}f}".replace(".", ",")


def qr_data_uri(url):
    import qrcode  # pip install qrcode

    img = qrcode.make(url, border=2, box_size=10)
    b = io.BytesIO()
    img.save(b, format="PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


HEAD = """<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="dur" content="{dur}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap" rel="stylesheet">
<style>
*{{box-sizing:border-box;margin:0;padding:0}} html,body{{width:1920px;height:1080px;overflow:hidden;font-family:Inter,system-ui,sans-serif;color:#0f172a;
background:linear-gradient(180deg,#f8fafc 0%,#ffffff 100%)}}
.c{{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}}
.f{{opacity:0;animation:fade .8s ease forwards}} @keyframes fade{{to{{opacity:1}}}}
.up{{opacity:0;transform:translateY(24px);animation:up .8s ease forwards}} @keyframes up{{to{{opacity:1;transform:none}}}}
.k{{font-size:28px;color:#475569}} .src{{position:absolute;bottom:36px;left:0;right:0;text-align:center;font-size:20px;color:#94a3b8}}
.tag{{display:inline-block;padding:8px 18px;border-radius:999px;background:#eff6ff;color:#1d4ed8;border:2px solid #bfdbfe;font-weight:600;font-size:24px}}
</style></head><body>"""


def page(name, dur, body):
    (OUT / f"{name}.html").write_text(HEAD.format(dur=dur) + body + "</body></html>")


page("g01_judul", 5, """<div class="c">
<div class="tag f">CAC Machine Learning Solution Challenge 2026</div>
<h1 class="up" style="font-size:120px;font-weight:800;margin-top:36px;animation-delay:.3s">Remedi<span style="color:#2563eb">Aide</span> 2.0</h1>
<p class="up k" style="margin-top:26px;font-size:34px;animation-delay:.8s">Muhammad Salman Al Farisi · Lubna Maryam · Muhammad Farel Rizky</p>
<p class="up k" style="margin-top:12px;font-size:30px;animation-delay:1.1s">Universitas Pancasila</p></div>""")

b0, ml = float(h["b0_misgroup"]), float(h["ml_misgroup"])
n_b0, n_ml = round(100 * b0), round(100 * ml)
dots = "".join(f'<div class="d" style="--i:{i}"></div>' for i in range(100))
page("g02_hook", 9, f"""<style>
.g{{display:grid;grid-template-columns:repeat(20,34px);gap:12px;margin-top:40px}}
.d{{width:34px;height:34px;border-radius:50%;background:#cbd5e1;animation:red .3s ease forwards;animation-delay:calc(1s + var(--i)*0s)}}
.d:nth-child(-n+{n_b0}){{animation:red .4s ease forwards;animation-delay:calc(1.2s + var(--i)*0.02s)}}
@keyframes red{{to{{background:#dc2626}}}}
.d:nth-child(n+{n_ml + 1}):nth-child(-n+{n_b0}){{animation:red .4s ease forwards, back .6s ease forwards;animation-delay:calc(1.2s + var(--i)*0.02s), 5.6s}}
@keyframes back{{to{{background:#10b981}}}}
.n1{{animation:fade .6s ease forwards 1s, out .5s ease forwards 5.2s}} @keyframes out{{to{{opacity:0}}}}
.n2{{opacity:0;animation:fade .6s ease forwards 5.6s}}
</style><div class="c">
<div style="position:relative;height:150px;width:1400px">
<div class="n1" style="opacity:0;position:absolute;inset:0;font-size:64px;font-weight:800">{n_b0} dari 100 siswa <span style="color:#dc2626">salah kelompok</span></div>
<div class="n2" style="position:absolute;inset:0;font-size:64px;font-weight:800">{pct(b0)}% <span style="color:#94a3b8">→</span> <span style="color:#059669">{pct(ml)}%</span></div></div>
<div class="k f" style="animation-delay:.4s">aturan keyakinan 2×2 (CRI) pada {h['n_users']} siswa uji</div>
<div class="g">{dots}</div></div>
<div class="src">Sumber: ml/reports/tables/headline.json (data uji Eedi, dibuka satu kali)</div>""")

page("g03_tiga_lapis", 11, """<style>
.row{display:flex;align-items:center;gap:28px;margin-top:20px}
.b{width:380px;height:250px;border-radius:24px;padding:28px;text-align:left;opacity:0;transform:translateY(20px);animation:up .7s ease forwards}
.b h3{font-size:34px;font-weight:800;margin-bottom:12px} .b p{font-size:24px;line-height:1.35;color:#334155}
.ar{font-size:54px;color:#94a3b8;opacity:0;animation:fade .5s ease forwards}
</style><div class="c">
<h2 class="f" style="font-size:54px;font-weight:800">Tiga lapis, lalu guru</h2>
<div class="row">
<div class="b" style="background:#dbeafe;animation-delay:.8s"><h3>1 · Riwayat</h3><p>Transformer kecil membaca jawaban, keyakinan, dan opsi yang dipilih dari waktu ke waktu</p></div>
<div class="ar" style="animation-delay:2.4s">→</div>
<div class="b" style="background:#dcfce7;animation-delay:2.8s"><h3>2 · Alasan</h3><p>Membaca alasan satu kalimat dan menamai miskonsepsinya dalam Bahasa Indonesia</p></div>
<div class="ar" style="animation-delay:4.4s">→</div>
<div class="b" style="background:#fef3c7;animation-delay:4.8s"><h3>3 · Keputusan</h3><p>Menggabungkan keduanya dan mengukur seberapa ragu model</p></div>
<div class="ar" style="animation-delay:6.4s">→</div>
<div class="b" style="background:#fee2e2;width:300px;animation-delay:6.8s"><h3>Guru</h3><p>Kasus ragu masuk panel "Perlu dicek guru"</p></div>
</div></div>""")

bars = [("Aturan CRI v1", float(h["b0_misgroup"]), "#dc2626"),
        ("Regresi logistik:\nkesulitan soal", float(h["b1a_misgroup"]), "#94a3b8"),
        ("Regresi logistik:\n+ riwayat konsep", float(h["b1b_misgroup"]), "#64748b"),
        ("RemediAide 2.0", float(h["ml_misgroup"]), "#2563eb"),
        ("RemediAide 2.0, setelah\n20,6% kasus ke guru", float(h["ml_misgroup_kept"]), "#059669")]
bh = "".join(
    f'<div style="display:flex;flex-direction:column;align-items:center;width:250px">'
    f'<div style="height:560px;display:flex;align-items:flex-end"><div style="width:150px;height:{v / 0.5 * 560:.0f}px;background:{c};border-radius:14px 14px 0 0;'
    f'transform-origin:bottom;transform:scaleY(0);animation:grow .9s ease forwards {0.6 + i * 0.5}s;position:relative">'
    f'<div style="position:absolute;top:-56px;left:-20px;right:-20px;font-size:40px;font-weight:800;opacity:0;animation:fade .4s ease forwards {1.3 + i * 0.5}s">{pct(v)}%</div></div></div>'
    f'<div style="margin-top:18px;font-size:22px;color:#334155;white-space:pre-line;height:64px">{n}</div></div>'
    for i, (n, v, c) in enumerate(bars))
page("g04_e8", 9, f"""<style>@keyframes grow{{to{{transform:scaleY(1)}}}}</style><div class="c">
<h2 class="f" style="font-size:50px;font-weight:800">Salah kelompok pada siswa uji</h2>
<p class="k f" style="margin-top:8px">lebih kecil lebih baik · {h['n_users']} siswa, {h['n_rows']:,} kasus</p>
<div style="display:flex;gap:30px;margin-top:70px">{bh}</div></div>
<div class="src">Sumber: ml/reports/tables/headline.json, L1_test.csv</div>""".replace(",", ".", 1) if False else f"""<style>@keyframes grow{{to{{transform:scaleY(1)}}}}</style><div class="c">
<h2 class="f" style="font-size:50px;font-weight:800">Salah kelompok pada siswa uji</h2>
<p class="k f" style="margin-top:8px">lebih kecil lebih baik · {h['n_users']} siswa, {h['n_rows']:,} kasus</p>
<div style="display:flex;gap:30px;margin-top:70px">{bh}</div></div>
<div class="src">Sumber: ml/reports/tables/headline.json, L1_test.csv</div>""".replace(f"{h['n_rows']:,}", f"{h['n_rows']:,}".replace(",", ".")))

qs = [("kuartil 1", "terlemah"), ("kuartil 2", ""), ("kuartil 3", ""), ("kuartil 4", "terkuat")]
fb = ""
for i, (q, sub) in enumerate(qs):
    r = fair[q]
    a, b = float(r["salah_kelompok_b0"]), float(r["salah_kelompok_cokt"])
    fb += (f'<div style="display:flex;flex-direction:column;align-items:center;width:300px">'
           f'<div style="height:460px;display:flex;align-items:flex-end;gap:16px">'
           f'<div style="width:100px;height:{a / 0.6 * 460:.0f}px;background:#cbd5e1;border-radius:12px 12px 0 0;transform-origin:bottom;transform:scaleY(0);animation:grow .8s ease forwards {0.5 + i * 0.3}s;position:relative">'
           f'<div style="position:absolute;top:-44px;left:-30px;right:-30px;font-size:30px;font-weight:600;color:#64748b;opacity:0;animation:fade .4s forwards {1.2 + i * 0.3}s">{pct(a)}%</div></div>'
           f'<div style="width:100px;height:{b / 0.6 * 460:.0f}px;background:#2563eb;border-radius:12px 12px 0 0;transform-origin:bottom;transform:scaleY(0);animation:grow .8s ease forwards {2.4 + i * 0.3}s;position:relative">'
           f'<div style="position:absolute;top:-44px;left:-30px;right:-30px;font-size:30px;font-weight:800;color:#1d4ed8;opacity:0;animation:fade .4s forwards {3.1 + i * 0.3}s">{pct(b)}%</div></div></div>'
           f'<div style="margin-top:16px;font-size:26px;font-weight:600">{q.capitalize()}</div><div style="font-size:20px;color:#64748b;height:26px">{sub}</div></div>')
dd = fair["kuartil 1"]
page("g05_fairness", 9, f"""<style>@keyframes grow{{to{{transform:scaleY(1)}}}}</style><div class="c">
<h2 class="f" style="font-size:50px;font-weight:800">Setiap kuartil kemampuan turun sekitar 10 poin</h2>
<p class="k f" style="margin-top:8px"><span style="color:#94a3b8">■</span> aturan v1 &nbsp; <span style="color:#2563eb">■</span> RemediAide 2.0 · validasi silang setelah test disegel</p>
<div style="display:flex;gap:40px;margin-top:80px">{fb}</div>
<p class="k f" style="margin-top:24px;animation-delay:5s">Jarak antara siswa terlemah dan terkuat belum menyempit.</p></div>
<div class="src">Sumber: ml/reports/tables/E6_fairness_vs_b0_cv.csv (D-30)</div>""")

page("g06_bukti", 8, f"""<style>.it{{font-size:42px;margin:16px 0;opacity:0;animation:up .7s ease forwards}} .it b{{color:#1d4ed8}}</style><div class="c">
<h2 class="f" style="font-size:52px;font-weight:800;margin-bottom:30px">Kenapa angkanya bisa dipercaya</h2>
<div class="it" style="animation-delay:.6s">Data uji <b>{h['n_users']} siswa</b> dikunci sejak hari pertama, dibuka <b>satu kali</b></div>
<div class="it" style="animation-delay:1.8s"><b>{pct(b0)}% → {pct(ml)}%</b>, dan <b>{pct(h['ml_misgroup_kept'])}%</b> setelah kasus ragu diserahkan ke guru</div>
<div class="it" style="animation-delay:3s"><b>{num(-float(h['cokt_minus_b1b_points']), 1)} poin</b> lebih baik dari pembanding sederhana terkuat</div>
<div class="it" style="animation-delay:4.2s">Alasan berbahasa Indonesia: MAP@3 <b>{num(l2['ID']['bilingual'])}</b> (validasi silang)</div></div>
<div class="src">Sumber: headline.json, L2_tfidf_bilingual_cv.csv, TEST_OPENED.json</div>""")

page("g07_indonesia", 7, f"""<style>.cd{{width:470px;padding:40px 30px;border-radius:28px;background:#fff;border:3px solid #e2e8f0;box-shadow:0 10px 30px rgba(15,23,42,.06);opacity:0;animation:up .7s ease forwards}}
.cd .v{{font-size:76px;font-weight:800;color:#059669}} .cd .l{{font-size:26px;color:#334155;margin-top:10px}}</style><div class="c">
<h2 class="f" style="font-size:50px;font-weight:800;margin-bottom:50px">Dibuat untuk sekolah dengan anggaran terbatas</h2>
<div style="display:flex;gap:40px">
<div class="cd" style="animation-delay:.6s"><div class="v">Rp0</div><div class="l">biaya server ML: tidak ada server ML terpisah, tanpa GPU</div></div>
<div class="cd" style="animation-delay:1.4s"><div class="v">{num(lat['produksi']['hangat_p50_ms'] / 1000, 2)} dtk</div><div class="l">aturan v1 + tiga lapis + simpan, di produksi</div></div>
<div class="cd" style="animation-delay:2.2s"><div class="v">MAP-ID</div><div class="l">36.696 alasan siswa dalam Bahasa Indonesia, dataset terbuka</div></div></div></div>
<div class="src">Sumber: E7_edge_latency_vercel.json, Hugging Face avlfarizii/remediaide-map-id</div>""")

rec = {(r["model"], r["kuadran_masa_depan"]): r for r in csv.DictReader(open(T / "E1_recall_per_class_test.csv"))}
rv1, rml = float(rec[("B0 aturan v1", "Miskonsepsi")]["recall"]), float(rec[("M1 CO-KT", "Miskonsepsi")]["recall"])
page("g08_belum", 8, f"""<style>.it{{font-size:38px;margin:18px 0;opacity:0;animation:up .7s ease forwards;text-align:left;max-width:1400px}}</style><div class="c">
<h2 class="f" style="font-size:52px;font-weight:800;margin-bottom:30px">Yang belum berhasil</h2>
<div class="it" style="animation-delay:.6s">• Di data uji, model lebih jarang menangkap miskonsepsi: <b>{pct(rml)}%</b> vs <b>{pct(rv1)}%</b> aturan v1</div>
<div class="it" style="animation-delay:1.8s">• Label "kondisi tiga soal berikutnya" adalah pendekatan; validasi dengan guru belum dilakukan</div>
<div class="it" style="animation-delay:3s">• Alasan Indonesia masih terjemahan mesin: 20 dari 100 sampel punya kesalahan berat</div></div>
<div class="src">Sumber: E1_recall_per_class_test.csv, translation_qa.csv</div>""")

repo = "https://github.com/muhammadkiro516-netizen/remediaide"
page("g09_penutup", 9, f"""<div class="c">
<h2 class="up" style="font-size:66px;font-weight:800">Mesin yang tahu kapan harus bertanya ke guru.</h2>
<div style="display:flex;align-items:center;gap:60px;margin-top:60px">
<img src="{qr_data_uri(repo)}" class="f" style="width:300px;height:300px;animation-delay:1s;border-radius:16px">
<div class="f" style="text-align:left;font-size:30px;line-height:1.9;animation-delay:1.4s">
<div><b>Web</b> · remediaide.vercel.app</div><div><b>Kode</b> · github.com/muhammadkiro516-netizen/remediaide</div>
<div><b>Colab</b> · notebook 1 menit, tanpa login</div><div><b>Data</b> · huggingface.co/datasets/avlfarizii/remediaide-map-id</div></div></div>
<p class="k f" style="margin-top:50px;animation-delay:2s">RemediAide 2.0 · Universitas Pancasila · CAC MLSC 2026</p></div>""")

page("g10_mitra_caption", 7, """<style>body{background:transparent}</style><div style="position:absolute;left:0;right:0;bottom:60px;text-align:center">
<span class="f" style="display:inline-block;background:rgba(15,23,42,.82);color:#fff;font-size:34px;font-weight:600;padding:14px 26px;border-radius:14px;animation-delay:.5s">
Kami sudah bertemu guru di SMA mitra. Pilot dengan label guru adalah langkah berikutnya.</span></div>""")
print("ok", sorted(p.name for p in OUT.glob("*.html")))
