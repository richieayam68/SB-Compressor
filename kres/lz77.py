"""LZ77 (varian LZSS) dengan jendela geser 32 KB.

Data dikelompokkan per 8 item, didahului 1 byte flag (bit=1 -> match):
  literal : 1 byte
  match   : 2 byte (jarak-1, big-endian) + 1 byte (panjang-4)  -> panjang 4..259
Pencarian match memakai hash chain berdasarkan 4 byte pertama.
"""
from array import array

WINDOW = 32768
MIN_LEN = 4
MAX_LEN = 259
MAX_CHAIN = 24


def compress(data: bytes) -> bytes:
    n = len(data)
    out = bytearray()
    head = {}
    prev = array("i", [-1]) * n
    i = flags = fbit = fpos = 0

    while i < n:
        best_len = best_off = 0
        if i + MIN_LEN <= n:
            cand = head.get(data[i:i + MIN_LEN], -1)
            limit = i - WINDOW
            maxl = min(MAX_LEN, n - i)
            chain = MAX_CHAIN
            while cand >= 0 and cand >= limit and chain:
                l = MIN_LEN
                while l + 8 <= maxl and data[cand + l:cand + l + 8] == data[i + l:i + l + 8]:
                    l += 8
                while l < maxl and data[cand + l] == data[i + l]:
                    l += 1
                if l > best_len:
                    best_len, best_off = l, i - cand
                    if l == maxl:
                        break
                cand = prev[cand]
                chain -= 1

        if fbit == 0:
            fpos = len(out)
            out.append(0)
            flags = 0
        if best_len >= MIN_LEN:
            flags |= 1 << fbit
            off = best_off - 1
            out.append(off >> 8)
            out.append(off & 255)
            out.append(best_len - MIN_LEN)
            step = best_len
        else:
            out.append(data[i])
            step = 1
        fbit += 1
        if fbit == 8:
            out[fpos] = flags
            fbit = 0

        for p in range(i, min(i + step, n - MIN_LEN + 1)):  # daftarkan posisi ke hash chain
            key = data[p:p + MIN_LEN]
            prev[p] = head.get(key, -1)
            head[key] = p
        i += step

    if fbit:
        out[fpos] = flags
    return bytes(out)


def decompress(data: bytes, size: int) -> bytes:
    out = bytearray()
    i = 0
    try:
        while len(out) < size:
            flags = data[i]
            i += 1
            for bit in range(8):
                if len(out) >= size:
                    break
                if (flags >> bit) & 1:
                    off = ((data[i] << 8) | data[i + 1]) + 1
                    length = data[i + 2] + MIN_LEN
                    i += 3
                    start = len(out) - off
                    if start < 0:
                        raise ValueError("Referensi LZ77 tidak valid.")
                    if off >= length:
                        out += out[start:start + length]
                    else:  # match tumpang tindih -> ulangi pola
                        out += (out[start:] * (length // off + 1))[:length]
                else:
                    out.append(data[i])
                    i += 1
    except IndexError:
        raise ValueError("Data LZ77 terpotong.")
    if len(out) != size:
        raise ValueError("Ukuran hasil LZ77 tidak sesuai.")
    return bytes(out)
