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
  await page.route(api+'ai-chat',route=>{
    const req=route.request();
    if(req.method()==='GET')return route.fulfill({json:options});
    const body=req.postDataJSON();
    posts.push(body);
    const ok=body.context.steps[0]==='x=(1,2)';
    const note=ok
      ? {state:'ok',line:0,title:'结果正确，过程可选',detail:'已将列向量代回全部原方程。省略的推导没有核验。'}
      : {state:'issue',line:1,title:'代回检查',detail:'代回第 2 个方程，左边算得 7，右边是 8。请对照这一行的系数和各分量。'};
    return route.fulfill({json:{...options,check:note,remaining:6-posts.length,
      answer:ok?'这次两行都成立，你也可以消元再检查一遍。':'第二行是 \\(2x_1+3x_2=8\\)。把两个分量放回对应的位置，再算一次。'}});
  });
  await page.setViewportSize({width:360,height:780});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'guest required');
  try{
    await click('开始一次练习');
    await page.getByLabel('选择练习题目').selectOption('linear-systems-01');
    const work=page.locator('#work-step-0');
    await work.fill('x=(2,1)');
    await open();
    await input.fill('哪里有问题？');
    await click('发送问题');
    await page.getByText(/本次会先核对所选步骤/).waitFor();
    check(!posts.length,'sent before confirmation');
    await click('确认发送');
    await button('带我验算').waitFor();
    await button('回到原稿第 1 步').waitFor();
    await shot('issue');
    await click('带我验算');
    check((await input.inputValue()).includes('第 1 步')&&posts.length===1,'prompt auto-sent');
    await input.fill('');
    await click('回到原稿第 1 步');
    await page.waitForFunction(()=>document.activeElement?.id==='work-step-0');
    await work.fill('x=(1,2)');
    await open();
    check(!await button('带我验算').count(),'offered stale step');
    check(!await page.locator('.chat-work-link').count(),'bound old answer to changed draft');
    await input.fill('我改成这样呢？');
    await click('发送问题');
    await button('确认发送').waitFor();
    check(posts.length===1,'updated steps require consent');
    await click('确认发送');
    await button('解释为什么').waitFor();
    check(posts[1].context.steps[0]==='x=(1,2)'&&posts[1].history.length===1,'wrong context');
    check(!('check' in posts[1].history[0]),'an archived note impersonated a live check');
    await shot('fixed');
    await page.reload();await open();
    await page.locator('.chat-check.ok').waitFor();
    check(await page.locator('.chat-check').count()===2,'lost historical checks');
    check(!await page.locator('.chat-work-link').count(),'linked historical response to editor');
    await page.setViewportSize({width:320,height:568});
    await shot('reload');
    check(!submissions&&!errors.length&&!await page.locator('.katex-error').count(),'chat changed grading or display');
    return {posts:posts.length,checks:2,submissionCount:submissions,simulatedProvider:true};
  }finally{
    const clean=await page.evaluate(async({api,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const me=await (await fetch(api+'me',{headers})).json();
      return me.guest&&id===me.id&&(await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})})).ok;
    },{api,id:user.id});
    check(clean,'cleanup failed');
  }
}
