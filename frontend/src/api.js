const BASE = "http://127.0.0.1:8000/api";

async function check(res) {
  if (!res.ok) {
    let msg = `Greška ${res.status}`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") msg = body.detail;
      else if (Array.isArray(body.detail)) msg = body.detail.map((d) => d.msg).join("; ");
    } catch {
      /* odgovor nije JSON */
    }
    throw new Error(msg);
  }
  return res;
}

export const getJson = async (path) => (await check(await fetch(BASE + path))).json();

export const postJson = async (path, body = {}) =>
  (await check(await fetch(BASE + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }))).json();

async function postFiles(path, files) {
  const fd = new FormData();
  for (const f of files) fd.append("files", f);
  return (await check(await fetch(BASE + path, { method: "POST", body: fd }))).json();
}

// Load fajlova ima više od 1000, pa se šalju u paketima, a uvoz se pokreće jednom
export async function importLoad(files, onProgress) {
  const csvs = files.filter((f) => f.name.toLowerCase().endsWith(".csv"));
  if (!csvs.length) throw new Error("Nije izabran nijedan CSV fajl.");
  const CHUNK = 200;
  for (let i = 0; i < csvs.length; i += CHUNK) {
    await postFiles("/import/load/stage", csvs.slice(i, i + CHUNK));
    onProgress?.(Math.min(i + CHUNK, csvs.length), csvs.length);
  }
  return postJson("/import/load/commit");
}

export const importWeather = (files) => {
  const csvs = files.filter((f) => f.name.toLowerCase().endsWith(".csv"));
  if (!csvs.length) return Promise.reject(new Error("Nije izabran nijedan CSV fajl."));
  return postFiles("/import/weather", csvs);
};

export const exportUrl = (fname) => `${BASE}/exports/${encodeURIComponent(fname)}`;
export const forecastExportUrl = (start, end) => `${BASE}/forecast/export?start=${start}&end=${end}`;

export async function fillTemplate(file, filename) {
  const fd = new FormData();
  fd.append("file", file);
  const res = await check(await fetch(
    `${BASE}/forecast/fill-template?filename=${encodeURIComponent(filename)}`,
    { method: "POST", body: fd }));
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}