# V60 Golden Window V7 — Revisi Alur & Dataset

## Menjalankan

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Mengapa dataset versi sebelumnya tidak muncul?

Dataset disimpan dalam file `v60_data.sqlite3` di folder aplikasi. Folder versi baru mempunyai database sendiri. **Tutup aplikasi**, lalu salin `v60_data.sqlite3` dari folder V6/V5 ke folder V7 sebelum menjalankan V7. Alternatif: ekspor JSON dari menu Laboratorium di versi yang masih berisi dataset, lalu impor di V7. Jangan menimpa database yang sudah berisi dataset baru tanpa cadangan.

## Cara pakai

1. Kalkulator Kopi: masukkan gram kopi, rasio, suhu ruangan, rentang konsumsi. Air dan volume estimasi langsung dihitung. Klik Hitung.
2. Laboratorium: unggah CSV `time_min,temp_c` atau isi tabel; gram kopi dan rasio otomatis menentukan volume estimasi. Jika ada volume nyata, centang opsi volume terukur.
3. Kalibrasi: pilih dua atau lebih dataset dan simpan model; status dan nama dataset sumber akan ditampilkan.
4. Numerical Methods: lihat pembuktian **untuk hasil resep terakhir di kalkulator**, grafik Euler/RK4/analitik, iterasi Newton-Raphson, galat, dan kesimpulan.

## Kejujuran ilmiah

- Retensi air default 2 g/g dan densitas 1 g/mL merupakan asumsi untuk estimasi volume.
- Mode umum menggunakan k asumsi, bukan konstanta baku literatur.
- Suhu awal tanpa pengukuran menggunakan rumus demonstrasi, bukan relasi empiris tervalidasi.
- Data dummy untuk uji algoritma, bukan bukti validitas prediksi.
- Kalibrasi dua/tiga volume masih eksploratif; validasi memerlukan pengamatan independen.
- Penyimpanan SQLite lokal dapat hilang saat hosting ephemeral; backup rutin.
