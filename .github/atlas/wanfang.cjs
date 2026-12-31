// Only use the public search and detail pages. Never authenticate or bypass challenges.
const {chromium}=require('playwright-core');
const fs=require('node:fs');
(async()=>{
  const original=fs.readFileSync('model-averaging/index.html','utf8');
  const known=new Set(JSON.parse(original.match(/^const DB=(.*);$/m)[1]).map(p=>p.t.replace(/\s/g,'')));
  const browser=await chromium.launch({channel:'chrome',headless:true});
  const papers=[];
  const seenPages=new Set();
  let stage='start';
  const warn=(n,reason)=>console.log('::warning::Wanfang page '+n+' ('+stage+'): '+reason);
  try {
    const page=await browser.newPage({locale:'zh-CN'});
    for(let i=1;i<=3;i++){
      const url='https://s.wanfangdata.com.cn/paper?q='+encodeURIComponent('题名:"模型平均"')+
        '&sort=date_desc&o='+encodeURIComponent(JSON.stringify({field:'出版时间',order:1}))+'&p='+i;
      const results=page.locator('.normal-list.periodical-list, .normal-list.thesis-list');
      let ready=false;
      for(let attempt=0;attempt<2;attempt++){
        try{
          stage='navigation';
          const response=await page.goto(url,{waitUntil:'domcontentloaded',timeout:25000});
          if(response && [401,403,429].includes(response.status())){
            warn(i,'HTTP '+response.status()); return;
          }
          stage='public search results';
          await results.first().waitFor({state:'visible',timeout:22000});
          ready=true;
          break;
        }catch(e){
          const text=await page.locator('body').innerText({timeout:2000}).catch(()=>'');
          if(/验证码|安全验证|captcha|access denied/i.test(text)){
            warn(i,'site requires verification'); return;
          }
          if(attempt){warn(i,e.name==='TimeoutError'?'timeout':'network error');return}
          await page.waitForTimeout(4000);
        }
      }
      if(!ready)return;
      stage='metadata';
      const rows=await results.evaluateAll(els=>els.map(e=>{
        const txt=s=>e.querySelector(s)?.innerText.trim()||'';
        const t=txt('.title-area .title'),meta=txt('.author-area'),summary=txt('.abstract-area');
        const y=Number(meta.match(/(20\d\d)(?:年|$)/)?.[1]);
        const cn=txt('.essay-type').replace('论文','');
        const j=cn==='期刊'?txt('.periodical-title').replace(/[《》]/g,''):txt('.org').replace(/\s*20\d\d$/,'').trim();
        const a=Array.from(e.querySelectorAll('.author-area .authors'),n=>n.innerText.trim()).filter(x=>x&&!/^\d{4}|^等/.test(x));
        return {t,y,cn,j,a,summary,issue:meta.match(/年(\d+)期/)?.[1]||'',truncated:meta.includes('等 -')||meta.includes('等-')};
      }));
      if(!rows.some(x=>x.t.includes('模型平均')&&x.y&&x.j)){
        warn(i,'no complete records');return;
      }
      const signature=rows.map(x=>x.t).join('|');
      if(seenPages.has(signature)){warn(i,'repeated page');return}
      seenPages.add(signature);
      for(const [index,r] of rows.entries()){
        if(known.has(r.t.replace(/\s/g,''))||!r.t.includes('模型平均')||/贝叶斯|贝叶士/.test(r.t))continue;
        if(!r.truncated&&r.a.length&&r.y&&r.j&&/交叉验证|刀切|频率|最小二乘|Mallows|Jackknife|渐近最优|分位数回归|模型平均估计/i.test(r.t+r.summary)){
          try {
          const popup=page.waitForEvent('popup',{timeout:8500}).catch(()=>null);
          await results.nth(index).locator('.title-area .title').first().click({timeout:7000});
          const tab=await popup;
          if(tab){
            try {
              await tab.waitForURL(/^https:\/\/d\.wanfangdata\.com\.cn\/(periodical|thesis)\//,{timeout:10000,waitUntil:'commit'});
              r.wf=tab.url().split('?')[0];
            } finally {await tab.close()}
          }
          }catch{warn(i,'detail link not verified, retained for review')}
          await page.waitForTimeout(1200);
        }
        papers.push({...r,source:'Wanfang'});
      }
      fs.writeFileSync(process.argv[2],JSON.stringify({pages:i,papers}));
      if(i<3)await page.waitForTimeout(2400);
    }

  } finally {await browser.close()}
})().catch(e=>{console.log('::warning::Wanfang browser task failed: '+e.name)});
