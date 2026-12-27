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
    await page.screenshot({path:'output/playwright/chat-opening-'+name+'.png',animations:'disabled'});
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
    let status=0,requests=0,unlock;
    const ready=new Promise(resolve=>{unlock=resolve});
    page.on('request',req=>{if(req.method()==='GET'&&req.url()===api+'ai-chat')status++});
    await page.route(chunk,async route=>{
      requests++;
      await ready;
      await route.continue();
    });
    await btn('开始一次练习').tap();
    await page.getByLabel('选择练习题目').selectOption('det-01');
    const first=page.getByRole('textbox',{name:'第 1 步',exact:true});
    await first.fill('8-3');
    await bubble.tap();
    await btn('取消打开').waitFor();
    const notice=page.getByRole('dialog',{name:'打开答疑',exact:true});
    check(await notice.isVisible(),'loading notice');
    await save('pending');
    await page.evaluate(()=>document.querySelector('dialog.chat-loading[open],dialog.tutor-window[open]')
      .dispatchEvent(new Event('cancel',{cancelable:true})));
    await bubble.waitFor();
    await bubble.tap();
    await btn('取消打开').tap();
    check(await first.inputValue()==='8-3'&&!status&&!cloud,'cancel changed draft or requested AI');
    unlock();
    await page.waitForFunction(()=>performance.getEntriesByType('resource').some(e=>/\/TutorPanel-[A-Za-z0-9_-]+\.js/.test(e.name)));
    await page.waitForTimeout(320);
    check(requests===1&&await bubble.isVisible()&&!await opened.isVisible()&&!status,'late module reopened after cancel');
    const sessionReady=page.waitForResponse(r=>r.url()===api+'ai-chat');
    await bubble.tap();
    await opened.waitFor();
    await sessionReady;
    check(status===1&&!checks&&!submissions&&!cloud,'unexpected activity on open');
    await opened.fill('我的草稿');
    await btn('收起 AI 答疑').tap();
    await bubble.tap();
    await opened.waitFor();
    check(await opened.inputValue()==='我的草稿'&&requests===1,'lost chat state or imported twice');
    await save('preserved');
    await btn('收起 AI 答疑').tap();
    check(await first.inputValue()==='8-3'&&!errors.length,'original work or runtime error');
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
