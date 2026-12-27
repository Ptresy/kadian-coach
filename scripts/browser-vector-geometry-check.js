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
    await page.screenshot({path:'output/playwright/vector-geometry-'+name+'.png',animations:'disabled'});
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
  await page.setViewportSize({width:320,height:680});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    await btn('打开 AI 答疑').tap();
    const field=page.getByLabel('输入你的问题');
    const start=async q=>{
      await field.fill(q);
      await btn('本站验算').tap();
    };
    const panel=page.locator('.site-check');
    const answer=panel.locator('.site-answer');
    const menu=panel.getByRole('group',{name:'选择向量运算'});
    const verify=async (snap)=>{
      check(!await panel.locator('.katex-error').count(),'invalid formula');
      const bad=await panel.evaluate(root=>[root,...root.querySelectorAll('button,.vector-plot,.vector-choice,.site-walk,.site-answer')].filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.className));
      check(!bad.length,'card overflow '+bad);
      await save(snap);
    };
    const original='u=(2,3)，v=(−1,0)，求u在v上的投影';
    await start(original);
    await answer.getByRole('img',{name:/垂足在反向延长线上/}).waitFor();
    await answer.locator('.katex').first().waitFor();
    await verify('foot');
    await btn('查看投影图').tap();
    const plot=answer.locator('.vector-plot');
    check(await plot.evaluate(p=>{
      const outer=p.closest('.chat-body').getBoundingClientRect(),rect=p.getBoundingClientRect();
      return document.activeElement===p&&rect.top>=outer.top-1&&rect.bottom<=outer.bottom+1;
    }),'diagram obscured');
    await verify('plot');
    const swap=btn('反过来，求 v 在 u 上的投影');
    await swap.scrollIntoViewIfNeeded();
    await verify('swap');
    await swap.tap();
    await answer.getByText('v 在 u 上的正交投影',{exact:true}).waitFor();
    await answer.locator('.katex').first().waitFor();
    check((await answer.locator('annotation').first().textContent()).includes('13}'),'wrong direction');
    await answer.locator('.math-block').first().scrollIntoViewIfNeeded();
    await verify('fraction');
    await btn('看演算').tap();
    for(let ix=0;ix<5;ix++)await btn('下一步验算').tap();
    await page.locator('.site-walk').getByText(/余下部分/).waitFor();
    await verify('residual');
    await btn('用原向量，换个运算').tap();
    await menu.waitFor();
    check(await menu.locator('button').count()===11,'missing vector operations');
    check(await menu.locator('button').evaluateAll(xs=>xs.every(x=>x.clientHeight>=44)),'tap targets');
    await verify('menu');
    await btn('夹角余弦').tap();
    await answer.locator('.katex').first().waitFor();
    await answer.getByText('夹角余弦',{exact:true}).waitFor();
    await btn('恢复原提问').tap();
    await answer.getByText('u 在 v 上的正交投影',{exact:true}).waitFor();
    await btn('返回修改').tap();
    check(await field.inputValue()===original,'initial question lost');
    await start('α=(1/2,-1,1),β=(2,1,0)');
    await menu.waitFor();
    await btn('是否正交').tap();
    await answer.getByText('两向量正交',{exact:true}).waitFor();
    await answer.locator('.katex').first().waitFor();
    await verify('greek');
    await btn('返回修改').tap();
    await start('求 (0,0) 与 (2,3) 的夹角');
    await answer.getByText('夹角未定义',{exact:true}).waitFor();
    check(!await panel.locator('svg[role=img]').count(),'invented direction');
    await btn('返回修改').tap();
    await start('u=(1,2),v=(2,3)，求投影');
    await panel.getByText('暂时无法验算，已保留原文').waitFor();
    await btn('返回修改').tap();
    check((await field.inputValue()).endsWith('求投影'),'ambiguous prompt lost');
    check(!errors.length,JSON.stringify(errors));
    check(checks===9&&submissions===0&&cloud===0,'unexpected calls '+[checks,submissions,cloud]);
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
