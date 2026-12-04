/* 2026 Wrapped: isolated overlay, no chat or profile data leaves the app
 * until the user explicitly requests a share card. */
(() => {
  'use strict';
  const CAPTION = 'Мои итоги года в @AnonChatMgn_Bot';
  const DURATION = 6500;
  let initialized = false;
  window.initAnonWrapped = async ({request, apiBase, tg, toast, autoOpen}) => {
    if (initialized || !tg?.initData) return;
    initialized = true;
    let data;
    try { data = await request('/api/miniapp/wrapped'); } catch (_) { return; }
    if (!data?.available || !data.stats) return;
    const fmt = n => new Intl.NumberFormat('ru-RU').format(Math.max(0, Number(n) || 0));
    const s = data.stats;
    const style = document.createElement('style');
    style.textContent = `
      .aw26-entry{display:flex;width:100%;margin:12px 0;padding:16px 18px;align-items:center;justify-content:space-between;border:0;border-radius:20px;background:#ff4936;color:#fff;font:800 19px/1.2 system-ui,sans-serif;cursor:pointer;text-align:left}
      .aw26-entry span:last-child{font-size:27px}
      .aw26{position:fixed;inset:0;z-index:2147483000;display:flex;flex-direction:column;background:#ff4936;color:white;font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;transition:background .35s,color .35s;overflow:hidden;padding:max(14px,env(safe-area-inset-top),var(--tg-content-safe-area-inset-top,0px)) 20px max(16px,env(safe-area-inset-bottom),var(--tg-content-safe-area-inset-bottom,0px));box-sizing:border-box;touch-action:pan-y}
      .aw26[hidden]{display:none!important}.aw26 *{box-sizing:border-box}
      .aw26-bars{display:flex;gap:4px;padding-top:8px}.aw26-track{flex:1;height:3px;background:rgba(127,127,127,.35);border-radius:8px;overflow:hidden}.aw26-fill{height:100%;width:0;background:currentColor}
      .aw26-head,.aw26-foot{display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:12px;font-weight:800}.aw26-head{margin-top:12px}.aw26-foot{margin-top:auto}
      .aw26 button{font:inherit;cursor:pointer;color:inherit;touch-action:manipulation}.aw26-round{width:42px;height:42px;border:1px solid currentColor;border-radius:50%;background:transparent;font-size:22px!important;display:grid;place-items:center}
      .aw26-body{flex:1;min-height:0;display:flex;align-items:center;justify-content:center;text-align:center;padding:12px 0;overflow:auto;overscroll-behavior:contain}
      .aw26-slide{width:min(100%,520px);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px;padding:12px 0}
      .aw26-emoji{font-size:clamp(46px,12vh,78px);line-height:1.15}.aw26-num{font-size:clamp(44px,17vw,108px);line-height:.98;font-weight:950;letter-spacing:-.08em;max-width:100%;overflow-wrap:anywhere;animation:aw26-pop .72s cubic-bezier(.16,1,.3,1) both;font-variant-numeric:tabular-nums}
      .aw26-label{font-size:clamp(20px,5.5vw,32px);line-height:1.05;font-weight:850;letter-spacing:-.035em;animation:aw26-rise .5s .14s both}.aw26-intro{font-size:clamp(60px,23vw,130px);transform:rotate(-7deg);animation:aw26-intro .8s cubic-bezier(.16,1,.3,1) both}
      .aw26-tile{width:100%;display:flex;justify-content:space-between;align-items:center;gap:8px;background:#fff;color:#161616;border-radius:18px;padding:13px 15px;text-align:left;font-size:14px;font-weight:700;animation:aw26-rise .5s var(--delay,0s) both}.aw26-tile b{font-size:clamp(19px,6vw,29px);letter-spacing:-.05em;overflow-wrap:anywhere;text-align:right}
      .aw26-share{width:100%;border:0;border-radius:16px;background:white;color:#2647ff!important;font-size:16px!important;font-weight:850!important;padding:16px;margin-top:8px}.aw26-share:disabled{opacity:.6;cursor:wait}.aw26-caption{font-size:12px;opacity:.8}.aw26-status{font-size:13px;font-weight:650}.aw26-fallback{font-size:13px;color:inherit}
      .aw26-pause{background:transparent;border:0;font-size:12px!important;font-weight:800!important}
      @keyframes aw26-pop{0%{opacity:0;transform:scale(.6) translateY(28px)}65%{opacity:1;transform:scale(1.04)}100%{opacity:1;transform:scale(1)}}
      @keyframes aw26-rise{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:translateY(0)}}
      @keyframes aw26-intro{from{opacity:0;transform:scale(1.6) rotate(14deg)}to{opacity:1;transform:scale(1) rotate(-7deg)}}
      @media(max-height:560px){.aw26-slide{gap:9px}.aw26-emoji{font-size:38px}.aw26-tile{padding:9px 13px}.aw26-share{padding:11px}}
      @media(prefers-reduced-motion:reduce){.aw26,.aw26 *{animation:none!important;transition:none!important}}
    `;
    document.head.append(style);
    const entry = document.createElement('button');
    entry.type = 'button'; entry.className = 'aw26-entry';
    entry.innerHTML = '<span>Твои итоги 2026</span><span>🎉</span>';
    const home = document.querySelector('[data-page="home"] .hero');
    if (home) home.after(entry);
    const overlay = document.createElement('section');
    overlay.className = 'aw26'; overlay.hidden = true; overlay.setAttribute('role','dialog');
    overlay.setAttribute('aria-modal','true'); overlay.setAttribute('aria-label','Итоги года 2026');
    overlay.innerHTML = '<div class="aw26-bars"></div><header class="aw26-head"><span>АНОН МГН.</span><button type="button" class="aw26-round aw26-close" aria-label="Закрыть">×</button></header><div class="aw26-body"></div><footer class="aw26-foot"><button type="button" class="aw26-round aw26-prev" aria-label="Назад">‹</button><button type="button" class="aw26-pause">Пауза</button><button type="button" class="aw26-round aw26-next" aria-label="Далее">›</button></footer>';
    document.body.append(overlay);
    const q = sel => overlay.querySelector(sel);
    const stats = [
      {bg:'#2647ff',fg:'#fff',emoji:'💬',value:s.messages,label:'сообщений',tile:'💬 Сообщения'},
      {bg:'#ffbd19',fg:'#18120a',emoji:'🤝',value:s.dialogs,label:'диалогов',tile:'🤝 Диалоги'},
      {bg:'#f62c82',fg:'#fff',emoji:'🎮',value:s.games,label:'игр',tile:'🎮 Игры'},
      {bg:'#7939eb',fg:'#fff',emoji:'🔥',value:s.best_streak,label:'дней подряд',tile:'🔥 Лучшая серия'},
    ];
    const slides = [{bg:'#ff4936',fg:'#fff',intro:true}, ...stats, {bg:'#2647ff',fg:'#fff',final:true}];
    const bars = q('.aw26-bars');
    slides.forEach(() => {const t=document.createElement('div');t.className='aw26-track';t.innerHTML='<div class="aw26-fill"></div>';bars.append(t);});
    const fills = [...bars.querySelectorAll('.aw26-fill')];
    let index=0, elapsed=0, last=0, paused=false, raf=0, countRaf=0, focusBefore=null, prevOverflow='', originalInert=false;
    const app = document.getElementById('app');
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    const vibrate = () => {try {tg.HapticFeedback?.selectionChanged();} catch (_) {}};
    function render(n) {
      index=Math.max(0,Math.min(slides.length-1,n)); elapsed=0; last=0;
      cancelAnimationFrame(countRaf);
      const slide=slides[index], body=q('.aw26-body');
      overlay.style.background=slide.bg;overlay.style.color=slide.fg;
      fills.forEach((f,j)=>f.style.width=j<index||slide.final&&j===index?'100%':'0%');
      q('.aw26-prev').disabled=index===0;q('.aw26-next').disabled=!!slide.final;
      q('.aw26-pause').hidden=!!slide.final;
      if(slide.intro) body.innerHTML='<div class="aw26-slide"><div class="aw26-label">Твой год в АНОНЕ.</div><div class="aw26-num aw26-intro">2026</div><div class="aw26-emoji">👀</div></div>';
      else if(slide.final) {
        body.innerHTML='<div class="aw26-slide"><div class="aw26-label" style="font-size:40px">МОЙ 2026.</div>'+stats.map((item,j)=>'<div class="aw26-tile" style="--delay:'+j*.07+'s"><span>'+item.tile+'</span><b>'+fmt(item.value)+(j===3?' дн.':'')+'</b></div>').join('')+'<button type="button" class="aw26-share">Поделиться в Stories</button><div class="aw26-caption">'+CAPTION+'</div><div class="aw26-status" role="status" hidden></div><a class="aw26-fallback" hidden target="_blank" rel="noopener noreferrer">Открыть картинку</a></div>';
        q('.aw26-share').onclick=share;
      } else {
        body.innerHTML='<div class="aw26-slide"><div class="aw26-emoji">'+slide.emoji+'</div><div class="aw26-num">0</div><div class="aw26-label">'+slide.label+'</div></div>';
        const el=q('.aw26-num'), value=Math.max(0,Number(slide.value)||0);
        const start=performance.now();
        function count(t){const p=reduced?1:Math.min(1,(t-start)/1050);el.textContent=fmt(Math.round(value*(1-(1-p)**3)));if(p<1)countRaf=requestAnimationFrame(count);}
        countRaf=requestAnimationFrame(count);
      }
    }
    function tick(t){
      if(last&&!paused&&!document.hidden&&!slides[index].final){
        elapsed+=Math.min(100,t-last);fills[index].style.width=Math.min(100,elapsed/DURATION*100)+'%';
        if(elapsed>=DURATION)render(index+1);
      }
      last=t;if(!overlay.hidden)raf=requestAnimationFrame(tick);
    }
    function close(){
      if(overlay.hidden)return;
      overlay.hidden=true;cancelAnimationFrame(raf);cancelAnimationFrame(countRaf);
      document.body.style.overflow=prevOverflow;if(app)app.inert=originalInert;
      focusBefore?.focus?.();
    }
    function open(){
      if(!overlay.hidden)return;
      focusBefore=document.activeElement;prevOverflow=document.body.style.overflow;
      if(app){originalInert=app.inert;app.inert=true;}
      document.body.style.overflow='hidden';overlay.hidden=false;paused=!!reduced;
      q('.aw26-pause').textContent=paused?'Продолжить':'Пауза';render(0);q('.aw26-close').focus();raf=requestAnimationFrame(tick);
    }
    function move(delta){vibrate();render(index+delta);}
    async function share(){
      const button=q('.aw26-share');if(!button||button.disabled)return;
      button.disabled=true;button.textContent='Готовим картинку…';
      const status=q('.aw26-status');
      const message=text=>{if(status){status.textContent=text;status.hidden=!text;}else toast?.(text);};
      message('');
      try{
        const result=await request('/api/miniapp/wrapped/share',{method:'POST',body:'{}'});
        if(!overlay.contains(button)||overlay.hidden)return;
        if(!/^\/api\/miniapp\/wrapped\/story\/[A-Za-z0-9_.-]+\.png$/.test(result.media_url||''))throw Error('Картинка недоступна');
        const url=new URL(apiBase+result.media_url,location.origin);
        if(url.protocol!=='https:')throw Error('Для Stories требуется HTTPS');
        const fallback=q('.aw26-fallback');fallback.href=url.href;fallback.hidden=false;
        if(typeof tg.shareToStory==='function'&&(!tg.isVersionAtLeast||tg.isVersionAtLeast('7.8'))){
          try{tg.shareToStory(url.href,{text:CAPTION});}
          catch(_){message('Открой картинку и добавь её в Stories вручную');}
        }else if(typeof tg.downloadFile==='function'&&tg.isVersionAtLeast?.('8.0')){
          tg.downloadFile({url:url.href,file_name:'anon-mgn-2026.png'});message('Добавь картинку в Stories вручную');
        }else{message('Открой картинку и добавь её в Stories вручную');}
      }catch(e){message(e.message||'Не удалось подготовить картинку');}
      finally{if(overlay.contains(button)){button.disabled=false;button.textContent='Поделиться в Stories';}}
    }
    q('.aw26-close').onclick=close;q('.aw26-prev').onclick=()=>move(-1);q('.aw26-next').onclick=()=>move(1);
    q('.aw26-pause').onclick=()=>{paused=!paused;q('.aw26-pause').textContent=paused?'Продолжить':'Пауза';};
    q('.aw26-body').onclick=e=>{if(e.target.closest('button,a')||slides[index].final)return;move(e.clientX<innerWidth*.3?-1:1);};
    let touchX=null;
    q('.aw26-body').addEventListener('touchstart',e=>{touchX=e.changedTouches[0].clientX;},{passive:true});
    q('.aw26-body').addEventListener('touchend',e=>{if(touchX===null||e.target.closest('button,a'))return;const delta=e.changedTouches[0].clientX-touchX;touchX=null;if(Math.abs(delta)>65){e.preventDefault();move(delta>0?-1:1);}},{passive:false});
    overlay.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();close();}else if(e.key==='ArrowRight')move(1);else if(e.key==='ArrowLeft')move(-1);else if(e.key==='Tab'){const items=[...overlay.querySelectorAll('button:not([disabled]):not([hidden]),a:not([hidden])')];if(e.shiftKey&&document.activeElement===items[0]){e.preventDefault();items.at(-1)?.focus();}else if(!e.shiftKey&&document.activeElement===items.at(-1)){e.preventDefault();items[0]?.focus();}}});
    window.closeAnonWrapped = () => {if(overlay.hidden)return false;close();return true;};
    entry.onclick=open;if(autoOpen())open();
  };
})();
