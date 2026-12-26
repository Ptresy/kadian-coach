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
    await tap('本站验算');await tap('解方程组 x+y=3，2x+3y=8');
    check(!checked.length && !questions.length,'sample sent');
    await snap('input');
    await tap('本站验算');await page.locator('.site-board').waitFor();
    const rows=()=>page.locator('.site-board td').allTextContents();
    check((await rows()).join()==='1,1,3,2,3,8','initial matrix');
    check(!await button('上一步验算').isEnabled(),'back at start');
    await tap('下一步验算');await snap('eliminate');
    check((await rows()).join()==='1,1,3,0,1,2','row operation');
    await tap('下一步验算');check((await rows()).join()==='1,0,1,0,1,2','last operation');
    await tap('上一步验算');check((await rows()).join()==='1,1,3,0,1,2','row replay');
    await tap('返回修改');
    check((await input.inputValue()).includes('2x+3y=8'),'draft cleared');
    await page.setViewportSize({width:320,height:650});
    await input.fill('求 [2 3;1 4] 的逆矩阵');
    await tap('本站验算');await page.locator('.site-board').waitFor();
    await tap('下一步验算');await page.locator('.site-board').scrollIntoViewIfNeeded();await snap('inverse320');
    await tap('返回修改');
    await input.fill('求 [1 2 3;0 4 5;6 7 8] 的行列式');
    await tap('本站验算');await tap('下一步验算');await snap('cofactor');
    await tap('返回修改');
    await input.fill('只要提示，求 [1 2;3 4] 的行列式');await tap('本站验算');
    await page.getByText('暂时无法验算，已保留原文',{exact:true}).waitFor();
    check(!await page.locator('.site-answer').count()&&!await button('请 AI 讲解').count(),'unexpected answer or cloud prompt');
    await tap('返回修改');
    await input.fill('求 [1 2\n3 4] 的秩');await tap('本站验算');
    await page.locator('.site-board').waitFor();
    check(await page.locator('.site-board tr').count()===2 && (await rows()).join()==='1,2,3,4','merged matrix rows');
    check((await page.locator('.site-answer').innerText()).includes('2 个主元'),'wrong rank');
    await tap('返回修改');
    await input.fill('解 \\frac{x+y}{2}=3, (x-y)/2=1');await tap('本站验算');
    await page.locator('.site-board').waitFor();
    check((await rows()).join()==='1/2,1/2,3,1/2,−1/2,1','grouping or denominator changed');
    check(await page.locator('.site-givens .math-block').count()===2,'equation inputs were not separated');
    await snap('fraction320');
    await tap('看演算');
    check(await page.locator('.site-walk').evaluate(e=>document.activeElement===e),'jump to calculation');
    await tap('下一步验算');await snap('fraction-step320');
    await tap('返回修改');
    await input.fill('x/(2+y)=1,x-y=2');await tap('本站验算');
    await page.getByText('暂时无法验算，已保留原文',{exact:true}).waitFor();
    check(await page.locator('.site-answer').count()===0,'nonlinear question was simplified');
    await tap('收起 AI 答疑');
    available=true;
    await page.setViewportSize({width:390,height:844});
    await tap('开始一次练习');
    await page.getByLabel('选择练习题目').selectOption('linear-systems-01');
    const work=page.locator('#work-step-0');
    await work.fill('x=(2,1)');
    await tap('打开 AI 答疑');await tap('核对草稿');
    await page.locator('.site-check .chat-check.issue').waitFor();
    await snap('draft');
    check((await page.locator('.site-check').innerText()).includes('第 2 个方程'),'misplaced diagnosis');
    check(checked.at(-1).context.steps[0]==='x=(2,1)'&&!checked.at(-1).question,'scope leak');
    await tap('请 AI 讲解');await button('确认发送').waitFor();
    check(!questions.length&&!submissions,'sent without confirmation');
    await tap('确认发送');await page.locator('.chat-reply').waitFor();
    check(questions.length===1&&questions[0].context.steps[0]==='x=(2,1)'&&questions[0].consent,'cloud opt-in');
    await tap('收起 AI 答疑');
    check(await work.inputValue()==='x=(2,1)'&&!submissions,'draft modified');
    check(!errors.length,errors.join(','));
    return {checked:checked.length,submissions,simulatedProviderCalls:questions.length};
  }finally{
    const clean=await page.evaluate(async({api,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const me=await (await fetch(api+'me',{headers})).json();
      return me.guest&&id===me.id&&(await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})})).ok;
    },{api,id:user.id});
    check(clean,'cleanup failed');
  }
}
