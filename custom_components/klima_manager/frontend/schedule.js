// Weekly schedule editor. Edits stay local until the panel saves the configuration.
export function scheduleCopy(panel, target, keys) {
  const box=panel.el("div",undefined,"room-actions");
  const sources=panel.config.rooms.filter(r=>r.kind!=="observation" && r.id!==target.id && keys.some(k=>r[k]?.length));
  if(!sources.length)return box;
  const label=panel.el("label",keys.length===2?"Wochenpläne übernehmen von":"Aktiven Wochenplan übernehmen von");
  const select=panel.el("select");
  for(const source of sources){
    const option=panel.el("option",source.name);option.value=source.id;select.append(option);
  }
  label.append(select);
  box.append(label,panel.button("Kopieren",()=>{
    const source=sources.find(r=>r.id===select.value);
    if(!source)return;
    const names=keys.map(k=>k==="slots"?"Normal":"Abwesend").join(" und ");
    if(keys.some(k=>target[k]?.length) &&
      !confirm("Pläne für "+target.name+" ersetzen ("+names+")? Leere Quellpläne löschen vorhandene Zeiten."))return;
    panel.edit(()=>{
      for(const key of keys)target[key]=structuredClone(source[key]||[]);
      panel.selectedSlot=null;
      panel.notice="Heizzeiten von "+source.name+" nach "+target.name+" kopiert. Bitte prüfen und speichern.";
    });
  }));
  return box;
}

export function renderSchedule(panel, main) {
  const fmt=m=>String(Math.floor(m/60)).padStart(2,"0")+":"+String(m%60).padStart(2,"0");
  const names=["Mo","Di","Mi","Do","Fr","Sa","So"];
  const color=t=>t>=21?"#b65b42":t>=19?"#a67732":"#397b9c";
  const rooms=panel.config.rooms.filter(room=>room.kind!=="observation");
  if(!rooms.length){main.append(panel.el("p","Bitte zuerst einen Heizraum einrichten."));return;}
  const r=rooms.find(x=>x.id===panel.scheduleRoom)||rooms[0];panel.scheduleRoom=r.id;
  const label=panel.el("label","Raum"),roomSelect=panel.el("select");
  for(const room of rooms){const o=panel.el("option",room.name);o.value=room.id;roomSelect.append(o);}roomSelect.value=r.id;roomSelect.onchange=()=>{panel.scheduleRoom=roomSelect.value;panel.scheduleKey="slots";panel.selectedSlot=null;panel.render();};label.append(roomSelect);main.append(label);
  const key=panel.scheduleKey==="away_slots"?"away_slots":"slots";r[key]??=[];
  const daySlots = weekday => r[key]
    .filter(slot => slot.weekdays.includes(weekday))
    .sort((a, b) => a.start - b.start);
  const modes=panel.el("div",undefined,"room-actions");for(const [k,n] of [["slots","Normal"],["away_slots","Abwesend"]]){const btn=panel.button(n,()=>{panel.scheduleKey=k;panel.selectedSlot=null;panel.render();});if(k===key)btn.className="active";modes.append(btn);}main.append(modes);
  main.append(panel.scheduleCopy(r,[key]));
  const c=panel.card("Wochenübersicht");
  const day=panel.scheduleDay??0;
  const selectSlot=slot=>{panel.selectedSlot=slot;panel.render();};
  const axis=panel.el("div",undefined,"timeline-axis");for(const t of ["00","06","12","18","24"])axis.append(panel.el("span",t));c.append(axis);
  for(let d=0;d<7;d++){
    const row=panel.el("div",undefined,"timeline-row"),dayBtn=panel.button(names[d],()=>{panel.scheduleDay=d;panel.selectedSlot=null;panel.render();});if(d===day)dayBtn.className="active";row.append(dayBtn);
    const track=panel.el("div",undefined,"timeline-track");track.setAttribute("aria-label",names[d]+" Heizzeiten");
    for(const slot of daySlots(d)){
      const block=panel.button(slot.end-slot.start>=180?String(slot.temperature).replace(".",","):"",()=>{panel.scheduleDay=d;selectSlot(slot);});
      block.className="timeline-block";block.style.left=(100*slot.start/1440)+"%";block.style.width=(100*(slot.end-slot.start)/1440)+"%";block.style.background=color(slot.temperature);block.title=fmt(slot.start)+"–"+fmt(slot.end)+" · "+slot.temperature+" °C";block.setAttribute("aria-label",names[d]+" "+block.title);track.append(block);
    }row.append(track);c.append(row);
  }
  const legend=panel.el("div",undefined,"timeline-legend");for(const [n,col] of [["Absenkung","#397b9c"],["Normal","#a67732"],["Komfort","#b65b42"]]){const item=panel.el("span",n);item.style.borderLeft="10px solid "+col;legend.append(item);}c.append(legend);main.append(c);
  const daily=panel.card(names[day]+" · Heizphasen");
  for(const slot of daySlots(day)){
    const btn=panel.button(fmt(slot.start)+" – "+fmt(slot.end)+"     "+String(slot.temperature).replace(".",",")+" °C",()=>selectSlot(slot));btn.className="phase";btn.style.borderLeft="5px solid "+color(slot.temperature);daily.append(btn);
  }
  daily.append(panel.button("+ Heizphase hinzufügen", () => {
    let start = 0;
    let end = 1440;
    for (const slot of daySlots(day)) {
      if (slot.start > start) {
        end = slot.start;
        break;
      }
      start = Math.max(start, slot.end);
    }
    if (start >= end) {
      panel.error = "Dieser Tag ist vollständig belegt. Bearbeite oder teile zuerst eine Heizphase.";
      panel.render();
      return;
    }
    panel.edit(() => {
      const slot = {weekdays: [day], start, end: Math.min(start + 120, end), temperature: r.fallback};
      r[key].push(slot);
      panel.selectedSlot = slot;
    });
  }));
  main.append(daily);
  const slot=panel.selectedSlot;if(!r[key].includes(slot))return;
  const ed=panel.card("Heizphase bearbeiten");ed.append(panel.el("p","Änderungen gelten für die ausgewählten Wochentage."));
  const weekdays=panel.el("div",undefined,"day-chips");for(let d=0;d<7;d++){const btn=panel.button(names[d],()=>panel.edit(()=>{slot.weekdays=slot.weekdays.includes(d)?slot.weekdays.filter(x=>x!==d):[...slot.weekdays,d].sort();}));if(slot.weekdays.includes(d))btn.className="active";weekdays.append(btn);}ed.append(weekdays);
  for(const [k,n] of [["start","Beginn"],["end","Ende"]]){const l=panel.el("label",n+" · "+fmt(slot[k])),slider=panel.el("input");slider.type="range";slider.min=k==="start"?0:1;slider.max=k==="start"?1439:1440;slider.step=1;slider.value=slot[k];slider.oninput=()=>{l.firstChild.textContent=n+" · "+fmt(Number(slider.value));};slider.onchange=()=>panel.edit(()=>slot[k]=Number(slider.value));l.append(slider);const exact=panel.el("input");exact.type="text";exact.value=fmt(slot[k]);exact.setAttribute("aria-label",n+" Uhrzeit");exact.onchange=()=>{if(!/^([01][0-9]|2[0-3]):[0-5][0-9]$|^24:00$/.test(exact.value)){panel.error="Bitte Uhrzeit als HH:MM eingeben.";panel.render();return;}const [h,m]=exact.value.split(":").map(Number);panel.edit(()=>slot[k]=60*h+m);};l.append(exact);ed.append(l);}
  const step=panel.el("div",undefined,"stepper");step.append(panel.button("−",()=>panel.edit(()=>slot.temperature=Math.max(5,slot.temperature-.5))),panel.el("strong",String(slot.temperature).replace(".",",")+" °C"),panel.button("+",()=>panel.edit(()=>slot.temperature=Math.min(30,slot.temperature+.5))));ed.append(step);
  const actions=panel.el("div",undefined,"actions");const split=panel.button("Phase teilen",()=>{if(slot.end-slot.start<2)return;panel.edit(()=>{const midpoint=Math.floor((slot.start+slot.end)/2),next={...slot,weekdays:[...slot.weekdays],start:midpoint};slot.end=midpoint;r[key].push(next);panel.selectedSlot=next;});});const remove=panel.button("Entfernen",()=>{if(confirm("Diese Heizphase entfernen?"))panel.edit(()=>{r[key]=r[key].filter(x=>x!==slot);panel.selectedSlot=null;});});remove.className="danger";actions.append(split,remove,panel.button("Fertig",()=>{panel.selectedSlot=null;panel.render();}));ed.append(actions);main.append(ed);
}
