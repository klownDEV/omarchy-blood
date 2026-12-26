const assert = require("node:assert/strict")
const { parse } = require("../Watts.js")
for (const raw of ["", "null", "[]", "{}", "<img src=x>", " ".repeat(4097),
                   '{"rate_w":"<img src=x>"}', '{"rate_w":1e999}', '{"rate_w":-1}', '{"rate_w":null}']) {
  assert.equal(parse(raw), null)
}
assert.deepEqual(parse('{"rate_w":12,"state":"<img src=x>","percentage":"<img src=x>"}'),
                 { watts: 12, arrow: "", percentage: null })
assert.deepEqual(parse('{"rate_w":0,"state":"charging","percentage":100}'),
                 { watts: 0, arrow: "↑", percentage: 100 })
assert.equal(parse('{"rate_w":13.4,"state":"discharging","percentage":105}').arrow, "↓")
const activity = require("../widgets/system/Activity.js")
for (const raw of ["", "null", "[]", "{}", "<img src=x>", " ".repeat(4097),
                   '{"memory_percent":"<img src=x>"}', '{"memory_percent":1e999}',
                   '{"memory_percent":-1}', '{"memory_percent":101}']) {
  assert.equal(activity.parse(raw), null)
}
assert.deepEqual(activity.parse('{"memory_percent":25,"cpu_percent":99,"memory_used_kib":1048576,"temperature_c":52.5,"temperature_control":true}'),
  {cpu:99, ram:25, used:1, heat:52.5, control:true})
assert.deepEqual(activity.parse('{"memory_percent":0,"cpu_percent":"<img src=x>","memory_used_kib":-1,"temperature_c":999,"temperature_control":"yes"}'),
  {cpu:null, ram:0, used:null, heat:null, control:false})
console.log("Both widget parsers passed")
