"""Membaca/menulis file dan folder asli di disk."""
import os

from .container import KresError


def safe_relpath(path):
    """Tolak path berbahaya (.., drive, absolut) saat mengekstrak arsip."""
    parts = [p for p in path.replace("\\", "/").split("/") if p not in ("", ".")]
    if not parts or any(p == ".." or ":" in p for p in parts):
        raise KresError(f"Path tidak aman di dalam arsip: {path!r}")
    return "/".join(parts)


def collect(path):
    """File -> [(nama, isi)]. Folder -> semua file di dalamnya (rekursif) dengan path relatif."""
    path = os.path.abspath(path)
    if os.path.isfile(path):
        with open(path, "rb") as f:
            return [(os.path.basename(path), f.read())]
    if os.path.isdir(path):
        parent, entries = os.path.dirname(path), []
        for root, dirs, files in os.walk(path):
            dirs.sort()
            for name in sorted(files):
                full = os.path.join(root, name)
                with open(full, "rb") as f:
                    entries.append((os.path.relpath(full, parent).replace(os.sep, "/"), f.read()))
        if not entries:
            raise KresError("Folder kosong, tidak ada file untuk dikompres.")
        return entries
    raise FileNotFoundError(f"Tidak ditemukan: {path}")


def extract(entries, outdir):
    """Tulis entri ke outdir, mengembalikan daftar path file yang dibuat."""
    written = []
    for path, data in entries:
        dest = os.path.join(outdir, *safe_relpath(path).split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(data)
        written.append(dest)
    return written
