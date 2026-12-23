const assert = require("node:assert/strict");

// Exercise the card render methods without starting a browser or Home Assistant.
class Element {
  constructor(tag) {
    this.tag = tag;
    this.children = [];
    this.style = {};
  }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  attachShadow() { this.shadowRoot = new Element("shadow"); }
  all(tag) {
    return [
      ...(this.tag === tag ? [this] : []),
      ...this.children.flatMap(child => child.all(tag)),
    ];
  }
}
global.HTMLElement = Element;
global.document = {createElement: tag => new Element(tag)};
global.window = {};
const registry = new Map();
global.customElements = {
  define: (tag, ctor) => registry.set(tag, ctor),
  get: tag => registry.get(tag),
};
require("../custom_components/klima_manager/frontend/cards.js");

const Room = registry.get("klima-manager-room-card");
const Overview = registry.get("klima-manager-overview-card");
const room = new Room();
const overview = new Overview();
const id = "climate.living";
const entity = {
  entity_id: id,
  state: "auto",
  attributes: {
    heating_manager_room: "living",
    temperature: 20,
    current_temperature: 19.5,
    control_active: true,
    hvac_action: "heating",
  },
};
const calls = [];
const hass = {
  states: {
    "climate.physical": {entity_id: "climate.physical", attributes: {}},
    [id]: entity,
    "climate.kitchen": {
      entity_id: "climate.kitchen", state: "unavailable",
      attributes: {heating_manager_room: "kitchen", regulation_reason: "window"},
    },
  },
  callService: async (...args) => { calls.push(args); },
};

async function test() {
  assert.throws(() => room.setConfig({}), /Raumthermostat/);
  assert.deepEqual(Room.getStubConfig(hass), {entity: id});
  room.setConfig({entity: id});
  room.hass = hass;
  const buttons = () => room.shadowRoot.all("button");
  const plus = () => buttons().find(b => b.textContent === "+");
  assert.ok(room.shadowRoot.all("div").some(d => d.textContent === "19,5 °C"));
  assert.ok(!plus().disabled);
  await plus().onclick();
  assert.deepEqual(calls, [["climate", "set_temperature", {entity_id: id, temperature: 20.5}]]);

  for (const reason of ["window", "vacation"]) {
    entity.attributes.regulation_reason = reason;
    room.hass = hass;
    assert.ok(plus().disabled);
    assert.ok(buttons().find(b => b.textContent === "−").disabled);
  }
  delete entity.attributes.regulation_reason;
  entity.attributes.control_active = false;
  room.hass = hass;
  assert.ok(buttons().every(b => b.disabled));
  room.setConfig({entity: "climate.kitchen"});
  assert.equal(buttons().length, 0);
  assert.ok(room.shadowRoot.all("div").some(d => d.textContent === "Nicht verfügbar"));

  overview.hass = hass;
  const summary = Object.fromEntries(overview.shadowRoot.all("div").map(row =>
    row.children.map(child => String(child.textContent))));
  assert.deepEqual(summary, {
    Räume: "2", Heizend: "1", Fensterpause: "1", Störungen: "1", Betrieb: "Nicht aktiv",
  });
  assert.equal(overview.shadowRoot.all("a")[0].href, "/klima-manager");
}
test().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
