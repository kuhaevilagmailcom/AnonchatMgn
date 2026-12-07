const tg=window.Telegram?.WebApp;
const qs=new URLSearchParams(location.search);
const $=id=>document.getElementById(id);
const audio=$('audio'), play=$('play'), seek=$('seek'), status=$('status');
const durations=[1,3,5,10,15,30];
const heights=[14,22,10,30,44,28,18,38,51,29,16,24,43,33,12,25,48,38,20,11,30,49,39,23,14,34,53,36,19,10,24,39,48,25,15,33,45,21,12,28,38,17];
const bars=heights.map(h=>{const el=document.createElement('i');el.style.setProperty('--h',h+'px');$('wave').append(el);return el;});
let mediaUrl='',frame=0,state=null,mediaKey='',mediaSeq=0,busy=false,polling=false,timer=null,closed=false;
let replayOnly=qs.get('replay')==='1',revision=0;
const g=Number(qs.get('g')),initialRound=Number(qs.get('r')),initialStage=Number(qs.get('s'));
const time=s=>Number.isFinite(s)?Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0'):'0:00';
const haptic=()=>{try{tg?.HapticFeedback?.impactOccurred('light');}catch(_){}};
try{tg?.ready();tg?.expand();tg?.setHeaderColor?.('#000000');tg?.setBackgroundColor?.('#000000');}catch(_){}
function theme(value){if(['pink','blue','violet','green','orange','mono'].includes(value))document.body.dataset.theme=value;}
try{theme(localStorage.getItem('anon_mgn_theme'));}catch(_){}
const headers={'X-Telegram-Init-Data':tg?.initData||''};
if(tg?.initData)fetch('/api/miniapp/me',{headers,cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>theme(d?.user?.theme)).catch(()=>{});
async function api(path,body){const r=await fetch('/api/miniapp/music/'+path,{headers:body?{...headers,'Content-Type':'application/json'}:headers,method:body?'POST':'GET',body:body?JSON.stringify(body):undefined,cache:'no-store'});if(!r.ok){let msg='Действие недоступно. Попробуй ещё раз.';try{const d=await r.json();msg=d.message||d.error||msg;}catch(_){}const error=Error(msg);error.status=r.status;throw error;}return r.json();}
function showRound(round,total=5){$('round').textContent=(round+1)+' / '+total;document.querySelectorAll('#rounds i').forEach((el,i)=>{el.classList.toggle('done',i<round);el.classList.toggle('active',i===round);});}
function setPlaying(playing){$('playText').textContent=playing?'Пауза':audio.ended?'Повторить':'Слушать';$('playIcon').innerHTML=playing?'<path d="M9 5v14M15 5v14"/>':'<path d="m8 5 12 7-12 7z"/>';}
function update(){const ratio=audio.duration>0?Math.min(1,audio.currentTime/audio.duration):0;bars.forEach((b,i)=>b.classList.toggle('played',i<Math.round(ratio*bars.length)));seek.value=String(Math.round(ratio*1000));$('elapsed').textContent=time(audio.currentTime);if(Number.isFinite(audio.duration))$('total').textContent=time(Math.round(audio.duration));}
function tick(){update();if(!audio.paused&&!audio.ended)frame=requestAnimationFrame(tick);}
function clearMedia(){mediaSeq++;audio.pause();audio.removeAttribute('src');audio.load();if(mediaUrl)URL.revokeObjectURL(mediaUrl);mediaUrl='';mediaKey='';play.disabled=true;seek.disabled=true;setPlaying(false);update();}
async function loadClip(round,stage,replay=false){
  const key=[round,stage,replay].join(':');if(mediaKey===key)return;
  clearMedia();mediaKey=key;const seq=mediaSeq;
  $('fragment').textContent=replay?'Песня раскрыта':'Отрывок '+(stage+1);
  $('duration').textContent=stage<durations.length?durations[stage]+' сек.':'Полная песня';
  $('total').textContent=stage<durations.length?time(durations[stage]):'—';
  status.textContent='Загружаем отрывок…';
  try{const params=new URLSearchParams({g:String(g),r:String(round),s:String(stage),...(replay?{replay:'1'}:{})});
    const resp=await fetch('/api/miniapp/music/clip?'+params,{headers,cache:'no-store'});
    if(!resp.ok)throw Error('Отрывок недоступен. Попробуй ещё раз.');
    const blob=await resp.blob();if(seq!==mediaSeq||closed)return;
    mediaUrl=URL.createObjectURL(blob);audio.src=mediaUrl;play.disabled=false;status.textContent=replay?'Прослушай раскрытую песню':'Перемотка доступна внутри отрывка';
  }catch(e){if(seq===mediaSeq){mediaKey='';status.textContent=e.message;}}
}
seek.addEventListener('input',()=>{if(Number.isFinite(audio.duration)&&audio.duration>0){audio.currentTime=audio.duration*Number(seek.value)/1000;update();}});
play.addEventListener('click',async()=>{haptic();if(audio.paused){try{if(audio.ended)audio.currentTime=0;await audio.play();}catch{status.textContent='Не удалось воспроизвести. Попробуй ещё раз.';}}else audio.pause();});
audio.addEventListener('play',()=>{setPlaying(true);cancelAnimationFrame(frame);tick();});
audio.addEventListener('pause',()=>{cancelAnimationFrame(frame);setPlaying(false);update();});
audio.addEventListener('ended',()=>{cancelAnimationFrame(frame);setPlaying(false);update();});
audio.addEventListener('loadedmetadata',()=>{seek.disabled=false;update();});
audio.addEventListener('error',()=>{if(audio.getAttribute('src')){status.textContent='Не удалось воспроизвести отрывок.';mediaKey='';}});
function notice(text){$('duelNotice').hidden=!text;$('duelNotice').textContent=text||'';}
function render(s){
  const changed=state&&state.round!==s.round;
  if(changed)$('answer').value='';
  state=s;showRound(s.round,s.rounds);
  $('scoreboard').hidden=false;$('myScore').textContent=s.score;$('peerScore').textContent=s.partner_score;
  $('myAttempts').textContent=s.attempts+' / 5 попыток';$('peerAttempts').textContent=s.partner_attempts+' / 5 попыток';
  const active=s.connected&&s.status==='active', ended=s.status==='round_done'||s.status==='finished';
  const finished=s.status==='finished';
  $('answerPanel').hidden=!s.can_guess;$('controls').hidden=!(s.connected&&(active||s.can_next_round));
  $('nextClip').hidden=!s.can_advance;$('nextTrack').hidden=!s.can_next_round;
  $('stopGame').hidden=!(active||s.can_next_round);
  $('nextClip').textContent=s.partner_requested?(s.last_clip?'Согласиться и пропустить':'Слушать следующий отрывок'):s.requested&&s.partner_attempts>0?'Ждём собеседника…':s.last_clip?'Пропустить трек':'Следующий отрывок';
  $('nextClip').disabled=busy||(s.requested&&!s.partner_requested&&s.partner_attempts>0);
  $('nextTrack').disabled=busy;$('submitAnswer').disabled=busy;$('answer').disabled=busy;
  let n='';
  if(s.status==='cancelled')n='Игра завершена.';
  else if(!s.connected&&!finished)n='Собеседник вышел из диалога.';
  else if(active&&s.partner_attempts===0&&s.attempts>0)n='Собеседник не угадал. Вы ещё в игре!';
  else if(active&&s.partner_requested)n=s.last_clip?'Собеседник хочет пропустить трек.':'Собеседник хочет следующий отрывок.';
  else if(active&&s.requested)n='Запрос отправлен. Ждём согласия собеседника.';
  else if(active&&s.attempts===0)n='Попытки закончились. Собеседник ещё угадывает.';
  else if(finished)n=s.score===s.partner_score?'Игра завершена — ничья!':s.score>s.partner_score?'Игра завершена — вы победили!':'Игра завершена — собеседник победил.';
  notice(n);
  $('resultPanel').hidden=!s.reveal;
  if(s.reveal){$('resultTitle').textContent=s.reveal.artist+' — '+s.reveal.title;$('resultLabel').textContent=s.outcome==='win'?'Вы угадали!':s.outcome==='loss'?'Собеседник угадал':'Вы не угадали';$('resultDetail').textContent=s.outcome==='win'?'+'+s.reward+' 💎':ended?'Счёт '+s.score+':'+s.partner_score:'Дождись завершения раунда.';}
  $('musicCard').hidden=!(s.connected&&(active||ended)&& (s.reveal||s.can_guess));
  if(finished||s.status==='cancelled')clearInterval(timer);
  if(!$('musicCard').hidden){loadClip(s.round,s.reveal?s.reveal.stage:s.stage,!!s.reveal);}else if(mediaKey){clearMedia();}
}
async function refresh(){if(closed||busy||polling||replayOnly)return;polling=true;const rev=revision;try{const fresh=await api('state?g='+g);if(!closed&&!busy&&rev===revision)render(fresh);}catch(e){if(!closed&&!busy&&rev===revision){if(e.status===404&&state){render({...state,status:'cancelled',connected:false,can_guess:false,can_advance:false,can_next_round:false,reveal:null});notice('Игра завершена.');}else notice(e.message);}}finally{polling=false;}}
async function action(kind,answer){if(!state||busy||closed)return;revision++;busy=true;haptic();render(state);try{const d=await api('action',{g,r:state.round,s:state.stage,action:kind,...(answer?{answer}:{})});render(d.state);if(d.message)status.textContent=d.message;if(kind==='guess')$('answer').value='';}catch(e){status.textContent=e.message;}finally{busy=false;if(state)render(state);}}
$('answerForm').addEventListener('submit',e=>{e.preventDefault();const value=$('answer').value.trim();if(value)action('guess',value);});
$('nextClip').addEventListener('click',()=>action('skip'));
$('nextTrack').addEventListener('click',()=>action('next'));
$('stopGame').addEventListener('click',()=>{if(confirm('Завершить игру?'))action('stop');});
function shutdown(){closed=true;clearInterval(timer);cancelAnimationFrame(frame);clearMedia();}
function close(){shutdown();haptic();tg?.close();}
$('close').addEventListener('click',close);$('closeTop').addEventListener('click',close);
window.addEventListener('pagehide',shutdown);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')refresh();});
(async()=>{try{
 if(!tg?.initData)throw Error('Открой игру из сообщения бота.');
 if(!Number.isInteger(g)||g<=0||!Number.isInteger(initialRound)||initialRound<0||!Number.isInteger(initialStage)||initialStage<0)throw Error('Неверная игра.');
 if(replayOnly){showRound(initialRound);await loadClip(initialRound,initialStage,true);return;}
 if(qs.get('next')==='1'){try{await api('next',{g,r:initialRound,s:initialStage});}catch(_){}}
 await refresh();if(!state||!['finished','cancelled'].includes(state.status))timer=setInterval(refresh,1500);
}catch(e){status.textContent=e.message;}})();