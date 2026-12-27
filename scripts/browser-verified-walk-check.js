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
    await page.screenshot({path:'output/playwright/verified-walk-'+name+'.png',animations:'disabled'});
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
    await btn('开始一次练习').tap();
    await page.getByLabel('选择练习题目').selectOption('orthogonality-04');
    const field=page.getByRole('textbox',{name:'第 1 步',exact:true});
    const submit=async revise=>{
      const req=response(revise?'/revise':'/sessions');
      await btn(revise?'修改好了，再核验':'找到我的卡点').tap();
      return (await (await req).json()).diagnosis;
    };
    await field.fill('AᵀAx=Aᵀb');
    const incomplete=await submit(false);
    check(!incomplete.coach.walk&&!incomplete.goal_reached,'a setup unlocked a final answer');
    await btn('再写一步').tap();
    const answer=page.getByRole('textbox',{name:'第 2 步',exact:true});
    await answer.fill('x=(5/6,3/2)');
    const d=await submit(true);
    check(d.goal_reached&&d.coach.walk?.rows.length===5&&d.coach.process==='result_only','walk or result-only status missing');
    const details=page.locator('.method-walk');
    const summary=details.locator('summary');
    await summary.scrollIntoViewIfNeeded();
    check((await summary.boundingBox()).height>=44,'small disclosure');
    await summary.tap();
    const quiz=details.getByRole('group');
    await quiz.waitFor();
    await summary.evaluate(el=>el.scrollIntoView({block:'start'}));
    const equations=details.locator('.walk-equation[role=math]');
    await details.locator('.walk-equation .katex .mfrac').first().waitFor();
    await save('walk');
    const content=await details.innerText();
    check(await equations.count()===5&&(await equations.nth(3).getAttribute('aria-label')).includes('0 − 1/3 + 1/3 = 0'),'missing arithmetic');
    check(content.includes('‖b−q‖² = 1/6')&&content.includes('不计分'),'missing reasoning');
    check(!await details.locator('.katex-error').count(),'malformed formula');
    check(await details.locator('.walk-equation>.math-inline').evaluateAll(rows=>rows.length>5&&rows.every(el=>el.scrollWidth<=el.clientWidth+1)),'clipped equation');
    const attempt=async label=>{
      const option=quiz.getByRole('button',{name:label,exact:true});
      await option.scrollIntoViewIfNeeded();
      const hit=await option.boundingBox();
      check(hit.height>=44&&hit.width>=44,'small quiz button');
      await option.tap();
      await page.waitForTimeout(120);
      check((await option.getAttribute('aria-pressed'))==='true','unselected');
    };
    await attempt('0');
    await details.getByText('再比较一下。',{exact:true}).waitFor();
    await attempt('3');
    await details.getByText('答对了。',{exact:true}).waitFor();
    await details.locator('[aria-live]').scrollIntoViewIfNeeded();
    await save('quiz');
    check((await details.innerText()).includes('19/6'),'incorrect perturbation');
    check(await details.evaluate(el=>el.scrollWidth<=el.clientWidth+1),'walk overflow');
    check((await field.inputValue())==='AᵀAx=Aᵀb'&&(await answer.inputValue())==='x=(5/6,3/2)','stored steps changed');
    await answer.fill('x=(1,2)');
    await details.waitFor({state:'detached'});
    const wrong=await submit(true);
    check(!wrong.coach.walk&&wrong.status==='needs_revision','walk shown on incorrect answer');
    await answer.fill('x=(5/6,3/2)');
    const fixed=await submit(true);
    check(fixed.goal_reached&&fixed.coach.walk,'no walk after fixing answer');
    await summary.tap();
    await quiz.waitFor();
    check(!await quiz.locator('button[aria-pressed=true]').count(),'quiz state leaked into new revision');
    check(!errors.length,'browser errors');
    check(!cloud&&submissions===1&&!checks,'extra request');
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
