const tg=window.Telegram?.WebApp;
const qs=new URLSearchParams(location.search);
const audio=document.querySelector('#audio');
const play=document.querySelector('#play');
const playText=document.querySelector('#playText');
const playIcon=document.querySelector('#playIcon');
const status=document.querySelector('#status');
const wave=document.querySelector('#wave');
const durations=[1,3,5,10,15,30];
const heights=[14,22,10,30,44,28,18,38,51,29,16,24,43,33,12,25,48,38,20,11,30,49,39,23,14,34,53,36,19,10,24,39,48,25,15,33,45,21,12,28,38,17];
const bars=heights.map(h=>{const el=document.createElement('i');el.style.setProperty('--h',h+'px');wave.append(el);return el;});
let mediaUrl='',frame=0;
const replay=qs.get('replay')==='1';
const time=s=>Number.isFinite(s)?Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0'):'0:00';
const haptic=()=>{try{tg?.HapticFeedback?.impactOccurred('light');}catch(_){}};
try{tg?.ready();tg?.setHeaderColor?.('#000000');tg?.setBackgroundColor?.('#000000');}catch(_){}
function theme(value){if(['pink','blue','violet','green','orange','mono'].includes(value))document.body.dataset.theme=value;}
try{theme(localStorage.getItem('anon_mgn_theme'));}catch(_){}
const headers={'X-Telegram-Init-Data':tg?.initData||''};
if(tg?.initData)fetch('/api/miniapp/me',{headers,cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>theme(d?.user?.theme)).catch(()=>{});
function setStage(stage){document.querySelector('#fragment').textContent='Отрывок '+(stage+1);document.querySelector('#duration').textContent=stage<durations.length?durations[stage]+' сек.':'Полная песня';document.querySelector('#total').textContent=stage<durations.length?time(durations[stage]):'—';}
function close(){audio.pause();haptic();tg?.close();}
document.querySelector('#close').addEventListener('click',close);
document.querySelector('#closeTop').addEventListener('click',close);
function setPlaying(playing){playText.textContent=playing?'Пауза':audio.ended?'Повторить':'Слушать';playIcon.innerHTML=playing?'<path d="M9 5v14M15 5v14"/>':'<path d="m8 5 12 7-12 7z"/>';}
function update(){const ratio=audio.duration>0?Math.min(1,audio.currentTime/audio.duration):0;bars.forEach((b,i)=>b.classList.toggle('played',i<Math.round(ratio*bars.length)));document.querySelector('#elapsed').textContent=time(audio.currentTime);if(Number.isFinite(audio.duration))document.querySelector('#total').textContent=time(Math.round(audio.duration));}
function tick(){update();if(!audio.paused&&!audio.ended)frame=requestAnimationFrame(tick);}
play.addEventListener('click',async()=>{haptic();if(audio.paused){try{if(audio.ended)audio.currentTime=0;await audio.play();}catch{status.textContent='Не удалось воспроизвести. Попробуй ещё раз.';}}else{audio.pause();}});
audio.addEventListener('play',()=>{setPlaying(true);status.textContent=replay?'Прослушивание раскрытой песни':'Слушай и напиши ответ в диалоге';cancelAnimationFrame(frame);tick();});
audio.addEventListener('pause',()=>{cancelAnimationFrame(frame);setPlaying(false);update();});
audio.addEventListener('ended',()=>{cancelAnimationFrame(frame);setPlaying(false);update();});
audio.addEventListener('loadedmetadata',update);
audio.addEventListener('error',()=>{status.textContent='Не удалось воспроизвести отрывок.';});
window.addEventListener('pagehide',()=>{audio.pause();cancelAnimationFrame(frame);if(mediaUrl)URL.revokeObjectURL(mediaUrl);});
(async()=>{try{
  if(!tg?.initData)throw Error('Открой плеер из сообщения бота.');
  const params=new URLSearchParams();
  for(const k of ['g','r','s']){const v=qs.get(k);if(!v||!/^\d+$/.test(v))throw Error('Неверный раунд.');params.set(k,v);}
  const round=Number(params.get('r'));document.querySelector('#round').textContent=(round+1)+' / 5';document.querySelectorAll('#rounds i').forEach((el,i)=>el.classList.toggle(i<round?'done':'active',i<=round));
  let stage=Number(params.get('s'));setStage(stage);
  if(replay){params.set('replay','1');document.querySelector('#fragment').textContent='Песня раскрыта';}
  if(qs.get('next')==='1'&&!replay){
    status.textContent='Открываем следующий отрывок…';
    const response=await fetch('/api/miniapp/music/next',{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(params)),cache:'no-store'});
    if(!response.ok)throw Error('Запрос устарел. Вернись в диалог.');
    stage=(await response.json()).stage;params.set('s',String(stage));setStage(stage);
  }
  const resp=await fetch('/api/miniapp/music/clip?'+params,{headers,cache:'no-store'});
  if(!resp.ok)throw Error('Отрывок недоступен. Вернись в диалог.');
  mediaUrl=URL.createObjectURL(await resp.blob());audio.src=mediaUrl;play.disabled=false;status.textContent=replay?'Нажми «Слушать»':'Нажми «Слушать» и угадай песню';
}catch(e){status.textContent=e.message;}})();