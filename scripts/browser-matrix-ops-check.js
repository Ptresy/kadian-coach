async (page,base='http://127.0.0.1:18717/')=>{
  if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Local QA only');
  const state=await page.context().storageState();
  if(page.url()!=='about:blank'||state.origins.length||state.cookies.length)throw Error('Use a fresh profile');
  const api=new URL('api/',base).href;
  const guest=page.waitForResponse(r=>r.url()===api+'auth/guest'&&r.ok()&&r.request().method()==='POST');
  const button=name=>page.getByRole('button',{name,exact:true});
  const tap=async name=>button(name).tap();
  const input=page.getByLabel('输入你的问题');
  const check=(test,msg)=>{if(!test)throw Error(msg)};
  const errors=[],questions=[];
  page.on('pageerror',e=>errors.push(e.name));
  const checked=[];
  let submissions=0, available=false;
  page.on('request',r=>{
    if(r.url()===api+'ai-chat/check'&&r.method()==='POST')checked.push(r.postDataJSON());
    if(r.url()===api+'sessions'&&r.method()==='POST')submissions++;
  });
  await page.route(api+'ai-chat',route=>{
    if(route.request().method()==='GET')return route.fulfill({json:{available,remaining:available?5:0,daily_limit:6}});
    questions.push(route.request().postDataJSON());
    return route.fulfill({json:{available:true,remaining:4,daily_limit:6,answer:'已按你的提问核对第二行。'}});
  });
  const snap=async name=>{
    await page.waitForTimeout(200);
    const overflow=await page.evaluate(()=>[...document.querySelectorAll(
      '.tutor-window,.chat-sheet,.site-check,.site-walk,.site-answer,.chat-confirm,.chat-bottom,.chat-bottom form'
    )].filter(e=>e.clientWidth>0&&e.scrollWidth>e.clientWidth+1).map(e=>e.className));
    check(!overflow.length,'horizontal overflow '+overflow.join(','));
    check(await page.locator('.katex-error').count()===0,'invalid math');
    await page.screenshot({path:'output/playwright/site-check-'+name+'.png',animations:'disabled'});
  };
  await page.setViewportSize({width:390,height:844});await page.goto(base);
  const {user}=await (await guest).json();check(user?.guest,'guest required');
  try{
    await tap('打开 AI 答疑');await button('刷新').waitFor();
    const pair='A=[1 2;0 1]，B=[2 0;1 3]';
    const group=page.getByRole('group',{name:'选择矩阵运算'});
    const menu=page.locator('.matrix-choice');
    const answer=page.locator('.site-answer');
    await input.fill(pair);await tap('本站验算');await group.waitFor();
    check((await menu.getByRole('table').count())===2,'pair input');
    check((await menu.locator('td').allTextContents()).join()==='1,2,0,1,2,0,1,3','matrix order');
    await snap('pair-menu');
    await page.setViewportSize({width:320,height:650});await snap('pair320');
    const bottom=await page.locator('.chat-bottom').boundingBox();
    const last=await group.getByRole('button',{name:'BA',exact:true}).boundingBox();
    check(last.y+last.height<=bottom.y,'matrix order hidden behind bottom controls');
    await tap('B−A');
    await answer.locator('.katex').waitFor();
    check((await answer.locator('.katex annotation').textContent()).includes('1&-2\\\\1&2'),'B-A wrong direction');
    await tap('看演算');await tap('下一步验算');
    await page.locator('.site-walk').scrollIntoViewIfNeeded();await snap('pair-step');
    await tap('用这两个矩阵，换个运算');await group.waitFor();await tap('AB');
    await answer.locator('.katex').waitFor();
    check((await answer.locator('.katex annotation').textContent()).includes('4&6\\\\1&3'),'wrong product');
    await tap('返回修改');check((await input.inputValue())===pair+'，求AB','set product question');
    await input.fill('A=[1 2 3;2 0 1], B=[1;0;-1]');await tap('本站验算');
    await group.waitFor();
    check((await group.locator('button').allTextContents()).join()==='AB','invalid shapes offered');
    await tap('返回修改');
    for (const [body,expected] of [
      ['求 [1 2;0 1] 的立方','1&6\\\\0&1'],
      ['A=[1 2;0 1]，求 AᵀA','1&2\\\\2&5'],
      [pair+'，求 2A-3B','-4&4\\\\-3&-7'],
    ]){
      await input.fill(body);await tap('本站验算');await answer.locator('.katex').waitFor();
      check((await answer.locator('.katex annotation').textContent()).includes(expected),body);
      await answer.scrollIntoViewIfNeeded();
      check(!await page.locator('.katex-error').count()&&await answer.evaluate(e=>e.scrollWidth<=e.clientWidth+1),'formula width');
      await tap('返回修改');
    }
    check(!submitted()&&!errors.length,'unexpected submission or error');
    function submitted(){return submissions||questions.length}
    return {siteChecks:checked.length,orders:true,shapeFilter:true,providerCalls:questions.length};
  }finally{
    const clean=await page.evaluate(async({api,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const me=await (await fetch(api+'me',{headers})).json();
      return me.guest&&id===me.id&&(await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})})).ok;
    },{api,id:user.id});
    check(clean,'cleanup failed');
  }
}
