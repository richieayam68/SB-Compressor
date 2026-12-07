"""Format berkas KRES + API tingkat tinggi (kompres/dekompres satu atau banyak file).

Header (19 byte, big-endian):
  magic "KRES" | versi (1) | kode algoritma (1) | jenis (1) | ukuran arsip mentah (8) | CRC32 (4)
Setelah header: data hasil kompresi algoritma terpilih atas "arsip mentah":
  [jumlah entri: 4] lalu per entri [panjang path: 2][path UTF-8][ukuran: 8][isi file]
"""
import binascii
import struct
import time

from . import huffman, lz77, rle


class KresError(ValueError):
    """File KRES rusak atau permintaan tidak valid."""


KIND_FILE, KIND_FOLDER = 0, 1
MAGIC, VERSION = b"KRES", 1
HEADER = struct.Struct(">4sBBBQI")

# nama: (kode, modul, ekstensi, label)
ALGOS = {
    "rle": (1, rle, ".rle", "RLE"),
    "huffman": (2, huffman, ".huff", "Huffman"),
    "lz77": (3, lz77, ".kres", "LZ77"),
}
_BY_CODE = {v[0]: k for k, v in ALGOS.items()}


def extension(algo):
    return ALGOS[algo][2]


def human_size(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def kind_of(entries):
    return KIND_FILE if len(entries) == 1 and "/" not in entries[0][0] else KIND_FOLDER


def archive_base(entries):
    """Nama dasar arsip: nama file, nama folder, atau 'arsip' untuk banyak file lepas."""
    if len(entries) == 1:
        return entries[0][0].split("/")[-1]
    roots = {p.split("/")[0] for p, _ in entries if "/" in p}
    if len(roots) == 1 and all("/" in p for p, _ in entries):
        return roots.pop()
    return "arsip"


def pack_entries(entries):
    parts = [struct.pack(">I", len(entries))]
    for path, data in entries:
        p = path.encode("utf-8")
        parts += [struct.pack(">H", len(p)), p, struct.pack(">Q", len(data)), data]
    return b"".join(parts)


def unpack_entries(blob):
    try:
        (count,) = struct.unpack_from(">I", blob, 0)
        pos, entries = 4, []
        for _ in range(count):
            (plen,) = struct.unpack_from(">H", blob, pos)
            pos += 2
            path = blob[pos:pos + plen].decode("utf-8")
            pos += plen
            (size,) = struct.unpack_from(">Q", blob, pos)
            pos += 8
            if pos + size > len(blob):
                raise KresError("Arsip terpotong.")
            entries.append((path, blob[pos:pos + size]))
            pos += size
    except (struct.error, UnicodeDecodeError):
        raise KresError("Isi arsip rusak.")
    return entries


def compress(entries, algo="lz77"):
    """entries: [(path, bytes)]. Mengembalikan (bytes_kres, statistik)."""
    if algo not in ALGOS:
        raise KresError(f"Algoritma tidak dikenal: {algo}")
    if not entries:
        raise KresError("Tidak ada file untuk dikompres.")
    code, mod, _, label = ALGOS[algo]
    blob = pack_entries(entries)

    t0 = time.perf_counter()
    payload = mod.compress(blob)
    seconds = time.perf_counter() - t0

    out = HEADER.pack(MAGIC, VERSION, code, kind_of(entries), len(blob), binascii.crc32(blob)) + payload
    original = sum(len(d) for _, d in entries)
    return out, {
        "algo": algo, "label": label, "files": len(entries),
        "original": original, "compressed": len(out),
        "ratio": (1 - len(out) / original) * 100 if original else 0.0,
        "seconds": seconds,
    }


def decompress(data):
    """Mengembalikan (entries, statistik). Memverifikasi ukuran dan CRC32."""
    if len(data) < HEADER.size:
        raise KresError("Bukan file KRES yang valid.")
    magic, ver, code, kind, size, crc = HEADER.unpack_from(data, 0)
    if magic != MAGIC:
        raise KresError("Bukan file KRES yang valid (header tidak cocok).")
    if ver != VERSION or code not in _BY_CODE:
        raise KresError("Versi atau algoritma file tidak didukung.")
    algo = _BY_CODE[code]

    t0 = time.perf_counter()
    try:
        blob = ALGOS[algo][1].decompress(data[HEADER.size:], size)
    except (ValueError, IndexError, struct.error) as e:
        raise KresError(f"File rusak: {e}")
    seconds = time.perf_counter() - t0

    if binascii.crc32(blob) != crc:
        raise KresError("File rusak: checksum CRC32 tidak cocok.")
    entries = unpack_entries(blob)
    return entries, {
        "algo": algo, "label": ALGOS[algo][3], "kind": kind, "files": len(entries),
        "compressed": len(data), "restored": sum(len(d) for _, d in entries),
        "seconds": seconds,
    }
