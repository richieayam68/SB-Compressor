import io
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from kres import container, fs
from kres.container import ALGOS, KresError

ALGO_LIST = list(ALGOS)
random.seed(1)
SAMPLES = {
    "kosong": b"",
    "satu_byte": b"A",
    "satu_simbol": b"\x00" * 5000,
    "teks": (b"halo dunia, ini contoh teks kompresi. " * 400),
    "acak": bytes(random.randrange(256) for _ in range(4000)),
    "campuran": b"abc" * 300 + bytes(random.randrange(256) for _ in range(500)) + b"z" * 700,
    "run_panjang": b"\xff" * 1000 + b"\x01\x02" * 3 + b"\xff" * 129,
}


@pytest.mark.parametrize("algo", ALGO_LIST)
@pytest.mark.parametrize("name", SAMPLES)
def test_roundtrip_identik(algo, name):
    entries = [("data.bin", SAMPLES[name])]
    blob, _ = container.compress(entries, algo)
    restored, _ = container.decompress(blob)
    assert restored == entries


@pytest.mark.parametrize("algo", ALGO_LIST)
def test_data_berulang_mengecil(algo):
    data = b"\x00" * 3000 + b"A" * 3000 + b"BC" * 50  # RLE hanya efektif bila ada pengulangan byte
    _, st = container.compress([("a.txt", data)], algo)
    assert st["compressed"] < st["original"] and st["ratio"] > 0 and st["seconds"] >= 0


@pytest.mark.parametrize("algo", ALGO_LIST)
def test_folder_roundtrip_di_disk(tmp_path, algo):
    src = tmp_path / "proyek"
    (src / "sub").mkdir(parents=True)
    (src / "a.txt").write_bytes(SAMPLES["teks"])
    (src / "sub" / "b.bin").write_bytes(SAMPLES["campuran"])
    (src / "sub" / "kosong.dat").write_bytes(b"")

    entries = fs.collect(str(src))
    blob, st = container.compress(entries, algo)
    assert st["files"] == 3 and container.archive_base(entries) == "proyek"

    restored, _ = container.decompress(blob)
    out = tmp_path / "hasil"
    fs.extract(restored, str(out))
    assert (out / "proyek" / "a.txt").read_bytes() == SAMPLES["teks"]
    assert (out / "proyek" / "sub" / "b.bin").read_bytes() == SAMPLES["campuran"]
    assert (out / "proyek" / "sub" / "kosong.dat").read_bytes() == b""


def test_ekstensi_algoritma():
    assert [container.extension(a) for a in ("rle", "huffman", "lz77")] == [".rle", ".huff", ".kres"]


@pytest.mark.parametrize("algo", ALGO_LIST)
def test_file_rusak_terdeteksi(algo):
    blob, _ = container.compress([("a.txt", SAMPLES["teks"])], algo)
    rusak = bytearray(blob)
    rusak[-5] ^= 0xFF
    with pytest.raises(KresError):
        container.decompress(bytes(rusak))


def test_bukan_kres_ditolak():
    with pytest.raises(KresError):
        container.decompress(b"ini bukan file kres sama sekali, hanya teks biasa")


def test_path_berbahaya_ditolak(tmp_path):
    with pytest.raises(KresError):
        fs.extract([("../luar.txt", b"x")], str(tmp_path))


# ---- web ----
@pytest.fixture
def client():
    from app import app
    return app.test_client()


def test_web_kompres_lalu_dekompres(client):
    data = SAMPLES["teks"]
    r = client.post("/api/compress", data={"files": (io.BytesIO(data), "catatan.txt"), "algo": "huffman"})
    assert r.status_code == 200 and r.headers["X-Filename"] == "catatan.txt.huff"
    assert int(r.headers["X-Output-Size"]) < int(r.headers["X-Input-Size"])

    r2 = client.post("/api/decompress", data={"file": (io.BytesIO(r.data), "catatan.txt.huff")})
    assert r2.status_code == 200 and r2.data == data and r2.headers["X-Filename"] == "catatan.txt"


def test_web_folder_dan_bandingkan(client):
    form = {"files": [(io.BytesIO(b"aaaa" * 100), "x"), (io.BytesIO(b"bbbb" * 100), "y")],
            "paths": ["dok/a.txt", "dok/sub/b.txt"], "algo": "lz77"}
    r = client.post("/api/compress", data=form)
    assert r.headers["X-Filename"] == "dok.kres" and r.headers["X-Files"] == "2"

    form["files"] = [(io.BytesIO(b"aaaa" * 100), "x"), (io.BytesIO(b"bbbb" * 100), "y")]
    j = client.post("/api/compare", data=form).get_json()
    assert [row["algo"] for row in j["rows"]] == ["rle", "huffman", "lz77"]


def test_web_error_ramah(client):
    assert client.post("/api/compress", data={}).status_code == 400
    r = client.post("/api/decompress", data={"file": (io.BytesIO(b"x" * 50), "a.kres")})
    assert r.status_code == 400 and "error" in r.get_json()
