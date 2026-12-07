"""GUI web KRES - jalankan: python app.py lalu buka http://127.0.0.1:5000"""
import io
import os
import zipfile

from flask import Flask, jsonify, render_template, request, send_file
from werkzeug.utils import secure_filename

from kres import container
from kres.container import ALGOS, KresError

MAX_MB = int(os.environ.get("MAX_MB", 20))  # algoritma ditulis dengan Python murni -> batasi ukuran

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_MB * 1024 * 1024
app.config["MAX_FORM_PARTS"] = 20000  # folder berisi banyak file


def clean_path(raw):
    parts = [secure_filename(p) for p in raw.replace("\\", "/").split("/")]
    return "/".join(p for p in parts if p) or "file"


def read_uploads():
    uploads = [f for f in request.files.getlist("files") if f.filename]
    if not uploads:
        raise KresError("Pilih minimal satu file.")
    paths = request.form.getlist("paths")
    return [(clean_path(paths[i] if i < len(paths) else f.filename), f.read())
            for i, f in enumerate(uploads)]


def reply(data, name, mime, input_size, output_size, ratio, seconds, files):
    resp = send_file(io.BytesIO(data), mimetype=mime, as_attachment=True, download_name=name)
    h = resp.headers
    h["X-Filename"], h["X-Input-Size"], h["X-Output-Size"] = name, str(input_size), str(output_size)
    h["X-Ratio"], h["X-Time-Ms"], h["X-Files"] = f"{ratio:.4f}", f"{seconds * 1000:.3f}", str(files)
    return resp


@app.get("/")
def index():
    return render_template("index.html", max_mb=MAX_MB)


@app.post("/api/compress")
def api_compress():
    entries = read_uploads()
    algo = request.form.get("algo", "lz77")
    data, st = container.compress(entries, algo)
    name = container.archive_base(entries) + container.extension(algo)
    return reply(data, name, "application/octet-stream", st["original"], st["compressed"],
                 st["ratio"], st["seconds"], st["files"])


@app.post("/api/compare")
def api_compare():
    entries = read_uploads()
    rows = []
    for algo in ALGOS:
        _, st = container.compress(entries, algo)
        rows.append({k: st[k] for k in ("algo", "label", "compressed", "ratio", "seconds")})
    return jsonify(original=sum(len(d) for _, d in entries), rows=rows)


@app.post("/api/decompress")
def api_decompress():
    f = request.files.get("file")
    if not f or not f.filename:
        raise KresError("Pilih file .kres, .huff, atau .rle.")
    entries, st = container.decompress(f.read())
    if st["kind"] == container.KIND_FILE:
        name, data, mime = entries[0][0], entries[0][1], "application/octet-stream"
    else:  # folder: dibungkus ZIP (tanpa kompresi) hanya agar bisa diunduh sebagai satu berkas
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
            for path, content in entries:
                z.writestr(path, content)
        name, data, mime = container.archive_base(entries) + ".zip", buf.getvalue(), "application/zip"
    return reply(data, name, mime, st["compressed"], st["restored"], 0, st["seconds"], st["files"])


@app.errorhandler(KresError)
def kres_error(e):
    return jsonify(error=str(e)), 400


@app.errorhandler(413)
def too_large(_):
    return jsonify(error=f"Total ukuran melebihi {MAX_MB} MB. Gunakan mode CLI untuk file lebih besar."), 413


@app.errorhandler(Exception)
def unexpected(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        return e
    app.logger.exception(e)
    return jsonify(error="File tidak dapat diproses."), 500


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
