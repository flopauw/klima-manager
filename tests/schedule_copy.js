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
const observation = {id: "o", name: "Beobachtung", kind: "observation"};
editor.config = {rooms: [observation, room]};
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
assert.equal(observation.slots, undefined);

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

function node(tag, text) {
  const children = [];
  return {
    tag, text, children,
    get options() { return children; },
    get firstElementChild() { return children[0]; },
    append(...items) {
      for (const child of items) child.parent = this;
      children.push(...items);
    },
    replaceChildren() { children.length = 0; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    replaceWith(next) {
      next.parent = this.parent;
      this.parent.children[this.parent.children.indexOf(this)] = next;
    },
    setAttribute() {},
  };
}
function find(node, text) {
  if (node.text === text || node.textContent === text) return node;
  for (const child of node.children) {
    const match = find(child, text);
    if (match) return match;
  }
}

async function testTopologyAndObservationRoom() {
  const panel = Object.create(Panel.prototype);
  const config = {
    rooms: [{id:"living",name:"Wohnzimmer",thermostats:["climate.living"],fallback:18,
      contacts:["binary_sensor.shared"]}],
    rules: [],
  };
  const root = node("root");
  Object.assign(panel, {
    config, isConnected: true, tab: "rooms", live: true, results: {}, shadowRoot: root, el: node,
    devices: [
      {domain:"sensor",measurement:"humidity",entity_id:"sensor.humidity",name:"Feuchte",available:true},
      {domain:"sensor",measurement:"temperature",entity_id:"sensor.flow",name:"Vorlauf",available:true},
    ],
    id: prefix => prefix ?? "bathroom",
  });
  panel.render();
  find(root, "+ Beobachtungsraum hinzufügen").onclick();
  const bathroom = config.rooms[1];
  assert.deepEqual(bathroom, {id:"bathroom",name:"Neuer Beobachtungsraum",kind:"observation",thermostats:[],contacts:[]});
  bathroom.contacts = ["binary_sensor.shared", "binary_sensor.observation_only"];
  const roomCard = panel.renderRoom(bathroom);
  assert.equal(find(roomCard, "Heizkörper"), undefined);
  const humidity = find(roomCard, "Luftfeuchtefühler").children[0];
  assert.equal(humidity.children[1].value, "sensor.humidity");
  humidity.value = "sensor.humidity";
  humidity.onchange();
  assert.equal(bathroom.humidity_sensor, "sensor.humidity");
  assert.equal(find(roomCard, "Temperaturfühler").children[0].children[1].value, "sensor.flow");
  assert.deepEqual([...panel.ruleContacts()], ["binary_sensor.shared"]);
  panel.setRoomKind(bathroom, "heating");
  assert.equal(bathroom.kind, "observation");

  panel.tab = "topology";
  panel.render();
  find(root, "+ Etage hinzufügen").onclick();
  find(root, "+ Anlage hinzufügen").onclick();
  find(root, "+ Heizkreis hinzufügen").onclick();
  assert.deepEqual(config.plants, [{id:"anlage",name:"Anlage",kind:"oil",read_enabled:false}]);
  assert.deepEqual(config.circuits, [{id:"kreis",name:"Heizkreis",plant_id:"anlage"}]);
  const plantFields = find(root, "Anlagen").parent.children[1];
  const plantName = find(plantFields, "Name").children[0];
  const plantOption = find(root, "Heizkreise").parent.children[1].children[2].children[0].children[0];
  plantName.value = "Pumpe";
  plantName.oninput();
  assert.equal(plantOption.textContent, "Pumpe");
  plantName.value = "Anlage";
  plantName.oninput();
  const flow = find(root, "Vorlauffühler").children[0];
  flow.value = "sensor.flow";
  flow.onchange();
  const permission = find(root, "Anlage und Heizkreise in der Vorschau lesen").parent.children[0];
  permission.checked = true;
  permission.onchange();
  assert.equal(config.plants[0].read_enabled, true);
  assert.equal(config.plants[0].flow_sensor, "sensor.flow");
  const assignedRoom = panel.renderRoom(bathroom);
  const floor = find(assignedRoom, "Etage").children[0];
  floor.value = "etage";
  floor.onchange();
  const circuitGroup = assignedRoom.children.find(child=>child.children[0]?.text==="Heizkreise");
  assert.ok(find(circuitGroup, "Heizkreis (Anlage)"));
  const circuit = circuitGroup.children[1].children[0];
  circuit.checked = true;
  circuit.onchange();

  let value = 42.5, actual = 19;
  panel.call = async (command, args) => {
    if (command === "config/save") {
      assert.equal(args.config.rooms[0].kind, undefined);
      assert.deepEqual(args.config.rooms[1].circuit_ids, ["kreis"]);
      return structuredClone(args.config);
    }
    assert.equal(command, "preview");
    return {
      rooms: {bathroom: {mode:"observation",actual_temperature:actual}},
      preview_only: false,
      topology: {floors: {etage:["bathroom"]}, circuits:{kreis:["bathroom"]},
        sources: {"sensor.flow":{value,unit:"°C"}}},
    };
  };
  const saving = panel.save();
  assert.equal(root.children[1].inert, true);
  await saving;
  assert.equal(root.children[1].inert, false);
  panel.tab = "overview";
  panel.render();
  const overviewRoom = root.children[1].children.find(child=>child.children[0]?.text===bathroom.name);
  assert.ok(find(overviewRoom, "19,0 °C"));
  assert.equal(find(overviewRoom, "Temperatur ändern"), undefined);
  assert.ok(find(root, "Heizkreis (Anlage) · Neuer Beobachtungsraum"));
  assert.ok(find(root, "Vorlauf · 42,5 °C"));
  const plantCard = find(root, "Ölkessel · Nur lesen").parent;
  value = 43;
  actual = 20;
  await panel.refreshLive();
  assert.ok(find(root, "Vorlauf · 43 °C"));
  assert.ok(find(root, "20,0 °C"));
  assert.equal(find(root, "Ölkessel · Nur lesen").parent, plantCard);
  panel.results.bathroom.warnings = ["external_sensor_stale"];
  panel.render();
  assert.ok(find(root, "Messwert des Raumfühlers ist veraltet."));

  panel.tab = "rooms";
  panel.render();
  const name = find(root, "Raumname").children[0];
  const save = find(root, "Änderungen speichern");
  assert.equal(save.disabled, true);
  panel.deviceRefresh = 0;
  panel.call = async () => [];
  const refresh = panel.refreshDevices();
  root.activeElement = {matches: selector => selector.includes("input")};
  name.value = "Salon";
  name.oninput();
  await refresh;
  assert.equal(panel.deviceUpdate.hidden, false);
  assert.equal(panel.config.rooms[0].name, "Salon");
  assert.equal(save.disabled, false);
  assert.equal(find(root, "Änderungen speichern"), save);
  assert.equal(find(root, "Raumname").children[0], name);
  panel.tab = "overview";
  panel.render();
  assert.equal(find(root, "Zuordnungen und Quellen"), undefined);
  assert.equal(find(root, "20,0 °C"), undefined);
  panel.call = async (command, args) => {
    if (command === "config/save") return structuredClone(args.config);
    throw new Error("offline");
  };
  panel.editor = {id:"living"};
  await panel.save();
  assert.equal(panel.dirty, false);
  assert.equal(panel.previewMissing, true);
  assert.equal(panel.editor, null);
  assert.equal(find(root, "Zuordnungen und Quellen"), undefined);
  const preview = {rooms:panel.results, topology:panel.topology, preview_only:false};
  panel.call = async () => preview;
  await panel.refreshLive();
  assert.equal(panel.previewMissing, false);
  assert.ok(find(root, "Zuordnungen und Quellen"));
}
testTopologyAndObservationRoom().catch(error => { console.error(error); process.exitCode = 1; });

function testPlantSchema() {
  const panel = Object.create(Panel.prototype);
  const main = node("main");
  const pump = {id:"hp", name:"Pumpe", kind:"heat_pump", read_enabled:true,
    mode_sensor:"sensor.mode", fault_sensor:"binary_sensor.fault", storage_sensor:"sensor.tank"};
  const boiler = {id:"oil", name:"Kessel", kind:"oil", read_enabled:false,
    burner_sensor:"binary_sensor.burner"};
  Object.assign(panel, {
    el:node, config:{plants:[pump,boiler], rooms:[], circuits:[
      {id:"c", name:"Kreis", plant_id:"hp", return_sensor:"sensor.back"},
    ]},
    topology:{sources:{
      "sensor.mode":{value:"Heizen",status:"ok"},
      "binary_sensor.fault":{value:"on",status:"ok"},
      "sensor.tank":{value:null,status:"stale"},
      "binary_sensor.burner":{value:"on",status:"ok"},
    }},
    devices:[
      {domain:"binary_sensor",entity_id:"binary_sensor.fault",measurement:"status",name:"Alarm"},
      {domain:"binary_sensor",entity_id:"binary_sensor.window",name:"Fenster"},
    ],
  });
  panel.renderTopologyPreview(main);
  assert.ok(find(main,"Betriebsart · Heizen"));
  assert.ok(find(main,"Speicher · Veraltet"));
  assert.ok(find(main,"Rücklauf · Nicht verfügbar"));
  assert.ok(find(main,"Ölkessel · Lesen deaktiviert"));
  assert.equal(find(main,"Brenner · Ein"),undefined);
  assert.deepEqual(panel.choices("binary_sensor").map(o=>o.id),["binary_sensor.window"]);
  const fault = find(main,"Störungssignal · Störung");
  assert.equal(fault.className,"reading fault");
  panel.topology.sources["binary_sensor.fault"] = {value:null,status:"unavailable"};
  for(const update of panel.readingUpdates)update();
  assert.equal(fault.className,"reading");
  assert.equal(fault.textContent,"Störungssignal · Nicht verfügbar");
}
testPlantSchema();
