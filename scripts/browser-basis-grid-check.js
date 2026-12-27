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
    await page.screenshot({path:'output/playwright/basis-grid-'+name+'.png',animations:'disabled'});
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
    await page.getByLabel('选择练习题目').selectOption('basis-dimension-02');
    await page.getByRole('textbox',{name:'第 1 步',exact:true}).fill('[[-1,-1],[-1,1],[1,0],[0,1]]');
    const submitted=response('/sessions');
    await btn('找到我的卡点').tap();
    check((await (await submitted).json()).diagnosis.goal_reached,'kernel basis');
    const request=response('/variant');
    await btn('进入独立检验').tap();
    const variant=await (await request).json();
    check(variant.grid_shape[0]===4&&variant.grid_shape[1]===null,'hidden dimension');
    await btn('填格作答').tap();
    const cells=page.locator('.grid-brackets input');
    await cells.first().waitFor();
    check(await cells.count()===4,'unexpected preset');
    await btn('4 列').tap();
    const counts=await cells.evaluateAll(list=>list.map(el=>[el.offsetWidth,el.offsetHeight]));
    check(counts.length===16&&counts.every(([w,h])=>w>=44&&h>=44),'small tap targets '+JSON.stringify(counts));
    await cells.nth(11).fill('0');
    await btn('2 列').tap();
    await page.getByRole('alert').filter({hasText:/请先清空/}).waitFor();
    check(await cells.count()===16 && await cells.nth(11).inputValue()==='0','discarded zero');
    await save('width');
    await cells.nth(11).fill('');
    await cells.nth(8).fill('-3/4');
    await btn('2 列').tap();
    check(await cells.count()===8&&await cells.nth(4).inputValue()==='-3/4','wrong reshape');
    await page.setViewportSize({width:390,height:844});
    await cells.nth(7).fill('1/2');
    await cells.nth(7).press('Enter');
    check(await cells.nth(0).evaluate(el=>document.activeElement===el),'missing earlier cell');
    await save('basis');
    await page.setViewportSize({width:1280,height:860});
    await btn('4 列').click();
    await save('desktop');
    check(await cells.count()===16&&!await btn('提交我的答案').count(),'invalid submit control');
    await btn('取消填格').click();
    check(await page.locator('#variant-answer').inputValue()==='','cancel');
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
