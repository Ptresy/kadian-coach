async (page,base='http://127.0.0.1:18717/')=>{
  if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Local QA only');
  const state=await page.context().storageState();
  if(page.url()!=='about:blank'||state.origins.length||state.cookies.length)throw Error('A new context is required');
  const api=new URL('api/',base).href;
  const response=path=>page.waitForResponse(r=>r.url().startsWith(api)&&r.url().endsWith(path)&&r.request().method()==='POST');
  const guest=response('auth/guest');
  const check=(test,message)=>{if(!test)throw Error(message)};
  const button=name=>page.getByRole('button',{name,exact:true});
  const input=name=>page.getByRole('textbox',{name,exact:true});
  const capture=async(name)=>{
    await page.waitForTimeout(190);
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'horizontal overflow '+name);
    await page.screenshot({path:'output/playwright/vector-group-'+name+'.png',animations:'disabled'});
  };
  const errors=[];
  page.on('pageerror',e=>errors.push(e.name));
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.setViewportSize({width:320,height:680});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    await button('开始一次练习').click();
    const select=page.getByLabel('选择练习题目');
    const first=input('第 1 步');
    const second=input('第 2 步');
    const press=async name=>button('插入 '+name).tap();
    const preview=page.locator('.reading-line').last();
    const math=page.locator('.math-keys .notation-keys');
    const again=async id=>{
      await button('手机导航：首页').tap();
      await button('开始一次练习').tap();
      await select.selectOption(id);
    };
    const submit=async revise=>{
      const req=response(revise?'/revise':'/sessions');
      await button(revise?'修改好了，再核验':'找到我的卡点').tap();
      const data=await (await req).json();
      check(data.diagnosis,'missing diagnosis');
      return data.diagnosis;
    };
    await select.selectOption('linear-systems-03');
    await first.tap();await press('r([A|b])=');await first.press('2');
    check(await first.inputValue()==='r([A|b])=2','matrix label');
    const partial=await submit(false);
    check(partial.status==='in_progress'&&partial.coach.detail.includes('系数矩阵'),'premature grade');
    check(!await button('进入独立检验').count(),'unearned completion');
    await page.locator('.method-check').scrollIntoViewIfNeeded();await capture('rank-part');
    if(!await second.count())await button('再写一步').tap();
    await second.tap();await press('r(A)=');await second.press('1');
    check(await second.inputValue()==='r(A)=1','separator crossed field');
    const rank=await submit(true);
    check(rank.goal_reached&&rank.steps[1].interpreted_as==='r=[[1,2]]','order');
    await preview.locator('.katex').waitFor();
    await capture('rank-done');
    await again('positive-definite-01');
    await first.tap();await press('Δ₂=');await first.press('5');await press('Δ₁=');await first.press('2');
    check(await first.inputValue()==='Δ₂=5,Δ₁=2','missed separator');
    check((await submit(false)).goal_reached,'minor pair');
    await page.setViewportSize({width:390,height:812});
    await again('positive-definite-02');
    await first.tap();await press('零=');await first.press('1');await press('负=');await first.press('0');await press('正=');await first.press('1');
    check(await first.inputValue()==='零=1,负=0,正=1','counts');
    await math.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));await capture('inertia-input');
    check((await submit(false)).goal_reached,'inertia');
    await again('positive-definite-04');
    await first.tap();await press('非正定');
    check(await first.inputValue()==='非正定','flag word');
    check((await submit(false)).goal_reached,'reading a flag');
    check(!errors.length&&!await page.locator('.katex-error').count(),'display errors');
    return {missing:false,partial:true,rank:true,minors:true,counts:true,flag:true};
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
