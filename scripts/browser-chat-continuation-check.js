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
    await page.screenshot({path:'output/playwright/chat-continuation-'+name+'.png',animations:'disabled'});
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
  await page.setViewportSize({width:320,height:690});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    const mock={available:true,model:'deepseek-v4-flash',provider:'UniPortAI',remaining:5,daily_limit:6};
    const calls=[];
    const question='A=[1 1;1 -1]，求 QR 分解';
    const firstAnswer='先把第一列单位化。\n\\[q_1=\\frac{1}{\\sqrt{2}}(1,1)^T\\]';
    const rest='第二列已经和第一列垂直。再将第二列单位化即可。';
    // Test fixtures only. The real provider must not receive a retry.
    await page.route(api+'ai-chat',route=>{
      if(route.request().method()==='GET')return route.fulfill({json:mock});
      calls.push(route.request().postDataJSON());
      return route.fulfill({json:{...mock,answer:calls.length===1?firstAnswer:rest,truncated:calls.length===1}});
    });
    const draftBox=page.getByLabel('输入你的问题');
    const offer=btn('填入续讲问题');
    const open=async()=>{
      await btn('打开 AI 答疑').tap();
      await page.locator('.chat-top small').filter({hasText:'DeepSeek'}).waitFor({state:'attached'});
    };
    await open();
    await draftBox.fill(question);
    await btn('发送问题').tap();
    await btn('确认发送').tap();
    await offer.waitFor();
    await page.reload();
    await open();
    await offer.waitFor();
    await page.locator('.chat-reply .katex').first().waitFor();
    await offer.scrollIntoViewIfNeeded();
    const rect=await offer.boundingBox();
    check(rect.height>=44&&rect.width>=44,'small continuation button');
    await save('short');
    await draftBox.fill('保留我的草稿');
    check(!await offer.count()&&await draftBox.inputValue()==='保留我的草稿','overwrote saved draft');
    await draftBox.fill('');
    await offer.tap();
    const next=await draftBox.inputValue();
    check(next.includes('最后一步继续')&&calls.length===1,'unexpected retry');
    check(await draftBox.evaluate(e=>e===document.activeElement),'draft not focused');
    await save('draft');
    await btn('发送问题').tap();
    await btn('确认发送').waitFor();
    check(calls.length===1,'no fresh consent');
    await btn('确认发送').tap();
    await page.locator('.chat-reply').filter({hasText:rest}).waitFor();
    check(calls.length===2&&calls[1].question===next&&calls[1].consent&&calls[1].history.length===1,'unexpected calls');
    const prior=calls[1].history[0];
    check(prior.answer===firstAnswer&&prior.question===question&&!await offer.count(),'bad follow-up history');
    check(!errors.length&&!await page.locator('.katex-error').count(),'render errors');
    await save('done');
    check(cloud===2&&!checks&&!submissions,'unexpected traffic');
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
