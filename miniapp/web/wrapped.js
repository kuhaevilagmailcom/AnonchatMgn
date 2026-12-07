/* 2026 Wrapped — one full-screen story per metric. */
(() => {
  'use strict';
  const CAPTION = 'Мои итоги года в @AnonChatMgn_Bot';
  const DURATION = 5200;
  let initialized = false;
  window.initAnonWrapped = async ({request, apiBase, tg, toast, autoOpen}) => {
    if (initialized || !tg?.initData) return;
    initialized = true;
    let data;
    try { data = await request('/api/miniapp/wrapped'); } catch (_) { return; }
    if (!data?.available || !data.stats) {
      if(tg.initDataUnsafe?.start_param==='wrapped2026')toast?.(data?.seen?'Вы уже посмотрели итоги года':'Итоги года пока недоступны');
      return;
    }
    const fmt = n => new Intl.NumberFormat('ru-RU').format(Math.max(0,Number(n)||0));
    const s = data.stats, d=data.details||{};
    const style = document.createElement('style');
    style.textContent = `
      .aw26-entry{display:flex;width:100%;margin:12px 0;padding:16px;justify-content:center;align-items:center;border:0;border-radius:16px;background:#f4a8d5;color:#20121c;font:800 17px/1.2 system-ui,sans-serif;cursor:pointer;text-align:center}
      .aw26{position:fixed;inset:0;z-index:2147483000;display:flex;flex-direction:column;background:#101012;color:#fff;font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;overflow:hidden;padding:max(16px,env(safe-area-inset-top),var(--tg-content-safe-area-inset-top,0px)) max(24px,env(safe-area-inset-right),var(--tg-content-safe-area-inset-right,0px)) max(24px,env(safe-area-inset-bottom),var(--tg-content-safe-area-inset-bottom,0px)) max(24px,env(safe-area-inset-left),var(--tg-content-safe-area-inset-left,0px));box-sizing:border-box;touch-action:none;user-select:none;transition:background .34s cubic-bezier(.2,.8,.2,1),color .25s ease}
      .aw26[hidden],.aw26 [hidden]{display:none!important}.aw26 *{box-sizing:border-box}
      .aw26-bars{display:flex;gap:3px;flex-shrink:0;width:100%;max-width:500px;align-self:center;z-index:2;margin-bottom:8px;pointer-events:none}
      .aw26-track{flex:1;min-width:0;height:2px;background:currentColor;opacity:.24;border-radius:3px;overflow:hidden}
      .aw26-track.active,.aw26-track.done{opacity:1;background:#8885}.aw26-fill{height:100%;width:0;background:currentColor}
      .aw26-close{position:absolute;right:max(24px,env(safe-area-inset-right),var(--tg-content-safe-area-inset-right,0px));top:calc(max(16px,env(safe-area-inset-top),var(--tg-content-safe-area-inset-top,0px)) + 14px);width:38px;height:38px;border:0;background:transparent;color:inherit;font:400 29px/1 system-ui,sans-serif;opacity:.72;z-index:4;cursor:pointer}
      .aw26-body{flex:1;min-height:0;display:flex;align-items:center;justify-content:center;text-align:center;position:relative;cursor:pointer;overflow:visible;margin-top:42px;container-type:size}
      .aw26-slide{width:100%;max-width:520px;min-width:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:clamp(8px,2.4cqh,16px);padding:10px 0}
      .aw26-emoji{font-size:clamp(56px,26vw,142px);font-size:min(clamp(56px,26vw,142px),24cqh);line-height:1.2;display:block;transform-origin:50% 70%;animation:aw26-pop .85s cubic-bezier(.16,1,.3,1) both;margin-bottom:8px}
      .aw26-value{display:block;flex-shrink:0;width:max-content;max-width:none;white-space:nowrap;padding:.045em .13em .07em;line-height:1.12;font-size:clamp(48px,24vw,136px);font-size:min(clamp(48px,24vw,136px),26cqh);font-weight:1000;letter-spacing:-.035em;-webkit-text-stroke:.6px currentColor;font-variant-numeric:tabular-nums;animation:aw26-reveal .72s .1s cubic-bezier(.16,1,.3,1) both;margin:0}
      .aw26-value.word{width:auto;max-width:100%;font-size:clamp(28px,11vw,66px);font-size:min(clamp(28px,11vw,66px),15cqh);white-space:normal;overflow-wrap:anywhere;letter-spacing:-.025em;line-height:1.14}
      .aw26-label{font-size:clamp(19px,6.6vw,34px);font-size:min(clamp(19px,6.6vw,34px),7cqh);line-height:1.2;font-weight:800;letter-spacing:-.025em;max-width:100%;padding:0 6px;overflow-wrap:anywhere;animation:aw26-rise .55s .28s both}
      .aw26-sub{font-size:14px;opacity:.7;animation:aw26-rise .5s .4s both}
      .aw26-intro .aw26-value{font-size:clamp(64px,29vw,160px);font-size:min(clamp(64px,29vw,160px),28cqh);letter-spacing:-.035em}
      .aw26-final{gap:clamp(8px,3cqh,20px);max-width:390px;max-height:100%}
      .aw26-final .aw26-emoji{font-size:80px;font-size:min(80px,16cqh);margin:0}
      .aw26-final .aw26-value{font-size:clamp(38px,13vw,76px);font-size:min(clamp(38px,13vw,76px),14cqh)}
      .aw26-summary{width:100%;display:flex;justify-content:center;gap:8px;animation:aw26-rise .55s .3s both}
      .aw26-stat{flex:1;min-width:0;border-radius:16px;background:#ffffff13;padding:14px 5px}
      .aw26-stat b{display:block;font-size:clamp(14px,5vw,25px);font-weight:950;letter-spacing:-.055em;overflow-wrap:anywhere}
      .aw26-stat small{font-size:11px;opacity:.75}
      .aw26-share{width:100%;border:0;border-radius:18px;background:#f4a8d5;color:#20121c;font:800 17px/1.2 system-ui,sans-serif;padding:17px 10px;cursor:pointer;animation:aw26-rise .55s .4s both}
      .aw26-share:disabled{opacity:.6;cursor:wait}.aw26-caption{font-size:12px;opacity:.68;max-width:100%;overflow-wrap:anywhere}.aw26-status,.aw26-fallback{font-size:13px;color:inherit}
      @keyframes aw26-pop{0%{opacity:0;transform:scale(.38) rotate(-12deg)}65%{opacity:1;transform:scale(1.09) rotate(3deg)}100%{opacity:1;transform:none}}
      @keyframes aw26-reveal{from{opacity:0;transform:translateY(18px) scale(.91)}to{opacity:1;transform:none}}
      @keyframes aw26-rise{from{opacity:0;transform:translateY(13px)}to{opacity:1;transform:none}}
      @media(max-height:520px){.aw26{padding-bottom:max(16px,env(safe-area-inset-bottom),var(--tg-content-safe-area-inset-bottom,0px))}.aw26-slide{gap:8px;padding:6px 0}.aw26-emoji{font-size:min(80px,22cqh);margin:0}.aw26-value{font-size:min(84px,24cqh)}.aw26-final{gap:8px}.aw26-final .aw26-emoji{font-size:42px}.aw26-final .aw26-value{font-size:36px}.aw26-share{padding:12px}}
      @media(prefers-reduced-motion:reduce){.aw26,.aw26 *{animation:none!important;transition:none!important}}
    `;
    document.head.append(style);
    const entry=document.createElement('button');entry.type='button';entry.className='aw26-entry';
    entry.textContent='🎉 Итоги года';
    document.querySelector('[data-page="home"] .hero')?.after(entry);
    const overlay=document.createElement('section');overlay.className='aw26';overlay.hidden=true;
    overlay.setAttribute('role','dialog');overlay.setAttribute('aria-modal','true');overlay.setAttribute('aria-label','Итоги года. Нажми слева для предыдущего экрана или справа для следующего.');
    overlay.innerHTML='<div class="aw26-bars" aria-hidden="true"></div><button type="button" class="aw26-close" aria-label="Закрыть">×</button><div class="aw26-body"></div>';
    document.body.append(overlay);
    const q=sel=>overlay.querySelector(sel);
    const colors=[['#f4a8d5','#20121c'],['#253dff','#fff'],['#ffd44b','#211900'],['#ff4e70','#fff'],['#6d36e5','#fff'],['#ece8e1','#171719'],['#ff633f','#171719']];
    const metrics=[
      ['💬',s.messages,'сообщений'],
      ['🤝',s.dialogs,'диалогов'],
      ['❤️',s.ratings,'положительных оценок'],
      ['👋',s.referrals,'приглашений'],
      ['🎮',s.games,'игр'],
      ['⚔️',s.battle_games,'игр в «Битву мнений»'],
      ['🎯',s.number_games,'игр в «Числа»'],
      ['🏆',s.achievements,'достижений'],
      ['🔥',s.best_streak,'дней подряд'],
      ['📅',s.member_days,'дней в АНОНЕ'],
      ['⏳',s.longest_minutes,'минут — самый долгий диалог','за 90 дней'],
      ['🕒',s.total_minutes,'минут общения','за 90 дней'],
      ['📊',d.average_per_day,'сообщений в день в среднем'],
      ['💥',d.max_dialog_messages,'сообщений в одном диалоге','рекорд за 90 дней'],
      ['🚀',d.best_day_messages,'сообщений за лучший день','за 40 дней'],
      ['💎',d.crystal_balance,'кристаллов на балансе'],
    ].filter(item=>typeof item[1]==='number'&&Number.isFinite(item[1])).map((item,i)=>({emoji:item[0],value:item[1],label:item[2],sub:item[3],bg:colors[i%colors.length][0],fg:colors[i%colors.length][1]}));
    if(typeof d.rank?.title==='string'&&d.rank.title&&typeof d.rank.emoji==='string'){
      metrics.push({emoji:d.rank.emoji,word:d.rank.title,label:'Твой ранг',bg:'#101012',fg:'#f4a8d5'});
    }
    const slides=[{intro:true,bg:'#101012',fg:'#f4a8d5'},...metrics,{final:true,bg:'#101012',fg:'#fff'}];
    const bars=q('.aw26-bars');
    slides.forEach(()=>{const t=document.createElement('div');t.className='aw26-track';t.innerHTML='<div class="aw26-fill"></div>';bars.append(t);});
    const tracks=[...bars.children];
    let index=0,elapsed=0,last=0,raf=0,countRaf=0,held=false,focusBefore=null,prevOverflow='',originalInert=false;
    const app=document.getElementById('app');
    const reduced=Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
    const vibrate=()=>{try{tg.HapticFeedback?.selectionChanged();}catch(_){}};
    function fitNumber(el,display){
      if(!el||el.classList.contains('word'))return;
      // Use the unconstrained intrinsic box (including glyph breathing room),
      // never a CSS-clamped max-width or an animated bounding rectangle.
      el.dataset.fitText=display;
      el.style.fontSize='';
      const current=el.textContent;el.textContent=display;
      const available=el.parentElement.clientWidth-12;
      if(available>0){
        let size=parseFloat(getComputedStyle(el).fontSize);
        for(let i=0;i<8;i++){
          const width=Math.max(el.offsetWidth,el.scrollWidth);
          if(width<=available)break;
          size=Math.max(12,size*Math.min(.96,available/width*.96));
          el.style.fontSize=size+'px';
        }
      }
      el.textContent=current;
    }
    function refit(){
      if(overlay.hidden)return;
      const el=q('.aw26-value[data-fit-text]');
      if(el)fitNumber(el,el.dataset.fitText);
    }
    if(typeof ResizeObserver==='function'){
      const observer=new ResizeObserver(refit);
      observer.observe(q('.aw26-body'));
    }
    window.addEventListener('resize',refit);
    window.visualViewport?.addEventListener('resize',refit);
    document.fonts?.ready.then(refit).catch(()=>{});
    function render(n){
      index=Math.max(0,Math.min(slides.length-1,n));elapsed=0;last=0;
      cancelAnimationFrame(countRaf);
      const slide=slides[index],body=q('.aw26-body');
      overlay.dataset.step=String(index);overlay.style.background=slide.bg;overlay.style.color=slide.fg;
      tracks.forEach((t,j)=>{t.className='aw26-track'+(j===index?' active':j<index?' done':'');t.firstElementChild.style.width=j<index||slide.final&&j===index?'100%':'0%'});
      if(slide.final){
        body.innerHTML='<div class="aw26-slide aw26-final"><div class="aw26-emoji">🎉</div><div class="aw26-value word">Мой 2026</div><div class="aw26-summary"></div><button type="button" class="aw26-share">Поделиться в Stories</button><div class="aw26-caption"></div><div class="aw26-status" role="status" hidden></div><a class="aw26-fallback" hidden target="_blank" rel="noopener noreferrer">Открыть картинку</a></div>';
        for(const [value,label] of [[s.messages,'Сообщения'],[s.dialogs,'Диалоги'],[s.best_streak,'Дни подряд']]){
          const tile=document.createElement('div');tile.className='aw26-stat';const b=document.createElement('b'),small=document.createElement('small');b.textContent=fmt(value);small.textContent=label;tile.append(b,small);q('.aw26-summary').append(tile);
        }
        q('.aw26-caption').textContent=CAPTION;q('.aw26-share').onclick=share;return;
      }
      body.innerHTML='<div class="aw26-slide'+(slide.intro?' aw26-intro':'')+'"><div class="aw26-emoji" aria-hidden="true"></div><div class="aw26-value"></div><div class="aw26-label"></div><div class="aw26-sub" hidden></div></div>';
      const emoji=q('.aw26-emoji'),value=q('.aw26-value');
      emoji.textContent=slide.intro?'🎉':slide.emoji;
      q('.aw26-label').textContent=slide.intro?'Твои итоги года':slide.label;
      if(slide.sub){q('.aw26-sub').textContent=slide.sub;q('.aw26-sub').hidden=false;}
      if(slide.intro){value.textContent='2026';fitNumber(value,'2026');return;}
      if(slide.word){value.classList.add('word');value.textContent=slide.word;return;}
      const target=Math.max(0,Number(slide.value)||0),formatted=fmt(target);
      value.textContent=reduced?formatted:'0';fitNumber(value,formatted);
      if(reduced)return;
      const start=performance.now();
      function count(t){const p=Math.max(0,Math.min(1,(t-start-140)/1250));value.textContent=fmt(Math.round(target*(1-(1-p)**4)));if(p<1)countRaf=requestAnimationFrame(count);}
      countRaf=requestAnimationFrame(count);
    }
    function tick(t){
      if(last&&!held&&!reduced&&!document.hidden&&!slides[index].final){
        elapsed+=Math.min(100,t-last);tracks[index].firstElementChild.style.width=Math.min(100,elapsed/DURATION*100)+'%';
        if(elapsed>=DURATION)render(index+1);
      }
      last=t;if(!overlay.hidden)raf=requestAnimationFrame(tick);
    }
    function close(){
      if(overlay.hidden)return;
      overlay.hidden=true;held=false;cancelAnimationFrame(raf);cancelAnimationFrame(countRaf);
      document.body.style.overflow=prevOverflow;if(app)app.inert=originalInert;
      focusBefore?.focus?.();
    }
    let opened=false,opening=false;
    async function open(){
      if(opened||opening||!overlay.hidden)return;
      opening=true;
      entry.disabled=true;
      try{
        const result=await request('/api/miniapp/wrapped/open',{method:'POST',body:'{}'});
        if(!result?.opened){opened=true;entry.remove();toast?.('Вы уже посмотрели итоги года');return;}
        opened=true;entry.remove();
      }catch(_){entry.disabled=false;toast?.('Не удалось открыть итоги. Попробуй ещё раз.');return;}
      finally{opening=false;}
      focusBefore=document.activeElement;prevOverflow=document.body.style.overflow;
      if(app){originalInert=app.inert;app.inert=true;}
      document.body.style.overflow='hidden';overlay.hidden=false;held=false;render(0);
      q('.aw26-close').focus({preventScroll:true});raf=requestAnimationFrame(tick);
    }
    function move(delta){const next=Math.max(0,Math.min(slides.length-1,index+delta));if(next!==index){vibrate();render(next);}}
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

    q('.aw26-close').onclick=close;
    // One gesture handler for mouse, touch and pen; no duplicate synthetic click.
    let gesture=null;
    const body=q('.aw26-body');
    body.addEventListener('pointerdown',e=>{
      if(!e.isPrimary||e.button!==0||e.target.closest('button,a'))return;
      gesture={id:e.pointerId,x:e.clientX,y:e.clientY,at:performance.now()};
      held=true;body.setPointerCapture?.(e.pointerId);
    });
    body.addEventListener('pointerup',e=>{
      if(!gesture||gesture.id!==e.pointerId)return;
      const g=gesture;gesture=null;held=false;
      const dx=e.clientX-g.x,dy=e.clientY-g.y;
      if(Math.abs(dx)>48&&Math.abs(dx)>Math.abs(dy)){move(dx>0?-1:1);return;}
      if(Math.abs(dx)>12||Math.abs(dy)>12||performance.now()-g.at>420)return;
      const rect=body.getBoundingClientRect();move(e.clientX<rect.left+rect.width/2?-1:1);
    });
    body.addEventListener('pointercancel',()=>{gesture=null;held=false;});
    body.addEventListener('lostpointercapture',()=>{gesture=null;held=false;});
    overlay.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();close();}else if(e.key==='ArrowRight'){e.preventDefault();move(1);}else if(e.key==='ArrowLeft'){e.preventDefault();move(-1);}else if(e.key==='Tab'){const items=[...overlay.querySelectorAll('button:not([disabled]):not([hidden]),a:not([hidden])')];if(e.shiftKey&&document.activeElement===items[0]){e.preventDefault();items.at(-1)?.focus();}else if(!e.shiftKey&&document.activeElement===items.at(-1)){e.preventDefault();items[0]?.focus();}}});
    window.closeAnonWrapped=()=>{if(overlay.hidden)return false;close();return true;};
    entry.onclick=open;if(autoOpen())await open();
  };
})();
