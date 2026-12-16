export function Notice({ kind = "info", children }) {
  if (!children) return null;
  return <div className={`notice ${kind}`}>{children}</div>;
}

export const day = (s) => (s ? String(s).slice(0, 10) : "");

export function addDays(s, n) {
  const d = new Date(day(s) + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}