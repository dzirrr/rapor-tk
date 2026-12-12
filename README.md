# Rapor TK

**Local Report Automation Tool** — aplikasi web lokal untuk membantu guru TK/PAUD menyusun rapor Word dan PDF tanpa mengedit dokumen satu per satu.

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Versi 0.5 · Windows-first · Offline · Tanpa AI · Gratis dan open source.

## Fitur

- Kelola biodata siswa, cari, edit, arsipkan, dan impor Excel/CSV.
- Isi capaian perkembangan, hafalan, membaca, kehadiran, pertumbuhan, dan narasi secara manual.
- Autosave, simpan manual, shortcut penilaian, dan pemeriksaan kelengkapan.
- Pratinjau PDF aktual, generate satu siswa atau massal, ekspor DOCX/PDF/ZIP.
- SQLite lokal, backup dan restore manual dengan validasi checksum.
- Tidak membutuhkan akun, API key, layanan cloud, atau internet setelah instalasi.

## Persyaratan

- Windows 10/11, Python 3.11 atau lebih baru yang kompatibel dengan dependensi, dan Git (opsional untuk ZIP).
- LibreOffice untuk PDF, unduh dari https://www.libreoffice.org/download/download-libreoffice/ . Microsoft Word tidak wajib.
- Browser modern (Edge/Chrome). Internet diperlukan hanya untuk memperoleh program dan memasang dependensi.

## Instalasi cepat (Windows)

1. Clone repository ini atau pilih **Code > Download ZIP** di GitHub, lalu ekstrak.
2. Instal Python dari https://www.python.org/downloads/ dan LibreOffice.
3. Klik dua kali `Setup_Rapor.bat`. Script membuat virtual environment, memasang dependensi, dan menghasilkan template demo generik serta data sintetis. Template lokal yang sudah ada tidak ditimpa.
4. Jalankan `Jalankan_Rapor.bat`, buka http://127.0.0.1:8765 .

Atau jalankan di PowerShell:

```powershell
git clone https://github.com/dzirrr/rapor-tk.git
cd rapor-tk
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_demo.py
.\.venv\Scripts\python.exe app.py
```

Jika port 8765 terpakai, hentikan instance Rapor TK sebelumnya. Jangan membuka server ke jaringan publik. Hentikan melalui Ctrl+C atau `Hentikan_Rapor.bat` setelah semua perubahan tersimpan dan tidak ada ekspor aktif.

## Cara penggunaan

1. **Pengaturan:** isi nama sekolah, alamat, kepala sekolah, wali kelas, kelas, semester, tahun ajaran, dan tanggal rapor.
2. **Data Siswa:** tambah siswa atau unduh template Excel lalu impor XLSX/CSV. Simpan NIS/NISN dan kontak sebagai teks agar nol awal tidak hilang.
3. **Pengisian Rapor:** isi 16 indikator perkembangan, 29 indikator hafalan, dua capaian membaca, kehadiran, pertumbuhan, 10 narasi, dan catatan. BSB/BSH/MB/BB adalah kategori capaian; BD berbeda dari belum diisi. Nilai harus ditetapkan guru.
4. **Generate Rapor:** pilih siswa yang lengkap, periksa PDF, lalu unduh Word, PDF atau ZIP.
5. **Backup:** simpan perubahan, tutup server, jalankan `Backup_Data.bat`. Untuk pemulihan, jalankan `Restore_Data.bat`, pilih ZIP dan konfirmasi RESTORE. Backup keselamatan dibuat sebelum restore.

## Template demo dan format sekolah

Repository tidak memuat dokumen referensi, logo, identitas siswa, indikator asli sekolah, atau desain rapor milik sekolah. `setup_demo.py` membuat template generik orisinal dengan indikator contoh; bukan standar kurikulum resmi. Gunakan data fiktif untuk pengujian. Sesuaikan dengan kebijakan sekolah sebelum dipakai untuk rapor resmi.

Mesin ini memakai struktur Word tertentu (16 tabel, 61 paragraf utama, posisi placeholder terpetakan). Bukan generator universal untuk semua DOCX. Adapter `report_engine/prepare_template.py` dibuat untuk format referensi Desember 2026 yang kompatibel; pengguna harus menyediakan sendiri dokumen yang berizin, memeriksa hasil sanitasi, dan menguji kesesuaian desain. Jangan menimpa template/konfigurasi aktif tanpa backup. Untuk format berbeda, ubah adapter/renderer dan pengujiannya.

## Teknologi

Python, Flask, Waitress, HTML/CSS/JavaScript, Bootstrap 5.3.3 (lokal), SQLite, openpyxl, docxtpl, python-docx, Pillow, pypdf, LibreOffice Headless.

## Struktur proyek

```text
app.py                  # aplikasi web
report_forms.py         # draf penilaian dan validasi
report_exports.py       # pratinjau, cache dan ekspor
report_engine/          # renderer Word dan PDF
setup_demo.py           # generator template demo
backup_restore.py       # backup/restore offline
templates/ static/      # antarmuka
tests/                  # regression tests
examples/               # pembuat data sintetis
database/               # dibuat lokal, tidak dilacak Git
report_templates/       # dibuat lokal, tidak dilacak Git
output/ backups/        # data lokal, tidak dilacak Git
```

## Pengujian

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe benchmark_25.py
```

Untuk audit browser dan PDF opsional: instal `requirements-dev.txt` (Playwright, PyMuPDF); `qa_browser.py` memakai Edge terinstal. Skrip QA menghasilkan data sintetis terpisah. Lihat [QA_REPORT.md](QA_REPORT.md) untuk hasil v0.5 pada perangkat pengembangan, bukan jaminan kinerja semua komputer. Benchmark sebelumnya: 25/25 rapor, 318,90 detik cold cache; target 120 detik belum tercapai.

## Privasi dan batasan

Data dan file hasil tetap di komputer. Aplikasi hanya mendengarkan localhost. Tidak ada autentikasi multi-user, enkripsi database atau backup. ZIP backup memuat data pribadi; simpan dengan akses terbatas. Jangan mengunggah folder runtime ke GitHub. Gunakan hanya template dan backup dari sumber tepercaya.

MVP mendukung satu kelas aktif, pengisian per siswa, daftar indikator tetap, narasi teks biasa, serta batch berurutan. Unggah foto melalui web, pengelolaan multi-kelas, pengeditan rich text, dan antrean persisten belum tersedia. Status: siap uji coba pengguna lokal, belum tervalidasi melalui UAT guru dan pencetakan resmi.

## Kontribusi

Issue dan pull request dipersilakan. Sertakan versi Python/LibreOffice, langkah reproduksi, dan data sintetis; jangan melampirkan identitas anak, foto, atau dokumen rapor asli.

## Lisensi

Kode aplikasi menggunakan [MIT License](LICENSE). Bootstrap dan dependensi lain memiliki lisensi masing-masing; lihat [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Dokumen sekolah dan data pengguna bukan bagian dari lisensi ini.
