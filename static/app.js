const $ = (id) => document.getElementById(id);
const HINTS = {
  rle: "Mengganti pengulangan byte dengan hitungan. Efektif untuk data yang banyak berulang (gambar BMP, log); pada teks biasa hasilnya bisa membesar.",
  huffman: "Byte yang sering muncul diberi kode bit lebih pendek. Cocok untuk teks dan data dengan sebaran byte tidak merata.",
  lz77: "Potongan data yang pernah muncul diganti referensi mundur dalam jendela 32 KB. Umumnya terbaik untuk dokumen dan kode.",
};
let items = [];      // mode kompres: [{file, path}]
let archive = null;  // mode dekompres: File
let busy = false;

const size = (n) => n < 1024 ? n + " B" : n < 1048576 ? (n / 1024).toFixed(1) + " KB" : (n / 1048576).toFixed(1) + " MB";
const secs = (ms) => ms < 1000 ? ms.toFixed(1) + " ms" : (ms / 1000).toFixed(2) + " s";
const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const tab = () => document.querySelector("input[name=tab]:checked").value;
const algo = () => document.querySelector("input[name=algo]:checked").value;

function clearOutput() {
  $("result").hidden = true;
  $("cmp").hidden = true;
  $("status").textContent = "";
  $("status").className = "";
}

function refresh() {
  const c = tab() === "compress";
  $("in-compress").hidden = !c;
  $("in-decompress").hidden = c;
  $("algo-sec").hidden = !c;
  $("compare").hidden = !c;
  $("actions").classList.toggle("single", !c);
  $("go").textContent = c ? "Kompres" : "Dekompres";
  $("go").disabled = busy || (c ? !items.length : !archive);
  $("compare").disabled = busy || !items.length;
  $("algoHint").textContent = HINTS[algo()];
}

function setItems(list) {
  items = list;
  const shown = items.slice(0, 6);
  $("list").innerHTML = shown.map(i => `<li><span>${esc(i.path)}</span><em>${size(i.file.size)}</em></li>`).join("") +
    (items.length > 6 ? `<li><span>… dan ${items.length - 6} file lainnya</span><em></em></li>` : "");
  const total = items.reduce((a, i) => a + i.file.size, 0);
  $("summary").textContent = items.length ? `${items.length} file · ${size(total)}` : "";
  clearOutput();
  refresh();
}

function setArchive(file) {
  archive = file || null;
  $("archiveName").textContent = archive ? `${archive.name} · ${size(archive.size)}` : "";
  clearOutput();
  refresh();
}

/* Input via tombol */
$("files").onchange = (e) => { setItems([...e.target.files].map(f => ({ file: f, path: f.name }))); e.target.value = ""; };
$("folder").onchange = (e) => { setItems([...e.target.files].map(f => ({ file: f, path: f.webkitRelativePath || f.name }))); e.target.value = ""; };
$("archive").onchange = (e) => { setArchive(e.target.files[0]); e.target.value = ""; };

/* Drag & drop (termasuk folder) */
async function walk(entry, prefix, out) {
  if (entry.isFile) {
    const file = await new Promise((res, rej) => entry.file(res, rej));
    out.push({ file, path: prefix + entry.name });
  } else if (entry.isDirectory) {
    const reader = entry.createReader();
    let batch;
    do {
      batch = await new Promise((res, rej) => reader.readEntries(res, rej));
      for (const e of batch) await walk(e, prefix + entry.name + "/", out);
    } while (batch.length);
  }
}
function wireDrop(id, onDrop) {
  const el = $(id);
  ["dragenter", "dragover"].forEach(t => el.addEventListener(t, e => { e.preventDefault(); el.classList.add("over"); }));
  ["dragleave", "drop"].forEach(t => el.addEventListener(t, e => { e.preventDefault(); el.classList.remove("over"); }));
  el.addEventListener("drop", onDrop);
}
wireDrop("drop", async (e) => {
  const entries = [...e.dataTransfer.items].map(i => i.webkitGetAsEntry && i.webkitGetAsEntry()).filter(Boolean);
  const out = [];
  for (const en of entries) await walk(en, "", out);
  setItems(out);
});
wireDrop("drop2", (e) => setArchive(e.dataTransfer.files[0]));
$("drop").addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); $("files").click(); } });
$("drop2").addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); $("archive").click(); } });

document.querySelectorAll("input[name=tab], input[name=algo]").forEach(r => r.onchange = () => { clearOutput(); refresh(); });

/* Permintaan ke server */
function formCompress() {
  const fd = new FormData();
  items.forEach(i => { fd.append("files", i.file); fd.append("paths", i.path); });
  fd.append("algo", algo());
  return fd;
}
async function send(url, fd, working) {
  busy = true; refresh(); clearOutput();
  $("status").textContent = working;
  try {
    const res = await fetch(url, { method: "POST", body: fd });
    if (!res.ok) {
      let msg = "Terjadi kesalahan.";
      try { msg = (await res.json()).error || msg; } catch (_) {}
      throw new Error(msg);
    }
    $("status").textContent = "";
    return res;
  } catch (err) {
    $("status").className = "error";
    $("status").textContent = err.message;
    return null;
  } finally {
    busy = false; refresh();
  }
}

function showResult(res, { headline, stats, before, after }) {
  $("headline").textContent = headline;
  $("stats").innerHTML = stats.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("");
  $("bars").hidden = !before;
  if (before) {
    $("sizeBefore").textContent = size(before);
    $("sizeAfter").textContent = size(after);
  }
  const a = $("download");
  if (a.href) URL.revokeObjectURL(a.href);
  return res.blob().then(blob => {
    a.href = URL.createObjectURL(blob);
    a.download = res.headers.get("X-Filename");
    a.textContent = "Unduh " + a.download;
    const bar = $("barAfter");
    bar.style.width = "100%";
    $("result").hidden = false;
    if (before) { void bar.offsetWidth; bar.style.width = Math.max(2, Math.min(100, after / before * 100)) + "%"; }
  });
}

$("go").onclick = async () => {
  if (tab() === "compress") {
    const res = await send("/api/compress", formCompress(), "Mengompres… file besar bisa memakan beberapa detik.");
    if (!res) return;
    const orig = +res.headers.get("X-Input-Size"), comp = +res.headers.get("X-Output-Size");
    const ratio = +res.headers.get("X-Ratio");
    await showResult(res, {
      headline: ratio > 0 ? `${ratio.toFixed(1)}% lebih kecil` : `Membesar ${Math.abs(ratio).toFixed(1)}%`,
      stats: [["Ukuran asli", size(orig)], ["Ukuran hasil", size(comp)],
              ["Rasio kompresi", ratio.toFixed(2) + "%"], ["Waktu kompresi", secs(+res.headers.get("X-Time-Ms"))]],
      before: orig, after: comp,
    });
  } else {
    const fd = new FormData();
    fd.append("file", archive);
    const res = await send("/api/decompress", fd, "Mendekompres dan memverifikasi CRC32…");
    if (!res) return;
    await showResult(res, {
      headline: "File kembali seperti aslinya",
      stats: [["Ukuran arsip", size(+res.headers.get("X-Input-Size"))], ["Ukuran hasil", size(+res.headers.get("X-Output-Size"))],
              ["Jumlah file", res.headers.get("X-Files")], ["Waktu dekompresi", secs(+res.headers.get("X-Time-Ms"))]],
    });
  }
};

$("compare").onclick = async () => {
  const res = await send("/api/compare", formCompress(), "Menjalankan ketiga algoritma… mohon tunggu.");
  if (!res) return;
  const { original, rows } = await res.json();
  const best = Math.min(...rows.map(r => r.compressed));
  $("cmpBody").innerHTML = rows.map(r =>
    `<tr class="${r.compressed === best ? "best" : ""}"><td>${r.label}</td><td>${size(r.compressed)}</td>` +
    `<td>${r.ratio.toFixed(1)}%</td><td>${secs(r.seconds * 1000)}</td></tr>`).join("");
  $("cmpNote").textContent = `Ukuran asli ${size(original)}. Baris tersorot = hasil terkecil.`;
  $("cmp").hidden = false;
};

refresh();
