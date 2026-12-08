/* 11/26: 시연 화면과 보드의 가정용·병상용을 맞춘다(주소에 ?board=ws://… 가 있을 때만).
   - 이 화면에서 가정용·병상용 단추를 누르면 보드에 {type:"mode", ward} 를 보내고 넘어간다(병상용 = 보드 병원 시연, 침대 3대)
   - 보드에서 모드를 바꾸면(보드 화면 칩) 보드 상태의 ward를 보고 맞는 페이지로 넘어간다(병원용 1대여도 병상용 페이지, 나머지 침대는 가만히)
   - 방금 단추로 바꾼 뒤 4초 동안은 보드의 예전 상태를 보고 되돌아가지 않는다 */
(function(){
 var q=location.search,url=new URLSearchParams(q).get('board');if(!url)return;
 var onWard=/\/ward\/?(index\.html)?$/.test(location.pathname);
 var home=onWard?'../':'./',ward=onWard?'./':'ward/';
 var KEY='jaljayo-mode-intent',ws=null;
 function intent(){try{var v=JSON.parse(sessionStorage.getItem(KEY)||'null');return v&&Date.now()<v.until?v:null}catch(e){return null}}
 function go(toWard){location.href=(toWard?ward:home)+q}
 function connect(){
  try{ws=new WebSocket(url)}catch(e){return}
  ws.onmessage=function(e){var m;try{m=JSON.parse(e.data)}catch(x){return}
   if(m.type!=='state'||!('ward' in m))return;
   var boardWard=Array.isArray(m.ward),it=intent();
   if(it&&it.ward!==boardWard)return;   // 보드가 아직 바뀌는 중
   if(boardWard!==onWard)go(boardWard)};
  ws.onclose=function(){setTimeout(connect,2000)};
 }
 document.addEventListener('click',function(e){
  var a=e.target.closest&&e.target.closest('.mode-switch a');if(!a)return;
  var toWard=/ward\/?$/.test(a.getAttribute('href').split('?')[0])||(onWard&&a.getAttribute('href').split('?')[0]==='./');
  if(toWard===onWard)return;
  e.preventDefault();
  try{sessionStorage.setItem(KEY,JSON.stringify({ward:toWard,until:Date.now()+4000}))}catch(x){}
  if(ws&&ws.readyState===1)ws.send(JSON.stringify({type:'mode',ward:toWard}));
  setTimeout(function(){go(toWard)},150);
 },true);
 connect();
})();
