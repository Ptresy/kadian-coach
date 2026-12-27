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
    await page.screenshot({path:'output/playwright/equality-feedback-'+name+'.png',animations:'disabled'});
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
    await page.getByLabel('选择练习题目').selectOption('det-01');
    const first=page.getByRole('textbox',{name:'第 1 步',exact:true});
    const second=page.getByRole('textbox',{name:'第 2 步',exact:true});
    const submit=async revise=>{
      const req=response(revise?'/revise':'/sessions');
      await btn(revise?'修改好了，再核验':'找到我的卡点').tap();
      return (await (await req).json()).diagnosis;
    };
    await first.fill('1=2');
    await first.press('Enter');
    await second.fill('det(A)=8−3=5');
    const draft=await submit(false);
    check(draft.first_issue===0&&draft.final_check?.correct&&!draft.goal_reached,'endpoint');
    const final=page.locator('.step-item').nth(1);
    await final.getByText('末行答案正确').waitFor();
    await final.scrollIntoViewIfNeeded();
    await save('endpoint');
    await second.fill('det(A)=8−4=5');
    check(!await final.getByText('末行答案正确').count(),'stale endpoint');
    const correction=await submit(true);
    check(!correction.final_check&&correction.first_issue===0&&correction.steps[1].chain_issue,'conflict');
    check(!await final.getByText('末行答案正确').count(),'promoted a conflict');
    await first.fill('1=1');
    const issue=await submit(true);
    check(issue.first_issue===1&&!issue.goal_reached,'wrong line');
    await final.getByText(/第 2 个等号.*4.*5/).first().waitFor();
    await final.scrollIntoViewIfNeeded();
    await save('conflict');
    await second.fill('det(A)=2*4-3*1=8-3=5');
    const ok=await submit(true);
    check(ok.goal_reached&&ok.first_issue==null&&!ok.final_check,'unresolved correction');
    await btn('进入独立检验').waitFor();
    await save('revised');
    check(!errors.length,JSON.stringify(errors));
    check(checks===0&&submissions===1&&cloud===0,'unexpected traffic');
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
