// Only bounded numbers and a boolean can reach the label and tooltip.
function within(value, low, high) {
  return typeof value === "number" && Number.isFinite(value) && value >= low && value <= high
}

function parse(raw) {
  if (typeof raw !== "string" || raw.length > 4096) return null
  let data
  try { data = JSON.parse(raw) } catch (_) { return null }
  if (!data || !within(data.memory_percent, 0, 100)) return null
  const cpu = within(data.cpu_percent, 0, 100) ? data.cpu_percent : null
  const heat = within(data.temperature_c, -40, 150) ? data.temperature_c : null
  const used = within(data.memory_used_kib, 0, 9007199254740991) ? data.memory_used_kib / 1048576 : null
  return { cpu, ram: data.memory_percent, used, heat, control: data.temperature_control === true }
}

if (typeof module !== "undefined") module.exports = { parse }
