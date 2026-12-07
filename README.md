# KRES – Kompresor File Buatan Sendiri

Aplikasi seperti WinRAR / 7-Zip versi mini, tetapi **algoritma kompresinya ditulis sendiri** dengan Python murni
(tanpa `zipfile`, `zlib`, atau library kompresi lain). Bekerja pada file dan folder asli di disk Windows
lewat **mode CLI**, dan lewat **GUI web** (unggah file dari komputer, unduh hasilnya).

## Fitur

| Kebutuhan | Status | Keterangan |
|---|---|---|
| Kompres 1 file → `.kres` / `.huff` / `.rle` | ✅ | Ekstensi mengikuti algoritma: LZ77 → `.kres`, Huffman → `.huff`, RLE → `.rle` |
| Dekompres kembali 100% | ✅ | Diverifikasi dengan ukuran dan checksum CRC32; file rusak ditolak |
| Pilih algoritma: RLE, Huffman, LZ77 | ✅ | CLI `-a`, GUI lewat pilihan algoritma |
| Perbandingan: ukuran asli, ukuran hasil, rasio (%), waktu | ✅ | Tampil setiap kompresi; tombol/perintah *bandingkan* menjalankan ketiganya sekaligus |
| Kompres folder (banyak file sekaligus) | ✅ | Rekursif, struktur subfolder dipertahankan |
| Mode GUI | ✅ | Halaman web: tarik-lepas file/folder |

Ekstensi dekompresi tidak dipaksa: semua jenis file dikenali dari header, jadi `.kres`, `.huff`, atau `.rle` bisa didekompres oleh perintah yang sama.

## Struktur Proyek
```
web-file-compressor/
├── app.py                # GUI web (Flask) + API
├── cli.py                # Mode CLI
├── kres/
│   ├── rle.py            # Algoritma RLE (gaya PackBits)
│   ├── huffman.py        # Huffman kanonik
│   ├── lz77.py           # LZ77/LZSS, jendela 32 KB
│   ├── container.py      # Format file KRES, kompres/dekompres, statistik
│   └── fs.py             # Baca/tulis file & folder di disk
├── templates/index.html  # Halaman GUI
├── static/               # style.css, app.js
├── tests/test_kres.py    # 36 unit test
└── requirements.txt
```

## Menjalankan di VS Code (Windows)
1. Pasang **Python 3.12 atau 3.13** (versi pra-rilis seperti 3.15 sering belum didukung Flask) dan ekstensi **Python** di VS Code.
2. **File → Open Folder**, pilih folder yang langsung berisi `app.py` (bukan folder di atasnya).
3. Buka terminal (`` Ctrl+` ``):
   ```powershell
   python -m venv venv
   venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   Jika PowerShell menolak mengaktifkan venv: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
4. Pilih interpreter: `Ctrl+Shift+P` → **Python: Select Interpreter** → `venv`.
5. Jalankan GUI: tekan **F5** (konfigurasi *GUI Web*) atau `python app.py`, lalu buka http://127.0.0.1:5000.

## Mode GUI
- **Kompres**: tarik file/folder (atau pakai tombol *Pilih file* / *Pilih folder*), pilih algoritma, klik **Kompres**, lalu unduh hasilnya. Tombol **Bandingkan semua algoritma** menampilkan tabel ukuran, rasio, dan waktu untuk RLE, Huffman, dan LZ77.
- **Dekompres**: pilih berkas `.kres` / `.huff` / `.rle`. File tunggal diunduh dengan nama aslinya; hasil folder diunduh sebagai `.zip` (ZIP hanya pembungkus agar bisa diunduh sebagai satu berkas, tanpa kompresi).
- Batas unggahan 20 MB (ubah dengan variabel lingkungan `MAX_MB`, mis. `$env:MAX_MB=50; python app.py`). Algoritma ditulis dengan Python murni sehingga lebih lambat dari library C.

## Mode CLI (file asli di Windows)
```powershell
# kompres file -> foto.bmp.huff di folder yang sama
python cli.py compress foto.bmp -a huffman

# kompres folder -> Dokumen.kres, lalu verifikasi hasilnya
python cli.py compress "C:\Users\Saya\Dokumen" -a lz77 --verifikasi

# dekompres -> folder Dokumen_dekompres (atau tentukan dengan -o)
python cli.py decompress "C:\Users\Saya\Dokumen.kres"

# bandingkan ketiga algoritma pada satu file/folder
python cli.py compare laporan.txt
```
Contoh keluaran:
```
Berhasil -> C:\...\dok.huff
  Algoritma      : Huffman
  Jumlah file    : 2
  Ukuran asli    : 50.1 KB (51,280 B)
  Ukuran hasil   : 24.8 KB (25,445 B)
  Rasio kompresi : 50.38%
  Waktu kompresi : 3.8 ms
```
Hasil dekompresi selalu ditulis ke folder baru sehingga file asli tidak tertimpa.

## Cara Kerja Algoritma
- **RLE** (`kres/rle.py`): gaya PackBits. Pengulangan 3+ byte diganti `[hitungan][byte]`, sisanya disalin sebagai literal. Data acak hanya membesar ±0,8%. Efektif untuk data berulang (BMP, log); pada teks biasa tidak banyak membantu.
- **Huffman** (`kres/huffman.py`): menghitung frekuensi tiap byte, membangun pohon Huffman, lalu memakai *kode kanonik* sehingga header cukup menyimpan panjang kode. Panjang kode dibatasi 15 bit agar dekompresi memakai tabel lookup yang cepat.
- **LZ77** (`kres/lz77.py`): jendela geser 32 KB dengan pencarian *hash chain*. Pengulangan diganti pasangan (jarak, panjang 4–259), sisanya literal, dikelompokkan per 8 item dengan byte flag.

## Format Berkas `.kres` / `.huff` / `.rle`
Header 19 byte (big-endian), diikuti data terkompresi:

| Offset | Ukuran | Isi |
|---|---|---|
| 0 | 4 | Magic `KRES` |
| 4 | 1 | Versi (1) |
| 5 | 1 | Algoritma (1 = RLE, 2 = Huffman, 3 = LZ77) |
| 6 | 1 | Jenis (0 = satu file, 1 = folder/banyak file) |
| 7 | 8 | Ukuran arsip mentah |
| 15 | 4 | CRC32 arsip mentah |

Arsip mentah: `[jumlah entri:4]` lalu per entri `[panjang path:2][path UTF-8][ukuran:8][isi]`.
Semua file dalam satu kompresi diproses sebagai satu blok (seperti arsip *solid*).

## Rasio Kompresi
`Rasio = (1 − ukuran hasil ÷ ukuran asli) × 100%`. Semakin besar semakin baik; nilai negatif berarti file membesar (mis. RLE pada teks, atau file yang sudah terkompresi seperti JPG/MP4/ZIP).

## Pengujian
```powershell
python -m pytest
```
Menguji round-trip identik untuk setiap algoritma (data kosong, 1 byte, 1 simbol, acak, berulang), kompres folder di disk, deteksi file rusak, penolakan path berbahaya, dan API web.

## Keterbatasan
- Folder kosong dan atribut file (tanggal, izin) tidak disimpan; hanya file dan path-nya.
- Seluruh isi dibaca ke memori, jadi file sangat besar membutuhkan RAM besar.
- Kecepatan: kisaran 1 MB/detik untuk LZ77 pada teks (Huffman dan RLE lebih cepat).
