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
    await page.screenshot({path:'output/playwright/chat-substitution-'+name+'.png',animations:'disabled'});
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
    const draft=page.getByLabel('输入你的问题');
    const card=page.locator('.site-check');
    const review=card.locator('.substitution-check');
    const rows=review.locator('li');
    const inspect=async (question,mode='本站验算')=>{
      await draft.fill(question);
      const waiting=response('ai-chat/check');
      await btn(mode).tap();
      return (await waiting).json();
    };
    const capture=async name=>{
      await review.evaluate(node=>node.scrollIntoView({block:'center'}));
      check(await card.evaluate(el=>[el,el.closest('.chat-body'),el.querySelector('.substitution-check')].every(e=>e.scrollWidth<=e.clientWidth+1)),'overflow in chat '+name);
      await save(name);
    };
    const question='x+y=3，2x+3y=8，我算 x=1，y=x+2=2 对吗？';
    await btn('打开 AI 答疑').tap();
    const hint=await inspect(question,'只给下一步');
    check(hint.kind==='hint' && hint.title.includes('第 2 个式子')&&!JSON.stringify(hint).includes('='),'hint exposed answer');
    await btn('返回修改').tap();
    const bad=await inspect(question);
    await review.getByText('等号不成立',{exact:true}).waitFor();
    check(bad.issue&&bad.equationTrial.matches.every(Boolean)&&bad.equationTrial.inline.state==='equality','values and computation not separated');
    check((await rows.count())===2&&await rows.nth(1).getAttribute('data-flag')==='true','location');
    await card.getByText('再核对原方程',{exact:true}).waitFor();
    check((await review.locator('summary').boundingBox()).height>=44,'small summary');
    await capture('issue');
    await btn('第 2 式，成立').tap();
    await card.getByText(/第 2 式移项合并后，左边算得 8/).waitFor();
    await btn('返回修改').tap();
    check(await draft.inputValue()===question,'edit lost the typed expressions');
    const fixed=await inspect('x+y=3，2x+3y=8，我先消元得 y=2，再代入得 x=3-y 对吗？');
    await review.locator('summary').waitFor();
    check(!fixed.issue&&fixed.equationTrial.inline.state==='consistent'&&!(await rows.first().isVisible()),'fixed check');
    await review.locator('summary').tap();
    await rows.nth(1).waitFor();
    await capture('fixed');
    await btn('返回修改').tap();
    const gap=await inspect('x+y+z=3，y+z=2，我算 x=1⇒y=1，z=1 对吗？');
    await rows.nth(1).getByText('缺少条件',{exact:true}).waitFor();
    check(gap.issue&&gap.equationTrial.matches.every(Boolean)&&gap.equationTrial.inline.index===2,'wrong reason for warning');
    await capture('gap');
    await btn('只改数值再验').tap();
    await card.getByRole('textbox').first().waitFor();
    const entered=await card.getByRole('textbox').evaluateAll(nodes=>nodes.map(el=>el.value));
    check(entered.join()==='1,1,1','editing inferred values');
    await save('editing');
    check(!errors.length,'browser errors '+JSON.stringify(errors));
    check(checks===4&&!cloud&&!submissions,'unexpected requests');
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
