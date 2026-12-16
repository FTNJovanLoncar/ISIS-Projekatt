import { useEffect, useState } from "react";
import { getJson, postJson } from "../api";
import { Notice, day } from "./ui";

const DEFAULT_HP = {
  model_type: "mlp", hidden_layers: 3, neurons: 128, activation: "relu", dropout: 0.1,
  epochs: 60, batch_size: 256, learning_rate: 0.001, loss: "l1", gru_hidden: 32,
};

const PRESETS = {
  hybrid: "Preporučeni model: 3 MLP (GA) + 3 GRU (ansambl)",
  ga_ensemble: "3 MLP sa hiperparametrima iz genetskog algoritma",
  custom: "Ručno biram hiperparametre",
};

export default function TrainTab({ range }) {
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [preset, setPreset] = useState("custom");
  const [hp, setHp] = useState(DEFAULT_HP);
  const [valDays, setValDays] = useState(0);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [status, setStatus] = useState(null);

  const custom = preset === "custom";

  useEffect(() => {
    if (range?.load?.min && !start) setStart(day(range.load.min));
    if (range?.load?.max && !end) setEnd(day(range.load.max));
  }, [range]); // eslint-disable-line react-hooks/exhaustive-deps

  const loadStatus = () => getJson("/model/status").then(setStatus).catch(() => {});
  useEffect(() => { loadStatus(); }, []);

  const set = (k) => (e) => setHp({ ...hp, [k]: e.target.value });

  async function train() {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const res = await postJson("/train", {
        start_date: start,
        end_date: end,
        preset,
        val_days: Number(valDays),
        hp: {
          ...hp,
          hidden_layers: +hp.hidden_layers, neurons: +hp.neurons, dropout: +hp.dropout,
          epochs: +hp.epochs, batch_size: +hp.batch_size,
          learning_rate: +hp.learning_rate, gru_hidden: +hp.gru_hidden,
        },
      });
      setResult(res);
      loadStatus();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="card">
        <h2>Aktivni model</h2>
        {status?.trained ? (
          <p className="muted">
            Preset: <b>{status.preset}</b> | modela: {status.models.length} | trenirano na podacima{" "}
            {status.start_date} – {status.end_date} | {status.created_at.replace("T", " ")}
          </p>
        ) : (
          <p className="muted">Model još nije treniran.</p>
        )}
      </div>

      <div className="card">
        <h2>Trening modela</h2>
        <div className="grid">
          <label className="field"><span>Početni datum</span>
            <input type="date" value={start} onChange={(e) => setStart(e.target.value)} /></label>
          <label className="field"><span>Krajnji datum</span>
            <input type="date" value={end} onChange={(e) => setEnd(e.target.value)} /></label>
          <label className="field"><span>Validacioni dani (0 = bez)</span>
            <input type="number" min="0" max="365" value={valDays} onChange={(e) => setValDays(e.target.value)} /></label>
        </div>

        <div className="row">
          <label className="field" style={{ minWidth: 340 }}><span>Model</span>
            <select value={preset} onChange={(e) => setPreset(e.target.value)}>
              {Object.entries(PRESETS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
        </div>

        <h2 style={{ marginTop: 18 }}>Hiperparametri {!custom && <span className="muted">(zadati izabranim modelom)</span>}</h2>
        <div className="grid">
          <label className="field"><span>Tip mreže</span>
            <select disabled={!custom} value={hp.model_type} onChange={set("model_type")}>
              <option value="mlp">MLP (višeslojna)</option>
              <option value="gru">GRU (rekurentna)</option>
            </select></label>
          <label className="field"><span>Broj skrivenih slojeva</span>
            <input type="number" min="1" max="8" disabled={!custom} value={hp.hidden_layers} onChange={set("hidden_layers")} /></label>
          <label className="field"><span>Neurona po sloju</span>
            <input type="number" min="4" max="1024" disabled={!custom} value={hp.neurons} onChange={set("neurons")} /></label>
          <label className="field"><span>Broj epoha</span>
            <input type="number" min="1" max="1000" disabled={!custom} value={hp.epochs} onChange={set("epochs")} /></label>
          <label className="field"><span>Veličina batch-a</span>
            <input type="number" min="8" max="4096" disabled={!custom} value={hp.batch_size} onChange={set("batch_size")} /></label>
          <label className="field"><span>Stopa učenja</span>
            <input type="number" step="any" min="0.00001" max="1" disabled={!custom} value={hp.learning_rate} onChange={set("learning_rate")} /></label>
          <label className="field"><span>Aktivaciona funkcija</span>
            <select disabled={!custom} value={hp.activation} onChange={set("activation")}>
              {["relu", "elu", "gelu", "tanh"].map((a) => <option key={a}>{a}</option>)}
            </select></label>
          <label className="field"><span>Dropout</span>
            <input type="number" step="0.05" min="0" max="0.9" disabled={!custom} value={hp.dropout} onChange={set("dropout")} /></label>
          <label className="field"><span>Funkcija gubitka</span>
            <select disabled={!custom} value={hp.loss} onChange={set("loss")}>
              <option value="l1">L1 (MAE)</option>
              <option value="mse">MSE</option>
              <option value="huber">Huber</option>
            </select></label>
          {hp.model_type === "gru" && (
            <label className="field"><span>GRU skrivenih jedinica</span>
              <input type="number" min="4" max="256" disabled={!custom} value={hp.gru_hidden} onChange={set("gru_hidden")} /></label>
          )}
        </div>

        <div className="row">
          <button className="primary" disabled={busy || !start || !end} onClick={train}>
            {busy ? "Trening u toku…" : "Trening"}
          </button>
        </div>
        {busy && <Notice kind="info">Trening može trajati nekoliko minuta (preporučeni model i do desetak). Ne zatvarajte stranicu.</Notice>}
        <Notice kind="err">{error}</Notice>
        {result && (
          <>
            <Notice kind="ok">{result.message}</Notice>
            <div className="tablewrap">
              <table>
                <thead><tr><th>#</th><th>Tip</th><th>Uzoraka za trening</th><th>Validacija (MAPE %)</th></tr></thead>
                <tbody>
                  {result.results.map((r, i) => (
                    <tr key={i}>
                      <td>{i + 1}</td><td>{r.model_type}</td><td>{r.n_train}</td>
                      <td>{r.val_mape != null ? r.val_mape.toFixed(2) : "–"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </>
  );
}