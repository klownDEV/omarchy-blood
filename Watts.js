// Treat helper output as data. Never forward a device name or other free text
// into the bar or tooltip, even when a different binary is first on PATH.
function parse(raw) {
  if (typeof raw !== "string" || raw.length > 4096) return null
  let data
  try { data = JSON.parse(raw) } catch (_) { return null }
  if (!data || typeof data.rate_w !== "number" || !isFinite(data.rate_w) ||
      data.rate_w < 0 || data.rate_w > 10000) return null
  const arrow = data.state === "charging" ? "↑" : data.state === "discharging" ? "↓" : ""
  const pct = Number.isInteger(data.percentage) && data.percentage >= 0 && data.percentage <= 100
    ? data.percentage : null
  return { watts: data.rate_w, arrow: arrow, percentage: pct }
}

if (typeof module !== "undefined") module.exports = { parse }
