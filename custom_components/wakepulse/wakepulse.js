(() => {
  const pad = n => String(n).padStart(2,'0');
  const css = `
  dialog{background:#121c27;color:#f3f6fa;font:16px system-ui;width:min(438px,94vw);max-height:90dvh;padding:0;border:1px solid #354354;border-radius:26px;box-shadow:0 24px 80px #0007;color-scheme:dark}
  dialog::backdrop{background:#05101bc4}main{padding:22px}
  button,select,input{font:inherit;color:inherit;accent-color:#74e1c4}
  button,select{cursor:pointer;border:none;background:#223344;border-radius:14px;padding:12px}
  button:hover{background:#354a60}button:disabled{opacity:.5}
  .row{display:flex;align-items:center;gap:8px;margin:10px 0}
  .grow{flex:1;min-width:0;text-align:left;overflow-wrap:anywhere}
  h2{margin:0;font-size:23px;letter-spacing:-.6px}
  small{display:block;color:#afc2d6;font-size:13px;margin:4px 0}
  strong{font-size:32px;font-weight:550;font-variant-numeric:tabular-nums}
  .primary{background:#83e5c7;color:#10242a;font-weight:bold;width:100%}
  .primary:hover{background:#aaf3dc}
  .alarm{background:#1b2a39;border-radius:18px;padding:6px 12px 6px 5px}
  .alarm button,.flat{background:transparent}
  input[type=checkbox]{appearance:none;width:46px;height:26px;background:#506276;border-radius:20px;cursor:pointer;padding:4px;flex-shrink:0}
  input:checked{background:#72dfb7}
  input[type=checkbox]:before{display:block;content:'';background:white;width:18px;height:18px;border-radius:50%}
  input:checked:before{transform:translateX(20px);background:#102830}
  .clock{display:flex;align-items:center;justify-content:center;gap:14px;font-size:34px;background:linear-gradient(transparent 33.3%,#263d4d 33.3% 66.7%,transparent 66.7%);border-radius:16px}
  .wheel{width:93px;height:144px;overflow:auto;scrollbar-width:none;scroll-snap-type:y mandatory;overscroll-behavior:contain;mask-image:linear-gradient(transparent,black 35% 65%,transparent)}
  .wheel div{height:48px;line-height:48px;text-align:center;scroll-snap-align:center;font-variant-numeric:tabular-nums;cursor:pointer}
  .wheel:before,.wheel:after{content:'';display:block;height:48px}
  .row[hidden]{display:none}.day{flex:1;padding:10px 0;font-size:14px}.day[aria-pressed=true]{background:#86e5cd;color:#10242a}
  select,.wide{width:100%;margin:5px 0;white-space:normal;overflow-wrap:anywhere}
  output{color:#8cebc9;display:block;font-size:14px;overflow-wrap:anywhere}
  .danger{color:#ffaaa7;background:transparent}
  `;
  let active;
  async function open(hass) {
    if(active) return;
    const root=document.createElement('div');
    document.body.append(root);
    const shadow=root.attachShadow({mode:'open'});
    shadow.innerHTML='<style>'+css+'</style><dialog><main><div class="row"><h2 class="grow">WakePulse</h2><button id="close">✕</button></div><output role="status"></output><section></section></main></dialog>';
    const $=s=>shadow.querySelector(s), dialog=$('dialog'), body=$('section'), status=$('output');
    active=dialog;
    const da=(hass.language||'da').startsWith('da'), t=(a,b)=>da?a:b;
    const labels=t('Ma Ti On To Fr Lø Sø','Mo Tu We Th Fr Sa Su').split(' ');
    const fmt=new Intl.DateTimeFormat(da?'da-DK':'en-GB',{timeZone:hass.config.time_zone,weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
    const name=id=>hass.states[id]?.attributes.friendly_name||id;
    let state, busy=false;
    dialog.onclose=()=>{root.remove();active=null};
    $('#close').onclick=()=>dialog.close();
    $('#close').ariaLabel=t('Luk','Close');
    dialog.showModal();
    function el(parent,tag,text='',cls='',click){
      const node=document.createElement(tag);
      node.textContent=text;node.className=cls;
      if(click) node.onclick=click;
      parent.append(node);return node;
    }
    function toggle(parent,label,value,fn){
      const s=el(parent,'input');s.type='checkbox';s.checked=value;s.ariaLabel=label;
      s.onchange=()=>fn(s.checked);
    }
    async function run(fn){
      if(busy)return;
      busy=true;body.inert=true;status.textContent='…';
      try{await fn()}catch(err){
        status.textContent=t('Fejl. Kontrollér forbindelsen og åbn igen. ','Error. Check connection and reopen. ')+(err.message||err);
      }finally{busy=false;body.inert=false}
    }
    async function call(op,data={}){
      const res=await hass.callWS({type:'call_service',domain:'wakepulse',service:'alarms',return_response:true,service_data:{op,...data}});
      return res.response;
    }
    const next=a=>a.next?fmt.format(a.next*1000):t('Slået fra','Off');
    function list(message=''){
      body.replaceChildren();status.textContent=message;
      const rows=Object.entries(state.alarms).sort((a,b)=>(a[1].next||Infinity)-(b[1].next||Infinity));
      el(body,'small',rows[0]?.[1].next?t('Næste vækning · ','Next alarm · ')+next(rows[0][1]):t('Ingen aktive alarmer','No active alarms'));
      for(const [id,a] of rows){
        const row=el(body,'div','','row alarm');
        const b=el(row,'button','','grow',()=>edit(id));
        el(b,'strong',a.time);
        el(b,'small',(a.days.length===7?t('Dagligt','Daily'):a.days.length?a.days.map(d=>labels[d]).join(' '):t('Enkelt','Once'))+' · '+next(a)+' · '+name(a.speaker));
        el(b,'small',a.title||a.media);
        toggle(row,a.time,a.enabled,v=>save(id,{...a,enabled:v}));
      }
      el(body,'button',t('＋ Tilføj alarm','＋ Add alarm'),'primary',()=>edit());
    }
    function save(id,a){
      delete a.next;
      run(async()=>{
        const updated=await call('save',{...(id?{id}:{}),revision:state.revision,item:a});
        const key=id||Object.keys(updated.alarms).find(k=>!state.alarms[k]);
        state=updated;list(t('Gemt · ','Saved · ')+next(state.alarms[key]));
      });
    }
    function wheel(parent,n,v,title){
      const w=el(parent,'div','','wheel');w.tabIndex=0;w.ariaLabel=title;
      for(let i=0;i<n;i++) el(w,'div',pad(i),'',()=>w.scrollTop=i*48);
      w.scrollTop=v*48;
      return ()=>Math.min(n-1,Math.max(0,Math.round(w.scrollTop/48)));
    }
    function edit(id,draft){
      body.replaceChildren();status.textContent='';
      const players=Object.keys(hass.states).filter(k=>k.startsWith('media_player.'));
      const a=draft||structuredClone(state.alarms[id]||{time:'09:00',days:[],enabled:true,speaker:players[0]||'',volume:40,fade:false,media:'',title:'',kind:'music'});
      delete a.next;
      const top=el(body,'div','','row');
      el(top,'button',t('‹ Alarmer','‹ Alarms'),'flat grow',()=>list());
      el(top,'span',t('Aktiv','Active'));toggle(top,'Active',a.enabled,v=>a.enabled=v);
      const clock=el(body,'div','','clock');
      const hour=wheel(clock,24,+a.time.slice(0,2),t('Timer','Hours'));
      el(clock,'span',':');
      const minute=wheel(clock,60,+a.time.slice(3),t('Minutter','Minutes'));
      const read=()=>a.time=pad(hour())+':'+pad(minute());
      const modes=el(body,'div','','row');
      const once=el(modes,'button',t('Enkelt','Once'),'day',()=>change(false));
      const repeat=el(modes,'button',t('Gentagende','Recurring'),'day',()=>change(true));
      const days=el(body,'div','','row');
      let remembered=a.days.length?a.days:[0,1,2,3,4,5,6];
      function change(recurring){
        if(a.days.length)remembered=a.days;
        a.days=recurring?remembered:[];
        once.ariaPressed=String(!recurring);
        repeat.ariaPressed=String(recurring);
        days.hidden=!recurring;
        Array.from(days.children).forEach((b,i)=>b.ariaPressed=String(a.days.includes(i)));
      }
      labels.forEach((s,i)=>{
        const b=el(days,'button',s,'day',()=>{
          if(a.days.length===1 && a.days.includes(i)){
            status.textContent=t('Vælg mindst én dag eller Enkelt','Select at least one day or Once');
            return;
          }
          status.textContent='';
          a.days=a.days.includes(i)?a.days.filter(d=>d!==i):[...a.days,i].sort();
          b.ariaPressed=String(a.days.includes(i));
        });
      });
      change(a.days.length>0);
      const speaker=el(body,'select');speaker.ariaLabel=t('Højttaler','Speaker');
      for(const k of new Set([...players,a.speaker]))speaker.add(new Option(name(k),k));
      speaker.value=a.speaker;
      speaker.onchange=()=>{read();edit(id,{...a,speaker:speaker.value,media:'',title:''})};
      el(body,'button','♫  '+(a.title||a.media||t('Vælg musik','Choose music')),'wide',()=>{read();browse(id,a,[])});
      const line=el(body,'div','','row');
      const vol=el(line,'input','','grow');vol.type='range';vol.min=1;vol.max=100;vol.value=a.volume;
      const value=el(line,'span',a.volume+'%');vol.oninput=()=>value.textContent=(a.volume=+vol.value)+'%';
      const fade=el(body,'div','','row');el(fade,'span',t('Stigende lyd · 45 sek.','Fade in · 45 s'),'grow');
      toggle(fade,'Fade',a.fade,v=>a.fade=v);
      const actions=el(body,'div','','row');
      if(id)el(actions,'button',t('Slet','Delete'),'danger',()=>{
        if(confirm(t('Slet alarm?','Delete alarm?')))run(async()=>{state=await call('remove',{id,revision:state.revision});list(t('Slettet','Deleted'))});
      });
      const valid=()=>a.media&&a.speaker?true:(status.textContent=t('Vælg højttaler og musik','Select speaker and music'),false);
      el(actions,'button',t('Afprøv','Play'),'',()=>{read();if(valid())run(async()=>{await call('test',{item:a});status.textContent=t('Afspilning bestilt','Playback requested')})});
      el(actions,'button',t('Stop','Stop'),'',()=>run(async()=>{await hass.callService('media_player','media_stop',{entity_id:a.speaker});status.textContent=''}));
      el(actions,'button',t('Gem','Save'),'primary',()=>{read();if(valid())save(id,a)});
    }
    function browse(id,a,path){
      run(async()=>{
        const item=path.at(-1);
        const result=await hass.callWS({type:'media_player/browse_media',entity_id:a.speaker,...(item?{media_content_id:item.media_content_id,media_content_type:item.media_content_type}:{})});
        body.replaceChildren();status.textContent=result.title||'Music Assistant';
        el(body,'button',t('‹ Tilbage','‹ Back'),'wide',()=>path.length?browse(id,a,path.slice(0,-1)):edit(id,a));
        for(const m of result.children||[]){
          const row=el(body,'div','','row');
          const choose=()=>edit(id,{...a,title:m.title,media:m.media_content_id,kind:m.media_class==='playlist'?'playlist':'music'});
          if(m.can_expand)el(row,'button',m.title+' ›','grow',()=>browse(id,a,[...path,m]));
          if(m.can_play)el(row,'button',m.can_expand?t('Vælg','Select'):m.title,m.can_expand?'':'grow',choose);
        }
        dialog.scrollTop=0;
      });
    }
    await run(async()=>{state=await call('list');list()});
  }
  window.addEventListener('hp-navigate',event=>{
    if(event.detail?.path!=='/wakepulse')return;
    const host=event.composedPath().find(n=>n.localName==='homepulse-card');
    if(host?.hass){event.preventDefault();open(host.hass)}
  },true);
})();
