import { useState } from "react";
import { importLoad, importWeather } from "../api";
import { Notice, day } from "./ui";

function Result({ res }) {
  if (!res) return null;
  return (
    <>
      <Notice kind={res.kind}>{res.text}</Notice>
      {res.stats && (
        <details>
          <summary className="muted">Detalji obrade podataka</summary>
          <pre>{JSON.stringify(res.stats, null, 2)}</pre>
        </details>
      )}
    </>
  );
}

export default function ImportTab({ range, onImported }) {
  const [loadFiles, setLoadFiles] = useState([]);
  const [weatherFiles, setWeatherFiles] = useState([]);
  const [busy, setBusy] = useState("");
  const [progress, setProgress] = useState("");
  const [loadRes, setLoadRes] = useState(null);
  const [weatherRes, setWeatherRes] = useState(null);

  const csvCount = (files) => files.filter((f) => f.name.toLowerCase().endsWith(".csv")).length;

  async function doLoad() {
    setBusy("load");
    setLoadRes(null);
    try {
      const stats = await importLoad(loadFiles, (d, t) => setProgress(`Slanje fajlova: ${d}/${t}`));
      setProgress("");
      setLoadRes({ kind: "ok", text: `Uvezeno ${stats.rows_written} satnih vrijednosti potrošnje.`, stats });
      onImported();
    } catch (e) {
      setLoadRes({ kind: "err", text: e.message });
    } finally {
      setBusy("");
      setProgress("");
    }
  }

  async function doWeather() {
    setBusy("weather");
    setWeatherRes(null);
    try {
      const stats = await importWeather(weatherFiles);
      setWeatherRes({ kind: "ok", text: `Uvezeno ${stats.rows_written} satnih meteoroloških zapisa.`, stats });
      onImported();
    } catch (e) {
      setWeatherRes({ kind: "err", text: e.message });
    } finally {
      setBusy("");
    }
  }

  return (
    <>
      <div className="card">
        <h2>Stanje u bazi</h2>
        {range ? (
          <p className="muted">
            Potrošnja: {day(range.load?.min) || "nema podataka"} – {day(range.load?.max)} &nbsp;|&nbsp;
            Meteo: {day(range.weather?.min) || "nema podataka"} – {day(range.weather?.max)}
          </p>
        ) : (
          <p className="muted">Učitavanje…</p>
        )}
      </div>

      <div className="card">
        <h2>Podaci o potrošnji (CSV)</h2>
        <div className="row">
          <label className="field">
            <span>Izaberi fajlove</span>
            <input type="file" accept=".csv" multiple onChange={(e) => setLoadFiles([...e.target.files])} />
          </label>
          <label className="field">
            <span>ili cijeli folder (sa podfolderima)</span>
            <input type="file" multiple webkitdirectory="" onChange={(e) => setLoadFiles([...e.target.files])} />
          </label>
          <button className="primary" disabled={busy || !csvCount(loadFiles)} onClick={doLoad}>
            {busy === "load" ? "Uvoz u toku…" : "Uvezi potrošnju"}
          </button>
        </div>
        <p className="muted">Izabrano CSV fajlova: {csvCount(loadFiles)}</p>
        <Notice kind="info">{progress}</Notice>
        <Result res={loadRes} />
      </div>

      <div className="card">
        <h2>Meteorološki podaci (CSV)</h2>
        <div className="row">
          <label className="field">
            <span>Izaberi fajlove</span>
            <input type="file" accept=".csv" multiple onChange={(e) => setWeatherFiles([...e.target.files])} />
          </label>
          <button className="primary" disabled={busy || !csvCount(weatherFiles)} onClick={doWeather}>
            {busy === "weather" ? "Uvoz u toku…" : "Uvezi meteo podatke"}
          </button>
        </div>
        <p className="muted">Izabrano CSV fajlova: {csvCount(weatherFiles)}</p>
        <Result res={weatherRes} />
      </div>
    </>
  );
}