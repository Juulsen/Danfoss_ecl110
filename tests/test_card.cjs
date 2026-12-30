const {chromium}=require('playwright');const fs=require('fs');
(async()=>{
 const root=require('path').join(__dirname,'../custom_components/danfoss_ecl110_modbus/frontend/');
 const options={headless:true,args:['--no-sandbox']};if(process.env.ECL_CHROMIUM_PATH)options.executablePath=process.env.ECL_CHROMIUM_PATH;if(process.env.ECL_CHROMIUM_ARGS)options.args=JSON.parse(process.env.ECL_CHROMIUM_ARGS);const browser=await chromium.launch(options);const page=await browser.newPage({viewport:{width:1050,height:1100}});
 await page.route('http://ecl.test/**',r=>{const path=require('path');const urlPath=new URL(r.request().url()).pathname;const rel=decodeURIComponent(urlPath.replace(/^\/ecl110-static\//,'').replace(/^\//,''));const file=path.join(root,rel);if(rel.endsWith('.json')&&fs.existsSync(file))return r.fulfill({contentType:'application/json; charset=utf-8',body:fs.readFileSync(file)});if((rel.endsWith('.js')||rel.endsWith('.svg'))&&fs.existsSync(file))return r.fulfill({contentType:rel.endsWith('.svg')?'image/svg+xml; charset=utf-8':'text/javascript; charset=utf-8',body:fs.readFileSync(file)});const name=urlPath.split('/').pop().split('?')[0];if(['help.json','catalog.json'].includes(name))return r.fulfill({contentType:'application/json',body:fs.readFileSync(root+name,'utf8')});if(name.endsWith('.js')&&fs.existsSync(root+name))return r.fulfill({contentType:'text/javascript',body:fs.readFileSync(root+name,'utf8')});return r.fulfill({contentType:'text/html',body:'<style>body{background:#111418;color:#e8eef6;font:15px system-ui;padding:16px}ecl110-card{display:block;max-width:480px;margin:auto}</style><ecl110-card></ecl110-card>'});});
 const errors=[];page.on('pageerror',e=>errors.push(String(e)));page.on('dialog',d=>d.accept());
 await page.goto('http://ecl.test/');await page.addScriptTag({path:root+'ecl110-card.js'});
 await page.evaluate(()=>{
  const states={};const put=(key,state,domain='number',attr={})=>{states[domain+'.ecl_'+key]={state:String(state),attributes:{ecl_device:'test',ecl_application:'130',register_key:key,friendly_name:key,min:0,max:150,step:1,...attr}}};
  for(const [i,t] of [16.9,21.2,36.6,35.6].entries())put('temperature_s'+(i+1),t,'sensor',{unit_of_measurement:'°C'});
  put('heating_curve_slope',0.7,'number',{min:.1,max:4,step:.1});put('knee_point','off','select',{options:['off','30 °C','40 °C','50 °C']});put('flow_temperature_min',25);put('flow_temperature_max',43);put('desired_room_temperature',22,'number',{min:10,max:30,step:1,unit_of_measurement:'°C'});put('desired_s2',22,'sensor',{unit_of_measurement:'°C'});put('desired_mode','auto','select',{options:['auto','comfort','setback','standby']});
  const days=['monday','tuesday','wednesday','thursday','friday','saturday','sunday'];const slots=['start_1','stop_1','start_2','stop_2'];const times=['06:00','08:00','16:00','22:00'];
  for(const day of days)slots.forEach((slot,i)=>put('schedule_'+day+'_'+slot,times[i],'select',{options:['00:00','06:00','07:00','08:00','16:00','22:00','24:00']}));
  window.calls=[];window.fake={user:{id:'user1',is_admin:true},language:'da',states,formatEntityState:s=>s.state+(s.attributes.unit_of_measurement?' '+s.attributes.unit_of_measurement:''),callService:async(d,s,data)=>{window.calls.push([d,s,data]);window.fake.states[data.entity_id].state=String(data.option??data.value);}};
  const card=document.querySelector('ecl110-card');card.setConfig({type:'custom:ecl110-card'});card.hass=window.fake;
 });
 await page.getByRole('button',{name:'Uge',exact:true}).waitFor();await page.screenshot({path:'/tmp/ecl-overview.png'});

 // Overview customization is local only; verify order, persistence and incoming HA updates.
 const assert=require('node:assert/strict');
 await page.getByRole('button',{name:'Tilpas overblik',exact:true}).click();
 await page.getByLabel('Visning',{exact:true}).selectOption('focus');
 await page.getByLabel('Størrelse',{exact:true}).selectOption('large');
 await page.getByRole('checkbox',{name:'Vis Varmekurvens hældning',exact:true}).check();
 await page.getByRole('button',{name:'Flyt op: Varmekurvens hældning',exact:true}).click();
 await page.getByRole('button',{name:'Gem visning',exact:true}).click();
 assert.equal(await page.evaluate(()=>window.calls.length),0);
 assert.deepEqual(await page.evaluate(()=>document.querySelector('ecl110-card').overviewView),{fields:['temperature_s1','temperature_s2','temperature_s3','heating_curve_slope','temperature_s4'],layout:'focus',size:'large'});
 await page.evaluate(()=>{const c=document.querySelector('ecl110-card');c.setConfig({type:'custom:ecl110-card'});c.hass=window.fake;});
 assert.equal(await page.locator('.overview-grid.focus.large .metric').count(),5);


 await page.getByRole('button',{name:'Tilpas overblik',exact:true}).click();
 await page.getByLabel('Visning',{exact:true}).selectOption('list');
 await page.evaluate(()=>{window.fake.states['sensor.ecl_temperature_s1'].state='18.2';document.querySelector('ecl110-card').hass=window.fake;});
 assert.equal(await page.locator('[data-overview-value="temperature_s1"]').textContent(),'18.2 °C');
 await page.getByRole('button',{name:'Fortryd',exact:true}).click();
 assert.equal(await page.locator('.overview-grid.focus.large').count(),1);
 // Independent card views, users and devices must not inherit one another's local preferences.
 await page.evaluate(()=>{const c=document.querySelector('ecl110-card');c.setConfig({type:'custom:ecl110-card',overview_id:'second'});});
 assert.equal(await page.locator('.overview-grid .metric').count(),4);
 await page.evaluate(()=>{const c=document.querySelector('ecl110-card');c.setConfig({type:'custom:ecl110-card'});window.fake.user={id:'user2',is_admin:true};c.hass=window.fake;c.render();});
 assert.equal(await page.locator('.overview-grid .metric').count(),4);
 await page.evaluate(()=>{const c=document.querySelector('ecl110-card');window.fake.user={id:'user1',is_admin:true};c.hass=window.fake;c.render();});
 await page.getByRole('button',{name:'Felter',exact:true}).click();
 assert.equal(await page.locator('.overview-grid .metric').count(),5);
 // Recreating the element restores the saved view without depending on in-memory state.
 await page.evaluate(()=>{const old=document.querySelector('ecl110-card'),fresh=document.createElement('ecl110-card');old.replaceWith(fresh);fresh.setConfig({type:'custom:ecl110-card'});fresh.hass=window.fake;});
 await page.locator('.overview-grid.focus.large .metric').first().waitFor();
 assert.equal(await page.locator('.overview-grid .metric').count(),5);
 await page.evaluate(()=>{for(const state of Object.values(window.fake.states))state.attributes.ecl_device='second-device';const c=document.querySelector('ecl110-card');c.hass=window.fake;c.render();});
 assert.equal(await page.locator('.overview-grid .metric').count(),4);
 await page.evaluate(()=>{for(const state of Object.values(window.fake.states))state.attributes.ecl_device='test';const c=document.querySelector('ecl110-card');c.hass=window.fake;c.render();});
 assert.equal(await page.locator('.overview-grid .metric').count(),5);
 await page.evaluate(()=>{window.fake.entities=Object.fromEntries(Object.keys(window.fake.states).map(id=>[id,{platform:'danfoss_ecl110_modbus',unique_id:'entry_'+window.fake.states[id].attributes.register_key,config_entry_id:'entry'}]));window.fake.states['sensor.ecl_temperature_s1']={state:'unavailable',attributes:{friendly_name:'S1'}};document.querySelector('ecl110-card').hass=window.fake;});
 assert.equal(await page.locator('[data-overview-value="temperature_s1"]').textContent(),'Utilgængelig');
 await page.evaluate(()=>{window.fake.states['sensor.ecl_temperature_s1']={state:'18.2',attributes:{ecl_device:'test',ecl_application:'130',register_key:'temperature_s1',unit_of_measurement:'°C'}};document.querySelector('ecl110-card').hass=window.fake;});
 // Corrupt storage is ignored; blocked storage reports that choices are only temporary.
 await page.evaluate(()=>{const c=document.querySelector('ecl110-card');localStorage.setItem(c.overviewKey,'invalid JSON');c.setConfig({type:'custom:ecl110-card'});});
 await page.getByText('Gemte visningsvalg kunne ikke læses. Standardvisningen bruges.',{exact:true}).waitFor();
 await page.evaluate(()=>{window.originalSetItem=Storage.prototype.setItem;Storage.prototype.setItem=()=>{throw new Error('blocked');};});
 await page.getByRole('button',{name:'Tilpas overblik',exact:true}).click();
 await page.getByRole('button',{name:'Gem visning',exact:true}).click();
 await page.getByText('Browseren tillader ikke lagring. Visningen virker nu, men gemmes ikke efter genindlæsning.',{exact:true}).waitFor();
 await page.evaluate(()=>{Storage.prototype.setItem=window.originalSetItem;localStorage.clear();});
 assert.equal(await page.evaluate(()=>window.calls.length),0);
 await page.evaluate(()=>{const c=document.querySelector('ecl110-card');c.setConfig({type:'custom:ecl110-card',show_room_temperature:true});c.hass=window.fake;});
 await page.getByRole('button',{name:'Indstillinger',exact:true}).click();await page.getByText('Fremløb og varmekurve',{exact:true}).click();await page.getByRole('button',{name:'Info om Varmekurvens hældning'}).click();await page.locator('dialog').waitFor();await page.screenshot({path:'/tmp/ecl-help.png'});
 assert.equal(await page.getByText('Hvad betyder en ændring?',{exact:true}).count(),1);
 assert.equal(await page.locator('dialog details').getAttribute('open'),null);
 await page.getByText('Vis beregning',{exact:true}).click();
 assert.ok(!(await page.locator('dialog').textContent()).match(/PDF|Danfoss|manual|side [0-9]/i));
 await page.evaluate(()=>{document.querySelector('ecl110-card').hass=window.fake;});
 assert.equal(await page.locator('dialog[open]').count(),1);
await page.getByRole('button',{name:'Luk',exact:true}).click();
 await page.getByText('Rumregulering',{exact:true}).click();
 assert.equal(await page.getByLabel('Ønsket Rumtemperatur',{exact:true}).inputValue(),'22');
 await page.getByLabel('Ønsket Rumtemperatur',{exact:true}).fill('21');
 await page.getByLabel('Ønsket Rumtemperatur',{exact:true}).press('Tab');
 await page.getByText('Gemt og genlæst.',{exact:true}).waitFor();
 let roomCalls=await page.evaluate(()=>window.calls);
 assert.deepEqual(roomCalls.at(-1),['number','set_value',{entity_id:'number.ecl_desired_room_temperature',value:21}]);
 await page.evaluate(()=>{window.calls=[];});
 await page.getByText('Rumregulering',{exact:true}).click();
 await page.getByRole('button',{name:'Info om Ønsket Rumtemperatur',exact:true}).click();
 await page.getByText('Den rumtemperatur regulatoren forsøger at holde, når rumføleren bruges.',{exact:true}).waitFor();
 await page.getByRole('button',{name:'Luk',exact:true}).click();
 assert.equal(await page.evaluate(()=>window.calls.length),0);
 await page.getByRole('button',{name:'Uge',exact:true}).click();await page.screenshot({path:'/tmp/ecl-week.png',fullPage:true});
 await page.getByLabel('Mandag 1 start',{exact:true}).selectOption('07:00');await page.getByRole('button',{name:'Gem dag og valgte kopier',exact:true}).first().click();await page.getByText('Program gemt og genlæst.',{exact:true}).waitFor();
 let calls=await page.evaluate(()=>window.calls);if(calls.length!==1||calls[0][2].option!=='07:00')throw Error('schedule write mismatch');
 await page.getByRole('button',{name:'Forslag',exact:true}).click();await page.getByRole('button',{name:'Vis ændringer',exact:true}).first().click();if((await page.evaluate(()=>window.calls.length))!==1)throw Error('preset wrote before confirmation');await page.getByRole('button',{name:'Anvend de viste ændringer',exact:true}).click();
 await page.getByText('Forslag gemt og genlæst.',{exact:true}).waitFor();calls=await page.evaluate(()=>window.calls);if(calls.length!==3)throw Error('preset missing calls');
 await page.setViewportSize({width:390,height:850});await page.getByRole('button',{name:'Uge',exact:true}).click();await page.screenshot({path:'/tmp/ecl-mobile.png',fullPage:true});

 // English help is fully localized and contains no PDF/page attribution.
 await page.evaluate(()=>{const c=document.querySelector('ecl110-card');c.setConfig({type:'custom:ecl110-card',language:'en'});c.tab=1;c.render();c.showHelp(c.catalog.find(m=>m.line==='3182'));});
 await page.getByText('What does a change do?',{exact:true}).waitFor();
 await page.getByText('Show calculation',{exact:true}).click();
 assert.ok((await page.locator('dialog').textContent()).includes('Flow correction'));
 assert.ok(!(await page.locator('dialog').textContent()).match(/PDF|Danfoss|manual|page [0-9]|rumtemperatur/i));
 await page.getByRole('button',{name:'Close',exact:true}).click();
 // Mobile widths must not clip controls, in any overview layout.
 await page.setViewportSize({width:320,height:900});
 await page.addStyleTag({content:'body{padding:0;margin:0}'});
 await page.getByRole('button',{name:'Overview',exact:true}).click();
 await page.getByRole('button',{name:'Customize overview',exact:true}).click();
 for(const layout of ['tiles','list','focus']){
   await page.getByLabel('Layout',{exact:true}).selectOption(layout);
   for(const size of ['compact','normal','large']){
     await page.getByLabel('Size',{exact:true}).selectOption(size);
     assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   }
 }
 await page.screenshot({path:'/tmp/ecl040-mobile.png',fullPage:true});
 // A narrow card on a wide dashboard must reflow without relying on viewport media queries.
 await page.setViewportSize({width:1100,height:900});
 await page.addStyleTag({content:'ecl110-card{max-width:320px}'});
 assert.equal(await page.locator('.overview-controls').evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length),1);
 // Overview drawing: theme, equipment variants, in-place patching, history taps, alarms and admin-only saving.
 await page.setViewportSize({width:1224,height:900});
 await page.evaluate(()=>{
  localStorage.clear();document.querySelector('ecl110-card').remove();
  document.head.insertAdjacentHTML('beforeend','<style>body{padding:12px;margin:0}ecl110-card{display:block;max-width:none !important;width:1200px;margin:0}</style>');
  const states={};const put=(key,state,domain='sensor')=>{states[domain+'.ecl_'+key]={state:String(state),attributes:{ecl_device:'art',ecl_application:'130',register_key:key,unit_of_measurement:key.startsWith('temperature')||key==='return_temperature_limit'?'°C':''}}};
  [4.2,21.4,41.6,31.2].forEach((t,i)=>put('temperature_s'+(i+1),t));
  put('desired_s3',42);put('return_temperature_limit',40,'number');put('pump_state','on','binary_sensor');put('valve_open_signal','off','binary_sensor');put('valve_close_signal','off','binary_sensor');
  window.more=[];document.addEventListener('hass-more-info',event=>window.more.push(event.detail.entityId));
  window.ws=[];window.art={user:{id:'art',is_admin:true},language:'da',states,themes:{darkMode:false},formatEntityState:s=>s.state,callService:async()=>{throw new Error('the overview drawing must not write');},callWS:async message=>{window.ws.push(message.type);return message.type==='config/entity_registry/get'?{config_entry_id:'art'}:{};}};
  window.next=(key,state,domain='sensor')=>{const id=domain+'.ecl_'+key;window.art.states={...window.art.states,[id]:{...window.art.states[id],state:String(state)}};document.querySelector('ecl110-card').hass={...window.art};};
  const card=document.createElement('ecl110-card');document.body.append(card);card.setConfig({type:'custom:ecl110-card'});card.hass=window.art;
 });
 const svg=page.locator('.ecl-stack svg');
 await page.locator('.ecl-stack svg[viewBox="0 0 1200 600"]').waitFor();
 const theme=()=>page.evaluate(()=>document.querySelector('ecl110-card').dataset.hmi);
 assert.equal(await theme(),'light');
 await page.evaluate(()=>{window.kept=document.querySelector('ecl110-card').shadowRoot.querySelector('.ecl-stack svg');window.art.themes={darkMode:true};document.querySelector('ecl110-card').hass={...window.art};});
 assert.equal(await theme(),'dark');
 assert.equal(await page.evaluate(()=>window.kept.isConnected),true);
 // WCAG: every text in the drawing reaches 7:1 against its card in both themes, also while alarmed.
 const contrast=()=>page.evaluate(()=>{
  const root=document.querySelector('ecl110-card').shadowRoot.querySelector('.ecl-stack svg');
  const rgb=value=>value.match(/[\d.]+/g).slice(0,3).map(Number);
  const lum=value=>{const [r,g,b]=rgb(value).map(c=>{c/=255;return c<=0.03928?c/12.92:((c+0.055)/1.055)**2.4;});return 0.2126*r+0.7152*g+0.0722*b;};
  const surfaces=[...root.querySelectorAll('rect.nd-card,rect.nd-well,rect.nd-flag,rect.nd-bg,rect.nd-case,circle.nd-ring-bg,rect.nd-core-box')];
  let worst=99;
  for(const text of root.querySelectorAll('text')){
   if(text.classList.contains('nd-motor'))continue;
   const box=text.getBoundingClientRect(),x=box.x+box.width/2,y=box.y+box.height/2;
   let back=null;
   for(const node of surfaces){
    const r=node.getBoundingClientRect();const fill=getComputedStyle(node).fill;
    if(x<r.left||x>r.right||y<r.top||y>r.bottom||fill==='none')continue;
    // The cabinet is a gradient; test against both ends.
    back=node.classList.contains('nd-case')?['--metal1','--metal2'].map(name=>{const probe=document.createElement('i');probe.style.color=getComputedStyle(root).getPropertyValue(name);root.parentElement.append(probe);const color=getComputedStyle(probe).color;probe.remove();return color;}):[fill];
   }
   for(const color of back){const a=lum(getComputedStyle(text).fill),b=lum(color);worst=Math.min(worst,(Math.max(a,b)+0.05)/(Math.min(a,b)+0.05));}
  }
  return worst;
 });
 assert.ok(await contrast()>=7,'dark contrast '+await contrast());
 await page.evaluate(()=>{window.next('temperature_s4',47.8);window.next('temperature_s1','unavailable');});
 assert.equal(await page.locator('.ecl-stack [data-group="val-s5"]').getAttribute('data-alarm'),'on');
 assert.equal(await page.locator('.ecl-stack [data-group="val-s1"]').getAttribute('data-alarm'),'on');
 assert.equal(await page.locator('.ecl-stack [data-live="val-alarm"]').textContent(),'2');
 assert.ok(await contrast()>=7,'dark alarm contrast '+await contrast());
 await page.evaluate(()=>{window.art.themes={darkMode:false};document.querySelector('ecl110-card').hass={...window.art};});
 assert.ok(await contrast()>=7,'light alarm contrast '+await contrast());
 await page.evaluate(()=>{window.next('temperature_s4',31.2);window.next('temperature_s1',5.5);window.next('pump_state','off','binary_sensor');window.next('valve_close_signal','on','binary_sensor');});
 assert.ok(await contrast()>=7,'light contrast '+await contrast());
 assert.equal(await page.evaluate(()=>window.kept.isConnected),true);
 assert.equal(await page.locator('.ecl-stack [data-live="val-s1"]').textContent(),'5,5 °C');
 assert.equal(await page.locator('.ecl-stack [data-live="val-alarm"]').textContent(),'Ingen');
 assert.equal(await page.locator('.ecl-stack [data-live="val-motor"]').textContent(),'Lukker');
 assert.equal(await page.locator('.ecl-stack [data-group="val-motor"]').first().getAttribute('data-state'),'closing');
 assert.equal(await page.locator('.ecl-stack [data-group="val-pumpe"]').first().getAttribute('data-state'),'off');
 assert.ok((await page.locator('.chips').textContent()).includes('P1 stopper'));
 assert.equal(await page.locator('.ecl-stack .ecl-rotor').first().evaluate(node=>getComputedStyle(node).animationName),'none');
 await page.evaluate(()=>window.next('pump_state','on','binary_sensor'));
 assert.equal(await page.locator('.ecl-stack .ecl-rotor').first().evaluate(node=>getComputedStyle(node).animationName),'eclspin');
 assert.equal(await page.locator('.ecl-stack .ecl-flow').first().evaluate(node=>getComputedStyle(node).animationName),'eclchev');
 await page.locator('.ecl-stack [data-group="val-s3"] rect').first().click();
 assert.deepEqual(await page.evaluate(()=>window.more),['sensor.ecl_temperature_s3']);
 // Equipment is drawing-only, saved over the websocket and redrawn for every combination.
 for(const [connection,valve] of [['veksler','2vejs'],['direkte','2vejs'],['direkte','3vejs'],['veksler','3vejs']]){
  await page.getByRole('button',{name:'Indstillinger',exact:true}).click();
  await page.getByLabel('Tilslutning',{exact:true}).selectOption(connection);
  await page.getByText('Udstyr gemt. Tegningen er opdateret, og der er ikke skrevet til ECL110.',{exact:true}).waitFor();
  await page.getByLabel('Ventil',{exact:true}).selectOption(valve);
  await page.getByRole('button',{name:'Overblik',exact:true}).click();
  assert.equal(await svg.getAttribute('data-connection'),connection);
  assert.equal(await svg.getAttribute('data-valve-kind'),valve);
 }
 assert.ok((await page.evaluate(()=>window.ws)).includes('danfoss_ecl110_modbus/plant/set'));
 await page.evaluate(()=>{window.art.user={id:'viewer',is_admin:false};const card=document.querySelector('ecl110-card');card.hass={...window.art};card.render();});
 assert.equal(await page.getByRole('button',{name:'Indstillinger',exact:true}).count(),0);
 await page.addStyleTag({content:'ecl110-card{width:390px}'});
 await page.locator('.ecl-stack svg[viewBox="0 0 400 822"]').waitFor();
 assert.ok(await contrast()>=7,'mobile contrast '+await contrast());
 assert.ok(await page.evaluate(()=>document.querySelector('ecl110-card').scrollWidth<=390));
 const help=JSON.parse(fs.readFileSync(root+'help.json','utf8'));
 assert.equal(Object.keys(help).length,45);
 for(const entry of Object.values(help)){
   for(const language of ['da','en']){
     assert.ok(entry[language]);assert.ok(entry.effect[language]);
     for(const key of ['example','formula','note'])if(entry[key])assert.ok(entry[key][language]);
     const visible=[entry[language],...['effect','example','formula','note'].map(key=>entry[key]?.[language]||'')].join(' ');
     assert.ok(!/PDF|manual|Danfoss|page[s]? [0-9]|side[r]? [0-9]/i.test(visible));
   }
 }
 await page.evaluate(()=>{
  const card=document.querySelector('ecl110-card');
  window.art.user={id:'art',is_admin:true};
  window.art.states['select.ecl_desired_mode']={state:'auto',attributes:{ecl_device:'art',ecl_application:'130',register_key:'desired_mode',options:['auto','comfort','setback','standby']}};
  window.art.states['number.ecl_parallel_displacement']={state:'0',attributes:{ecl_device:'art',ecl_application:'130',register_key:'parallel_displacement',min:-20,max:20,step:1}};
  window.art.states['number.ecl_heating_curve_slope']={state:'0.7',attributes:{ecl_device:'art',ecl_application:'130',register_key:'heating_curve_slope',min:0.1,max:4,step:0.1}};
  window.calls=[];
  window.art.callService=async(d,s,data)=>{window.calls.push([d,s,data]);window.art.states[data.entity_id]={...window.art.states[data.entity_id],state:String(data.option??data.value)};};
  card.hass={...window.art};card.render();
 });
 await page.addStyleTag({content:'ecl110-card{width:1200px !important}'});
 await page.getByRole('button',{name:'Overblik',exact:true}).click();
 await page.locator('.ecl-stack svg[viewBox="0 0 1200 600"]').waitFor();
 await page.evaluate(()=>{
  window.art.states['select.ecl_desired_mode']={...window.art.states['select.ecl_desired_mode'],state:'comfort'};
  window.art.states['number.ecl_parallel_displacement']={...window.art.states['number.ecl_parallel_displacement'],state:'5'};
  window.art.states['select.ecl_boost']={state:'off',attributes:{ecl_device:'art',ecl_application:'130',register_key:'boost',options:['off','one_percent','10 %']}};
  document.querySelector('ecl110-card').hass={...window.art};
 });
 assert.equal(await page.locator('.controls,.segmented,.stepper,.adjust-box').count(),0);
 assert.equal(await page.locator('.ecl-stack [data-live="val-driftsform"]').textContent(),'Komfort');
 assert.equal(await page.locator('.ecl-stack [data-live="val-parallel"]').textContent(),'5 °C');
 assert.equal(await page.locator('.ecl-stack [data-live="val-boost"]').textContent(),'Fra');
 assert.equal(await page.locator('.ecl-stack [data-live="val-kredslob"]').count(),1);
 await page.locator('.ecl-stack [data-group="val-driftsform"]').click();
 await page.locator('.tile-menu').waitFor();
 assert.equal(await page.locator('.tile-menu [aria-checked="true"]').textContent(),'Komfort ✓');
 await page.keyboard.press('Escape');
 assert.equal(await page.locator('.tile-menu').count(),0);
 await page.locator('.ecl-stack [data-group="val-driftsform"]').click();
 await page.locator('.tile-menu').getByRole('option',{name:'Sænk',exact:true}).click();
 await page.getByText('Gemt og genlæst.',{exact:true}).waitFor();
 assert.deepEqual((await page.evaluate(()=>window.calls.at(-1))),['select','select_option',{entity_id:'select.ecl_desired_mode',option:'setback'}]);
 await page.evaluate(()=>{window.art.states['number.ecl_parallel_displacement'].state='5';document.querySelector('ecl110-card').hass={...window.art};});
 await page.locator('.ecl-stack [data-group="val-parallel"] [data-step="1"]').click();
 await page.getByText('Gemt og genlæst.',{exact:true}).waitFor();
 assert.deepEqual((await page.evaluate(()=>window.calls.at(-1))),['number','set_value',{entity_id:'number.ecl_parallel_displacement',value:6}]);
 await page.evaluate(()=>{window.art.states['number.ecl_parallel_displacement'].state='8';});
 await page.locator('.ecl-stack [data-group="val-parallel"] [data-step="1"]').click();
 await page.getByText('Gemt og genlæst.',{exact:true}).waitFor();
 assert.deepEqual((await page.evaluate(()=>window.calls.at(-1))),['number','set_value',{entity_id:'number.ecl_parallel_displacement',value:9}]);
 await page.locator('.ecl-stack [data-group="val-boost"]').click();
 await page.locator('.tile-menu').getByRole('option',{name:'10 %',exact:true}).click();
 await page.getByText('Gemt og genlæst.',{exact:true}).waitFor();
 assert.deepEqual((await page.evaluate(()=>window.calls.at(-1))),['select','select_option',{entity_id:'select.ecl_boost',option:'10 %'}]);
 await page.locator('.ecl-stack [data-group="val-driftsform"]').click();
 await page.locator('.tile-menu').waitFor();
 await page.locator('h2').click();
 assert.equal(await page.locator('.tile-menu').count(),0);
 await page.evaluate(()=>{
  for(const [id,state] of Object.entries(window.art.states)){
   window.art.entities=window.art.entities||{};
   window.art.entities[id]={platform:'danfoss_ecl110_modbus',unique_id:'art_'+state.attributes.register_key,config_entry_id:'art'};
   window.art.states[id]={state:'unavailable',attributes:{friendly_name:id}};
  }
  document.querySelector('ecl110-card').hass={...window.art};
 });
 await page.getByRole('button',{name:'Alarmer',exact:true}).click();
 assert.ok((await page.locator('ha-card').textContent()).includes('mangler'));
 assert.ok(!(await page.locator('ha-card').textContent()).includes('Vælg en ECL110-entitet'));
 if(errors.length)throw Error(errors.join('\n'));
 const retry=await browser.newPage({viewport:{width:1050,height:1100}});
 let catalogHits=0,helpHits=0;
 await retry.route('http://ecl.test/**',r=>{
  const urlPath=new URL(r.request().url()).pathname;
  const name=urlPath.split('/').pop().split('?')[0];
  if(name==='catalog.json'){catalogHits++;if(catalogHits<=2)return r.fulfill({status:404,contentType:'text/plain',body:'missing'});}
  if(name==='help.json'){helpHits++;if(helpHits<=2)return r.fulfill({status:404,contentType:'text/plain',body:'missing'});}
  const rel=decodeURIComponent(urlPath.replace(/^\/ecl110-static\//,'').replace(/^\//,''));
  const file=require('path').join(root,rel);
  if(rel.endsWith('.json')&&fs.existsSync(file))return r.fulfill({contentType:'application/json; charset=utf-8',body:fs.readFileSync(file)});
  if(rel.endsWith('.js')&&fs.existsSync(file))return r.fulfill({contentType:'text/javascript; charset=utf-8',body:fs.readFileSync(file)});
  return r.fulfill({contentType:'text/html',body:'<style>body{background:#111418;color:#e8eef6;font:15px system-ui;padding:16px}ecl110-card{display:block;max-width:480px;margin:auto}</style><ecl110-card></ecl110-card>'});
 });
 await retry.goto('http://ecl.test/');
 await retry.addScriptTag({path:root+'ecl110-card.js'});
 await retry.evaluate(()=>{
  const states={};const put=(key,state,domain='sensor')=>{states[domain+'.ecl_'+key]={state:String(state),attributes:{ecl_device:'retry',ecl_application:'130',register_key:key,unit_of_measurement:'°C'}};};
  [7.8,21,39.7,35.8].forEach((t,i)=>put('temperature_s'+(i+1),t));
  const card=document.querySelector('ecl110-card');
  card.setConfig({type:'custom:ecl110-card'});
  card.hass={user:{id:'retry',is_admin:false},language:'da',states,formatEntityState:s=>s.state,callService:async()=>{},callWS:async()=>({})};
 });
 await retry.getByText('Venter på Home Assistant …',{exact:true}).waitFor();
 assert.ok(!(await retry.locator('ha-card').textContent()).includes('catalog.json: 404'));
 await retry.getByRole('button',{name:'Overblik',exact:true}).waitFor({timeout:15000});
 assert.ok(catalogHits>=3&&helpHits>=3);
 assert.ok((await retry.locator('ha-card').textContent()).includes('7,8 °C')||(await retry.locator('ha-card').textContent()).includes('7.8'));
 await retry.close();
 console.log('PASS: overview persistence/isolation/cancel, live updates, zero overview writes, storage failure, DA/EN help, responsive layouts, staged schedule, profile confirmation, drawing theme/contrast/variants/patching/taps/alarms, static 404 retry');await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
