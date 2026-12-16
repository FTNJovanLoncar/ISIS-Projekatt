import { useEffect, useState } from "react";
import { forecastExportUrl, getJson } from "../api";
import DataTable from "./DataTable";
import ForecastChart from "./ForecastChart";
import { Notice, addDays, day } from "./ui";

export default function DisplayTab({ range }) {
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (range?.load?.max && !start) {
      setEnd(day(range.load.max));
      setStart(addDays(range.load.max, -6));
    }
  }, [range]); // eslint-disable-line react-hooks/exhaustive-deps

  async function show() {
    setBusy(true);
    setError("");
    setData(null);
    try {
      setData(await getJson(`/forecast?start=${start}&end=${end}`));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card">
      <h2>Prikaz prognoziranih vrijednosti</h2>
      <div className="row">
        <label className="field"><span>Od</span>
          <input type="date" value={start} onChange={(e) => setStart(e.target.value)} /></label>
        <label className="field"><span>Do</span>
          <input type="date" value={end} onChange={(e) => setEnd(e.target.value)} /></label>
        <button className="primary" disabled={busy || !start || !end} onClick={show}>Prikaži</button>
        {data?.rows.length > 0 && (
          <a className="btn" href={forecastExportUrl(start, end)}>Eksportuj CSV</a>
        )}
      </div>
      <Notice kind="err">{error}</Notice>
      {data && data.rows.length === 0 && <Notice kind="info">Nema prognoziranih podataka za izabrani opseg.</Notice>}
      {data?.rows.length > 0 && (
        <>
          {data.mape != null && (
            <Notice kind="info">
              MAPE prema ostvarenoj potrošnji (za sate gdje postoji): <b>{data.mape.toFixed(2)}%</b>
            </Notice>
          )}
          <ForecastChart rows={data.rows} />
          <DataTable rows={data.rows} />
        </>
      )}
    </div>
  );
}