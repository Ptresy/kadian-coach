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
    await page.screenshot({path:'output/playwright/component-groups-'+name+'.png',animations:'disabled'});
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
  await page.setViewportSize({width:320,height:690});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    await btn('开始一次练习').tap();
    await page.getByLabel('选择练习题目').selectOption('linear-systems-01');
    const first=page.getByRole('textbox',{name:'第 1 步',exact:true});
    const second=page.getByRole('textbox',{name:'第 2 步',exact:true});
    const review=async state=>{
      await btn('打开 AI 答疑').tap();
      const req=response('/ai-chat/check');
      await btn('核对草稿').tap();
      const note=(await (await req).json()).check;
      check(note.state===state,'expected '+state+' got '+note.state);
      const card=page.locator('.site-check .chat-check.'+state);
      await card.waitFor();
      await card.scrollIntoViewIfNeeded();
      await save('check-'+state);
      await btn('收起 AI 答疑').tap();
      return note;
    };
    await first.fill('x=1');
    const missing=await review('pending');
    check(missing.detail.includes('还缺 y')&&await first.inputValue()==='x=1','missing y');
    const req=response('/sessions');
    await btn('找到我的卡点').tap();
    const incomplete=(await (await req).json()).diagnosis;
    check(incomplete.status==='uncertain'&&incomplete.steps[0].format_issue,'charged incomplete input');
    await page.locator('.step-item').first().getByText(/还缺 y/).first().waitFor();
    await save('missing');
    await first.fill('y=2，');
    await first.press('Enter');
    await second.fill('所以 x=1');
    await review('ok');
    check(await first.inputValue()==='y=2，'&&await second.inputValue()==='所以 x=1','changed draft');
    const revision=response('/revise');
    await btn('修改好了，再核验').tap();
    const fixed=(await (await revision).json()).diagnosis;
    check(fixed.goal_reached&&fixed.steps[1].interpreted_as==='x=[[1],[2]]','order');
    await btn('进入独立检验').waitFor();
    await save('fixed');
    check(!errors.length,JSON.stringify(errors));
    check(checks===2&&submissions===1&&cloud===0,'unexpected traffic');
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
