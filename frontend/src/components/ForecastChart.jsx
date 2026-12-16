import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export default function ForecastChart({ rows }) {
  const hasActual = rows.some((r) => r.actual != null);
  return (
    <div className="chart">
      <ResponsiveContainer width="100%" height={340}>
        <LineChart data={rows} margin={{ top: 10, right: 20, left: 10, bottom: 10 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="datetime" tickFormatter={(s) => s.slice(5, 13)} minTickGap={40} />
          <YAxis domain={["auto", "auto"]} width={60} />
          <Tooltip />
          <Legend />
          <Line type="monotone" dataKey="predicted" name="Prognozirano" stroke="#12265a" dot={false} strokeWidth={2} />
          {hasActual && (
            <Line type="monotone" dataKey="actual" name="Ostvareno" stroke="#9ca3af" dot={false} strokeWidth={2} />
          )}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}