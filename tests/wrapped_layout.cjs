'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {chromium}=require('playwright-core');
(async()=>{
  const chrome=process.env.CHROME_BIN||['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium'].find(fs.existsSync);
  assert.ok(chrome);
  const browser=await chromium.launch({executablePath:chrome,headless:true,args:['--no-sandbox']});
  try{
    for(const width of [320,360,390,430]){
      const page=await browser.newPage({viewport:{width,height:width===320?480:740},reducedMotion:'reduce'});
      await page.setContent('<meta name="viewport" content="width=device-width, initial-scale=1"><style>body{margin:0}[hidden]{display:none!important}</style><main id="app"><section data-page="home"><div class="hero"></div></section></main>');
      await page.addScriptTag({path:path.resolve(__dirname,'../miniapp/web/wrapped.js')});
      await page.evaluate(async()=>{
        await window.initAnonWrapped({
          request:async(path)=>path.endsWith('/open')?{opened:true}:({available:true,stats:{messages:59,dialogs:384,ratings:96,referrals:27,games:142,battle_games:85,number_games:57,achievements:14,best_streak:18,member_days:82,longest_minutes:342,total_minutes:1734},details:{average_per_day:155,max_dialog_messages:712,best_day_messages:965,crystal_balance:123456789012,rank:{emoji:'🏆',title:'Легенда'}}}),
          tg:{initData:'test'},apiBase:'',autoOpen:()=>true
        });
      });
      const stage=page.locator('.aw26-body');
      if(width===360)await page.evaluate(()=>{document.documentElement.style.setProperty('--tg-content-safe-area-inset-top','42px');document.documentElement.style.setProperty('--tg-content-safe-area-inset-bottom','28px');});
      const bounds=await stage.boundingBox();
      const tap=async direction=>page.mouse.click(bounds.x+bounds.width*(direction>0?.83:.17),bounds.y+bounds.height*.5);
      assert.equal(await page.locator('.aw26-track').count(),19);
      assert.equal(await page.locator('.aw26-head,.aw26-kicker,.aw26-prev,.aw26-next,.aw26-foot').count(),0);
      for(let step=0;step<19;step++){
        assert.equal(await page.locator('.aw26').getAttribute('data-step'),String(step));
        const layout=await page.evaluate(()=>{
          const body=document.querySelector('.aw26-body'),b=body.getBoundingClientRect();
          return [...body.querySelectorAll('.aw26-emoji,.aw26-value,.aw26-label,.aw26-sub:not([hidden]),.aw26-share,.aw26-summary,.aw26-caption')].map(e=>{
            const r=e.getBoundingClientRect();return {className:e.className,left:r.left,right:r.right,top:r.top,bottom:r.bottom,overflow:e.scrollWidth>e.clientWidth+2,bodyTop:b.top,bodyBottom:b.bottom,bodyLeft:b.left,bodyRight:b.right,clip:getComputedStyle(e).clipPath};
          });
        });
        for(const t of layout)assert.ok(t.left>=t.bodyLeft-1&&t.right<=t.bodyRight+1&&t.top>=t.bodyTop-1&&t.bottom<=t.bodyBottom+1&&!t.overflow&&t.clip==='none',width+'px step '+step+': '+JSON.stringify(t));
        if(step===1){
          assert.equal((await page.locator('.aw26-value').textContent()).replace(/\s/g,''),'59');
          const appearance=await page.locator('.aw26-slide').evaluate(t=>({weight:Number(getComputedStyle(t.querySelector('.aw26-value')).fontWeight),emoji:parseFloat(getComputedStyle(t.querySelector('.aw26-emoji')).fontSize)}));
          assert.ok(appearance.weight>=950&&appearance.emoji>=60);
          await tap(-1);assert.equal(await page.locator('.aw26').getAttribute('data-step'),'0');await tap(1);
        }
        if(step<18)await tap(1);
      }
      assert.equal(await page.locator('.aw26-share').textContent(),'Поделиться в Stories');
      await tap(-1);assert.equal(await page.locator('.aw26').getAttribute('data-step'),'17');await tap(1);
      assert.equal(await page.locator('.aw26-entry').count(),0);
      if(width===390){
        await page.emulateMedia({reducedMotion:'no-preference'});
        await tap(-1);await tap(-1);
        await page.waitForTimeout(1400);
        const animation=await page.locator('.aw26-value').evaluate(e=>getComputedStyle(e).animationName);
        assert.equal(animation,'aw26-reveal');
        assert.equal(await page.locator('.aw26-value').evaluate(e=>getComputedStyle(e).clipPath),'none');
        await page.setViewportSize({width:320,height:540});
        await page.waitForTimeout(100);
        assert.ok(await page.locator('.aw26-value').evaluate(e=>e.offsetWidth<=e.parentElement.clientWidth-10));
      }
      await page.locator('.aw26-close').click();assert.equal(await page.locator('.aw26').isVisible(),false);
      assert.equal(await page.locator('.aw26-entry').count(),0);
      await page.close();
      console.log('Wrapped stories OK: '+width+'px');
    }
  }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
