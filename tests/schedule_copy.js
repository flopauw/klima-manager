const assert = require("node:assert/strict");
global.HTMLElement = class {};
let Panel;
global.customElements = {get:()=>false, define:(tag,ctor)=>{Panel=ctor;}};
require("../custom_components/klima_manager/frontend/panel.js");
const source={id:"a",slots:[{weekdays:[1],temperature:19}],away_slots:[]};
const target={id:"b",slots:[],away_slots:[{temperature:15}],fallback:17};
const p=Object.create(Panel.prototype);
p.config={rooms:[source,target]};
p.render=()=>{};
p.el=()=>({value:"a",append(){}});
let copy;
p.button=(_,handler)=>{copy=handler;};
p.scheduleCopy(target,["slots"]);
copy();
target.slots[0].weekdays.push(4);
assert.deepEqual(source.slots[0].weekdays,[1]);
assert.equal(target.away_slots[0].temperature,15);
p.scheduleCopy(target,["slots","away_slots"]);
global.confirm=()=>false;
copy();
assert.equal(target.away_slots.length,1);
global.confirm=()=>true;
copy();
assert.deepEqual(target.away_slots,[]);
assert.equal(target.fallback,17);
assert.equal(p.dirty,true);

// Exercise the extracted editor through the panel, including both schedule modes.
const editor = Object.create(Panel.prototype);
const room = {id: "r", name: "Raum", fallback: 18, slots: [], away_slots: []};
editor.config = {rooms: [room]};
editor.render = () => {};
editor.el = (tag, text) => ({tag, text, style: {}, append() {}, setAttribute() {}});
const actions = new Map();
editor.button = (text, fn) => {
  actions.set(text, fn);
  return editor.el("button", text);
};
const main = editor.el("main");
editor.renderSchedule(main);
actions.get("Abwesend")();
editor.renderSchedule(main);
actions.get("+ Heizphase hinzufügen")();
assert.deepEqual(room.slots, []);
assert.deepEqual(room.away_slots, [{weekdays: [0], start: 0, end: 120, temperature: 18}]);
editor.renderSchedule(main);
actions.get("Phase teilen")();
assert.deepEqual(room.away_slots.map(s => [s.start, s.end]), [[0, 60], [60, 120]]);
assert.notEqual(room.away_slots[0].weekdays, room.away_slots[1].weekdays);

// Even if the room snapshot is unchanged, a recovery error must refresh the panel.
async function testControlError() {
  const panel = Object.create(Panel.prototype);
  let renders = 0;
  let error = "Legacy restore pending: automation.old";
  Object.assign(panel, {
    isConnected: true, config: {}, tab: "overview", live: false,
    results: {}, alerts: [], shadowRoot: {querySelector: () => null},
    call: async () => ({rooms: {}, preview_only: true, control_error: error}),
    render: () => { renders++; },
  });
  await panel.refreshLive();
  assert.equal(panel.controlError, error);
  error = null;
  await panel.refreshLive();
  assert.equal(panel.controlError, null);
  assert.equal(renders, 2);
}
testControlError().catch(error => { console.error(error); process.exitCode = 1; });
