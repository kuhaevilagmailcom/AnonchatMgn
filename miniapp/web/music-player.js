// Suppress page pinch/double-tap zoom where the Telegram WebView permits it.
for (const name of ['gesturestart','gesturechange','gestureend']) {
  document.addEventListener(name,e=>{if(e.cancelable)e.preventDefault();},{passive:false});
}
document.addEventListener('touchmove',e=>{if(e.touches.length>1&&e.cancelable)e.preventDefault();},{passive:false});
document.addEventListener('wheel',e=>{if(e.ctrlKey&&e.cancelable)e.preventDefault();},{passive:false});
const tg=window.Telegram?.WebApp;
const qs=new URLSearchParams(location.search);
const $=id=>document.getElementById(id);
const audio=$('audio'), play=$('play'), seek=$('seek'), status=$('status');
const durations=[1,3,5,10,15,30];
const guessList=$('guessList');
const guessRows=Array.from({length:6},()=>{const el=document.createElement('div');el.className='guess-row';guessList.append(el);return el;});
$('sound').addEventListener('click',()=>{audio.muted=!audio.muted;const label=audio.muted?'Включить звук':'Выключить звук';$('sound').title=label;$('sound').setAttribute('aria-label',label);$('soundIcon').innerHTML=audio.muted?'<path d="M11 5 6 9H3v6h3l5 4zM16 9l5 6m0-6-5 6"/>':'<path d="M11 5 6 9H3v6h3l5 4zM15 9a4 4 0 0 1 0 6M18 5a9 9 0 0 1 0 14"/>';});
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
function showRound(round,total=5){$('round').textContent=(round+1)+' / '+total;}
function setPlaying(playing){const label=playing?'Пауза':audio.ended?'Повторить':'Слушать';play.setAttribute('aria-label',label);play.title=label;$('playIcon').innerHTML=playing?'<path d="M8 5h3v14H8zM14 5h3v14h-3z"/>':'<path d="m8 5 12 7-12 7z"/>';}
function update(){const ratio=audio.duration>0?Math.min(1,audio.currentTime/audio.duration):0;$('seekFill').style.width=(ratio*100)+'%';seek.value=String(Math.round(ratio*1000));$('elapsed').textContent=time(audio.currentTime);if(Number.isFinite(audio.duration))$('total').textContent=time(Math.round(audio.duration));}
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
    mediaUrl=URL.createObjectURL(blob);audio.src=mediaUrl;play.disabled=false;status.textContent='';
  }catch(e){if(seq===mediaSeq){mediaKey='';status.textContent=e.message;}}
}
seek.addEventListener('input',()=>{if(Number.isFinite(audio.duration)&&audio.duration>0){audio.currentTime=audio.duration*Number(seek.value)/1000;update();}});
play.addEventListener('click',async()=>{haptic();if(audio.paused){try{if(audio.ended)audio.currentTime=0;await audio.play();}catch{status.textContent='Не удалось воспроизвести. Попробуй ещё раз.';}}else audio.pause();});
audio.addEventListener('play',()=>{setPlaying(true);cancelAnimationFrame(frame);tick();});
audio.addEventListener('pause',()=>{cancelAnimationFrame(frame);setPlaying(false);update();});
audio.addEventListener('ended',()=>{cancelAnimationFrame(frame);setPlaying(false);update();});
audio.addEventListener('loadedmetadata',()=>{seek.disabled=false;update();});
audio.addEventListener('error',()=>{if(audio.getAttribute('src')){status.textContent='Не удалось воспроизвести отрывок.';mediaKey='';}});
const answerInput=$('answer'),suggestions=$('trackSuggestions');
let suggestionTimer=null,suggestionRevision=0,suggestionItems=[],suggestionCursor=-1;
function closeSuggestions(){clearTimeout(suggestionTimer);suggestionRevision++;suggestionItems=[];suggestionCursor=-1;suggestions.replaceChildren();suggestions.hidden=true;answerInput.setAttribute('aria-expanded','false');answerInput.removeAttribute('aria-activedescendant');}
function chooseTrack(i){const item=suggestionItems[i];if(!item||!state?.can_guess||busy)return;answerInput.value=item.artist+' — '+item.title;closeSuggestions();syncAnswerButton();answerInput.focus({preventScroll:true});}
function highlightTrack(i,scroll=true){suggestionCursor=i;Array.from(suggestions.children).forEach((el,j)=>el.setAttribute('aria-selected',String(j===i)));const el=suggestions.children[i];if(el){answerInput.setAttribute('aria-activedescendant',el.id);if(scroll){const top=el.offsetTop,bottom=top+el.offsetHeight;if(top<suggestions.scrollTop)suggestions.scrollTop=top;else if(bottom>suggestions.scrollTop+suggestions.clientHeight)suggestions.scrollTop=bottom-suggestions.clientHeight;}}else answerInput.removeAttribute('aria-activedescendant');}
function syncAnswerButton(){
  const hasText=!!answerInput.value.trim(),canAnswer=!!state?.can_guess&&hasText;
  $('submitAnswer').hidden=!canAnswer;$('submitAnswer').disabled=busy||!canAnswer;
  $('nextClip').hidden=!state?.can_advance||canAnswer;
}
function showSuggestions(items){
  suggestionItems=items;suggestionCursor=-1;suggestions.replaceChildren();
  items.forEach((item,i)=>{
    const button=document.createElement('button');button.type='button';button.className='track-option';button.id='track-option-'+i;
    button.setAttribute('role','option');button.setAttribute('aria-selected','false');
    button.textContent=item.artist+' — '+item.title;button.title=button.textContent;
    button.addEventListener('pointerdown',e=>{if(e.pointerType==='mouse')e.preventDefault();});
    button.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse')highlightTrack(i,false);});
    button.addEventListener('click',()=>chooseTrack(i));suggestions.append(button);
  });
  suggestions.hidden=!items.length;answerInput.setAttribute('aria-expanded',String(!!items.length));
  if(items.length){suggestions.scrollTop=0;highlightTrack(0,false);}
}
answerInput.addEventListener('input',()=>{closeSuggestions();syncAnswerButton();const q=answerInput.value.trim();if(q.length<2||!state?.can_guess||busy)return;const rev=suggestionRevision,round=state.round;suggestionTimer=setTimeout(async()=>{try{const d=await api('suggest?'+new URLSearchParams({g:String(g),q}));if(rev===suggestionRevision&&state?.can_guess&&state.round===round&&answerInput.value.trim()===q&&!busy&&!closed)showSuggestions(d.tracks||[]);}catch(_){}},180);});
answerInput.addEventListener('keydown',e=>{if(suggestions.hidden)return;if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();const step=e.key==='ArrowDown'?1:-1;highlightTrack(suggestionCursor<0?(step>0?0:suggestionItems.length-1):(suggestionCursor+step+suggestionItems.length)%suggestionItems.length);}else if(e.key==='Enter'&&suggestionCursor>=0){e.preventDefault();chooseTrack(suggestionCursor);}else if(e.key==='Escape'){e.preventDefault();closeSuggestions();}});
document.addEventListener('pointerdown',e=>{if(!e.target.closest('#answerPanel')&&!e.target.closest('#submitAnswer'))closeSuggestions();});
$('answerHelp').addEventListener('click',()=>{const message='Напиши исполнителя и название песни или просто название. Например: макан — асфальт 8. Выбери песню в списке и нажми «Ответить».';try{if(tg?.showAlert){tg.showAlert(message);return;}}catch(_){}status.textContent=message;});
function renderGuesses(s){
  $('guessArea').hidden=false;
  const wrong=Math.max(0,5-s.attempts),history=s.guesses||[],revealed=s.reveal,correct=s.outcome==='win';
  guessRows.forEach((el,i)=>{
    let kind='',text='',icon='';
    if(i<5&&i<wrong){kind='wrong';text=history[i]||'Неверный ответ';icon=text==='Пропуск'?'<path d="m6 5 10 7-10 7zM19 5v14"/>':'<path d="m7 7 10 10M17 7 7 17"/>';}
    else if(i<5&&i===wrong&&correct&&revealed){kind='correct';text=revealed.artist+' — '+revealed.title;icon='<path d="m5 12 4 4L19 6"/>';}
    else if(i<5&&i===wrong&&s.can_guess){kind='current';}
    else if(i===5){kind=revealed?'revealed':'result-empty';text=revealed?(correct?'Угадано!':revealed.artist+' — '+revealed.title):'';icon=revealed?'<path d="M9 18V5l12-2v13M9 18a3 3 0 1 1-3-3c1.7 0 3 1.3 3 3M21 16a3 3 0 1 1-3-3c1.7 0 3 1.3 3 3"/>':'';}
    const signature=[kind,text].join('|');if(el.dataset.value===signature)return;el.dataset.value=signature;
    el.className='guess-row '+kind;el.replaceChildren();if(icon){const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 24 24');svg.innerHTML=icon;el.append(svg);}const label=document.createElement('span');label.textContent=text;el.append(label);
  });
}
function notice(text){$('duelNotice').hidden=!text;$('duelNotice').textContent=text||'';}
function render(s){
  const changed=state&&state.round!==s.round;
  if(changed){answerInput.value='';closeSuggestions();}
  if(!s.can_guess)closeSuggestions();
  state=s;showRound(s.round,s.rounds);renderGuesses(s);
  $('categoryName').textContent=s.category&&s.category!=='Все песни'?s.category.toUpperCase():'УГАДАЙ ПЕСНЮ';
  $('scoreboard').hidden=false;$('myScore').textContent=s.score;$('peerScore').textContent=s.partner_score;
  $('myAttempts').textContent=s.attempts+' / 5 попыток';$('peerAttempts').textContent=s.partner_attempts+' / 5 попыток';
  const active=s.connected&&s.status==='active', ended=s.status==='round_done'||s.status==='finished';
  const finished=s.status==='finished';
  $('answerPanel').hidden=!s.can_guess;$('controls').hidden=!(s.connected&&(active||s.can_next_round));
  $('nextClip').hidden=!s.can_advance;$('nextTrack').hidden=!s.can_next_round;
  $('nextClip').textContent=s.last_clip?(s.requested?'Ожидание…':s.partner_requested?'Подтвердить':'Пропустить трек'):'Пропустить';
  $('nextClip').disabled=busy||!s.can_advance||s.requested;
  $('nextTrack').disabled=busy;$('answer').disabled=busy;syncAnswerButton();
  let n='';
  if(s.status==='cancelled')n='Игра завершена.';
  else if(!s.connected&&!finished)n='Собеседник вышел из диалога.';
  else if(active&&s.partner_requested)n='Собеседник хочет пропустить трек. Можешь угадывать дальше или подтвердить.';
  else if(active&&s.requested)n='Ждём подтверждения собеседника. Раунд продолжается.';
  else if(active&&s.partner_attempts===0&&s.attempts>0)n='Собеседник не угадал. Вы ещё в игре!';
  else if(active&&s.attempts===0)n='Попытки закончились. Собеседник ещё угадывает.';
  else if(finished)n=s.score===s.partner_score?'Игра завершена — ничья!':s.score>s.partner_score?'Игра завершена — вы победили!':'Игра завершена — собеседник победил.';
  notice(n);
  $('resultPanel').hidden=!s.reveal;
  $('resultTitle').hidden=true;
  if(s.reveal){$('resultTitle').textContent=s.reveal.artist+' — '+s.reveal.title;$('resultLabel').textContent=s.outcome==='win'?'Вы угадали!':s.outcome==='loss'?'Собеседник угадал':'Вы не угадали';$('resultDetail').textContent=s.outcome==='win'?'+'+s.reward+' 💎':ended?'Счёт '+s.score+':'+s.partner_score:'Дождись завершения раунда.';}
  $('musicCard').hidden=!(s.connected&&(active||ended)&& (s.reveal||s.can_guess));
  if(finished||s.status==='cancelled')clearInterval(timer);
  if(!$('musicCard').hidden){loadClip(s.round,s.reveal?s.reveal.stage:s.stage,!!s.reveal);}else if(mediaKey){clearMedia();}
}
async function refresh(){if(closed||busy||polling||replayOnly)return;polling=true;const rev=revision;try{const fresh=await api('state?g='+g);if(!closed&&!busy&&rev===revision)render(fresh);}catch(e){if(!closed&&!busy&&rev===revision){if(e.status===404&&state){render({...state,status:'cancelled',connected:false,can_guess:false,can_advance:false,can_next_round:false,reveal:null});notice('Игра завершена.');}else notice(e.message);}}finally{polling=false;}}
async function action(kind,answer){if(!state||busy||closed)return;closeSuggestions();revision++;busy=true;haptic();render(state);try{const d=await api('action',{g,r:state.round,s:state.stage,action:kind,...(answer?{answer}:{})});render(d.state);if(d.message)status.textContent=d.message;if(kind==='guess')$('answer').value='';}catch(e){status.textContent=e.message;}finally{busy=false;if(state)render(state);}}
$('answerForm').addEventListener('submit',e=>{e.preventDefault();if(!state?.can_guess||busy)return;const value=answerInput.value.trim();if(!value)return;const item=!suggestions.hidden?suggestionItems[suggestionCursor]:null;action('guess',item?item.artist+' — '+item.title:value);});
$('nextClip').addEventListener('click',()=>action('skip'));
$('nextTrack').addEventListener('click',()=>action('next'));
function shutdown(){closeSuggestions();closed=true;clearInterval(timer);cancelAnimationFrame(frame);clearMedia();}
function close(){shutdown();haptic();tg?.close();}
$('closeTop').addEventListener('click',close);
window.addEventListener('pagehide',shutdown);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')refresh();});
(async()=>{try{
 if(!tg?.initData)throw Error('Открой игру из сообщения бота.');
 if(!Number.isInteger(g)||g<=0||!Number.isInteger(initialRound)||initialRound<0||!Number.isInteger(initialStage)||initialStage<0)throw Error('Неверная игра.');
 if(replayOnly){showRound(initialRound);$('guessArea').hidden=true;document.querySelector('.music-opponent').hidden=true;await loadClip(initialRound,initialStage,true);return;}
 await refresh();if(!state||!['finished','cancelled'].includes(state.status))timer=setInterval(refresh,1500);
}catch(e){status.textContent=e.message;}})();