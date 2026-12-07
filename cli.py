"""Mode CLI untuk KRES.

Contoh:
  python cli.py compress foto.bmp -a huffman
  python cli.py compress "C:\\Users\\Saya\\Dokumen" -a lz77
  python cli.py decompress foto.bmp.huff
  python cli.py compare laporan.txt
"""
import argparse
import os
import sys

from kres import container, fs
from kres.container import ALGOS, KresError, human_size


def show(rows):
    w = max(len(k) for k, _ in rows)
    for k, v in rows:
        print(f"  {k:<{w}} : {v}")


def fmt_time(s):
    return f"{s * 1000:.1f} ms" if s < 1 else f"{s:.2f} s"


def cmd_compress(a):
    entries = fs.collect(a.path)
    data, st = container.compress(entries, a.algo)
    out = a.output or os.path.abspath(a.path) + container.extension(a.algo)
    with open(out, "wb") as f:
        f.write(data)
    print(f"Berhasil -> {out}")
    show([
        ("Algoritma", st["label"]), ("Jumlah file", st["files"]),
        ("Ukuran asli", f"{human_size(st['original'])} ({st['original']:,} B)"),
        ("Ukuran hasil", f"{human_size(st['compressed'])} ({st['compressed']:,} B)"),
        ("Rasio kompresi", f"{st['ratio']:.2f}%"),
        ("Waktu kompresi", fmt_time(st["seconds"])),
    ])
    if a.verifikasi:
        restored, _ = container.decompress(data)
        print("  Verifikasi     :", "OK, identik dengan aslinya" if restored == entries else "GAGAL")
        if restored != entries:
            return 1


def cmd_decompress(a):
    with open(a.path, "rb") as f:
        entries, st = container.decompress(f.read())
    outdir = a.output or os.path.splitext(os.path.abspath(a.path))[0] + "_dekompres"
    files = fs.extract(entries, outdir)
    print(f"Berhasil -> {outdir}")
    show([
        ("Algoritma", st["label"]), ("Jumlah file", len(files)),
        ("Ukuran arsip", human_size(st["compressed"])),
        ("Ukuran hasil", human_size(st["restored"])),
        ("Waktu dekompresi", fmt_time(st["seconds"])),
        ("Integritas", "CRC32 cocok"),
    ])


def cmd_compare(a):
    entries = fs.collect(a.path)
    print(f"{'Algoritma':<10}{'Asli':>12}{'Hasil':>12}{'Rasio':>10}{'Waktu':>12}")
    for algo in ALGOS:
        _, st = container.compress(entries, algo)
        print(f"{st['label']:<10}{human_size(st['original']):>12}{human_size(st['compressed']):>12}"
              f"{st['ratio']:>9.1f}%{fmt_time(st['seconds']):>12}")


def main():
    p = argparse.ArgumentParser(description="KRES - kompresor RLE / Huffman / LZ77")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("compress", help="kompres file atau folder")
    c.add_argument("path")
    c.add_argument("-a", "--algo", choices=list(ALGOS), default="lz77")
    c.add_argument("-o", "--output", help="nama file hasil (default: <path>.<ekstensi>)")
    c.add_argument("--verifikasi", action="store_true", help="dekompres ulang & bandingkan")
    c.set_defaults(fn=cmd_compress)

    d = sub.add_parser("decompress", help="dekompres file .kres/.huff/.rle")
    d.add_argument("path")
    d.add_argument("-o", "--output", help="folder tujuan (default: <nama>_dekompres)")
    d.set_defaults(fn=cmd_decompress)

    m = sub.add_parser("compare", help="bandingkan ketiga algoritma")
    m.add_argument("path")
    m.set_defaults(fn=cmd_compare)

    a = p.parse_args()
    try:
        return a.fn(a) or 0
    except (KresError, FileNotFoundError, PermissionError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
