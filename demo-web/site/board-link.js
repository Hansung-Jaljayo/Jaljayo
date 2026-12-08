// 이 화면을 침대 역할로 보드에 연결한다. 주소 뒤에 ?board=ws://보드주소:8765 를 붙이면 켜진다.
// 형식은 잘자요 저장소 docs/interfaces/board-link.md. 보드가 시키는 대로 움직이고, 현재 각도를 돌려준다.
export function initBoardLink({current,target}){
 const url=new URLSearchParams(location.search).get('board');
 // 압력 센서 표시(pressure.js)가 쓰는 통로. 보드 주소가 없으면 enabled가 false다
 const listeners=[];
 const api={enabled:!!url,open:()=>!!ws&&ws.readyState===1,send:o=>send(o),on:fn=>listeners.push(fn)};
 let ws=null,cmd=0,active=false,timer=0;
 const send=o=>{if(ws&&ws.readyState===1)ws.send(JSON.stringify(o))};
 if(!url)return api;
 const $=id=>document.getElementById(id);
 const dirOf=p=>Math.abs(target[p]-current[p])<=.001?'stop':target[p]>current[p]?'up':'down';
 const moving=()=>dirOf('head')!=='stop'||dirOf('leg')!=='stop';
 const round=v=>Math.round(v*10)/10;
 const report=result=>send({type:'bed-state',id:cmd,head:round(current.head),leg:round(current.leg),targetHead:target.head,targetLeg:target.leg,headMove:dirOf('head'),legMove:dirOf('leg'),result});
 // 11/25: 보드에 붙어 있어도 패널 단추를 쓴다. 화면이 스스로 움직이지 않고, 누른 것을 보드로 보낸다(보드가 시킨 대로만 움직임).
 // 예시 문장·자세·예/아니오는 글(type text)로, 각도 막대·−/+는 폰 앱과 같은 요청(bed-move)으로, 알람·예약 시각 단추는 demo로. 침대에서 나가기는 압력 센서 칸이 맡는다
 let rid=900000;const req=(name,body)=>send({type:'req',id:++rid,name,body});
 const SAY={read:'독서 자세로 해 줘',tv:'티비 자세로 해 줘',rest:'휴식 자세로 해 줘',sleep:'잠 자세로 해 줘'};
 const linked=()=>!!ws&&ws.readyState===1;
 const block=e=>{e.stopImmediatePropagation();e.preventDefault()};
 function lock(on){
  document.body.classList.toggle('board-linked',on);
  document.querySelectorAll('#occupied').forEach(b=>{b.disabled=on});
 }
 const cap=(type,fn)=>document.addEventListener(type,e=>{if(linked())fn(e)},true);
 cap('click',e=>{
  const t=e.target.closest('button');if(!t)return;
  if(t.closest('#talk-items')&&t.dataset.heard){block(e);send({type:'text',text:t.dataset.heard});return}
  if(t.dataset.purpose){block(e);const k=t.dataset.purpose;
   const mode=$('pose-save').getAttribute('aria-pressed')==='true'?'save':$('pose-reset').getAttribute('aria-pressed')==='true'?'reset':null;
   if(mode==='save')req('pose-save',{preset:k,head:Math.round(current.head),leg:Math.round(current.leg)});
   else if(mode==='reset')req('pose-delete',{preset:k});
   else send({type:'text',text:SAY[k]});
   if(mode)$('pose-'+mode).click();return}
  if(t.id==='confirm-yes'){block(e);send({type:'text',text:'응'});return}
  if(t.id==='confirm-no'){block(e);send({type:'text',text:'아니'});return}
  if(t.dataset.jog){block(e);const[k,d]=t.dataset.jog.split(','),lim=k==='head'?60:40;const a={head:Math.round(target.head),leg:Math.round(target.leg)};a[k]=Math.max(0,Math.min(lim,a[k]+(+d)*5));req('bed-move',a);return}
  if(t.id==='alarm'){block(e);send({type:'demo',action:'alarm-now'});return}
  if(t.id==='reservation'){block(e);send({type:'demo',action:'reservation-now'});return}
  if(t.id==='alarm-off'){block(e);send({type:'button',long:true});return}
 });
 // −/+는 누르고 있는 동안 화면 혼자 움직이던 처리를 막고, 한 번 누를 때마다 5도씩 보드에 보낸다
 for(const ty of ['pointerdown','pointerup','pointercancel','keydown','keyup'])cap(ty,e=>{if(e.target.closest&&e.target.closest('[data-jog]'))e.stopImmediatePropagation()});
 // 각도 막대는 끌 때 화면 혼자 움직이지 않고, 놓으면 그 값을 보드에 보낸다
 cap('input',e=>{if(e.target.id==='head'||e.target.id==='leg')e.stopImmediatePropagation()});
 cap('change',e=>{if(e.target.id==='head'||e.target.id==='leg')req('bed-move',{head:Math.round(+$('head').value),leg:Math.round(+$('leg').value)})});
 $('stop').addEventListener('click',e=>{if(!ws||ws.readyState!==1)return;e.stopImmediatePropagation();send({type:'button'})},true);
 function apply(m){
  if(m.type==='bed-move'){cmd=m.id;target.head=m.head;target.leg=m.leg;if(m.snap){current.head=m.head;current.leg=m.leg;report(null)}else active=true;$('head').value=m.head;$('leg').value=m.leg}
  else if(m.type==='bed-stop'){cmd=m.id;target.head=current.head;target.leg=current.leg;active=false;report('stopped')}
  else if(m.type==='turn'){if(m.heard)$('heard').textContent=m.heard;if(m.say)$('reply').textContent=m.say;if(m.output)$('model-output').textContent=m.output}
  else if(m.type==='speech'){$('reply').textContent=m.say}
  else if(m.type==='state'){$('reservation').disabled=!m.reservation;$('alarm').disabled=!!m.ringing;$('alarm-off').disabled=!m.ringing;const w=Array.isArray(m.ward)?`   /   병실 · ${m.ward.map(b=>`${b.active?'▶':''}${b.name} ${b.head}°/${b.leg}°${b.moving?'…':''}`).join(' · ')}`:'';$('device-state').textContent=`예약 · ${m.reservation?.label||'없음'}   /   알람 · ${m.ringing?'울리는 중':m.alarms?.[0]?.label||'없음'}${w}`}  // 11/14 병원 시연: 3D 침대는 지금 부른 침대(▶), 침대 3대 각도는 이 줄에
 }
 function connect(){
  ws=new WebSocket(url);
  ws.onopen=()=>{send({type:'hello',role:'bed'});send({type:'time',epochMs:Date.now()});lock(true);report(null)};
  ws.onmessage=e=>{try{const m=JSON.parse(e.data);apply(m);listeners.forEach(fn=>fn(m))}catch(err){console.warn('보드 글 해석 실패',err)}};
  ws.onclose=()=>{lock(false);active=false;setTimeout(connect,2000)};
 }
 timer=setInterval(()=>{if(!active)return;if(moving())report(null);else{active=false;report('arrived')}},200);
 connect();
 return api;
}
