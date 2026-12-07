"""Huffman kanonik.

Payload: [jumlah simbol: 2 byte] [pasangan (simbol, panjang kode) x jumlah] [bit data].
Panjang kode dibatasi 15 bit agar dekompresi bisa memakai tabel lookup.
"""
import heapq
import struct
from collections import Counter

MAX_LEN = 15


def _lengths(freq):
    if len(freq) == 1:
        return {next(iter(freq)): 1}
    f = dict(freq)
    while True:
        heap = [(c, s, s) for s, c in f.items()]  # (jumlah, penentu urutan, node)
        heapq.heapify(heap)
        uid = 256
        while len(heap) > 1:
            c1, _, n1 = heapq.heappop(heap)
            c2, _, n2 = heapq.heappop(heap)
            heapq.heappush(heap, (c1 + c2, uid, (n1, n2)))
            uid += 1
        lengths, stack = {}, [(heap[0][2], 0)]
        while stack:
            node, d = stack.pop()
            if isinstance(node, tuple):
                stack.append((node[0], d + 1))
                stack.append((node[1], d + 1))
            else:
                lengths[node] = d
        if max(lengths.values()) <= MAX_LEN:
            return lengths
        f = {s: (c >> 1) | 1 for s, c in f.items()}  # ratakan frekuensi lalu ulangi


def _canonical(lengths):
    order = sorted(lengths.items(), key=lambda kv: (kv[1], kv[0]))
    codes, code, prev = {}, 0, order[0][1]
    for sym, ln in order:
        code <<= ln - prev
        prev = ln
        codes[sym] = (code, ln)
        code += 1
    return codes


def compress(data: bytes) -> bytes:
    if not data:
        return b""
    lengths = _lengths(Counter(data))
    codes = _canonical(lengths)
    out = bytearray(struct.pack(">H", len(lengths)))
    for s, ln in sorted(lengths.items()):
        out += bytes((s, ln))

    table = [""] * 256
    for s, (c, ln) in codes.items():
        table[s] = format(c, "0%db" % ln)
    get = table.__getitem__

    leftover, CH = "", 1 << 16
    for k in range(0, len(data), CH):
        s = leftover + "".join(map(get, data[k:k + CH]))
        cut = len(s) & ~7
        if cut:
            out += int(s[:cut], 2).to_bytes(cut >> 3, "big")
        leftover = s[cut:]
    if leftover:
        out.append(int(leftover.ljust(8, "0"), 2))
    return bytes(out)


def decompress(data: bytes, size: int) -> bytes:
    if size == 0:
        return b""
    try:
        n = struct.unpack_from(">H", data, 0)[0]
        pos, lengths = 2, {}
        for _ in range(n):
            lengths[data[pos]] = data[pos + 1]
            pos += 2
    except (struct.error, IndexError):
        raise ValueError("Header Huffman rusak.")
    if not lengths or any(not 1 <= ln <= MAX_LEN for ln in lengths.values()):
        raise ValueError("Header Huffman rusak.")

    tab = [0] * (1 << MAX_LEN)
    for s, (c, ln) in _canonical(lengths).items():
        start = c << (MAX_LEN - ln)
        end = start + (1 << (MAX_LEN - ln))
        if end > len(tab):
            raise ValueError("Tabel Huffman tidak valid.")
        tab[start:end] = [(s << 4) | ln] * (end - start)

    stream = bytes(data[pos:]) + b"\0" * 8
    out = bytearray(size)
    i = buf = nbits = p = 0
    mask = (1 << MAX_LEN) - 1
    while i < size:
        buf = ((buf & ((1 << nbits) - 1)) << 48) | int.from_bytes(stream[p:p + 6], "big")
        p += 6
        nbits += 48
        while nbits >= MAX_LEN and i < size:
            e = tab[(buf >> (nbits - MAX_LEN)) & mask]
            out[i] = e >> 4
            i += 1
            nbits -= e & 15
        if p > len(stream) + 6:
            raise ValueError("Data Huffman terpotong.")
    return bytes(out)
