# V60 Golden Window

Tugas Besar Metode Numerik  
Kelompok 3  
Semester Gasal 2026/2027

## Deskripsi

V60 Golden Window merupakan aplikasi berbasis Python dan Streamlit
untuk memperkirakan waktu pendinginan kopi V60 setelah dituangkan
ke dalam mug keramik.

Perhitungan menggunakan Hukum Pendinginan Newton untuk menentukan
waktu ketika suhu kopi mencapai batas atas dan batas bawah suhu
konsumsi, serta durasi kopi berada dalam rentang suhu tersebut.

## Akses Aplikasi

https://v-sixty-golden-window.streamlit.app/

## Metode Numerik

- Regresi linear untuk menentukan konstanta pendinginan.
- Metode Euler untuk menghitung perubahan suhu terhadap waktu.
- Metode Runge-Kutta Orde 4 (RK4) sebagai metode pembanding.
- Metode Newton-Raphson untuk menentukan waktu tercapainya suhu target.
- Solusi analitik sebagai acuan perhitungan galat numerik.

## Menjalankan Program

Pastikan Python 3 sudah terpasang. Buka terminal pada direktori
aplikasi, kemudian jalankan perintah berikut.

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Petunjuk Penggunaan

### 1. Kalkulator Kopi

Masukkan massa bubuk kopi, rasio penyeduhan, suhu air seduh,
suhu lingkungan, dan rentang suhu konsumsi. Volume hasil seduhan
dihitung secara otomatis berdasarkan asumsi retensi air.

Klik tombol Hitung waktu minum untuk memperoleh hasil perhitungan.

### 2. Laboratorium

Data pendinginan dapat dimasukkan secara manual melalui tabel
atau diunggah dalam format CSV dan Excel.

Format data CSV yang digunakan:

```csv
time_min,temp_c
0.0,80.0
0.5,78.5
1.0,77.0
1.5,75.6
```

Pilih minimal dua dataset dengan volume berbeda untuk melakukan
kalibrasi hubungan antara volume dan konstanta pendinginan.

### 3. Numerical Methods

Halaman ini menampilkan perhitungan numerik berdasarkan hasil
terakhir pada halaman Kalkulator Kopi, meliputi grafik pendinginan,
tabel iterasi Euler dan RK4, iterasi Newton-Raphson, solusi analitik,
serta galat absolut.

Hasil iterasi Euler dan RK4 dapat diunduh dalam format CSV.

## Contoh Parameter Masukan

| Parameter | Nilai |
|---|---:|
| Massa bubuk kopi | 15 g |
| Rasio penyeduhan | 1:15 |
| Suhu air seduh | 93 °C |
| Suhu awal kopi | 80 °C |
| Suhu lingkungan | 27 °C |
| Retensi air | 2 g/g |
| Volume estimasi | 195 mL |
| Batas suhu atas | 66 °C |
| Batas suhu bawah | 58 °C |
| Langkah waktu | 2 menit |

## Contoh Hasil Perhitungan

Dengan model kalibrasi simulasi yang menggunakan konstanta
referensi 0,05682 per menit dan eksponen 0,8029, diperoleh hasil
sebagai berikut.

| Parameter | Hasil |
|---|---:|
| Konstanta pendinginan | 0,05798684 per menit |
| Waktu mencapai 66 °C | 5 menit 17 detik |
| Waktu mencapai 58 °C | 9 menit 15 detik |
| Durasi rentang konsumsi | 3 menit 58 detik |

## Asumsi dan Batasan

- Suhu lingkungan dianggap konstan selama proses pendinginan.
- Wadah yang digunakan berupa mug keramik tanpa penutup.
- Densitas kopi diasumsikan sebesar 1 g/mL.
- Retensi air diasumsikan sebesar 2 g per gram bubuk kopi.
- Konstanta pendinginan efektif dianggap tetap selama satu proses pendinginan.
- Rentang suhu konsumsi ditentukan berdasarkan masukan pengguna.
- Mode umum menggunakan parameter asumsi untuk simulasi.
- Data simulasi digunakan untuk pengujian algoritma dan perbandingan
  hasil perhitungan. Validasi empiris memerlukan data pengamatan
  secara langsung dan independen.

## Struktur Program

| Berkas | Keterangan |
|---|---|
| app.py | Antarmuka dan program utama |
| engine.py | Model matematika dan algoritma numerik |
| storage.py | Pengelolaan dataset dan penyimpanan SQLite |
| requirements.txt | Daftar pustaka Python yang digunakan |
| README.md | Dokumentasi dan petunjuk penggunaan |

## Penyimpanan Data

Dataset dan parameter kalibrasi disimpan menggunakan SQLite.
Pencadangan data dapat dilakukan melalui menu Laboratorium
dalam format JSON.
