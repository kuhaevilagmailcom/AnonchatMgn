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
      .aw26-entry{display:flex;width:100%;margin:12px 0;padding:16px;align-items:center;justify-content:space-between;border:1px solid #34282f;border-radius:14px;background:#1a1418;color:#f5b0db;font:700 16px/1.2 system-ui,sans-serif;cursor:pointer;text-align:left}
      .aw26{position:fixed;inset:0;z-index:2147483000;display:flex;flex-direction:column;background:#101012;color:#f9f7f5;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;overflow:hidden;padding:max(12px,env(safe-area-inset-top),var(--tg-content-safe-area-inset-top,0px)) max(16px,calc((100vw - 420px)/2)) max(14px,env(safe-area-inset-bottom),var(--tg-content-safe-area-inset-bottom,0px));box-sizing:border-box;touch-action:pan-y}
      .aw26[hidden]{display:none!important}.aw26 *{box-sizing:border-box}.aw26 [hidden]{display:none!important}
      .aw26-bars{display:flex;gap:4px;padding-top:6px;flex-shrink:0}.aw26-track{flex:1;height:2px;background:#ffffff20;border-radius:2px;overflow:hidden}.aw26-fill{height:100%;width:0;background:#f5b0db}
      .aw26-head,.aw26-foot{display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:12px;font-weight:650;flex-shrink:0}.aw26-head{margin-top:8px;letter-spacing:.04em}.aw26-foot{margin-top:4px;padding-top:9px;border-top:1px solid #29282b}
      .aw26 button{font:inherit;cursor:pointer;color:inherit;touch-action:manipulation}.aw26-round{width:40px;height:40px;border:0;border-radius:10px;background:#222225;font-size:24px!important;display:grid;place-items:center;line-height:1}.aw26-round:disabled{opacity:.3}
      .aw26-body{flex:1;min-height:0;display:flex;align-items:flex-start;justify-content:center;text-align:left;padding:12px 0;overflow:auto;overscroll-behavior:contain}
      .aw26-slide{width:100%;max-width:420px;display:flex;flex-direction:column;align-items:stretch;justify-content:center;gap:14px;padding:4px 0;margin:auto 0;min-width:0}
      .aw26-kicker{font-size:11px;font-weight:650;color:#a6a2a7;letter-spacing:.12em;text-transform:uppercase}
      .aw26-heading{font-size:clamp(32px,10vw,48px);font-weight:950;letter-spacing:-.065em;-webkit-text-stroke:.35px currentColor;line-height:1.04;margin:0;color:#f9f7f5;animation:aw26-title .58s cubic-bezier(.16,1,.3,1) both}
      .aw26-intro-card{aspect-ratio:1/1.05;border-radius:24px;background:#f4a8d5;color:#20121c;padding:22px;display:flex;flex-direction:column;justify-content:space-between;animation:aw26-card .78s cubic-bezier(.16,1,.3,1) both}
      .aw26-intro-card .aw26-intro-year{font-size:clamp(72px,23vw,126px);font-weight:950;-webkit-text-stroke:1.1px currentColor;line-height:.85;animation:aw26-title .8s .15s both;letter-spacing:-.09em;font-variant-numeric:tabular-nums}
      .aw26-intro-card .aw26-intro-title{font-size:clamp(24px,8vw,40px);font-weight:950;-webkit-text-stroke:.5px currentColor;line-height:1.04;letter-spacing:-.05em;animation:aw26-title .65s .08s both}
      .aw26-intro-card .aw26-intro-mark{font-size:clamp(50px,16vw,76px);line-height:1;animation:aw26-emoji .75s .1s both}
      .aw26-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;width:100%;min-width:0}
      .aw26-grid.final{grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}
      .aw26-tile{container-type:inline-size;aspect-ratio:1;min-width:0;min-height:0;display:flex;flex-direction:column;align-items:flex-start;justify-content:space-between;gap:3px;background:#242426;color:#f8f6f3;border-radius:16px;padding:12px;text-align:left;animation:aw26-card .68s var(--delay,0s) cubic-bezier(.16,1,.3,1) both;transform-origin:center;overflow:hidden}
      .aw26-tile.accent{background:#f4a8d5;color:#20121c}.aw26-tile.paper{background:#ece8e1;color:#171719}
      .aw26-tile .aw26-icon{font-size:clamp(30px,13vw,56px);font-size:clamp(30px,35cqw,56px);line-height:1;display:block;transform-origin:50% 70%;animation:aw26-emoji .68s calc(var(--delay,0s) + .12s) both}
      .aw26-tile .aw26-value{display:block;width:100%;font-size:clamp(22px,9vw,46px);font-size:clamp(14px,32cqw,52px);line-height:1;font-weight:950;-webkit-text-stroke:.55px currentColor;letter-spacing:-.075em;white-space:nowrap;font-variant-numeric:tabular-nums}
      .aw26-tile .aw26-value.long{font-size:clamp(10px,23cqw,39px)}.aw26-tile .aw26-value.xlong{font-size:clamp(8px,12cqw,22px)}
      .aw26-tile small{font-size:13px;font-size:clamp(10px,12cqw,15px);font-weight:750;line-height:1.12;letter-spacing:-.015em;overflow-wrap:normal;word-break:normal;display:block}
      .aw26-tile small em{display:block;font-size:.82em;font-style:normal;opacity:.76;margin-top:2px}
      .aw26-grid.final .aw26-tile{border-radius:11px;padding:8px;gap:2px}
      .aw26-grid.final .aw26-icon{font-size:clamp(20px,29cqw,32px);line-height:1}
      .aw26-grid.final .aw26-value{font-size:clamp(12px,30cqw,34px);-webkit-text-stroke:.3px currentColor}.aw26-grid.final .aw26-value.long{font-size:clamp(9px,20cqw,24px)}.aw26-grid.final .aw26-value.xlong{font-size:clamp(7px,12cqw,15px)}
      .aw26-grid.final .aw26-tile small{font-size:clamp(9px,14cqw,12px);line-height:1.08}
      .aw26-slide.final{gap:9px;padding:0}
      .aw26-share{width:100%;border:0;border-radius:13px;background:#f4a8d5;color:#20121c!important;font-size:15px!important;font-weight:750!important;padding:14px;margin-top:2px}
      .aw26-share:disabled{opacity:.6;cursor:wait}.aw26-caption{font-size:11px;color:#a6a2a7;text-align:center}.aw26-status{font-size:13px;font-weight:600}.aw26-fallback{font-size:13px;color:inherit}
      .aw26-pause{background:transparent;border:0;font-size:12px!important;font-weight:650!important;color:#aaa5ab!important;padding:10px}
      @keyframes aw26-title{0%{opacity:0;transform:translateY(15px);clip-path:inset(0 0 100% 0)}100%{opacity:1;transform:none;clip-path:inset(0)}}
      @keyframes aw26-card{0%{opacity:0;transform:translateY(16px) scale(.91)}65%{opacity:1;transform:translateY(-1px) scale(1.015)}100%{opacity:1;transform:none}}
      @keyframes aw26-emoji{0%{opacity:0;transform:scale(.55)}65%{opacity:1;transform:scale(1.13)}100%{opacity:1;transform:scale(1)}}
      @media(max-width:350px){.aw26-grid.final .aw26-tile{padding:6px;border-radius:9px}.aw26-grid.final .aw26-icon{font-size:21px}.aw26-grid.final .aw26-tile small{font-size:9px}}
      @media(max-height:650px){.aw26-slide{gap:9px}.aw26-grid:not(.final){max-width:310px;align-self:center}.aw26-grid.final{max-width:320px;align-self:center}.aw26-share{padding:11px}}
      @media(prefers-reduced-motion:reduce){.aw26,.aw26 *{animation:none!important;transition:none!important}}
    `;
    document.head.append(style);
    const entry = document.createElement('button');
    entry.type = 'button'; entry.className = 'aw26-entry';
    entry.innerHTML = '<span>Итоги года · 2026</span><span aria-hidden="true">→</span>';
    const home = document.querySelector('[data-page="home"] .hero');
    if (home) home.after(entry);
    const overlay = document.createElement('section');
    overlay.className = 'aw26'; overlay.hidden = true; overlay.setAttribute('role','dialog');
    overlay.setAttribute('aria-modal','true'); overlay.setAttribute('aria-label','Итоги года 2026');
    overlay.innerHTML = '<div class="aw26-bars"></div><header class="aw26-head"><span>АНОН МГН.</span><button type="button" class="aw26-round aw26-close" aria-label="Закрыть">×</button></header><div class="aw26-body"></div><footer class="aw26-foot"><button type="button" class="aw26-round aw26-prev" aria-label="Назад">‹</button><button type="button" class="aw26-pause">Пауза</button><button type="button" class="aw26-round aw26-next" aria-label="Далее">›</button></footer>';
    document.body.append(overlay);
    const q = sel => overlay.querySelector(sel);
    const stats = [
      {emoji:'💬',value:s.messages,label:'Сообщения'},
      {emoji:'🤝',value:s.dialogs,label:'Диалоги'},
      {emoji:'❤️',value:s.ratings,label:'Лайки'},
      {emoji:'👋',value:s.referrals,label:'Приглашения'},
      {emoji:'🎮',value:s.games,label:'Игры'},
      {emoji:'⚔️',value:s.battle_games,label:'Битва мнений'},
      {emoji:'🎯',value:s.number_games,label:'Числа'},
      {emoji:'🏆',value:s.achievements,label:'Достижения'},
      {emoji:'🔥',value:s.best_streak,label:'Серия, дни'},
      {emoji:'📅',value:s.member_days,label:'В АНОНЕ, дни'},
      {emoji:'⏳',value:s.longest_minutes,label:'Рекорд, мин',sub:'90 дней'},
      {emoji:'🕒',value:s.total_minutes,label:'Общение, мин',sub:'90 дней'},
    ];
    const slides = [
      {intro:true},
      {heading:'Общение',items:stats.slice(0,4)},
      {heading:'Игры',items:stats.slice(4,8)},
      {heading:'Активность',items:stats.slice(8,12)},
      {final:true,items:stats},
    ];
    function valueClass(text){
      return text.length>8?' xlong':text.length>4?' long':'';
    }
    function grid(items,final=false){
      return '<div class="aw26-grid'+(final?' final':'')+'">'+items.map((item,j)=>{
        const value=Math.max(0,Number(item.value)||0), formatted=fmt(value);
        const tone=j===0?' accent':j===1?' paper':'';
        return '<div class="aw26-tile'+tone+'" style="--delay:'+j*(final ? .045 : .105)+'s">'+
          '<span class="aw26-icon" aria-hidden="true">'+item.emoji+'</span>'+
          '<b class="aw26-value'+valueClass(formatted)+'" data-aw-value="'+value+'">'+(final?formatted:'0')+'</b>'+
          '<small>'+item.label+(item.sub?'<em>'+item.sub+'</em>':'')+'</small></div>';
      }).join('')+'</div>';
    }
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
      overlay.dataset.step=String(index);
      fills.forEach((f,j)=>f.style.width=j<index||slide.final&&j===index?'100%':'0%');
      q('.aw26-prev').disabled=index===0;q('.aw26-next').disabled=!!slide.final;
      q('.aw26-pause').hidden=!!slide.final;
      if(slide.intro) body.innerHTML='<div class="aw26-slide"><div class="aw26-kicker">01 / 05</div><div class="aw26-intro-card"><span class="aw26-intro-mark">💬</span><div class="aw26-intro-title">Твой год<br>в АНОНЕ</div><div class="aw26-intro-year">2026</div></div></div>';
      else if(slide.final) {
        body.innerHTML='<div class="aw26-slide final"><div class="aw26-kicker">05 / 05</div><h2 class="aw26-heading">Мой 2026</h2>'+grid(stats,true)+'<button type="button" class="aw26-share">Поделиться в Stories</button><div class="aw26-caption">'+CAPTION+'</div><div class="aw26-status" role="status" hidden></div><a class="aw26-fallback" hidden target="_blank" rel="noopener noreferrer">Открыть картинку</a></div>';
        q('.aw26-share').onclick=share;
      } else {
        body.innerHTML='<div class="aw26-slide"><div class="aw26-kicker">0'+(index+1)+' / 05</div><h2 class="aw26-heading">'+slide.heading+'</h2>'+grid(slide.items)+'</div>';
        const counters=[...body.querySelectorAll('[data-aw-value]')];
        const start=performance.now();
        function count(t){
          let unfinished=false;
          counters.forEach((el,j)=>{
            const p=reduced?1:Math.max(0,Math.min(1,(t-start-j*105-160)/1050));
            el.textContent=fmt(Math.round(Number(el.dataset.awValue)*(1-(1-p)**4)));
            if(p<1)unfinished=true;
          });
          if(unfinished)countRaf=requestAnimationFrame(count);
        }
        countRaf=requestAnimationFrame(count);
      }
      body.scrollTop=0;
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
