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
    await page.screenshot({path:'output/playwright/system-trial-'+name+'.png',animations:'disabled'});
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
  await page.setViewportSize({width:320,height:720});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    const original='x+y=3，2x+3y=8，我算 x=2，y=1 对吗？';
    const draft=page.getByLabel('输入你的问题');
    const card=page.locator('.site-check');
    const walk=card.getByRole('region',{name:'验算过程'});
    const inspect=async name=>{
      const wait=response('ai-chat/check');
      await btn(name).tap();
      return (await wait).json();
    };
    const press=async name=>{
      const item=btn(name);
      await item.scrollIntoViewIfNeeded();
      const box=await item.boundingBox();
      check(box&&box.width>=44&&box.height>=44,'small control '+name);
      await item.tap();
    };
    const capture=async name=>{
      check(await card.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&el.closest('.chat-body').scrollWidth<=el.closest('.chat-body').clientWidth+1),'overflow in chat '+name);
      await save(name);
    };
    await btn('打开 AI 答疑').tap();
    await draft.fill(original);
    const given=await inspect('本站验算');
    await btn('第 2 式，不成立').waitFor();
    check(given.issue&&given.equationTrial.matches.join()==='true,false','incorrect candidate');
    check(await btn('第 2 式，不成立').getAttribute('aria-pressed')==='true','start on first failing equation');
    await walk.getByText(/第 2 式移项合并后，左边算得 7，右边是 8/).waitFor();
    await capture('wrong');
    await press('第 1 式，成立');
    await walk.getByText(/第 1 式移项合并后，左边算得 3/).waitFor();
    await press('下一步验算');
    await walk.getByText(/第 2 式移项合并后/).waitFor();
    await capture('back');
    await press('返回修改');
    check(await draft.inputValue()===original,'preserve draft');
    await draft.fill('x+y=3，2x+3y=8，我算 y=2，x=1 对吗？');
    const correct=await inspect('本站验算');
    await btn('第 2 式，成立').waitFor();
    check(!correct.issue && correct.equationTrial.unique && correct.equationTrial.matches.every(Boolean),'reversed named answers');
    await capture('fixed');
    await press('返回修改');
    await draft.fill('x₁+x₂+x₃=3，x₂+x₃=2，我算 x₁=1，x₂=2，x₃=0 是唯一解吗？');
    const multi=await inspect('本站验算');
    await card.getByText('满足方程，另有其他解',{exact:true}).waitFor();
    check(multi.issue && multi.equationTrial.unique===false && multi.equationTrial.matches.every(Boolean),'wrong scope');
    await capture('family');
    check(!errors.length&&!await page.locator('.katex-error').count(),'rendering');
    check(checks===3&&!cloud&&!submissions,'unexpected requests');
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
