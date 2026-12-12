# Rapor TK v0.5 — QA / acceptance report
Tanggal: 12 Desember 2026. Windows, local-only.
## Regression
50/50 PASS (41.533 s): engine 13, web 11, report form 10, export 10, backup 6. Log TEST_RESULTS_WINDOWS.txt.
## E2E dan benchmark
Cold-cache Flask test-client E2E, 25 siswa sintetis dari CSV, pengisian 45 indikator dan 10 narasi per siswa, LibreOffice aktual: 25/25 berhasil, 318.90 detik, mean 12.72 s, median 9.97 s, min 7.81 s, max 41.64 s. 25 DOCX + 25 PDF, ZIP 11,246,745 byte CRC PASS. Target awal 120 detik belum tercapai. Tidak ada paralelisme.
Folder: output/qa/benchmark_c417fd5eb7 (summary.json, content_audit.json, visual_summary.json, exports).
## Audit dokumen
1,125 baris checklist sesuai data, 1,100 glyph centang PDF, 25 BD tanpa centang, 226 halaman (24 x 9 + 1 x 10). Tidak ditemukan placeholder dinamis, nama siswa QA lain, marker identitas referensi yang diperiksa, halaman kosong, atau word bounding box di luar halaman. Visual montage dua dokumen (9 dan 10 halaman) diperiksa; halaman narasi akhir bisa memiliki ruang kosong. Bukan validasi cetak seluruh halaman oleh guru.
## Audit browser
Microsoft Edge/Playwright dengan database terpisah: settings, biodata, autosave, reload, keyboard, pengisian lengkap, pilih siswa, unduh DOCX, panduan backup. 18/18 cek overflow (6 halaman pada 1366/768/390 px), 0 page errors. Perbaikan label aksesibilitas ikon sidebar. Folder output/qa/browser_c795692c berisi screenshot dan summary.json. Uji interaksi PDF viewer browser belum dilakukan; PDF aktual diuji backend.
## Backup dan restore
Backup_Data.bat, Restore_Data.bat, Hentikan_Rapor.bat, panduan /backup. Offline, ZIP berisi database konsisten, template, defaults dan hasil ekspor web. Tidak berisi cache/QA/program. Validasi checksum, skema, integritas SQLite, path ZIP; backup sebelum restore, rollback apabila gagal. 6/6 tes dengan database terpisah, tidak melakukan restore pada data utama. Backup awal lokal terverifikasi. ZIP tidak terenkripsi; gunakan hanya backup tepercaya. Batas 2 GiB/20.000 file.
## Deployment lokal
v0.5 berjalan pada 127.0.0.1:8765; dashboard, backup, generate dan settings HTTP 200. Database integrity OK, 0 siswa dan 0 draf sebelum/sesudah. Dokumen referensi lokal tidak berubah.
## Batas rilis
MVP teknis untuk uji pengguna, belum UAT guru. Satu kelas aktif, input per siswa, indikator tetap, narasi teks biasa, tanpa upload foto via web, tanpa queue persisten, tanpa riwayat versi final. Batch masih sinkron. Audit visual representatif, bukan pemeriksaan seluruh 226 halaman pada ukuran cetak. Tidak ada commit/push/deploy cloud.
