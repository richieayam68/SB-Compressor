"""RLE (Run-Length Encoding) gaya PackBits.

Byte kontrol c:
  0..127   -> salin (c+1) byte literal yang mengikuti
  129..255 -> ulangi 1 byte berikutnya sebanyak (257 - c) kali (2..128)
  128      -> tidak dipakai
Dengan format ini data acak hanya membesar sekitar 0,8%, tidak dua kali lipat.
"""


def _flush(out, data, start, end):
    while start < end:
        n = min(128, end - start)
        out.append(n - 1)
        out += data[start:start + n]
        start += n


def compress(data: bytes) -> bytes:
    out = bytearray()
    n, i, lit = len(data), 0, 0
    while i < n:
        b = data[i]
        j = i + 1
        while j < n and j - i < 128 and data[j] == b:
            j += 1
        if j - i >= 3:  # pengulangan >= 3 baru menguntungkan
            _flush(out, data, lit, i)
            out.append(257 - (j - i))
            out.append(b)
            lit = j
        i = j
    _flush(out, data, lit, n)
    return bytes(out)


def decompress(data: bytes, size: int) -> bytes:
    out = bytearray()
    i, n = 0, len(data)
    try:
        while i < n:
            c = data[i]
            i += 1
            if c < 128:
                k = c + 1
                chunk = data[i:i + k]
                if len(chunk) < k:
                    raise ValueError("Data RLE terpotong.")
                out += chunk
                i += k
            elif c > 128:
                out += bytes((data[i],)) * (257 - c)
                i += 1
    except IndexError:
        raise ValueError("Data RLE terpotong.")
    if len(out) != size:
        raise ValueError("Ukuran hasil RLE tidak sesuai.")
    return bytes(out)
