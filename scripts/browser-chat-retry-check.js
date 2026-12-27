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
    await page.screenshot({path:'output/playwright/chat-retry-'+name+'.png',animations:'disabled'});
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
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    const chunk=/\/assets\/TutorPanel-[a-zA-Z0-9_-]+\.js(?:\?.*)?$/;
    const style=/\/assets\/ai-chat-[a-zA-Z0-9_-]+\.css(?:\?.*)?$/;
    const opened=page.getByLabel('输入你的问题');
    const bubble=btn('打开 AI 答疑');
    await bubble.waitFor();
    const before=await page.evaluate(()=>performance.getEntriesByType('resource').map(r=>r.name));
    check(!before.some(url=>chunk.test(url)||style.test(url)),'chat loaded before student intent');
    let recovery=false,loaded=0,asks=0,styled=0,acceptStyle=false;
    page.on('request',req=>{if(req.method()==='GET'&&req.url()===api+'ai-chat')asks++});
    await page.route(chunk,route=>{
      loaded++; if(!recovery)return route.abort('failed');
      return route.continue();
    });
    await page.route(style,route=>{
      styled++;
      if(!acceptStyle)return route.abort('failed');
      return route.continue();
    });
    await btn('开始一次练习').tap();
    const first=page.getByRole('textbox',{name:'第 1 步',exact:true});
    await first.fill('8-3');
    await bubble.tap();
    const retry=btn('重新加载答疑');
    await retry.waitFor();
    check(!asks&&!cloud&&await first.inputValue()==='8-3','unexpected request during failure');
    await save('failed');
    recovery=true;
    const missing=page.waitForEvent('requestfailed',r=>style.test(r.url()));
    await retry.tap();
    await missing;
    await retry.waitFor();
    check(!asks&&!await opened.isVisible()&&styled>=2,'unstyled chat opened');
    acceptStyle=true;
    const req=page.waitForResponse(r=>r.url()===api+'ai-chat');
    await retry.tap();
    await opened.waitFor();
    await req;check(asks===1&&loaded>=2&&styled>=3,'module did not recover');
    check(await page.locator('.chat-sheet').evaluate(el=>getComputedStyle(el).display==='flex'),'missing CSS');
    await save('retried');
    await btn('收起 AI 答疑').tap();
    check(await first.inputValue()==='8-3'&&!errors.length,'lost original draft');
    check(!checks&&!submissions&&!cloud,'unexpected submit');
    return {checks,submissions,cloud};
  } finally {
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
