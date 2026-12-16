import { useEffect, useState } from "react";
import { exportUrl, fillTemplate, postJson } from "../api";
import DataTable from "./DataTable";
import ForecastChart from "./ForecastChart";
import { Notice, addDays, day } from "./ui";

export default function ForecastTab({ range }) {
  const [start, setStart] = useState("");
  const [days, setDays] = useState(7);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const [tplFile, setTplFile] = useState(null);
  const [outName, setOutName] = useState("Prezime_Ime_BrojIndeksa.csv");
  const [tplMsg, setTplMsg] = useState(null);

  useEffect(() => {
    if (range?.load?.max && !start) setStart(addDays(range.load.max, 1));
  }, [range]); // eslint-disable-line react-hooks/exhaustive-deps

  const daysOk = Number.isInteger(Number(days)) && days >= 1 && days <= 7;

  async function run() {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      setResult(await postJson("/forecast", { start_date: start, days: Number(days) }));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function fill() {
    setTplMsg(null);
    try {
      await fillTemplate(tplFile, outName);
      setTplMsg({ kind: "ok", text: "Obrazac popunjen i preuzet." });
    } catch (e) {
      setTplMsg({ kind: "err", text: e.message });
    }
  }

  return (
    <>
      <div className="card">
        <h2>Prognoza potrošnje</h2>
        <div className="row">
          <label className="field"><span>Početni datum</span>
            <input type="date" value={start} onChange={(e) => setStart(e.target.value)} /></label>
          <label className="field"><span>Broj dana (1–7)</span>
            <input type="number" min="1" max="7" value={days} onChange={(e) => setDays(e.target.value)} /></label>
          <button className="primary" disabled={busy || !start || !daysOk} onClick={run}>
            {busy ? "Prognoza u toku…" : "Pokreni prognozu"}
          </button>
        </div>
        {!daysOk && <Notice kind="err">Broj dana mora biti između 1 i 7.</Notice>}
        <p className="muted">Meteo podaci u bazi do: {day(range?.weather?.max) || "–"}</p>
        <Notice kind="err">{error}</Notice>
        {result && (
          <>
            <Notice kind="ok">{result.message}</Notice>
            <div className="row">
              <a className="btn" href={exportUrl(result.export_file)}>Preuzmi CSV ({result.export_file})</a>
            </div>
            <ForecastChart rows={result.rows} />
            <DataTable rows={result.rows} />
          </>
        )}
      </div>

      <div className="card">
        <h2>Obrazac za predaju prognoze (odbrana)</h2>
        <p className="muted">
          Prvo pokreni prognozu za period iz obrasca, zatim izaberi <b>forecast_template.csv</b>. Kolona
          Load se popunjava, a format (DateTime,Load, 168 redova) ostaje nepromijenjen.
        </p>
        <div className="row">
          <label className="field"><span>forecast_template.csv</span>
            <input type="file" accept=".csv" onChange={(e) => setTplFile(e.target.files[0] || null)} /></label>
          <label className="field"><span>Naziv izlazne datoteke</span>
            <input value={outName} onChange={(e) => setOutName(e.target.value)} style={{ minWidth: 280 }} /></label>
          <button className="primary" disabled={!tplFile || !outName} onClick={fill}>Popuni i preuzmi</button>
        </div>
        {tplMsg && <Notice kind={tplMsg.kind}>{tplMsg.text}</Notice>}
      </div>
    </>
  );
}