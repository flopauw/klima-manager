/* Preview-only HA panel. No physical device commands. */
class HeatingManagerPanel extends HTMLElement {
  constructor() { super(); this.attachShadow({mode:"open"}); this.tab="overview"; this.config=null; this.devices=[]; this.results={}; this.busy=false; this.dirty=false; this.notice=""; this.editor=null; this.deviceRefresh=0; this.refreshing=false; this.lastRefresh=null; }
  set hass(value) { this._hass=value; if(this.isConnected && !this.started) {this.started=true;this.load();} }
  connectedCallback(){if(this._hass&&!this.started){this.started=true;this.load();}else this.render();if(!this.refreshTimer)this.refreshTimer=setInterval(()=>this.refreshLive(),2000);}
  disconnectedCallback(){clearInterval(this.refreshTimer);this.refreshTimer=null;}
  scheduleCopy(target,keys){
    const box=this.el("div",undefined,"room-actions");
    const sources=this.config.rooms.filter(r=>r.id!==target.id && keys.some(k=>r[k]?.length));
    if(!sources.length)return box;
    const label=this.el("label",keys.length===2?"Wochenpläne übernehmen von":"Aktiven Wochenplan übernehmen von");
    const select=this.el("select");
    for(const source of sources){
      const option=this.el("option",source.name);option.value=source.id;select.append(option);
    }
    label.append(select);
    box.append(label,this.button("Kopieren",()=>{
      const source=sources.find(r=>r.id===select.value);
      if(!source)return;
      const names=keys.map(k=>k==="slots"?"Normal":"Abwesend").join(" und ");
      if(keys.some(k=>target[k]?.length) &&
        !confirm("Pläne für "+target.name+" ersetzen ("+names+")? Leere Quellpläne löschen vorhandene Zeiten."))return;
      this.edit(()=>{
        for(const key of keys)target[key]=structuredClone(source[key]||[]);
        this.selectedSlot=null;
        this.notice="Heizzeiten von "+source.name+" nach "+target.name+" kopiert. Bitte prüfen und speichern.";
      });
    }));
    return box;
  }
  async toggleControl(){
    if(this.busy||this.dirty)return;
    const active=!this.live;
    this.busy=true;
    this.error="";
    this.render();
    try{
      const status=await this.call("control/status");
      if(status.active!==this.live)throw new Error("Betriebsart geändert. Bitte neu laden.");
      const legacy=[];
      if(active){
        const ids=prompt("Optional: bisherige Heizungsautomationen oder switch.schedule_… mit Komma trennen. Für eigenständigen Betrieb leer lassen.", "");
        if(ids===null)return;
        legacy.push(...ids.split(",").map(id=>id.trim()).filter(Boolean));
      }
      const message=active
        ? "Jetzt die Thermostate aller gespeicherten Räume steuern? " +
          (legacy.length?"Diese Regeln werden gestoppt: "+legacy.join(", "):"Andere Regeln bleiben aktiv. Prüfe, dass sie nicht dieselben Thermostate steuern.")
        : "Steuerung beenden und übernommene Regeln wiederherstellen? Die letzten Thermostatwerte bleiben bis zur nächsten Änderung bestehen.";
      if(!confirm(message))return;
      const result=await this.call("control/set",{active,legacy});
      this.live=result.active;
      await this.load();
      if(result.error)this.error=result.error;
    }catch(e){this.error=e.message||String(e);}
    finally{this.busy=false;this.render();}
  }
  async refreshLive(){if(!this.isConnected||!this.config||this.tab!=="overview"||this.busy||this.dirty||this.editor||this.refreshing)return;this.refreshing=true;try{const preview=await this.call("preview");if(!this.isConnected||this.tab!=="overview"||this.busy||this.dirty||this.editor)return;const changed=JSON.stringify(this.results)!==JSON.stringify(preview.rooms)||JSON.stringify(this.alerts)!==JSON.stringify(preview.alerts||[])||this.live!==(preview.preview_only===false);this.results=preview.rooms;this.alerts=preview.alerts||[];this.live=preview.preview_only===false;this.lastRefresh=new Date();if(changed||this.liveError){this.liveError=false;this.render();}const stamp=this.shadowRoot.querySelector(".live-stamp");if(stamp)stamp.textContent="Live · "+this.lastRefresh.toLocaleTimeString("de-DE");}catch(e){this.liveError=true;const stamp=this.shadowRoot.querySelector(".live-stamp");if(stamp)stamp.textContent="Verbindung unterbrochen · Messwerte möglicherweise veraltet";}finally{this.refreshing=false;}}
  async refreshDevices(){const seq=++this.deviceRefresh;try{const devices=await this.call("devices");if(seq!==this.deviceRefresh)return;this.devices=devices;if(this.tab==="rooms")this.render();}catch(e){this.error="Geräteliste konnte nicht aktualisiert werden: "+(e.message||String(e));this.render();}}
  call(type, args={}) {return this._hass.callWS({type:"klima_manager/"+type,...args});}
  async load(){this.busy=true;this.render();try{const [config,devices,preview]=await Promise.all([this.call("config/get"),this.call("devices"),this.call("preview")]);this.config=config;this.devices=devices;this.live=preview.preview_only===false;this.results=preview.rooms;this.alerts=preview.alerts||[];this.dirty=false;this.error="";}catch(e){this.error=e.message||String(e);}finally{this.busy=false;this.render();}}
  async save(){this.busy=true;this.render();try{this.config=await this.call("config/save",{config:this.config});this.dirty=false;const preview=await this.call("preview");this.live=preview.preview_only===false;this.results=preview.rooms;this.alerts=preview.alerts||[];this.error="";}catch(e){this.error=e.message||String(e);}finally{this.busy=false;this.render();}}
  el(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;}
  button(label,fn){const b=this.el("button",label);b.disabled=this.busy;b.onclick=fn;return b;}
  edit(fn){fn();this.dirty=true;this.render();}
  field(label,value,onchange,type="text"){const l=this.el("label",label);const i=this.el("input");i.type=type;i.value=value??"";if(type==="number"){i.min=5;i.max=30;i.step=.5;}i.onchange=()=>{onchange(type==="number"?Number(i.value):i.value);this.dirty=true;this.render();};l.append(i);return l;}
  checks(label,options,selected,onchange){const group=this.el("fieldset");group.append(this.el("legend",label));for(const o of options){const l=this.el("label",undefined,"check");const i=this.el("input");i.type="checkbox";i.checked=selected.includes(o.id);i.onchange=()=>this.edit(()=>onchange(i.checked?[...selected,o.id]:selected.filter(x=>x!==o.id)));l.append(i,this.el("span",o.name));group.append(l);}return group;}
  choices(domain,selected=[]){const a=this.devices.filter(d=>d.domain===domain).map(d=>({id:d.entity_id,name:d.name+(d.available?"":" (nicht erreichbar)")}));for(const id of selected)if(!a.some(x=>x.id===id))a.push({id,name:id+" (nicht gefunden)"});return a;}
  card(title){const c=this.el("section");c.append(this.el("h2",title));return c;}
  id(){return "r_"+crypto.randomUUID().replaceAll("-","");}
  async hold(room,kind,value,minutes,override){if(this.dirty){this.error="Bitte zuerst Änderungen speichern.";this.render();return;}this.busy=true;this.render();try{this.config=await this.call("hold/set",{room_id:room.id,kind,...(kind==="auto"?{}:{temperature:value,minutes,override})});const preview=await this.call("preview");this.live=preview.preview_only===false;this.results=preview.rooms;this.alerts=preview.alerts||[];this.error="";this.notice=kind==="auto"?this.live?"Automatik wieder aktiv.":"Automatik wieder aktiv (Testbetrieb).":this.live?"Wunschtemperatur gespeichert.":"Wunschtemperatur gespeichert – nur Testbetrieb, Heizkörper unverändert.";this.editor=null;}catch(e){this.error=e.message||String(e);}finally{this.busy=false;this.render();}}
  renderSchedule(main){
    const fmt=m=>String(Math.floor(m/60)).padStart(2,"0")+":"+String(m%60).padStart(2,"0");
    const names=["Mo","Di","Mi","Do","Fr","Sa","So"];
    const color=t=>t>=21?"#b65b42":t>=19?"#a67732":"#397b9c";
    if(!this.config.rooms.length){main.append(this.el("p","Bitte zuerst einen Raum einrichten."));return;}
    let r=this.config.rooms.find(x=>x.id===this.scheduleRoom)||this.config.rooms[0];this.scheduleRoom=r.id;
    const label=this.el("label","Raum"),roomSelect=this.el("select");
    for(const room of this.config.rooms){const o=this.el("option",room.name);o.value=room.id;roomSelect.append(o);}roomSelect.value=r.id;roomSelect.onchange=()=>{this.scheduleRoom=roomSelect.value;this.scheduleKey="slots";this.selectedSlot=null;this.render();};label.append(roomSelect);main.append(label);
    const key=this.scheduleKey==="away_slots"?"away_slots":"slots";r[key]??=[];
    const modes=this.el("div",undefined,"room-actions");for(const [k,n] of [["slots","Normal"],["away_slots","Abwesend"]]){const btn=this.button(n,()=>{this.scheduleKey=k;this.selectedSlot=null;this.render();});if(k===key)btn.className="active";modes.append(btn);}main.append(modes);
    main.append(this.scheduleCopy(r,[key]));
    const c=this.card("Wochenübersicht");
    const day=this.scheduleDay??0;
    const selectSlot=slot=>{this.selectedSlot=slot;this.render();};
    const axis=this.el("div",undefined,"timeline-axis");for(const t of ["00","06","12","18","24"])axis.append(this.el("span",t));c.append(axis);
    for(let d=0;d<7;d++){
      const row=this.el("div",undefined,"timeline-row"),dayBtn=this.button(names[d],()=>{this.scheduleDay=d;this.selectedSlot=null;this.render();});if(d===day)dayBtn.className="active";row.append(dayBtn);
      const track=this.el("div",undefined,"timeline-track");track.setAttribute("aria-label",names[d]+" Heizzeiten");
      for(const slot of r[key].filter(x=>x.weekdays.includes(d)).sort((a,b)=>a.start-b.start)){
        const block=this.button(slot.end-slot.start>=180?String(slot.temperature).replace(".",","):"",()=>{this.scheduleDay=d;selectSlot(slot);});
        block.className="timeline-block";block.style.left=(100*slot.start/1440)+"%";block.style.width=(100*(slot.end-slot.start)/1440)+"%";block.style.background=color(slot.temperature);block.title=fmt(slot.start)+"–"+fmt(slot.end)+" · "+slot.temperature+" °C";block.setAttribute("aria-label",names[d]+" "+block.title);track.append(block);
      }row.append(track);c.append(row);
    }
    const legend=this.el("div",undefined,"timeline-legend");for(const [n,col] of [["Absenkung","#397b9c"],["Normal","#a67732"],["Komfort","#b65b42"]]){const item=this.el("span",n);item.style.borderLeft="10px solid "+col;legend.append(item);}c.append(legend);main.append(c);
    const daily=this.card(names[day]+" · Heizphasen");
    for(const slot of r[key].filter(x=>x.weekdays.includes(day)).sort((a,b)=>a.start-b.start)){
      const btn=this.button(fmt(slot.start)+" – "+fmt(slot.end)+"     "+String(slot.temperature).replace(".",",")+" °C",()=>selectSlot(slot));btn.className="phase";btn.style.borderLeft="5px solid "+color(slot.temperature);daily.append(btn);
    }
    daily.append(this.button("+ Heizphase hinzufügen",()=>{const slots=r[key].filter(x=>x.weekdays.includes(day)).sort((a,b)=>a.start-b.start);let start=0,end=1440;for(const slot of slots){if(slot.start>start){end=slot.start;break;}start=Math.max(start,slot.end);}if(start>=end){this.error="Dieser Tag ist vollständig belegt. Bearbeite oder teile zuerst eine Heizphase.";this.render();return;}this.edit(()=>{const slot={weekdays:[day],start,end:Math.min(start+120,end),temperature:r.fallback};r[key].push(slot);this.selectedSlot=slot;});}));main.append(daily);
    const slot=this.selectedSlot;if(!r[key].includes(slot))return;
    const ed=this.card("Heizphase bearbeiten");ed.append(this.el("p","Änderungen gelten für die ausgewählten Wochentage."));
    const weekdays=this.el("div",undefined,"day-chips");for(let d=0;d<7;d++){const btn=this.button(names[d],()=>this.edit(()=>{slot.weekdays=slot.weekdays.includes(d)?slot.weekdays.filter(x=>x!==d):[...slot.weekdays,d].sort();}));if(slot.weekdays.includes(d))btn.className="active";weekdays.append(btn);}ed.append(weekdays);
    for(const [k,n] of [["start","Beginn"],["end","Ende"]]){const l=this.el("label",n+" · "+fmt(slot[k])),slider=this.el("input");slider.type="range";slider.min=k==="start"?0:1;slider.max=k==="start"?1439:1440;slider.step=1;slider.value=slot[k];slider.oninput=()=>{l.firstChild.textContent=n+" · "+fmt(Number(slider.value));};slider.onchange=()=>this.edit(()=>slot[k]=Number(slider.value));l.append(slider);const exact=this.el("input");exact.type="text";exact.value=fmt(slot[k]);exact.setAttribute("aria-label",n+" Uhrzeit");exact.onchange=()=>{if(!/^([01][0-9]|2[0-3]):[0-5][0-9]$|^24:00$/.test(exact.value)){this.error="Bitte Uhrzeit als HH:MM eingeben.";this.render();return;}const [h,m]=exact.value.split(":").map(Number);this.edit(()=>slot[k]=60*h+m);};l.append(exact);ed.append(l);}
    const step=this.el("div",undefined,"stepper");step.append(this.button("−",()=>this.edit(()=>slot.temperature=Math.max(5,slot.temperature-.5))),this.el("strong",String(slot.temperature).replace(".",",")+" °C"),this.button("+",()=>this.edit(()=>slot.temperature=Math.min(30,slot.temperature+.5))));ed.append(step);
    const actions=this.el("div",undefined,"actions");const split=this.button("Phase teilen",()=>{if(slot.end-slot.start<2)return;this.edit(()=>{const midpoint=Math.floor((slot.start+slot.end)/2),next={...slot,weekdays:[...slot.weekdays],start:midpoint};slot.end=midpoint;r[key].push(next);this.selectedSlot=next;});});const remove=this.button("Entfernen",()=>{if(confirm("Diese Heizphase entfernen?"))this.edit(()=>{r[key]=r[key].filter(x=>x!==slot);this.selectedSlot=null;});});remove.className="danger";actions.append(split,remove,this.button("Fertig",()=>{this.selectedSlot=null;this.render();}));ed.append(actions);main.append(ed);
  }
  render(){const root=this.shadowRoot;root.replaceChildren();const style=this.el("style");style.textContent=`
    :host{display:block;color:var(--primary-text-color);font-family:inherit;background:var(--primary-background-color);min-height:100%}main{max-width:760px;margin:auto;padding:16px 16px 80px}h1{font-size:26px;margin:12px 0}h2{font-size:19px;margin:0 0 14px}nav,.actions{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}button,input,select{font:inherit;color:inherit}button{background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:12px;padding:12px 16px;min-height:44px;cursor:pointer}button.active{background:var(--primary-color);color:var(--text-primary-color,#fff)}button:disabled{opacity:.5}section{background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:16px;padding:16px;margin:12px 0}label{display:flex;flex-direction:column;gap:6px;margin:10px 0}input,select{box-sizing:border-box;background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:8px;padding:10px;min-height:44px;width:100%}fieldset{border:1px solid var(--divider-color);border-radius:10px;margin:12px 0;padding:10px}label.check{flex-direction:row;align-items:center;min-height:40px;margin:2px 0}input[type=checkbox]{width:22px;min-height:22px;flex-shrink:0}small{color:var(--secondary-text-color)}.notice{padding:12px;border-left:4px solid var(--warning-color,#e4a11b);background:var(--secondary-background-color)}.temp{font-size:32px;font-weight:600}.slot{border-top:1px solid var(--divider-color);margin:12px 0;padding-top:8px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px}
    *{box-sizing:border-box}main{overflow-wrap:anywhere}nav{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}nav button{padding:10px 4px;font-size:14px}.readings{display:grid;grid-template-columns:1fr 1fr;gap:12px}.temp{font-size:clamp(23px,6vw,32px);white-space:nowrap}.room-actions{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:12px 0}.room-actions button{padding:10px 5px}.editor{border-top:1px solid var(--divider-color);padding-top:12px;margin-top:12px}.stepper{display:flex;align-items:center;justify-content:space-between;gap:8px}.stepper button{font-size:28px;min-width:54px}.stepper strong{font-size:30px;font-variant-numeric:tabular-nums}.success{padding:12px;border-left:4px solid var(--success-color,#399568);background:var(--secondary-background-color)}.status{font-weight:600;margin:8px 0}details{margin-top:12px;color:var(--secondary-text-color)}[hidden]{display:none!important}@media(max-width:420px){main{padding:10px 10px 80px}section{padding:12px}nav button{font-size:12px}input,select{font-size:16px}}
    .timeline-row{display:grid;grid-template-columns:42px minmax(0,1fr);gap:6px;align-items:center;margin:5px 0}.timeline-row>button{padding:4px;min-height:44px}.timeline-track{height:44px;position:relative;background:var(--secondary-background-color);border-radius:8px;overflow:hidden}.timeline-block{position:absolute;top:0;height:100%;min-height:0;border:1px solid var(--card-background-color);border-radius:4px;padding:0;color:white;font-size:12px;overflow:hidden;white-space:nowrap}.timeline-axis{display:flex;justify-content:space-between;margin-left:48px;font-size:11px;color:var(--secondary-text-color)}.timeline-legend{display:flex;gap:8px;flex-wrap:wrap;font-size:12px;margin-top:12px}.timeline-legend span{padding-left:4px}.phase{display:block;width:100%;text-align:left;margin:6px 0}.day-chips{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px}.day-chips button{padding:4px;font-size:12px}.positive{background:#24794b;color:white;border-color:#24794b}.danger{color:var(--error-color,#c94b4b)}.danger-text{color:var(--error-color,#c94b4b)}.ok-text{color:var(--success-color,#399568)}input[type=range]{accent-color:var(--primary-color);padding:0}
  `;root.append(style);const main=this.el("main");root.append(main);main.append(this.el("h1","Klima Manager"),this.el("small","Version 1.0.0"),this.el("p",this.live?"Aktive Heizungssteuerung":"Testbetrieb – keine Heizkörper werden gesteuert.","notice"));
  if(this.error)main.append(this.el("p",this.error,"notice"));if(this.notice){const n=this.el("p",this.notice,"success");n.setAttribute("role","status");main.append(n);}
  if(!this.config){main.append(this.button(this.busy?"Lädt …":"Erneut laden",()=>this.load()));return;}
  const nav=this.el("nav");for(const [id,name] of [["overview","Übersicht"],["rooms","Räume"],["schedule","Heizzeiten"],["rules","Fensterregeln"],["vacation","Urlaub"],["history","Verlauf"],["analysis","Analyse & Export"]]){const b=this.button(name,()=>{this.tab=id;this.render();if(id==="rooms")this.refreshDevices();});if(this.tab===id)b.className="active";nav.append(b);}main.append(nav);
  const actions=this.el("div",undefined,"actions");const save=this.button(this.busy?"Speichert …":"Änderungen speichern",()=>this.save());save.disabled=this.busy||!this.dirty;actions.append(save,this.button("Neu laden",()=>{if(!this.dirty||confirm("Ungespeicherte Änderungen verwerfen?"))this.load();}));if(this.tab!=="overview"||this.dirty)main.append(actions);else main.append(this.button("Aktualisieren",()=>this.load()),this.el("small",this.liveError?"Verbindung unterbrochen · Messwerte möglicherweise veraltet":this.lastRefresh?"Live · "+this.lastRefresh.toLocaleTimeString("de-DE"):"Live-Aktualisierung aktiv","live-stamp"));if(this.dirty)main.append(this.el("small","Ungespeicherte Änderungen – Vorschau zeigt zuletzt gespeicherte Einstellungen."));
  if(this.tab==="overview"){
    const toggle=this.button(this.live?"Steuerung beenden":"Steuerung aktivieren",()=>this.toggleControl());
    toggle.disabled=this.busy||this.dirty||(!this.live&&!this.config.rooms.length);
    main.append(toggle);
    for(const a of this.alerts||[])main.append(this.el("p","Fenster seit mindestens 30 Minuten geöffnet: "+(this.devices.find(d=>d.entity_id===a.entity_id)?.name||a.entity_id),"notice"));
    if(!this.config.rooms.length)main.append(this.el("p","Noch keine Räume eingerichtet. Öffne den Bereich Räume."));
    for(const r of this.config.rooms){
      const c=this.card(r.name),p=this.results[r.id],fmt=v=>Number.isFinite(v)?v.toLocaleString("de-DE",{minimumFractionDigits:1,maximumFractionDigits:1})+" °C":"–";
      const grid=this.el("div",undefined,"readings");
      for(const [label,value] of [["Isttemperatur",fmt(p?.actual_temperature)],[this.live?"Raumsoll":"Raumsoll (Test)",p?.mode==="off"?"Aus":fmt(p?.temperature)]]){const cell=this.el("div");cell.append(this.el("small",label),this.el("div",value,"temp"));grid.append(cell);}c.append(grid);
      const reason=({window:"Lüftungspause",schedule:"Automatik",fallback:"Grundtemperatur",manual:"Manuell",vacation:"Urlaub",confirmed_override:"Fensterübersteuerung"})[p?.reason]||"–";
      c.append(this.el("p",reason,"status "+(p?.reason==="window"?"danger-text":p?.reason==="schedule"?"ok-text":"")));
      if(r.hold&&(r.hold.kind==="permanent"||Date.parse(r.hold.expires)>Date.now()))c.append(this.el("small","Wunsch: "+fmt(r.hold.temperature)+" · "+(r.hold.kind==="permanent"?"bis Automatik": "bis "+new Date(r.hold.expires).toLocaleString("de-DE",{day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit"}))));
      for(const [id,d] of Object.entries(p?.proposed_actuation?.devices||{})){
        const name=this.devices.find(x=>x.entity_id===id)?.name||id;
        c.append(this.el("p",name+" · Gerät misst "+fmt(d.actual)+" · Gerätesoll "+fmt(d.reported)+" · Geplant "+fmt(d.target)));
        if(d.waiting)c.append(this.el("small","Die nächste Erhöhung wartet auf den Mindestabstand von 5 Minuten."));
        else if(d.action!=="heating" && p.reason!=="window"){
          const reached=Number.isFinite(d.reported)&&Number.isFinite(d.actual)&&d.actual>=d.reported;
          c.append(this.el("small",reached?"Gerätesoll erreicht. Am Raumfühler kann es noch kälter sein.":"Das Gerät meldet keinen Heizbetrieb."));
        }
        if(d.limit>3)c.append(this.el("small","Nachregelung aktiv · Korrektur bis +"+fmt(d.limit)));
      }
      if(p?.warnings?.includes("external_sensor_stale"))c.append(this.el("p","Raumfühler seit über 30 Minuten ohne gültige Meldung. Interne Messung wird verwendet, sofern verfügbar.","notice"));
      else if(p?.warnings?.length)c.append(this.el("p","Sensor oder Thermostat nicht erreichbar – bitte prüfen.","notice"));
      const controls=this.el("div",undefined,"room-actions");
      controls.append(this.button("Temperatur ändern",()=>{this.notice="";this.editor={id:r.id,value:r.hold?.temperature??(p?.reason==="window"?r.fallback:p?.temperature)??r.fallback,kind:"duration",minutes:60,override:false};this.render();}),this.button("Automatik",()=>this.hold(r,"auto")));c.append(controls);
      if(this.editor?.id===r.id){
        const e=this.editor,editor=this.el("div",undefined,"editor"),step=this.el("div",undefined,"stepper"),value=this.el("strong",fmt(e.value));
        const adjust=d=>{e.value=Math.min(30,Math.max(5,Math.round((e.value+d)*2)/2));value.textContent=fmt(e.value);};
        const minus=this.button("−",()=>adjust(-.5)),plus=this.button("+",()=>adjust(.5));minus.setAttribute("aria-label","Temperatur senken");plus.setAttribute("aria-label","Temperatur erhöhen");step.append(minus,value,plus);editor.append(this.el("h3","Wunschtemperatur"),step);
        const label=this.el("label","Gültigkeit"),select=this.el("select");for(const [v,n] of [["next_phase","Bis zur nächsten Heizphase"],["duration","Für eine bestimmte Dauer"],["permanent","Bis Automatik aktiviert wird"]]){const o=this.el("option",n);o.value=v;select.append(o);}select.value=e.kind;label.append(select);editor.append(label);
        const dl=this.el("label","Dauer"),ds=this.el("select");for(const [v,n] of [[15,"15 Minuten"],[30,"30 Minuten"],[60,"1 Stunde"],[120,"2 Stunden"],[240,"4 Stunden"],[480,"8 Stunden"],[1440,"24 Stunden"]]){const o=this.el("option",n);o.value=v;ds.append(o);}ds.value=String(e.minutes);ds.onchange=()=>e.minutes=Number(ds.value);dl.append(ds);dl.hidden=e.kind!=="duration";select.onchange=()=>{e.kind=select.value;dl.hidden=e.kind!=="duration";};editor.append(dl);
        const cl=this.el("label",undefined,"check"),check=this.el("input");check.type="checkbox";check.checked=e.override;check.onchange=()=>e.override=check.checked;cl.append(check,this.el("span","Fensterregel maximal 2 Stunden übergehen"));editor.append(cl);
        const actions=this.el("div",undefined,"room-actions"),apply=this.button(this.live?"Übernehmen":"Im Test übernehmen",()=>{if(e.override&&!confirm("Trotz geöffnetem Fenster heizen?"))return;this.hold(r,e.kind,e.value,e.minutes,e.override);});apply.className="positive";actions.append(apply,this.button("Abbrechen",()=>{this.editor=null;this.render();}));editor.append(actions);c.append(editor);
      }
      if(p?.proposed_actuation){const details=this.el("details");details.append(this.el("summary","Technische Details"));for(const cmd of p.proposed_actuation.commands){const name=this.devices.find(d=>d.entity_id===cmd.entity_id)?.name||cmd.entity_id;details.append(this.el("p",name+": "+(cmd.data.hvac_mode==="off"?"Aus":cmd.data.temperature+" °C")));}if(!p.proposed_actuation.commands.length)details.append(this.el("p",Object.values(p.proposed_actuation.devices||{}).some(d=>d.waiting)?"Wartezeit vor der nächsten Erhöhung.":p.proposed_actuation.warnings.length?"Hinweise zur Steuerung beachten.":"Thermostate bereits korrekt eingestellt – kein Steuerbefehl erforderlich."));for(const warning of p.proposed_actuation.warnings){
        const [code,id]=warning.split(":");
        const name=this.devices.find(d=>d.entity_id===id)?.name||id;
        const messages={
          unsupported_capabilities:"Die Steuerung benötigt eine Temperaturangabe in °C.",
          internal_sensor_stale:"Lokale Temperatur fehlt oder ist veraltet. Keine Kompensation.",
          invalid_limits:"Der zulässige Temperaturbereich fehlt oder ist ungültig.",
          invalid_step:"Das Gerät meldet eine ungültige Temperaturschrittweite.",
          unsupported_target:"Das Gerät unterstützt keinen einzelnen Sollwert.",
          unsupported_mode:p.mode==="off"?"Das Gerät lässt sich nicht ausschalten.":"Das Gerät unterstützt keinen direkten Heizbetrieb.",
          device_unavailable:"Das Gerät ist nicht erreichbar.",
          target_out_of_range:"Der Sollwert liegt außerhalb des einstellbaren Bereichs.",
          room_temperature_unavailable:"Es liegt keine gültige Raumtemperatur vor.",
          frost_protection:"Frostschutz aktiv."
        };
        details.append(this.el("p",(name?name+": ":"")+(messages[code]||code),"notice"));
      }c.append(details);}main.append(c);
    }return;
  }
  if(this.tab==="analysis"){
    const c=this.card("Analysedaten exportieren");
    c.append(this.el("p","Exportiert die gespeicherte Konfiguration und Recorder-Verläufe als ZIP-Paket für Menschen oder KI. Es werden keine Daten automatisch übertragen."));
    const l=this.el("label","Zeitraum"),sel=this.el("select");
    for(const n of [1,3,7,14,30]){const o=this.el("option",n+" Tage");o.value=n;sel.append(o);}sel.value=this.analysisDays||7;sel.onchange=()=>this.analysisDays=Number(sel.value);l.append(sel);c.append(l);
    const presence=this.el("label","Anwesenheit (optional, nur Zuhause/Abwesend)"),check=this.el("input");check.type="checkbox";check.checked=!!this.analysisPresence;check.onchange=()=>this.analysisPresence=check.checked;presence.append(check);c.append(presence);
    const extra=this.el("label","Weitere Sensoren (optional, z. B. Außentemperatur oder Energie)");const input=this.el("input");input.placeholder="sensor.aussentemperatur, sensor.energie";input.value=this.analysisExtras||"";input.oninput=()=>this.analysisExtras=input.value;extra.append(input);c.append(extra);
    c.append(this.el("p","Raumnamen, Geräte-IDs und Heizzeiten können private Rückschlüsse erlauben. Datei vor Weitergabe prüfen. Historie hängt von Recorder-Aufbewahrung und bisherigen Aufzeichnungen ab."));
    const privacy=this.el("label","Raum- und Gerätekennungen pseudonymisieren"),privacyCheck=this.el("input");privacyCheck.type="checkbox";privacyCheck.checked=this.analysisPrivacy!==false;privacyCheck.onchange=()=>this.analysisPrivacy=privacyCheck.checked;privacy.append(privacyCheck);c.append(privacy);
    const profileLabel=this.el("label","Für wen ist der Export?"),profile=this.el("select");
    for(const [id,name] of [["full","Für Menschen und KI (empfohlen)"],["human","Nur für Menschen"],["ai","Nur für KI"]]){const o=this.el("option",name);o.value=id;profile.append(o);}profile.value=this.analysisProfile||"full";profile.onchange=()=>this.analysisProfile=profile.value;profileLabel.append(profile);c.append(profileLabel);
    const download=this.button("ZIP herunterladen",async()=>{if(this.analysisBusy)return;this.analysisBusy=true;download.disabled=true;download.textContent="Export wird erstellt …";try{const data=await this.call("analysis/export",{days:Number(sel.value),profile:profile.value,pseudonymize:privacyCheck.checked,include_presence:check.checked,extras:input.value.split(",").map(x=>x.trim()).filter(Boolean)});const blob=new Blob([Uint8Array.from(atob(data.zip_base64),x=>x.charCodeAt(0))],{type:"application/zip"}),url=URL.createObjectURL(blob),a=this.el("a");a.href=url;a.download="Heizungsanalyse-"+new Date().toISOString().slice(0,10)+".zip";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);status.textContent="Export erstellt: "+(data.coverage?.state_records||0)+" historische Zustände.";}catch(e){status.textContent="Export fehlgeschlagen: "+(e.message||String(e));}finally{this.analysisBusy=false;download.disabled=false;download.textContent="ZIP herunterladen";}});
    const status=this.el("p","");c.append(download,status);main.append(c);
  }
  if(this.tab==="history"){main.append(this.el("p","Testverlauf: Messwerte werden alle fünf Minuten sowie bei Vorschauabfragen gesammelt und beim Neustart gelöscht."));for(const r of this.config.rooms){const c=this.card(r.name);c.append(this.button("Verlauf laden",async()=>{try{const data=await this.call("history",{room_id:r.id});const old=c.querySelector(".chart");if(old)old.remove();const wrap=this.el("div",undefined,"chart");if(!data.length){wrap.append(this.el("p","Noch keine Daten."));c.append(wrap);return;}const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg");svg.setAttribute("viewBox","0 0 320 150");svg.setAttribute("width","100%");svg.setAttribute("role","img");svg.setAttribute("aria-label","Verlauf von Ist- und Solltemperatur");const vals=data.flatMap(p=>[p.actual,p.target]).filter(Number.isFinite);const min=Math.min(5,...vals),max=Math.max(30,...vals);const first=Date.parse(data[0].time),last=Date.parse(data.at(-1).time);const x=p=>20+280*(Date.parse(p.time)-first)/Math.max(1,last-first),y=v=>130-110*(v-min)/(max-min);for(const [key,color] of [["actual","#3b82c4"],["target","#e18b37"]]){let prev=null;for(const p of data){if(!Number.isFinite(p[key])){prev=null;continue;}const dot=document.createElementNS(ns,"circle");dot.setAttribute("cx",x(p));dot.setAttribute("cy",y(p[key]));dot.setAttribute("r",2);dot.setAttribute("fill",color);svg.append(dot);if(prev){const line=document.createElementNS(ns,"line");for(const [k,v] of Object.entries({x1:x(prev),y1:y(prev[key]),x2:x(p),y2:y(p[key]),stroke:color,"stroke-width":2}))line.setAttribute(k,v);svg.append(line);}prev=p;}}wrap.append(svg,this.el("p","Blau: Isttemperatur · Orange: Solltemperatur"),this.el("small",data.length+" Messpunkte"));c.append(wrap);}catch(e){this.error=e.message||String(e);this.render();}}));main.append(c);}return;}
  if(this.tab==="vacation"){const c=this.card("Urlaub für das gesamte Haus");const v=this.config.vacation;if(!v){c.append(this.button("Urlaub planen",()=>this.edit(()=>{const d=new Date();const day=d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0");this.config.vacation={start:day,end:day,temperature:16};})));}else{c.append(this.field("Startdatum",v.start,x=>v.start=x,"date"),this.field("Enddatum (einschließlich)",v.end,x=>v.end=x,"date"),this.field("Temperatur (°C)",v.temperature,x=>v.temperature=x,"number"),this.button("Urlaub entfernen",()=>this.edit(()=>delete this.config.vacation)));}main.append(c);return;}
  if(this.tab==="rooms"){const tools=this.el("div",undefined,"actions");tools.append(this.button("Geräte und Sensoren aktualisieren",()=>this.refreshDevices()));tools.append(this.button("Konfiguration exportieren",()=>{const blob=new Blob([JSON.stringify(this.config,null,2)],{type:"application/json"});const url=URL.createObjectURL(blob);const a=this.el("a");a.href=url;a.download="klima-manager-config.json";a.click();URL.revokeObjectURL(url);}),this.button("Konfiguration importieren",()=>{const input=this.el("input");input.type="file";input.accept=".json,application/json";input.onchange=async()=>{try{const file=input.files[0];if(!file)return;if(file.size>1000000)throw Error("Datei zu groß");const c=JSON.parse(await file.text());if(!Array.isArray(c.rooms)||!Array.isArray(c.rules))throw Error("Ungültige Konfiguration");if(!confirm("Lokalen Entwurf durch importierte Konfiguration ersetzen? Änderungen werden erst beim Speichern übernommen."))return;this.edit(()=>this.config=c);}catch(e){this.error=e.message||String(e);this.render();}};input.click();}));main.append(tools);main.append(this.button("+ Raum hinzufügen",()=>this.edit(()=>this.config.rooms.push({id:this.id(),name:"Neuer Raum",thermostats:[],contacts:[],sensor:null,persons:[],fallback:18,pause_temperature:5,slots:[],away_slots:[]}))));for(const r of this.config.rooms){const c=this.card(r.name);c.append(this.field("Raumname",r.name,v=>r.name=v),this.checks("Heizkörper",this.choices("climate",r.thermostats),r.thermostats,v=>r.thermostats=v),this.checks("Fensterkontakte",this.choices("binary_sensor",r.contacts),r.contacts,v=>r.contacts=v),this.checks("Personen",this.choices("person",r.persons),r.persons,v=>r.persons=v));const l=this.el("label","Temperaturfühler");const s=this.el("select");for(const o of [{id:"",name:"Interne Thermostatmessung"},...this.choices("sensor",r.sensor?[r.sensor]:[])]){const opt=this.el("option",o.name);opt.value=o.id;s.append(opt);}s.value=r.sensor||"";s.onchange=()=>this.edit(()=>r.sensor=s.value||null);l.append(s);c.append(l,this.field("Ersatztemperatur außerhalb der Heizzeiten (°C)",r.fallback,v=>r.fallback=v,"number"));c.append(this.checks("Heizpause",[{id:"off",name:"Thermostat ausschalten statt absenken"}],r.pause_temperature===null?["off"]:[],v=>r.pause_temperature=v.length?null:5));if(r.pause_temperature!==null)c.append(this.field("Absenktemperatur (°C)",r.pause_temperature,v=>r.pause_temperature=v,"number"));c.append(this.scheduleCopy(r,["slots","away_slots"]));c.append(this.button("Raum entfernen",()=>{if(confirm("Raum und zugehörige Regelverweise entfernen?"))this.edit(()=>{this.config.rooms=this.config.rooms.filter(x=>x!==r);const contacts=new Set(this.config.rooms.flatMap(x=>x.contacts));this.config.rules=this.config.rules.map(x=>({...x,targets:x.targets.filter(id=>id!==r.id),sources:x.sources.filter(id=>contacts.has(id))})).filter(x=>x.targets.length&&x.sources.length);});}));main.append(c);}return;}
  if(this.tab==="schedule"){this.renderSchedule(main);return;}
  if(this.tab==="rules"){main.append(this.el("p","Sobald eines der ausgewählten Fenster offen ist, pausieren die ausgewählten Räume. Erst wenn alle relevanten Fenster geschlossen sind, wird der aktuelle Zeitplan wieder freigegeben."));main.append(this.button("+ Fensterregel",()=>this.edit(()=>this.config.rules.push({id:this.id(),sources:[],targets:[]}))));const sources=[...new Set(this.config.rooms.flatMap(r=>r.contacts))].map(id=>({id,name:this.devices.find(d=>d.entity_id===id)?.name||id}));for(const r of this.config.rules){const c=this.card("Fensterregel");c.append(this.checks("Überwachte Fenster (nicht ausgewählte werden ignoriert)",sources,r.sources,v=>r.sources=v),this.checks("Betroffene Räume",this.config.rooms.map(x=>({id:x.id,name:x.name})),r.targets,v=>r.targets=v),this.button("Regel entfernen",()=>this.edit(()=>this.config.rules=this.config.rules.filter(x=>x!==r))));main.append(c);}}
  }
}
if(!customElements.get("klima-manager-panel-v100"))customElements.define("klima-manager-panel-v100",HeatingManagerPanel);
