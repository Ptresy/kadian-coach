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
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'horizontal overflow '+name);
    await page.screenshot({path:'output/playwright/followups-'+name+'.png',animations:'disabled'});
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
  await page.setViewportSize({width:320,height:670});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    const submissionsToProvider=[], bodies=[];
    const matrix='B=[7 0;5 4]，求λ=7对应的特征向量';
    const vector='v=[0;1] 对吗？';
    const service={available:true,provider:'UniPortAI',model:'deepseek-v4-flash',remaining:5,daily_limit:6};
    page.on('request',r=>{
      if(r.method()==='POST'&&r.url()===api+'ai-chat/check')bodies.push(r.postDataJSON());
    });
    await page.route(api+'ai-chat',route=>{
      const r=route.request();
      if(r.method()==='GET')return route.fulfill({json:service});
      const prompt=r.postDataJSON();
      submissionsToProvider.push(prompt.question);
      return route.fulfill({json:{...service,answer:'历史回复里的错误数据 B=[1 0;0 1]，不要沿用。',check:prompt.question===matrix
        ? {state:'ok',line:0,title:'指定特征值的特征空间',detail:'λ=7'}
        : {state:'issue',line:0,title:'特征值不对应',detail:'应再核对向量。'}}});
    });
    const input=page.getByLabel('输入你的问题');
    const open=async()=>{
      await btn('打开 AI 答疑').tap();
      await page.locator('.chat-top small').filter({hasText:'DeepSeek'}).waitFor({state:'attached'});
    };
    await open();
    await input.fill(matrix);
    await btn('发送问题').tap();await btn('确认发送').tap();
    await btn('展开步骤').tap();await btn('本站验算').tap();
    const answer=page.locator('.site-answer');
    await answer.getByText('指定特征值的特征空间').waitFor();
    check(bodies.at(-1).previous===matrix&&submissionsToProvider.length===1,'missing previous matrix');
    await btn('返回修改').tap();
    await input.fill(vector);
    await btn('本站验算').tap();
    await answer.getByText('特征值不对应').waitFor();
    check(bodies.at(-1).previous===matrix&&bodies.at(-1).question===vector,'bracketed vector swallowed');
    await answer.scrollIntoViewIfNeeded();await save('vector');
    await btn('返回修改').tap();
    check(await input.inputValue()===vector,'raw vector dropped');
    await btn('发送问题').tap();
    await btn('反求特征值').tap();
    check(submissionsToProvider.length===2,'chip sent a question');
    await btn('本站验算').tap();
    await answer.getByText('核验通过 · 特征向量').waitFor();
    check(JSON.stringify(bodies.at(-1).previous)===JSON.stringify([matrix,vector]),'wrong user trail');
    check((await answer.innerText()).includes('对应特征值为 4'),'incorrect value');
    await answer.scrollIntoViewIfNeeded();await save('root');
    await btn('返回修改').tap();
    await page.reload();await open();
    check((await input.inputValue()).includes('对应哪个特征值'),'follow-up not restored');
    check((await page.locator('.chat-check.issue').innerText()).includes('特征值不对应'),'lost issue on reload');
    await btn('本站验算').tap();
    await answer.getByText('核验通过 · 特征向量').waitFor();
    check(JSON.stringify(bodies.at(-1).previous)===JSON.stringify([matrix,vector]),'history after reload');
    await btn('返回修改').tap();await input.fill('A=[1 0;0 2]，v=(0,1)是特征向量吗？');
    await btn('本站验算').tap();await answer.getByText(/对应特征值为 2/).waitFor();
    check(!bodies.at(-1).previous&&!JSON.stringify(bodies).includes('错误数据'),'cross-topic request');
    check(!errors.length,JSON.stringify(errors));
    check(checks===5&&cloud===2&&submissions===0,'unexpected requests');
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
