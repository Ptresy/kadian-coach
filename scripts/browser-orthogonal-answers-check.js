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
    await page.screenshot({path:'output/playwright/orthogonal-answers-'+name+'.png',animations:'disabled'});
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
    await page.getByLabel('选择练习题目').selectOption('orthogonality-01');
    const first=page.getByRole('textbox',{name:'第 1 步',exact:true});
    const submit=async revise=>{
      const req=response(revise?'/revise':'/sessions');
      await btn(revise?'修改好了，再核验':'找到我的卡点').tap();
      return (await (await req).json()).diagnosis;
    };
    await first.fill('s=uᵀv=2=−2');
    const issue=await submit(false);
    check(!issue.goal_reached&&issue.first_issue===0&&issue.steps[0].chain_issue,'bad equality accepted');
    const error=page.locator('.step-item').first();
    await error.getByText(/第 3 个等号.*单独符合/).first().waitFor();
    await error.scrollIntoViewIfNeeded();
    await save('chain');
    await first.fill('v·u=−2，故正交');
    const conflict=await submit(true);
    check(!conflict.goal_reached&&conflict.steps[0].format_issue&&conflict.steps[0].reason.includes('正交'),'mixed verdict ignored');
    await error.scrollIntoViewIfNeeded();
    await save('claim');
    await first.fill('v·u=−2≠0，故不正交');
    const passed=await submit(true);
    check(passed.goal_reached&&passed.first_issue===null,'equivalent reversed dot rejected');
    const generated=response('/variant');
    await btn('进入独立检验').tap();
    const variant=await (await generated).json();
    const numbers=variant.latex.match(/-?\d+/g).map(Number);
    check(numbers.length===6&&!('answer' in variant),'dot input');
    const value=numbers.slice(0,3).reduce((s,x,i)=>s+x*numbers[i+3],0);
    const field=page.getByRole('textbox',{name:'你的答案',exact:true});
    await field.fill('vᵀu='+value+'，故'+(value?'正交':'不正交'));
    const bad=response('/preview');
    await page.getByRole('button',{name:/先看读法/}).tap();
    check((await bad).status()===422,'contradictory preview');
    await page.getByText(/内积等于零才正交/).first().waitFor();
    await save('repair');
    await field.fill('vᵀu='+value+'，故'+(value?'不正交':'正交'));
    const read=response('/preview');
    await page.getByRole('button',{name:/先看读法/}).tap();
    check((await (await read).json()).reading==='s='+value,'incorrect preview');
    const graded=response('/answer');
    await btn('提交我的答案').tap();
    const data=await (await graded).json();
    check(data.attempts===1&&data.correct&&data.first_correct,'preview consumed an attempt');
    await btn('已完成本题').waitFor();
    await save('complete');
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
