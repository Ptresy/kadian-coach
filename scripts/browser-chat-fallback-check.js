async (page,base='http://127.0.0.1:18717/')=>{
  if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Local QA only');
  const state=await page.context().storageState();
  if(page.url()!=='about:blank'||state.origins.length||state.cookies.length)throw Error('Use a fresh profile');
  const api=new URL('api/',base).href;
  const guest=page.waitForResponse(r=>r.url()===api+'auth/guest'&&r.ok()&&r.request().method()==='POST');
  const button=name=>page.getByRole('button',{name,exact:true});
  const click=async name=>button(name).tap();
  const check=(test,msg)=>{if(!test)throw Error(msg)};
  const input=page.getByLabel('输入你的问题');
  const errors=[],posts=[];
  let submissions=0;
  const open=async()=>{
    await click('打开 AI 答疑');
    await page.locator('.chat-top small').filter({hasText:'DeepSeek'}).waitFor({state:'attached'});
  };
  const shot=async name=>{
    await page.waitForTimeout(260);
    check(await page.locator('.tutor-window').evaluate(dialog=>dialog.scrollWidth<=dialog.clientWidth+1),'wide dialog');
    check(await page.locator('.chat-check').last().evaluate(e=>e.scrollWidth<=e.clientWidth+1),'clipped note');
    await page.screenshot({path:'output/playwright/draft-chat-'+name+'.png',animations:'disabled'});
  };
  page.on('pageerror',e=>errors.push(e.name));
  page.on('request',r=>{if(r.url()===api+'sessions'&&r.method()==='POST')submissions++});
  const options={available:true,provider:'UniPortAI',model:'deepseek-v4-flash',remaining:6,daily_limit:6};
  let siteChecks=0;
  page.on('request',r=>{if(r.url()===api+'ai-chat/check'&&r.method()==='POST')siteChecks++});
  await page.route(api+'ai-chat',async route=>{
    if(route.request().method()==='GET')
      return route.fulfill({json:{...options,remaining:6-posts.length}});
    const payload=route.request().postDataJSON();
    posts.push(payload);
    if(posts.length===2) return route.fulfill({json:{
      ...options,remaining:4,answer:'把主对角线的两个 2 相加，得到 4。',truncated:false}});
    const check=payload.context
      ? {line:1,state:'issue',title:'代回检查',detail:'代回第 2 个方程，左边算得 7，右边是 8。'}
      : {line:0,state:'ok',title:'矩阵的迹',detail:'\\[4\\]把主对角线上的元素相加。'};
    return route.fulfill({status:502,json:{detail:'这次等待云端回复超时了。本次已计入答疑次数。',check}});
  });
  await page.setViewportSize({width:320,height:650});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'guest required');
  const fallback=page.getByRole('region',{name:'本站已完成核对'});
  const send=async()=>{await click('发送问题');await click('确认发送')};
  try{
    await open();
    const question='求 [2 1;1 2] 的迹';
    await input.fill(question);
    await send();
    await fallback.locator('.katex').waitFor();
    check(await input.inputValue()===question,'lost question');
    check(!await page.locator('.chat-reply').count()&&posts.length===1&&siteChecks===0,'fake reply or auto-retry');
    await shot('fallback-free');
    await click('看本站演算');
    // The temporary text view also contains hidden steps. Wait for the
    // interactive walkthrough before checking the answer and its calculation.
    const walk=page.getByRole('region',{name:'验算过程'});
    await walk.locator('.katex').waitFor();
    const answer=await page.locator('.site-answer > .math-block .katex annotation').textContent();
    const sum=await walk.locator('.katex annotation').textContent();
    check(answer==='4'&&sum.replace(/\s+/g,'')==='2+2=4'&&!await page.locator('.katex-error').count(),
      'wrong fallback or trace calculation '+JSON.stringify([answer,sum]));
    await click('返回修改');
    await click('重新发送问题');await button('确认发送').waitFor();
    check(posts.length===1&&siteChecks===1,'retry without consent');
    await click('确认发送');await page.locator('.chat-reply').waitFor();
    check(!posts[1].history.length&&!await fallback.count(),'failure persisted as a turn');
    await page.reload();await open();
    check(await page.locator('.chat-reply').count()===1&&!await fallback.count(),'bad reload');
    await click('收起 AI 答疑');
    await page.setViewportSize({width:390,height:844});
    await click('开始一次练习');
    await page.getByLabel('选择练习题目').selectOption('linear-systems-01');
    const work=page.locator('#work-step-0');
    await work.fill('x=(2,1)');
    await open();await input.fill('这一步应该怎么改？');await send();
    await fallback.locator('.issue').waitFor();
    check(posts[2].context.steps[0]==='x=(2,1)','steps not sent');
    await shot('fallback-steps');
    await click('查看对应原稿');await page.locator('.site-check blockquote').waitFor();
    check(await page.locator('.site-check blockquote').textContent()==='x=(2,1)','wrong step');
    await click('返回修改');await click('收起 AI 答疑');
    await work.fill('x=(1,2)');await open();
    check(!await fallback.count(),'stale check attached to changed steps');
    await input.fill('现在呢？');
    check(!await page.locator('.chat-body [role=alert]').count(),'old warning survived an edit');
    check(!submissions&&!errors.length&&!await page.locator('.katex-error').count(),'unexpected grading or display');
    check(posts.length===3&&siteChecks===2,'unexpected requests');
    return {simulatedFailures:2,confirmedRetry:1,siteChecks,submissions};
  }finally{
    const clean=await page.evaluate(async({api,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const me=await (await fetch(api+'me',{headers})).json();
      return me.guest&&id===me.id&&(await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})})).ok;
    },{api,id:user.id});
    check(clean,'cleanup failed');
  }
}
