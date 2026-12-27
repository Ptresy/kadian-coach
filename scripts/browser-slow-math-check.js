async (page,base='http://127.0.0.1:18717/')=>{
  if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Local QA only');
  const state=await page.context().storageState();
  if(page.url()!=='about:blank'||state.origins.length||state.cookies.length)throw Error('A new context is required');
  const api=new URL('api/',base).href;
  const response=path=>page.waitForResponse(r=>r.url().startsWith(api)&&r.url().endsWith(path)&&r.request().method()==='POST');
  const guest=response('auth/guest');
  const check=(test,message)=>{if(!test)throw Error(message)};
  const btn=name=>page.getByRole('button',{name,exact:true});
  const save=async(name)=>{
    await page.waitForTimeout(190);
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=(visualViewport?.width || innerWidth)+1),'horizontal overflow '+name);
    await page.screenshot({path:'output/playwright/slow-math-'+name+'.png',animations:'disabled'});
  };
  const errors=[];
  let checks=0,submissions=0,cloud=0;
  page.on('request',req=>{
    if(req.method()!=='POST')return;
    if(req.url()===api+'ai-chat/check')checks++;
    if(req.url()===api+'ai-chat')cloud++;
    if(req.url()===api+'sessions')submissions++;
  });
  page.on('pageerror',e=>errors.push(e.name));
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.setViewportSize({width:320,height:700});
  let release,chunks=0;
  const loaded=new Promise(resolve=>{release=resolve});
  await page.route(/\/(?:assets\/RenderedMath-[^/]+\.js|src\/RenderedMath\.tsx)(?:\?.*)?$/,async route=>{
    chunks++;
    await loaded;
    await route.continue();
  });
  await page.goto(base,{waitUntil:'domcontentloaded'});
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    const draft=page.getByLabel('输入你的问题');
    const card=page.locator('.site-check');
    const source=card.locator('.site-source');
    const work=card.locator('.site-answer');
    const run=async text=>{
      await draft.fill(text);
      const done=response('ai-chat/check');
      await btn('本站验算').tap();
      const result=await (await done).json();
      check(result.kind==='math','no calculation');
      await source.locator('.math-plain-grid').first().waitFor();
      check(chunks===1&&!await card.locator('.katex').count(),'typesetter must still be pending');
      check(!/[\\{}]/.test((await source.innerText())+(await work.innerText())),'unreadable TeX');
    };
    const capture=async step=>{
      check(await card.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&el.closest('.chat-body').scrollWidth<=el.closest('.chat-body').clientWidth+1),'card overflow');
      await save('slow-'+step);
    };
    await btn('打开 AI 答疑').tap();
    await run('B=[1 1;1 -1]，Q=1/√2 [-1 1;-1 -1]，R=[√2 0;0 √2]，对吗？');
    const entries=source.locator('.math-plain-cells > span');
    check((await entries.allTextContents()).join()==='1,1,1,-1','wrong fallback order');
    check((await work.innerText()).includes('(QR)[1,1]=-1≠1=B[1,1]'),'wrong subscript');
    check((await source.locator('[role=img]').getAttribute('aria-label')).includes('2 行 2 列'),'missing accessible information');
    await capture('grid');
    await btn('返回修改').tap();
    await run('x+y=3，2x+3y=8，我算 x=2，y=1 对吗？');
    check(await source.locator('.math-plain-grid').count()===2,'missing coefficient matrix or right-hand side');
    check((await work.innerText()).includes('(Ax)₂=7≠8=b₂'),'unreadable equation subscript');
    await capture('equation');
    await btn('返回修改').tap();
    const q='A=[1 0;1 1;1 2]，求 QR 分解';
    await run(q);
    const factors=work.locator('.qr-factor');
    await factors.locator('.math-plain-grid').waitFor();
    const cells=factors.locator('.math-plain-cells > span');
    check((await cells.allTextContents()).join()==='(1/√(3)),-(1/√(2)),(1/√(3)),0,(1/√(3)),(1/√(2))','fraction grid');
    await btn('R · 系数').tap();
    await factors.getByText('√(3)',{exact:true}).first().waitFor();
    await factors.scrollIntoViewIfNeeded();
    await capture('radicals');
    release();
    await factors.locator('.katex').waitFor();
    check((await factors.locator('annotation').textContent()).startsWith('R='),'selection reset');
    check(await btn('R · 系数').getAttribute('aria-pressed')==='true','tab state reset');
    await capture('rendered');
    await btn('返回修改').tap();
    check(await draft.inputValue()===q&&!errors.length,'draft or rendering');
    check(checks===3 && !submissions && !cloud,'unexpected network activity');
    return {checks,submissions,cloud};
  } finally {
    release();
    const clean=await page.evaluate(async({id,api})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const owner=await (await fetch(api+'me',{headers})).json();
      if(owner.id!==id||!owner.guest)return false;
      const deleted=await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})});
      return deleted.ok;
    },{api,id:user.id});
    check(clean,'guest deletion');
  }
}
