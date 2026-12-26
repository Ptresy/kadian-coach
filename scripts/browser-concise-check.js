async (page,base='http://127.0.0.1:18717/')=>{
  const state=await page.context().storageState();
  if(page.url()!=='about:blank'||state.origins.length||state.cookies.length)throw Error('A fresh context is required');
  const endpoint=new URL('api/',base).href;
  const guest=page.waitForResponse(r=>r.url()===endpoint+'auth/guest'&&r.ok()&&r.request().method()==='POST');
  const errors=[];
  page.on('pageerror',e=>errors.push(e.name));
  page.on('request',r=>{
    if(r.method()==='POST'&&r.url().startsWith(endpoint+'ai-'))errors.push('cloud request');
  });
  const button=name=>page.getByRole('button',{name,exact:true});
  const step=i=>page.getByRole('textbox',{name:'第 '+i+' 步',exact:true});
  const check=(ok,msg)=>{if(!ok)throw Error(msg)};
  const submit=async(revision=false)=>{
    const done=page.waitForResponse(r=>r.request().method()==='POST'&&r.ok()&&
      (revision?r.url().endsWith('/revise'):r.url()===endpoint+'sessions'));
    await button(revision?'修改好了，再核验':'找到我的卡点').click();
    return (await (await done).json()).diagnosis;
  };
  const screen=async(width,locator,name)=>{
    await page.setViewportSize({width,height:740});
    await page.waitForTimeout(310);
    await locator.evaluate(el=>el.scrollIntoView({block:'center',behavior:'instant'}));
    await page.waitForFunction(()=>document.querySelector('.chat-fab').getBoundingClientRect().bottom<=
      document.querySelector('.topbar').getBoundingClientRect().bottom);
    check(await locator.evaluate(el=>{
      const box=el.getBoundingClientRect();
      return box.top>=document.querySelector('.topbar').getBoundingClientRect().bottom &&
        box.bottom<=document.querySelector('.mobile-rail').getBoundingClientRect().top;
    }),'verdict outside screen '+name);
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'horizontal scroll '+name);
    check(await locator.evaluate(el=>el.scrollWidth<=el.clientWidth+1),'clipping '+name);
    await page.screenshot({path:'output/playwright/concise-'+name+'.png',animations:'disabled'});
  };
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.setViewportSize({width:390,height:740});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'disposable user required');
  try{
    await button('开始一次练习').click();
    await step(1).waitFor();
    await page.getByText('可以只写结果',{exact:true}).waitFor();
    await page.locator('.workspace .katex').first().waitFor();
    await page.screenshot({path:'output/playwright/concise-start.png',animations:'disabled'});
    await step(1).fill('det(A)=11');
    await step(1).press('Enter');
    await step(2).fill('5');
    const mixed=await submit();
    check(mixed.first_issue===0&&!mixed.goal_reached&&mixed.final_check?.correct,'incorrect process ignored');
    const notice=page.locator('.separate-outcome');
    await notice.getByText('末行答案正确').waitFor();
    check(!await button('修改好了，再核验').count(),'duplicate revision without editing');
    await screen(320,notice,'conflict');
    await button('删除第 1 步').click();
    check(await step(1).inputValue()==='5'&&await notice.count()===0,'stale conflict');
    const simple=await submit(true);
    check(simple.coach.process==='result_only'&&simple.goal_reached,'short answer');
    const reading=page.locator('.reading-line');
    await reading.getByText('det(A)=5').waitFor();
    check(await step(1).inputValue()==='5','overwritten original answer');
    await screen(390,reading,'result');
    await step(1).fill('2×4−3×1');
    await step(1).press('Enter');
    await step(2).fill('=5');
    check(!await reading.count(),'stale canonical reading');
    const expanded=await submit(true);
    check(expanded.coach.process==='supported'&&expanded.goal_reached,'chained equality');
    await reading.nth(1).waitFor();
    await screen(320,reading.first(),'chain');
    await button('删除第 2 步').click();
    await step(1).fill('1/2(10)');
    const unclear=await submit(true);
    check(unclear.status==='uncertain'&&unclear.coach.detail.includes('分母'),'ask about ambiguous division');
    await page.getByText(/除号后紧接括号有两种读法/).first().waitFor();
    const original='\\[ |A|=2(4)−3(1)=\\boxed{5} \\]';
    await step(1).fill(original);
    const corrected=await submit(true);
    check(corrected.goal_reached&&corrected.coach.process==='supported','formatted answer');
    check((await step(1).inputValue())===original,'raw math was changed');
    const math=reading.locator('.katex');
    await math.nth(2).waitFor();
    const shown=(await math.locator('annotation').allTextContents()).join('');
    check(shown.includes('\\times')&&shown.endsWith('=5'),'missing product signs or final answer');
    check(await reading.locator('.math-inline').evaluateAll(nodes=>nodes.every(el=>el.scrollWidth<=el.clientWidth+1)),'clipped numeric result');
    await screen(320,reading.first(),'wrapped');
    check(!errors.length,'unexpected calls or errors '+errors);
    return ['mixed','result_only','supported','ambiguous','wrapped'];
  }finally{
    const cleaned=await page.evaluate(async({endpoint,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const owner=await (await fetch(endpoint+'me',{headers})).json();
      if(owner.id!==id||!owner.guest)return false;
      const deleted=await fetch(endpoint+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})});
      if(deleted.ok)localStorage.removeItem('stuck-coach-token');
      return deleted.ok;
    },{endpoint,id:user.id});
    check(cleaned,'QA guest cleanup failed');
  }
}
