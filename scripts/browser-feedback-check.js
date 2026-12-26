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
    let revisions=0;
    page.on('request',r=>{if(r.method()==='POST'&&r.url().endsWith('/revise'))revisions++});
    await select.selectOption('det-01');
    await first.fill('先展开第一行');await second.fill('det(A)=2*4+3*1');
    const mistake=await submit(false);
    check(mistake.first_issue===1,'target step');
    const fix=button('编辑第 2 步');
    await fix.waitFor();
    const verdict=page.locator('.step-verdict.incorrect');
    const area=page.locator('.answer-sheet');
    const text=await area.innerText();
    check(text.split(mistake.coach.detail).length===2&&!text.includes('语义通道'),'repeated feedback');
    check(!await button('进入独立检验').count()&&!await area.locator('.math-keys').isVisible(),'premature completion');
    for (const el of [fix,button('查看第 2 步的指引')]) {
      const r=await el.boundingBox();
      check(r&&r.height>=44&&r.y>=60&&r.y+r.height<=615,'actions offscreen');
    }
    await capture('inline-issue');
    await page.locator('.method-feedback summary').tap();
    const responseCoach=response('/coach');
    await button('我算错了').tap();
    check((await responseCoach).ok(),'feedback request');
    await page.locator('.method-feedback [aria-pressed=true]').waitFor({state:'attached'});
    await fix.tap();
    check(await second.evaluate(e=>e===document.activeElement),'target focus');
    await area.locator('.math-keys').waitFor();
    await second.fill('5');
    check(!await button('对判断有异议').count()&&!await fix.count()&&!await verdict.count(),'old issue after edit');
    const corrected=await submit(true);
    check(corrected.goal_reached&&revisions===1,'revision');
    const practice=button('进入独立检验');
    await practice.waitFor();
    check(await practice.count()===1,'multiple actions');
    const b=await practice.boundingBox();
    check(b&&b.y>=60&&b.y+b.height<=615,'next question not visible');
    await capture('inline-correct');
    await button('补写关键一步').tap();
    const third=input('第 3 步');
    await third.waitFor();
    check(await first.inputValue()==='先展开第一行'&&await second.inputValue()===''&&await third.inputValue()==='5','answer replaced');
    check(!await practice.count()&&!await button('对判断有异议').count(),'stale feedback');
    await button('保留上次核验，不增加修订').tap();
    await practice.waitFor();
    check(!await third.count()&&await second.inputValue()==='5'&&revisions===1,'unnecessary revision');
    await button('补写关键一步').tap();
    await second.fill('det(A)=2*4-3*1');
    check((await submit(true)).goal_reached&&revisions===2,'supplement lost');
    await page.setViewportSize({width:390,height:844});
    await again('linear-systems-03');
    await first.fill('r(A)=1');await second.fill('r(A|b)=2');
    check((await submit(false)).goal_reached,'rank answer');
    await button('补写关键一步').tap();
    check(await first.inputValue()===''&&await second.inputValue()==='r(A)=1'&&await third.inputValue()==='r(A|b)=2','multiple lines were split');
    await button('保留上次核验，不增加修订').tap();
    await practice.waitFor();
    await practice.tap();await input('你的答案').waitFor();
    check(!errors.length,'page errors');
    return {targetStep:true,noDuplicate:true,correctCTA:true,preserved:true,revisions};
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
