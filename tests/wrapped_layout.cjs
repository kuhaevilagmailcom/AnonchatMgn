'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright-core');
(async () => {
  const chrome = process.env.CHROME_BIN || ['/usr/bin/google-chrome','/usr/bin/google-chrome-stable','/usr/bin/chromium'].find(fs.existsSync);
  assert.ok(chrome);
  const browser = await chromium.launch({executablePath:chrome,headless:true,args:['--no-sandbox']});
  try {
    for (const width of [320,360,390,430]) {
      const page = await browser.newPage({viewport:{width,height:640},reducedMotion:width===390?'no-preference':'reduce'});
      await page.setContent('<meta name="viewport" content="width=device-width, initial-scale=1"><style>body{margin:0}[hidden]{display:none!important}</style><main id="app"><section data-page="home"><div class="hero"></div></section></main>');
      await page.addScriptTag({path:path.resolve(__dirname,'../miniapp/web/wrapped.js')});
      await page.evaluate(async () => {
        await window.initAnonWrapped({
          request:async()=>({available:true,stats:{messages:12847,dialogs:384,ratings:96,referrals:27,games:142,battle_games:85,number_games:57,achievements:14,best_streak:18,member_days:82,longest_minutes:342,total_minutes:1734}}),
          tg:{initData:'test'},apiBase:'',autoOpen:()=>true
        });
      });
      for(let step=0;step<5;step++){
        await page.waitForFunction(()=>document.querySelector('.aw26:not([hidden])'));
        if(width===390)await page.waitForTimeout(1700);
        const layout=await page.evaluate(()=>{
          const tiles=[...document.querySelectorAll('.aw26-tile')];
          return tiles.map(t=>{const r=t.getBoundingClientRect();return {w:r.width,h:r.height,left:r.left,right:r.right,overflow:t.scrollWidth>t.clientWidth+1,clipped:t.scrollHeight>t.clientHeight+1};});
        });
        assert.equal(layout.length,step===0?0:step===4?12:4);
        for(const t of layout){
          assert.ok(Math.abs(t.w-t.h)<2,'Tile is not square: '+JSON.stringify(t));
          assert.ok(t.left>=0 && t.right<=width+1 && !t.overflow && !t.clipped,width+'px step '+step+': '+JSON.stringify(t));
        }
        if(step===1){
          await page.waitForFunction(()=>document.querySelector('.aw26-value')?.textContent.replace(/\s/g,'')==='12847');
          const styles=await page.locator('.aw26-tile').first().evaluate(t=>({weight:Number(getComputedStyle(t.querySelector('.aw26-value')).fontWeight),emoji:parseFloat(getComputedStyle(t.querySelector('.aw26-icon')).fontSize)}));
          assert.ok(styles.weight>=900 && styles.emoji>=30,'Heavy numbers and large emoji expected');
        }
        if(step<4)await page.locator('.aw26-next').click();
      }
      assert.equal(await page.locator('.aw26-share').textContent(),'Поделиться в Stories');
      await page.locator('.aw26-close').click();
      assert.equal(await page.locator('.aw26').isVisible(),false);
      await page.locator('.aw26-entry').click();
      assert.equal(await page.locator('.aw26').isVisible(),true);
      await page.close();
      console.log('Wrapped layout OK: '+width+'px');
    }
  }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
