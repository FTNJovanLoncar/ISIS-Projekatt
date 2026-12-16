export default function DataTable({ rows }) {
  const hasActual = rows.some((r) => r.actual != null);
  return (
    <div className="tablewrap">
      <table>
        <thead>
          <tr>
            <th>Datum i vrijeme</th>
            <th>Prognozirano opterećenje</th>
            {hasActual && <th>Ostvareno opterećenje</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.datetime}>
              <td>{r.datetime}</td>
              <td>{r.predicted.toFixed(2)}</td>
              {hasActual && <td>{r.actual != null ? r.actual.toFixed(2) : "–"}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}