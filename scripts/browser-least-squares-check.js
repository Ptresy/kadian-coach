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
    await page.screenshot({path:'output/playwright/least-squares-'+name+'.png',animations:'disabled'});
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
    const input=page.getByLabel('输入你的问题');
    await btn('打开 AI 答疑').tap();
    await input.waitFor();
    const card=page.locator('.site-check');
    const run=async(name,op)=>{
      const key=btn(name);
      await key.scrollIntoViewIfNeeded();
      const box=await key.boundingBox();
      check(box&&box.height>=43.8,'small target '+name+' '+box?.height);
      const wait=response('/ai-chat/check');
      await key.tap();
      const result=await (await wait).json();
      if(op==='menu'){
        check(result.kind==='fit'&&result.actions.length===6,'fit menu missing');
        await card.getByRole('group',{name:'选择矩阵运算'}).waitFor();
      }else{
        check(result.kind==='math'&&result.fit?.operation===op,'wrong calculation '+op+' '+result.title);
        await card.locator('.site-source').first().waitFor();
        await card.getByText(result.title,{exact:true}).first().waitFor();
        await card.locator('.site-answer .katex').first().waitFor();
        check(!await card.locator('.katex-error').count(),'formula render failed for '+op);
      }
      await page.waitForTimeout(170);
      const choices=card.locator(op==='menu'?'.matrix-choice [role=group]':'.trial-entry');
      check(await choices.evaluate(el=>{
        const view=el.closest('.chat-body').getBoundingClientRect(),rect=el.getBoundingClientRect();
        return rect.bottom<=view.bottom+1&&rect.top>=view.top-1;
      }),'next control hidden '+op);
      return result;
    };
    const original='求解 Ax=b，A=[1 0;1 1;1 2]，b=(1,2,4)ᵀ';
    await input.fill(original);
    const initial=await run('本站验算','system');
    check(initial.title==='方程组无解','mistaken exact solution');
    await save('inconsistent');
    const ls=await run('看最小二乘解','least_squares');
    check(ls.answer.includes('frac{5}{6}')&&ls.answer.includes('frac{3}{2}')&&ls.reason.includes('无精确解'),'wrong fit');
    await btn('看演算').tap();
    await page.waitForTimeout(240);
    const steps=card.getByRole('region',{name:'验算过程'});
    check((await steps.innerText()).includes('正规方程'),'gram rows not explained');
    await save('normal');
    let depth=0;
    while(await btn('下一步验算').isEnabled()&&depth<30){
      await btn('下一步验算').tap();
      depth++;
      await page.waitForTimeout(60);
      check(!await card.locator('.katex-error').count(),'math issue at '+depth);
    }
    check(depth===ls.frames.length+ls.details.length-1,'step count '+depth);
    check((await steps.innerText()).includes('残差平方和'),'distance check');
    await save('steps');
    const projected=await run('看投影 p = Ax','column_projection');
    check(projected.answer.includes('frac{23}{6}')&&projected.fit.input===ls.fit.input,'projection data changed');
    await save('projection');
    const rest=await run('看残差 r = b − p','fit_residual');
    check(rest.answer.includes('- \\frac{1}{3}'),'residual sign');
    const distance=await run('看最短距离','fit_distance');
    check(distance.answer.includes('sqrt{6}'),'squared distance instead of distance');
    await run('看正规方程怎么列','normal');
    await run('用同一组 A 和 b，换个问题','menu');
    await save('menu');
    await run('最小二乘解','least_squares');
    await run('恢复原提问','system');
    await btn('返回修改').tap();
    check(await input.inputValue()===original,'original question not restored');
    await input.fill('A=[1 2;2 4]，b=(1,0)，求最小二乘解');
    const family=await run('本站验算','least_squares');
    check(family.title.includes('无穷多')&&family.reason.includes('唯一')&&family.answer.includes('t_'),'dependent columns');
    await save('family');
    const unique=await run('看投影 p = Ax','column_projection');
    check(!unique.answer.includes('t_')&&unique.answer.includes('frac{1}{5}'),'projection must be unique');
    check(!errors.length,JSON.stringify(errors));
    check(checks===11&&!submissions&&!cloud,'traffic '+checks);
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
