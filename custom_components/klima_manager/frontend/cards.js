/* Klima Manager Lovelace card, uses native entities only. */
class HeatingRoomCard extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});}
  setConfig(config){if(!config.entity)throw Error("Raumthermostat auswählen");this.config=config;this.render();}
  set hass(hass){this._hass=hass;this.render();}
  getCardSize(){return 2;}
  static getStubConfig(hass){return {entity:Object.keys(hass?.states||{}).find(e=>e.startsWith("climate.")&&hass.states[e].attributes.heating_manager_room)||""};}
  static getConfigElement(){return document.createElement("klima-manager-room-editor");}
  render(){
    if(!this.config||!this._hass)return;
    const s=this._hass.states[this.config.entity],a=s?.attributes||{},root=this.shadowRoot;
    root.replaceChildren();
    const style=document.createElement("style");style.textContent="ha-card{padding:14px;display:grid;gap:8px}header{font-weight:600;display:flex;justify-content:space-between;align-items:center}.temp{font-size:26px;font-weight:600}.muted{color:var(--secondary-text-color);font-size:12px}.controls{display:flex;gap:8px;align-items:center;justify-content:space-between}button{background:var(--secondary-background-color);color:var(--primary-text-color);border:0;border-radius:12px;padding:10px;min-width:42px;font:inherit;cursor:pointer}button:disabled{opacity:.45}.active{color:var(--success-color,#388e3c)}.heat{color:var(--warning-color,#ef8c20)}";root.append(style);
    const card=document.createElement("ha-card");root.append(card);
    const el=(tag,text,cls)=>{const n=document.createElement(tag);n.textContent=text;if(cls)n.className=cls;return n;};
    const fmt=v=>typeof v==="number"?v.toFixed(1).replace(".",",")+" °C":"–";
    const header=el("header",this.config.name||a.friendly_name||"Raum");card.append(header);
    if(!s||["unavailable","unknown"].includes(s.state)){card.append(el("div","Nicht verfügbar","muted"));return;}
    card.append(el("div",fmt(a.current_temperature),"temp"));
    const pause=a.regulation_reason==="window";
    card.append(el("div",pause?"Fensterpause":a.hvac_action==="heating"?"Heizt":a.hvac_action==="off"?"Aus":"Bereitschaft",pause?"muted":a.hvac_action==="heating"?"heat":"muted"));
    if(a.device_targets?.length && !pause){
      const values=a.device_targets.map(fmt).join(" · ");
      const idle=a.hvac_action==="idle"?" · Kein Thermostat meldet Heizbetrieb":"";
      card.append(el("div","Gerätesoll (Plan) "+values+idle,"muted"));
    }
    const controls=el("div","","controls");card.append(controls);
    const btn=(label,fn,disabled=false)=>{const b=el("button",label);b.disabled=disabled||this.busy;b.onclick=async()=>{if(this.busy)return;this.busy=true;this.render();try{await fn();this.error="";}catch(e){this.error=e.message||String(e);}finally{this.busy=false;this.render();}};return b;};
    const temp=a.temperature,step=a.target_temp_step||0.5;
    const service=(name,data)=>this._hass.callService("climate",name,{entity_id:this.config.entity,...data});
    const locked=pause||a.regulation_reason==="vacation"||!a.control_active;
    controls.append(btn("−",()=>service("set_temperature",{temperature:Math.max(a.min_temp||5,temp-step)}),locked||typeof temp!=="number"),el("span","Raumsoll "+fmt(temp)),btn("+",()=>service("set_temperature",{temperature:Math.min(a.max_temp||30,temp+step)}),locked||typeof temp!=="number"));
    card.append(btn(s.state==="auto"?"Automatik aktiv":"Zur Automatik",()=>service("set_hvac_mode",{hvac_mode:"auto"}),s.state==="auto"||!a.control_active));
    if(this.error)card.append(el("div",this.error,"muted"));
  }
}
class HeatingRoomEditor extends HTMLElement {
  setConfig(c){this.config=c;this.render();}
  set hass(h){this._hass=h;this.render();}
  render(){if(!this.config||!this._hass)return;this.replaceChildren();const l=document.createElement("label");l.textContent="Raumthermostat ";const s=document.createElement("select");for(const [id,state] of Object.entries(this._hass.states)){if(!id.startsWith("climate.")||!state.attributes.heating_manager_room)continue;const o=document.createElement("option");o.value=id;o.textContent=state.attributes.friendly_name||id;s.append(o);}s.value=this.config.entity||"";s.onchange=()=>{this.config={...this.config,entity:s.value};this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:this.config},bubbles:true,composed:true}));};l.append(s);this.append(l);}
}
class HeatingOverviewCard extends HTMLElement{
  constructor(){super();this.attachShadow({mode:"open"});}
  setConfig(c){this.config=c;this.render();}
  set hass(h){this._hass=h;this.render();}
  getCardSize(){return 3;}
  static getStubConfig(){return {};}
  render(){if(!this._hass)return;const root=this.shadowRoot;root.replaceChildren();const card=document.createElement("ha-card");card.style.padding="16px";root.append(card);const rooms=Object.values(this._hass.states).filter(s=>s.entity_id.startsWith("climate.")&&s.attributes.heating_manager_room);const title=document.createElement("h3");title.textContent="Klima Manager";title.style.margin="0 0 12px";card.append(title);const rows=[["Räume",rooms.length],["Heizend",rooms.filter(s=>s.attributes.hvac_action==="heating").length],["Fensterpause",rooms.filter(s=>s.attributes.regulation_reason==="window").length],["Störungen",rooms.filter(s=>s.attributes.regulation_fault||s.state==="unavailable").length],["Betrieb",rooms.length&&rooms.every(s=>s.attributes.control_active)?"Aktiv":"Nicht aktiv"]];for(const [k,v] of rows){const line=document.createElement("div");line.style.cssText="display:flex;justify-content:space-between;padding:5px 0";const a=document.createElement("span"),b=document.createElement("strong");a.textContent=k;b.textContent=v;line.append(a,b);card.append(line);}const link=document.createElement("a");link.href="/heating-manager";link.textContent="Klima Manager öffnen";link.style.cssText="display:block;margin-top:12px;color:var(--primary-color)";card.append(link);}
}
for(const [name,cls] of [["klima-manager-room-card",HeatingRoomCard],["klima-manager-room-editor",HeatingRoomEditor],["klima-manager-overview-card",HeatingOverviewCard]])if(!customElements.get(name))customElements.define(name,cls);
window.customCards=window.customCards||[];window.customCards.push({type:"klima-manager-room-card",name:"Klima Manager – Raum",description:"Raumtemperatur und sichere Sollwertsteuerung"},{type:"klima-manager-overview-card",name:"Klima Manager – Übersicht",description:"Heizungsstatus aller Räume"});
// Keep existing dashboard card types working after migration.
for (const [type,base] of [["room-card",HeatingRoomCard],["room-editor",HeatingRoomEditor],["overview-card",HeatingOverviewCard]]) {
  const name="heating-manager-"+type;
  if(!customElements.get(name))customElements.define(name,class extends base {});
}
