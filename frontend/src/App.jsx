import { useCallback, useEffect, useState } from "react";
import "./App.css";
import { getJson } from "./api";
import DisplayTab from "./components/DisplayTab";
import ForecastTab from "./components/ForecastTab";
import ImportTab from "./components/ImportTab";
import TrainTab from "./components/TrainTab";
import { Notice } from "./components/ui";

const TABS = [
  ["import", "Uvoz podataka"],
  ["train", "Trening modela"],
  ["forecast", "Prognoza"],
  ["display", "Prikaz prognoze"],
];

export default function App() {
  const [tab, setTab] = useState("import");
  const [range, setRange] = useState(null);
  const [error, setError] = useState("");

  const refreshRange = useCallback(async () => {
    try {
      setRange(await getJson("/data/range"));
      setError("");
    } catch (e) {
      setError("Backend nije dostupan (pokrenite uvicorn na portu 8000): " + e.message);
    }
  }, []);

  useEffect(() => { refreshRange(); }, [refreshRange]);

    return (
    <>
      <header className="hero">
        <div className="hero-inner">
          <h1>Kratkoročna prognoza potrošnje električne energije</h1>
          <p className="sub">
            ISIS 2026 – satna prognoza do 7 dana (neuronske mreže + genetski algoritam + ansambl)
          </p>
        </div>
      </header>
      <div className="app">
        <div className="tabs">
          {TABS.map(([id, label]) => (
            <button key={id} className={tab === id ? "active" : ""} onClick={() => setTab(id)}>
              {label}
            </button>
          ))}
        </div>
        <Notice kind="err">{error}</Notice>
        <div hidden={tab !== "import"}><ImportTab range={range} onImported={refreshRange} /></div>
        <div hidden={tab !== "train"}><TrainTab range={range} /></div>
        <div hidden={tab !== "forecast"}><ForecastTab range={range} /></div>
        <div hidden={tab !== "display"}><DisplayTab range={range} /></div>
      </div>
    </>
  );
}