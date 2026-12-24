import { renderSchedule, scheduleCopy } from "./schedule.js";

class HeatingManagerPanel extends HTMLElement {
  constructor() { super(); this.attachShadow({mode:"open"}); this.tab="overview"; this.config=null; this.devices=[]; this.results={}; this.busy=false; this.dirty=false; this.notice=""; this.editor=null; this.deviceRefresh=0; this.refreshing=false; this.lastRefresh=null; }
  set hass(value) { this._hass=value; if(this.isConnected && !this.started) {this.started=true;this.load();} }
  connectedCallback(){if(this._hass&&!this.started){this.started=true;this.load();}else this.render();if(!this.refreshTimer)this.refreshTimer=setInterval(()=>this.refreshLive(),2000);}
  disconnectedCallback(){clearInterval(this.refreshTimer);this.refreshTimer=null;}
  scheduleCopy(target, keys) {
    return scheduleCopy(this, target, keys);
  }
  renderSchedule(main) {
    return renderSchedule(this, main);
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
        ? "Jetzt die Thermostate aller gespeicherten Heizräume steuern? " +
          (legacy.length?"Diese Regeln werden gestoppt: "+legacy.join(", "):"Andere Regeln bleiben aktiv. Prüfe, dass sie nicht dieselben Thermostate steuern.")
        : "Steuerung beenden und übernommene Regeln wiederherstellen? Die letzten Thermostatwerte bleiben bis zur nächsten Änderung bestehen.";
      if(!confirm(message))return;
      const result=await this.call("control/set",{active,legacy});
      this.live=result.active;
      await this.load();
    }catch(e){this.error=e.message||String(e);}
    finally{this.busy=false;this.render();}
  }
  applyPreview(preview){
    this.previewMissing=false;
    this.results=preview.rooms;
    this.alerts=preview.alerts||[];
    this.topology=preview.topology;
    this.moisture=preview.moisture;
    this.controlError=preview.control_error;
    this.live=preview.preview_only===false;
  }
  async refreshLive(){
    if(!this.isConnected||!this.config||this.tab!=="overview"||this.busy||this.dirty||this.editor||this.refreshing)return;
    const config=this.config;
    this.refreshing=true;
    try{
      const preview=await this.call("preview");
      if(this.config!==config||!this.isConnected||this.tab!=="overview"||this.busy||this.dirty||this.editor)return;
      const changed=this.previewMissing||this.controlError!==preview.control_error ||
        JSON.stringify(this.alerts)!==JSON.stringify(preview.alerts||[]) ||
        JSON.stringify(this.topology?.floors)!==JSON.stringify(preview.topology?.floors) ||
        JSON.stringify(this.topology?.circuits)!==JSON.stringify(preview.topology?.circuits) ||
        this.live!==(preview.preview_only===false);
      const previous=this.results;
      this.applyPreview(preview);
      this.lastRefresh=new Date();
      if(changed||this.liveError){
        this.liveError=false;
        this.render();
      }
      else{
        for(const update of this.readingUpdates??[])update();
        for(const [room,card] of this.roomCards??[]){
          if(JSON.stringify(previous[room.id])===JSON.stringify(this.results[room.id]))continue;
          const next=this.overviewRoom(room);
          const details=next.querySelector("details");
          if(details)details.open=!!card.querySelector("details")?.open;
          const controls="button,summary";
          const focused=[...card.querySelectorAll(controls)].indexOf(this.shadowRoot.activeElement);
          card.replaceWith(next);
          this.roomCards.set(room,next);
          if(focused>=0)next.querySelectorAll(controls)[focused]?.focus({preventScroll:true});
        }
      }
      const stamp=this.shadowRoot.querySelector(".live-stamp");
      if(stamp)stamp.textContent="Live · "+this.lastRefresh.toLocaleTimeString("de-DE");
    }catch(e){
      this.liveError=true;
      const stamp=this.shadowRoot.querySelector(".live-stamp");
      if(stamp)stamp.textContent="Verbindung unterbrochen · Messwerte möglicherweise veraltet";
    }finally{
      this.refreshing=false;
    }
  }
  async refreshDevices(){
    const seq=++this.deviceRefresh;
    try{
      const devices=await this.call("devices");
      if(seq!==this.deviceRefresh)return;
      if(!this.deviceError&&JSON.stringify(devices)===JSON.stringify(this.devices))return;
      this.devices=devices;
      this.deviceError="";
    }catch(e){
      if(seq!==this.deviceRefresh)return;
      this.deviceError="Geräteliste konnte nicht aktualisiert werden: "+(e.message||String(e));
    }
    // A delayed response must not replace the field being edited.
    if(this.tab!=="rooms"&&this.tab!=="topology")return;
    if(this.shadowRoot.activeElement?.matches("input,select")){
      this.deviceUpdate.hidden=false;
      this.deviceUpdate.textContent=this.deviceError||"Aktualisierte Geräteliste anzeigen";
      return;
    }
    this.render();
  }
  call(type, args={}) {return this._hass.callWS({type:"klima_manager/"+type,...args});}
  async load(){this.deviceRefresh++;this.deviceError="";this.busy=true;this.render();try{const [config,devices,preview]=await Promise.all([this.call("config/get"),this.call("devices"),this.call("preview")]);this.config=config;this.devices=devices;this.applyPreview(preview);this.dirty=false;this.error="";}catch(e){this.error=e.message||String(e);}finally{this.busy=false;this.render();}}
  async save(){
    this.busy=true;
    this.render();
    try{
      this.config=await this.call("config/save",{config:this.config});
      this.dirty=false;
      this.error="";
      this.editor=null;
      this.previewMissing=true;
      this.applyPreview(await this.call("preview"));
    }catch(e){
      if(this.dirty)this.error=e.message||String(e);
      else this.liveError=true;
    }finally{
      this.busy=false;
      this.render();
    }
  }
  el(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;}
  button(label,fn){const b=this.el("button",label);b.disabled=this.busy;b.onclick=fn;return b;}
  edit(fn){fn();this.dirty=true;this.render();}
  field(label,value,onchange,type="text",attributes){
    const field=this.el("label",label),input=this.el("input");
    input.type=type;
    input.value=value??"";
    if(type==="number")Object.assign(input,attributes??{min:5,max:30,step:.5});
    input.oninput=()=>{
      onchange(type==="number"?(attributes&&input.value===""?null:Number(input.value)):input.value);
      this.dirty=true;
      this.saveButton.disabled=this.busy;
      this.dirtyHint.hidden=false;
    };
    field.append(input);
    return field;
  }
  selectField(label,options,value,onchange){
    const field=this.el("label",label),select=this.el("select");
    for(const {id,name} of options){
      const option=this.el("option",name);
      option.value=id;
      select.append(option);
    }
    select.value=value;
    select.onchange=()=>onchange(select.value);
    field.append(select);
    return field;
  }
  checks(label,options,selected,onchange){const group=this.el("fieldset");group.append(this.el("legend",label));for(const o of options){const l=this.el("label",undefined,"check");const i=this.el("input");i.type="checkbox";i.checked=selected.includes(o.id);i.onchange=()=>this.edit(()=>onchange(i.checked?[...selected,o.id]:selected.filter(x=>x!==o.id)));l.append(i,this.el("span",o.name));group.append(l);}return group;}
  choices(domain,selected=[],measurement){const a=this.devices.filter(d=>d.domain===domain&&!(domain==="binary_sensor"&&!measurement&&d.measurement==="status")&&(!measurement||(d.measurement??"temperature")===measurement)).map(d=>({id:d.entity_id,name:d.name+(d.available?"":" (nicht erreichbar)")}));for(const id of selected)if(!a.some(x=>x.id===id))a.push({id,name:id+" (nicht gefunden)"});return a;}
  card(title){const c=this.el("section");c.append(this.el("h2",title));return c;}
  id(prefix="r"){
    const bytes=crypto.getRandomValues(new Uint8Array(16));
    const suffix=Array.from(bytes,byte=>byte.toString(16).padStart(2,"0")).join("");
    return prefix+"_"+suffix;
  }
  setOptionalField(record,key,value){
    if(value)record[key]=value;
    else delete record[key];
  }
  sensorField(label,record,key,measurement,emptyLabel="Keine Quelle",onchange){
    const value=record[key]||"";
    const options=this.choices(measurement==="status"?"binary_sensor":"sensor",value?[value]:[],measurement);
    return this.selectField(label,[{id:"",name:emptyLabel},...options],value,
      selected=>this.edit(()=>{
        this.setOptionalField(record,key,selected);
        onchange?.();
      }));
  }
  renderOutdoorSetup(main){
    const card=this.card("Außenklima");
    const outdoor=this.config.outdoor??{};
    const update=()=>this.setOptionalField(this.config,"outdoor",Object.keys(outdoor).length?outdoor:null);
    card.append(
      this.sensorField("Außentemperaturfühler",outdoor,"sensor","temperature",undefined,update),
      this.sensorField("Relative Außenfeuchte",outdoor,"humidity_sensor","humidity",undefined,update),
      this.sensorField("Absolute Außenfeuchte",outdoor,"absolute_sensor","absolute",undefined,update),
    );
    main.append(card);
  }
  ventilationSetup(room){
    const fields=this.el("fieldset");
    fields.append(this.el("legend","Lüftung"));
    const settings=room.ventilation??{};
    const set=(key,value)=>{
      room.ventilation=settings;
      settings[key]=value;
    };
    const checkbox=(label,key)=>this.checks(label,[{id:"on",name:"Aktivieren"}],
      settings[key]?["on"]:[],values=>set(key,values.length>0));
    const number=(label,key,defaultValue,attributes)=>this.field(label,
      settings[key]??defaultValue,value=>set(key,value),"number",attributes);
    const delta={min:0,max:100,step:.1},minutes={min:0,max:10080,step:1};
    fields.append(checkbox("Lüftungsempfehlungen","enabled"));
    if(!settings.enabled)return fields;
    const persons=settings.persons??[];
    const targets=this.choices("notify",settings.target?[settings.target]:[]);
    fields.append(
      this.checks("Anwesenheit",this.choices("person",persons),persons,value=>set("persons",value)),
      this.el("small","Mindestens eine ausgewählte Person muss zu Hause sein. Die Empfehlung benötigt einen zugeordneten Fensterkontakt."),
      this.field("Zeitfenster ab",settings.start??"00:00",value=>set("start",value),"time"),
      this.field("Zeitfenster bis",settings.end??"00:00",value=>set("end",value),"time"),
      this.el("small","Von 00:00 bis 00:00 gilt ganztags. Ein Zeitfenster kann über Mitternacht reichen."),
      number("Öffnungsschwelle (g/m³)","open_delta",1.2,delta),
      number("Schließschwelle (g/m³)","close_delta",0,delta),
      this.checks("Relative Außenfeuchte als Bedingung",[{id:"on",name:"Grenzwert anwenden"}],
        settings.outdoor_rh!==null?["on"]:[],values=>set("outdoor_rh",values.length?50:null)),
    );
    if(settings.outdoor_rh!==null)fields.append(
      number("Relative Außenfeuchte über (%)","outdoor_rh",50,{min:0,max:100,step:.1}));
    fields.append(
      number("Mindestdauer (Minuten)","minimum_minutes",0,minutes),
      checkbox("Lüftungsnachrichten","notify"),
    );
    if(settings.notify)fields.append(
      this.selectField("Nachrichtenziel",[{id:"",name:"Nur im Panel anzeigen"},...targets],
        settings.target??"",value=>this.edit(()=>{
          room.ventilation=settings;
          this.setOptionalField(settings,"target",value);
        })),
      number("Wiederholung (Minuten, 0 = aus)","repeat_minutes",0,minutes),
      number("Schließ-Erinnerung bei höchstens 2 °C außen (Minuten, 0 = aus)","reminder_minutes",300,minutes),
      this.el("p","Nachrichten werden nur bei aktiver Steuerung gesendet. Bestehende Lüftungsautomationen können dieselbe Meldung senden.","notice"),
    );
    return fields;
  }
  ruleContacts(excludeRoom){
    return new Set(this.config.rooms
      .filter(room=>room!==excludeRoom&&room.kind!=="observation")
      .flatMap(room=>room.contacts??[]));
  }
  setRoomKind(room,kind){
    if(kind===(room.kind??"heating"))return;
    if(this.live){
      this.error="Beende zuerst die aktive Steuerung, um den Raumtyp zu ändern.";
      this.render();
      return;
    }
    if(kind==="observation"){
      if(this.config.rules.some(rule=>rule.targets.includes(room.id))){
        this.error="Entferne den Raum zuerst als Ziel aus den Fensterregeln.";
        this.render();
        return;
      }
      const remainingContacts=this.ruleContacts(room);
      if(this.config.rules.some(rule=>rule.sources.some(id=>!remainingContacts.has(id)))){
        this.error="Entferne zuerst die ausschließlich diesem Raum zugewiesenen Kontakte aus den Fensterregeln.";
        this.render();
        return;
      }
      if((room.thermostats.length||room.persons?.length||room.slots?.length||room.away_slots?.length||room.hold)&&
        !confirm("Beim Wechsel zum Beobachtungsraum werden Heizkörperzuordnungen, Personen, Heizzeiten und Heizvorgaben entfernt. Individuelle Einstellungen gelöschter Home-Assistant-Entitäten können verloren gehen.")){
        this.render();
        return;
      }
    }
    this.edit(()=>{
      if(kind==="observation"){
        room.thermostats=[];
        for(const key of ["persons","fallback","pause_temperature","slots","away_slots","hold"])delete room[key];
        if(this.editor?.id===room.id)this.editor=null;
      }else{
        Object.assign(room,{fallback:18,pause_temperature:5,persons:[],slots:[],away_slots:[]});
      }
      room.kind=kind;
      this.error="";
    });
  }
  renderRoom(room){
    const observation=room.kind==="observation",card=this.card(room.name);
    card.append(
      this.field("Raumname",room.name,name=>{room.name=name;card.firstElementChild.textContent=name;}),
      this.selectField("Raumtyp",[{id:"heating",name:"Heizraum"},{id:"observation",name:"Beobachtungsraum"}],
        room.kind??"heating",kind=>this.setRoomKind(room,kind)),
      this.sensorField("Temperaturfühler",room,"sensor","temperature",observation?"Kein Temperaturfühler":"Interne Thermostatmessung"),
      this.sensorField("Luftfeuchtefühler",room,"humidity_sensor","humidity"),
      this.sensorField("Absolutfeuchtefühler",room,"absolute_sensor","absolute"),
    );
    const contacts=room.contacts??[];
    card.append(this.checks("Fensterkontakte",this.choices("binary_sensor",contacts),contacts,ids=>room.contacts=ids));
    const floors=this.config.floors??[],circuits=this.config.circuits??[];
    if(floors.length||room.floor_id){
      card.append(this.selectField("Etage",[{id:"",name:"Keine Etage"},...floors],room.floor_id??"",
        id=>this.edit(()=>this.setOptionalField(room,"floor_id",id))));
    }
    if(circuits.length||room.circuit_ids?.length){
      const choices=circuits.map(({id,name,plant_id})=>{
        const plant=this.config.plants?.find(item=>item.id===plant_id);
        return {id,name:plant?name+" ("+plant.name+")":name};
      });
      card.append(this.checks("Heizkreise",choices,room.circuit_ids??[],ids=>this.setOptionalField(room,"circuit_ids",ids.length?ids:null)));
    }
    if(!observation){
      const persons=room.persons??[];
      card.append(
        this.checks("Heizkörper",this.choices("climate",room.thermostats),room.thermostats,ids=>room.thermostats=ids),
        this.checks("Personen",this.choices("person",persons),persons,ids=>room.persons=ids),
        this.field("Ersatztemperatur außerhalb der Heizzeiten (°C)",room.fallback,v=>room.fallback=v,"number"),
        this.checks("Heizpause",[{id:"off",name:"Thermostat ausschalten statt absenken"}],
          room.pause_temperature===null?["off"]:[],values=>room.pause_temperature=values.length?null:5),
      );
      if(room.pause_temperature!==null){
        card.append(this.field("Absenktemperatur (°C)",room.pause_temperature,v=>room.pause_temperature=v,"number"));
      }
      card.append(this.scheduleCopy(room,["slots","away_slots"]));
    }
    card.append(this.ventilationSetup(room));
    card.append(this.button("Raum entfernen",()=>{
      if(!confirm("Raum und zugehörige Regelverweise entfernen?"))return;
      this.edit(()=>{
        this.config.rooms=this.config.rooms.filter(current=>current!==room);
        const remainingContacts=this.ruleContacts();
        this.config.rules=this.config.rules.map(rule=>({
          ...rule,
          targets:rule.targets.filter(id=>id!==room.id),
          sources:rule.sources.filter(id=>remainingContacts.has(id)),
        })).filter(rule=>rule.targets.length&&rule.sources.length);
      });
    }));
    return card;
  }
  renderTopologySetup(main){
    const plants=this.config.plants??[];
    const plantSelectors=[];
    const groups=[
      {key:"floors",title:"Etagen",label:"Etage",prefix:"etage",defaults:{},
        isUsed:id=>this.config.rooms.some(room=>room.floor_id===id),
        blocked:"Entferne zuerst die Etage aus den zugeordneten Räumen."},
      {key:"plants",title:"Anlagen",label:"Anlage",prefix:"anlage",defaults:{kind:"oil",read_enabled:false},
        isUsed:id=>this.config.circuits?.some(circuit=>circuit.plant_id===id),
        blocked:"Entferne oder ändere zuerst die Heizkreise dieser Anlage."},
      {key:"circuits",title:"Heizkreise",label:"Heizkreis",prefix:"kreis",defaults:{plant_id:plants[0]?.id},
        isUsed:id=>this.config.rooms.some(room=>room.circuit_ids?.includes(id)),
        blocked:"Entferne den Heizkreis zuerst aus den zugeordneten Räumen."},
    ];
    for(const {key,title,label,prefix,defaults,isUsed,blocked} of groups){
      const card=this.card(title);
      for(const row of this.config[key]??[]){
        const fields=this.el("fieldset");
        const legend=this.el("legend",row.name);
        fields.append(legend,this.field("Name",row.name,name=>{
          row.name=name;
          legend.textContent=name;
          if(key==="plants"){
            for(const select of plantSelectors){
              for(const option of select.options)if(option.value===row.id)option.textContent=name;
            }
          }
        }));
        if(key==="plants"){
          fields.append(
            this.selectField("Anlagentyp",[{id:"oil",name:"Ölheizung"},{id:"heat_pump",name:"Wärmepumpe"}],
              row.kind,kind=>{
                const remove=kind==="oil"?"mode_sensor":"burner_sensor";
                if(row[remove]&&!confirm("Beim Wechsel wird die typspezifische Statusquelle entfernt. Fortfahren?")){
                  this.render();
                  return;
                }
                this.edit(()=>{delete row[remove];row.kind=kind;});
              }),
            this.checks("Lesefreigabe",[{id:"read",name:"Anlage und Heizkreise in der Vorschau lesen"}],
              row.read_enabled?["read"]:[],values=>row.read_enabled=values.length>0),
            row.kind==="oil"?this.sensorField("Brenner aktiv",row,"burner_sensor","status"):
              this.sensorField("Betriebsart",row,"mode_sensor","mode"),
            this.sensorField("Störung aktiv",row,"fault_sensor","status"),
            this.sensorField("Speicherfühler",row,"storage_sensor","temperature"),
          );
        }
        if(key==="circuits"){
          const plant=this.selectField("Anlage",plants,row.plant_id,id=>this.edit(()=>row.plant_id=id));
          plantSelectors.push(plant.firstElementChild);
          fields.append(plant);
        }
        if(key!=="floors")fields.append(
          this.sensorField("Vorlauffühler",row,"flow_sensor","temperature"),
          this.sensorField("Rücklauffühler",row,"return_sensor","temperature"),
        );
        fields.append(this.button("Entfernen",()=>{
          if(isUsed(row.id)){
            this.error=blocked;
            this.render();
            return;
          }
          this.edit(()=>{
            this.config[key]=this.config[key].filter(item=>item!==row);
            this.error="";
          });
        }));
        card.append(fields);
      }
      const add=this.button("+ "+label+" hinzufügen",()=>this.edit(()=>{
        (this.config[key]??=[]).push({id:this.id(prefix),name:label,...defaults});
      }));
      if(key==="circuits"&&!plants.length){
        add.disabled=true;
        card.append(this.el("p","Lege zuerst eine Anlage an."));
      }
      card.append(add);
      main.append(card);
    }
  }
  // Bind each reading once so fresh plant data preserves focus and scroll position.
  bindReading(parent,id,field,label){
    if(!id)return;
    const button=this.button("",()=>this.dispatchEvent(new CustomEvent("hass-more-info",{
      bubbles:true,composed:true,detail:{entityId:id},
    })));
    button.className="reading";
    const update=()=>{
      const sample=this.topology?.sources?.[id];
      const value=sample?.value;
      let text="Nicht verfügbar";
      if(sample?.status==="stale")text="Veraltet";
      else if(value!=null){
        if(field==="fault_sensor")text=value==="on"?"Störung":"Keine Störung";
        else if(field==="burner_sensor")text=value==="on"?"Ein":"Aus";
        else text=typeof value==="number"?value.toLocaleString("de-DE")+" "+sample.unit:value;
      }
      const time=Date.parse(sample?.reported_at);
      const stamp=Number.isFinite(time)?" · "+new Date(time).toLocaleString("de-DE"):"";
      const line=label+" · "+text+stamp;
      if(button.textContent!==line)button.textContent=line;
      button.className="reading"+(field==="fault_sensor"&&value==="on"?" fault":"");
    };
    this.readingUpdates.push(update);
    update();
    parent.append(button);
  }
  renderPlants(main){
    for(const plant of this.config.plants??[]){
      const card=this.card(plant.name);
      const kind=plant.kind==="oil"?"Ölkessel":"Wärmepumpe";
      card.append(this.el("small",kind+" · "+(plant.read_enabled?"Nur lesen":"Lesen deaktiviert")));
      const branch=(item,fields)=>{
        const box=this.el("div",undefined,"plant-branch");
        if(item!==plant)box.append(this.el("strong",item.name));
        if(plant.read_enabled){
          for(const [key,label] of fields)this.bindReading(box,item[key],key,label);
          if(item===plant&&!fields.some(([key])=>item[key]))box.append(this.el("small","Keine Anlagenquelle eingerichtet"));
        }
        card.append(box);
        return box;
      };
      const pipes=[["flow_sensor","Vorlauf"],["return_sensor","Rücklauf"]];
      branch(plant,[["burner_sensor","Brenner"],["mode_sensor","Betriebsart"],["fault_sensor","Störungssignal"],
        ...pipes,["storage_sensor","Speicher"]]);
      const circuits=(this.config.circuits??[]).filter(c=>c.plant_id===plant.id);
      if(!circuits.length)card.append(this.el("p","Keine Heizkreise zugeordnet"));
      for(const circuit of circuits){
        const rooms=this.config.rooms.filter(r=>r.circuit_ids?.includes(circuit.id));
        branch(circuit,pipes).append(this.el("small",rooms.map(r=>r.name).join(", ")||"Keine Räume"));
      }
      main.append(card);
    }
  }
  renderTopologyPreview(main){
    this.readingUpdates=[];
    this.renderPlants(main);
    const {floors={},circuits={}}=this.topology??{};
    const groups=[["Etagen",floors,this.config.floors],["Heizkreise",circuits,this.config.circuits]];
    const card=this.card("Zuordnungen und Quellen");
    for(const [label,memberships,items] of groups){
      const entries=Object.entries(memberships);
      if(!entries.length)continue;
      const list=this.el("ul");
      for(const [id,roomIds] of entries){
        const item=items?.find(candidate=>candidate.id===id);
        const plant=this.config.plants?.find(candidate=>candidate.id===item?.plant_id);
        const names=roomIds.map(roomId=>this.config.rooms.find(room=>room.id===roomId)?.name??roomId);
        const name=(item?.name??id)+(plant?" ("+plant.name+")":"");
        list.append(this.el("li",name+" · "+(names.join(", ")||"Keine Räume")));
      }
      card.append(this.el("h3",label),list);
    }
    if(!this.moisture){
      for(const room of this.config.rooms){
        if(room.humidity_sensor)this.bindReading(card,room.humidity_sensor,"humidity_sensor",room.name+" · Luftfeuchte");
      }
    }
    if(card.children.length>1)main.append(card);
  }
  renderMoisture(main){
    if(!this.moisture)return;
    const rooms=this.config.rooms.filter(room=>room.humidity_sensor||room.absolute_sensor||room.ventilation?.enabled);
    if(!this.config.outdoor&&!rooms.length)return;
    const card=this.card("Raumklima und Lüftung");
    const format=value=>value.toLocaleString("de-DE",{maximumFractionDigits:2});
    const bind=(parent,tag,text,cls)=>{
      const line=this.el(tag,"",cls);
      const update=()=>{
        const next=text();
        if(line.textContent!==next)line.textContent=next;
        line.hidden=!next;
      };
      this.readingUpdates.push(update);
      update();
      parent.append(line);
    };
    const readings=(name,getSample)=>{
      const group=this.el("div");
      group.append(this.el("h3",name));
      for(const [key,label] of [["temperature","Temperatur"],["relative","Relative Luftfeuchte"],["absolute","Absolute Luftfeuchte"]]){
        bind(group,"p",()=>{
          const metric=getSample()?.[key];
          const value=Number.isFinite(metric?.value)?format(metric.value)+" "+metric.unit:"Nicht verfügbar";
          const method={direct:"Gemessen",calculated:"Berechnet"}[metric?.method];
          const sources=metric?.sources?.map(id=>this.devices.find(device=>device.entity_id===id)?.name??id).join(", ");
          const age=Number.isFinite(metric?.age)
            ?(metric.age<60?Math.floor(metric.age)+" Sek.":Math.floor(metric.age/60)+" Min.")
            :"Alter unbekannt";
          return [label+" · "+value,method,sources,age].filter(Boolean).join(" · ");
        });
      }
      card.append(group);
      return group;
    };
    if(this.config.outdoor)readings("Außen",()=>this.moisture?.outdoor);
    for(const room of rooms){
      const sample=()=>this.moisture?.rooms?.[room.id];
      const group=readings(room.name,sample);
      bind(group,"p",()=>{
        const reported=sample()?.ventilation?.delta;
        const indoor=sample()?.absolute?.value,outdoor=this.moisture?.outdoor?.absolute?.value;
        const delta=Number.isFinite(reported)?reported:
          (Number.isFinite(indoor)&&Number.isFinite(outdoor)?indoor-outdoor:null);
        if(delta===null)return "Trocknungspotenzial · Nicht verfügbar";
        const direction=delta>0?" · Außenluft ist trockener":delta<0?" · Außenluft ist feuchter":" · Gleiche absolute Feuchte";
        return "Trocknungspotenzial · "+format(delta)+" g/m³"+direction;
      });
      if(room.ventilation?.enabled){
        bind(group,"p",()=>{
          const ventilation=sample()?.ventilation;
          const action={open:"Öffnen empfohlen",airing:"Lüftung läuft",close:"Schließen empfohlen",none:"Keine Empfehlung"}[ventilation?.action];
          return [action??"Keine Empfehlung",ventilation?.reason].filter(Boolean).join(" · ");
        },"status");
        bind(group,"p",()=>sample()?.ventilation?.warning??"","notice");
      }
    }
    main.append(card);
  }
  async hold(room,kind,value,minutes,override){if(room.kind==="observation")return;if(this.dirty){this.error="Bitte zuerst Änderungen speichern.";this.render();return;}this.busy=true;this.render();try{this.config=await this.call("hold/set",{room_id:room.id,kind,...(kind==="auto"?{}:{temperature:value,minutes,override})});this.applyPreview(await this.call("preview"));this.error="";this.notice=kind==="auto"?this.live?"Automatik wieder aktiv.":"Automatik wieder aktiv (Testbetrieb).":this.live?"Wunschtemperatur gespeichert.":"Wunschtemperatur gespeichert – nur Testbetrieb, Heizkörper unverändert.";this.editor=null;}catch(e){this.error=e.message||String(e);}finally{this.busy=false;this.render();}}
  render(){const root=this.shadowRoot;root.replaceChildren();const style=this.el("style");style.textContent=`
    :host{display:block;color:var(--primary-text-color);font-family:inherit;background:var(--primary-background-color);min-height:100%}main{max-width:760px;margin:auto;padding:16px 16px 80px}h1{font-size:26px;margin:12px 0}h2{font-size:19px;margin:0 0 14px}nav,.actions{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}button,input,select{font:inherit;color:inherit}button{background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:12px;padding:12px 16px;min-height:44px;cursor:pointer}button.active{background:var(--primary-color);color:var(--text-primary-color,#fff)}button:disabled{opacity:.5}section{background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:16px;padding:16px;margin:12px 0}label{display:flex;flex-direction:column;gap:6px;margin:10px 0}input,select{box-sizing:border-box;background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:8px;padding:10px;min-height:44px;width:100%}fieldset{border:1px solid var(--divider-color);border-radius:10px;margin:12px 0;padding:10px}label.check{flex-direction:row;align-items:center;min-height:40px;margin:2px 0}input[type=checkbox]{width:22px;min-height:22px;flex-shrink:0}small{color:var(--secondary-text-color)}.notice{padding:12px;border-left:4px solid var(--warning-color,#e4a11b);background:var(--secondary-background-color)}.temp{font-size:32px;font-weight:600}.slot{border-top:1px solid var(--divider-color);margin:12px 0;padding-top:8px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px}
    .plant-branch{display:grid;gap:6px;border-inline-start:3px solid var(--primary-color);padding:4px 12px;margin:12px 0}
    .plant-branch+.plant-branch{margin-inline-start:20px;border-color:var(--divider-color)}
    .reading{text-align:left;font-variant-numeric:tabular-nums;font-size:14px}
    .reading.fault{color:var(--error-color,#b3261e);font-weight:bold}
    *{box-sizing:border-box}main{overflow-wrap:anywhere}nav{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}nav button{padding:10px 4px;font-size:14px}.readings{display:grid;grid-template-columns:1fr 1fr;gap:12px}.temp{font-size:clamp(23px,6vw,32px);white-space:nowrap}.room-actions{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:12px 0}.room-actions button{padding:10px 5px}.editor{border-top:1px solid var(--divider-color);padding-top:12px;margin-top:12px}.stepper{display:flex;align-items:center;justify-content:space-between;gap:8px}.stepper button{font-size:28px;min-width:54px}.stepper strong{font-size:30px;font-variant-numeric:tabular-nums}.success{padding:12px;border-left:4px solid var(--success-color,#399568);background:var(--secondary-background-color)}.status{font-weight:600;margin:8px 0}details{margin-top:12px;color:var(--secondary-text-color)}[hidden]{display:none!important}@media(max-width:420px){main{padding:10px 10px 80px}section{padding:12px}nav button{font-size:12px}input,select{font-size:16px}}
    .timeline-row{display:grid;grid-template-columns:42px minmax(0,1fr);gap:6px;align-items:center;margin:5px 0}.timeline-row>button{padding:4px;min-height:44px}.timeline-track{height:44px;position:relative;background:var(--secondary-background-color);border-radius:8px;overflow:hidden}.timeline-block{position:absolute;top:0;height:100%;min-height:0;border:1px solid var(--card-background-color);border-radius:4px;padding:0;color:white;font-size:12px;overflow:hidden;white-space:nowrap}.timeline-axis{display:flex;justify-content:space-between;margin-left:48px;font-size:11px;color:var(--secondary-text-color)}.timeline-legend{display:flex;gap:8px;flex-wrap:wrap;font-size:12px;margin-top:12px}.timeline-legend span{padding-left:4px}.phase{display:block;width:100%;text-align:left;margin:6px 0}.day-chips{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px}.day-chips button{padding:4px;font-size:12px}.positive{background:#24794b;color:white;border-color:#24794b}.danger{color:var(--error-color,#c94b4b)}.danger-text{color:var(--error-color,#c94b4b)}.ok-text{color:var(--success-color,#399568)}input[type=range]{accent-color:var(--primary-color);padding:0}
  `;root.append(style);const main=this.el("main");main.inert=this.busy;root.append(main);main.append(this.el("h1","Klima Manager"),this.el("small","Version "+new URL(import.meta.url).pathname.split("/").at(-2).slice(1)),this.el("p",this.live?"Aktive Heizungssteuerung":"Testbetrieb – keine Heizkörper werden gesteuert.","notice"));
  if(this.controlError && this.controlError!==this.error){
    const warning=this.el("p","Steuerung prüfen: "+this.controlError,"notice");
    warning.setAttribute("role","alert");
    main.append(warning);
  }
  if(this.error)main.append(this.el("p",this.error,"notice"));if(this.notice){const n=this.el("p",this.notice,"success");n.setAttribute("role","status");main.append(n);}
  if(!this.config){main.append(this.button(this.busy?"Lädt …":"Erneut laden",()=>this.load()));return;}
  const nav=this.el("nav");for(const [id,name] of [["overview","Übersicht"],["rooms","Räume"],["topology","Zuordnungen"],["schedule","Heizzeiten"],["rules","Fensterregeln"],["vacation","Urlaub"],["history","Verlauf"],["analysis","Analyse & Export"]]){const b=this.button(name,()=>{this.tab=id;this.render();if(id==="rooms"||id==="topology")this.refreshDevices();});if(this.tab===id)b.className="active";nav.append(b);}main.append(nav);
  const actions=this.el("div",undefined,"actions");const save=this.button(this.busy?"Speichert …":"Änderungen speichern",()=>this.save());this.saveButton=save;save.disabled=this.busy||!this.dirty;actions.append(save,this.button("Neu laden",()=>{if(!this.dirty||confirm("Ungespeicherte Änderungen verwerfen?"))this.load();}));if(this.tab!=="overview"||this.dirty)main.append(actions);else main.append(this.button("Aktualisieren",()=>this.load()),this.el("small",this.liveError?"Verbindung unterbrochen · Messwerte möglicherweise veraltet":this.lastRefresh?"Live · "+this.lastRefresh.toLocaleTimeString("de-DE"):"Live-Aktualisierung aktiv","live-stamp"));
  this.dirtyHint=this.el("small","Ungespeicherte Änderungen. Speichere oder lade neu, um die Vorschau zu sehen.");
  this.dirtyHint.hidden=!this.dirty;
  main.append(this.dirtyHint);
  if(this.tab==="rooms"||this.tab==="topology"){
    this.deviceUpdate=this.button(this.deviceError||"Aktualisierte Geräteliste anzeigen",
      ()=>this.deviceError?this.refreshDevices():this.render());
    this.deviceUpdate.hidden=!this.deviceError;
    main.append(this.deviceUpdate);
  }
  if(this.previewMissing)main.append(this.el("p","Konfiguration gespeichert. Vorschau nicht verfügbar. Öffne die Übersicht für einen erneuten Abruf.","notice"));
  if(this.tab==="overview"){
    const toggle=this.button(this.live?"Steuerung beenden":"Steuerung aktivieren",()=>this.toggleControl());
    toggle.disabled=this.busy||this.dirty||(!this.live&&(this.previewMissing||!this.config.rooms.some(room=>room.kind!=="observation")));
    main.append(toggle);
    if(this.dirty||this.previewMissing)return;
    this.renderTopologyPreview(main);
    this.renderMoisture(main);
    for(const a of this.alerts||[])main.append(this.el("p","Fenster seit mindestens 30 Minuten geöffnet: "+(this.devices.find(d=>d.entity_id===a.entity_id)?.name||a.entity_id),"notice"));
    if(!this.config.rooms.length)main.append(this.el("p","Noch keine Räume eingerichtet. Öffne den Bereich Räume."));
    this.roomCards=new Map();
    for(const room of this.config.rooms){
      const card=this.overviewRoom(room);
      this.roomCards.set(room,card);
      main.append(card);
    }
    return;
  }
  this.renderSettings(main);
  }
  overviewRoom(r){
      const c=this.card(r.name),p=this.results[r.id],fmt=v=>Number.isFinite(v)?v.toLocaleString("de-DE",{minimumFractionDigits:1,maximumFractionDigits:1})+" °C":"–";
      if(r.kind==="observation"||p?.mode==="observation"){
        c.append(this.el("p","Beobachtungsraum","status"),this.el("small","Isttemperatur"),this.el("div",fmt(p?.actual_temperature),"temp"));
        if(p?.warnings?.includes("external_sensor_stale"))c.append(this.el("p","Messwert des Raumfühlers ist veraltet.","notice"));
        else if(p?.warnings?.includes("external_sensor_unavailable"))c.append(this.el("p","Kein gültiger Messwert vom Raumfühler.","notice"));
        return c;
      }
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
      }c.append(details);}
      return c;
  }
  renderSettings(main){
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
  if(this.tab==="history"){main.append(this.el("p","Testverlauf: Messwerte werden alle fünf Minuten sowie bei Vorschauabfragen gesammelt und beim Neustart gelöscht."));for(const r of this.config.rooms){const c=this.card(r.name);c.append(this.button("Verlauf laden",async()=>{try{const data=await this.call("history",{room_id:r.id});const old=c.querySelector(".chart");if(old)old.remove();const wrap=this.el("div",undefined,"chart");if(!data.length){wrap.append(this.el("p","Noch keine Daten."));c.append(wrap);return;}const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg"),observation=r.kind==="observation";svg.setAttribute("viewBox","0 0 320 150");svg.setAttribute("width","100%");svg.setAttribute("role","img");svg.setAttribute("aria-label",observation?"Verlauf der Isttemperatur":"Verlauf von Ist- und Solltemperatur");const vals=data.flatMap(p=>observation?[p.actual]:[p.actual,p.target]).filter(Number.isFinite);const min=Math.min(5,...vals),max=Math.max(30,...vals);const first=Date.parse(data[0].time),last=Date.parse(data.at(-1).time);const x=p=>20+280*(Date.parse(p.time)-first)/Math.max(1,last-first),y=v=>130-110*(v-min)/(max-min);for(const [key,color] of (observation?[["actual","#3b82c4"]]:[["actual","#3b82c4"],["target","#e18b37"]])){let prev=null;for(const p of data){if(!Number.isFinite(p[key])){prev=null;continue;}const dot=document.createElementNS(ns,"circle");dot.setAttribute("cx",x(p));dot.setAttribute("cy",y(p[key]));dot.setAttribute("r",2);dot.setAttribute("fill",color);svg.append(dot);if(prev){const line=document.createElementNS(ns,"line");for(const [k,v] of Object.entries({x1:x(prev),y1:y(prev[key]),x2:x(p),y2:y(p[key]),stroke:color,"stroke-width":2}))line.setAttribute(k,v);svg.append(line);}prev=p;}}wrap.append(svg,this.el("p",observation?"Blau: Isttemperatur":"Blau: Isttemperatur · Orange: Solltemperatur"),this.el("small",data.length+" Messpunkte"));c.append(wrap);}catch(e){this.error=e.message||String(e);this.render();}}));main.append(c);}return;}
  if(this.tab==="vacation"){const c=this.card("Urlaub für das gesamte Haus");const v=this.config.vacation;if(!v){c.append(this.button("Urlaub planen",()=>this.edit(()=>{const d=new Date();const day=d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0");this.config.vacation={start:day,end:day,temperature:16};})));}else{c.append(this.field("Startdatum",v.start,x=>v.start=x,"date"),this.field("Enddatum (einschließlich)",v.end,x=>v.end=x,"date"),this.field("Temperatur (°C)",v.temperature,x=>v.temperature=x,"number"),this.button("Urlaub entfernen",()=>this.edit(()=>delete this.config.vacation)));}main.append(c);return;}
  if(this.tab==="rooms"){const tools=this.el("div",undefined,"actions");tools.append(this.button("Geräte und Sensoren aktualisieren",()=>this.refreshDevices()));tools.append(this.button("Konfiguration exportieren",()=>{const blob=new Blob([JSON.stringify(this.config,null,2)],{type:"application/json"});const url=URL.createObjectURL(blob);const a=this.el("a");a.href=url;a.download="klima-manager-config.json";a.click();URL.revokeObjectURL(url);}),this.button("Konfiguration importieren",()=>{const input=this.el("input");input.type="file";input.accept=".json,application/json";input.onchange=async()=>{try{const file=input.files[0];if(!file)return;if(file.size>1000000)throw Error("Datei zu groß");const c=JSON.parse(await file.text());if(!Array.isArray(c.rooms)||!Array.isArray(c.rules))throw Error("Ungültige Konfiguration");if(!confirm("Lokalen Entwurf durch importierte Konfiguration ersetzen? Änderungen werden erst beim Speichern übernommen."))return;this.edit(()=>this.config=c);}catch(e){this.error=e.message||String(e);this.render();}};input.click();}));main.append(tools);
    const add=this.el("div",undefined,"actions");
    add.append(this.button("+ Raum hinzufügen",()=>this.edit(()=>this.config.rooms.push({
      id:this.id(),name:"Neuer Raum",kind:"heating",thermostats:[],contacts:[],sensor:null,
      persons:[],fallback:18,pause_temperature:5,slots:[],away_slots:[],
    }))),this.button("+ Beobachtungsraum hinzufügen",()=>this.edit(()=>this.config.rooms.push({
      id:this.id(),name:"Neuer Beobachtungsraum",kind:"observation",thermostats:[],contacts:[],
    }))));
    main.append(add);
    for(const room of this.config.rooms)main.append(this.renderRoom(room));
    return;
  }
  if(this.tab==="topology"){this.renderOutdoorSetup(main);this.renderTopologySetup(main);return;}
  if(this.tab==="schedule"){this.renderSchedule(main);return;}
  if(this.tab==="rules"){main.append(this.el("p","Sobald eines der ausgewählten Fenster offen ist, pausieren die ausgewählten Räume. Erst wenn alle relevanten Fenster geschlossen sind, wird der aktuelle Zeitplan wieder freigegeben."));main.append(this.button("+ Fensterregel",()=>this.edit(()=>this.config.rules.push({id:this.id(),sources:[],targets:[]}))));const sources=[...this.ruleContacts()].map(id=>({id,name:this.devices.find(d=>d.entity_id===id)?.name||id}));for(const r of this.config.rules){const c=this.card("Fensterregel");c.append(this.checks("Überwachte Fenster (nicht ausgewählte werden ignoriert)",sources,r.sources,v=>r.sources=v),this.checks("Betroffene Räume",this.config.rooms.filter(x=>x.kind!=="observation"),r.targets,v=>r.targets=v),this.button("Regel entfernen",()=>this.edit(()=>this.config.rules=this.config.rules.filter(x=>x!==r))));main.append(c);}}
  }
}
if(!customElements.get("klima-manager-panel"))customElements.define("klima-manager-panel",HeatingManagerPanel);
