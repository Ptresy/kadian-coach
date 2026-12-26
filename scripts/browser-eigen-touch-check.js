async (page,base='http://127.0.0.1:18717/')=>{
  const storage=await page.context().storageState();
  if(!['localhost','127.0.0.1'].includes(new URL(base).hostname)||page.url()!=='about:blank'||
      storage.origins.length||storage.cookies.length)throw Error('A clean local context is required');
  const api=new URL('api/',base).href;
  const check=(ok,msg)=>{if(!ok)throw Error(msg)};
  const btn=name=>page.getByRole('button',{name,exact:true});
  let release;
  const loaded=new Promise(resolve=>{release=resolve});
  let chunks=0,checks=0,cloud=0;
  await page.route('**/assets/RenderedMath-*.js',async r=>{
    chunks++;
    await loaded;
    await r.continue();
  });
  page.on('request',r=>{
    if(r.method()==='POST'&&r.url()===api+'ai-chat/check')checks++;
    if(r.method()==='POST'&&r.url()===api+'ai-chat')cloud++;
  });
  const guest=page.waitForResponse(r=>r.url()===api+'auth/guest'&&r.ok());
  await page.setViewportSize({width:320,height:650});
  await page.goto(base,{waitUntil:'domcontentloaded'});
  const {user}=await (await guest).json();
  check(user?.guest,'guest required');
  try{
    await btn('打开 AI 答疑').tap();
    await page.getByLabel('输入你的问题').fill('B=[2 1;1 2]，求特征值');
    await btn('本站验算').tap();
    const pick=btn('求 λ=3 的特征向量');
    await pick.waitFor();
    const gap=()=>pick.evaluate(el=>Math.round(el.closest('.chat-body').getBoundingClientRect().bottom-el.getBoundingClientRect().bottom));
    await page.waitForTimeout(250);
    const early=await gap();
    check(early>=0&&chunks===1&&!await page.locator('.site-source .katex').count(),'fallback stage');
    release();
    await page.locator('.site-source .katex').first().waitFor();
    await page.evaluate(()=>document.fonts.ready.then(()=>true));
    await page.waitForTimeout(260);
    const late=await gap();
    await page.screenshot({path:'output/playwright/cold-eigen.png',animations:'disabled'});
    check(late>=0,'late formula overlaps the footer by '+(-late)+'px');
    const box=await pick.boundingBox();
    check(box.height>=44&&box.y>160,'insufficient tap area');
    const scroll=page.locator('.chat-body');
    await scroll.evaluate(el=>{
      el.dispatchEvent(new WheelEvent('wheel',{bubbles:true,deltaY:-80}));
      el.scrollTop=0;
    });
    await page.setViewportSize({width:320,height:620});
    await page.waitForTimeout(200);
    check((await scroll.evaluate(el=>el.scrollTop))===0,'manual scroll overridden');
    await pick.tap();
    await page.locator('.site-answer').getByText('指定特征值的特征空间',{exact:true}).waitFor();
    check(checks===2&&cloud===0,'extra call');
    return {early,late,checks,cloud,manualScroll:true};
  }finally{
    release();
    const clean=await page.evaluate(async({api,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const me=await (await fetch(api+'me',{headers})).json();
      return me.guest&&id===me.id&&(await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})})).ok;
    },{api,id:user.id});
    check(clean,'guest cleanup');
  }
}
