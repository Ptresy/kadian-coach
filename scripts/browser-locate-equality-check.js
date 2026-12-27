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
    await page.screenshot({path:'output/playwright/locate-equality-'+name+'.png',animations:'disabled'});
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
    const field=page.getByRole('textbox',{name:'第 1 步',exact:true});
    const submit=async(revise)=>{
      const wait=response(revise?'/revise':'/sessions');
      await btn(revise?'修改好了，再核验':'找到我的卡点').tap();
      return (await (await wait).json()).diagnosis;
    };
    const focus=async(text,ordinal,sign,snap)=>{
      const locate=btn('定位第 1 步原稿中的第 '+ordinal+' 个等号');
      await locate.waitFor();
      check((await locate.locator('mark').textContent())===sign,'incorrect operator');
      await locate.evaluate(el=>el.scrollIntoView({block:'center'}));
      const box=await locate.boundingBox();
      check(box.height>=44&&box.x>=0&&box.x+box.width<=320.5,'locator bounds');
      await save(snap);
      await locate.tap();
      const at=[...text.matchAll(/(?<![!<>])[=＝](?!>)/g)][ordinal-1].index+1;
      check(await field.evaluate((el,at)=>el===document.activeElement&&el.selectionStart===at&&el.selectionEnd===at,at),'caret placement');
      check(await field.inputValue()===text,'original changed');
      check(!await btn('修改好了，再核验').count(),'jump dirtied work');
      await page.setViewportSize({width:320,height:380});
      await page.waitForTimeout(180);
      check(await field.evaluate(el=>{
        const r=el.getBoundingClientRect();
        return r.top>=document.querySelector('.topbar').getBoundingClientRect().bottom-1&&
          r.bottom<=document.querySelector('.mobile-rail').getBoundingClientRect().top+1;
      }),'fixed bars overlap');
      await save(snap+'-short');
      await page.setViewportSize({width:320,height:720});
    };
    const first='s=uᵀv＝2＝−2';
    await field.fill(first);
    const initial=await submit(false);
    check(initial.steps[0].chain_position===3,'ordinal counts a shortened expression');
    await focus(first,3,'＝','label');
    const second='v·u=4=-2!=0，故不正交';
    await field.fill(second);
    check(!await page.locator('.equality-locate').count(),'stale location');
    const revision=await submit(true);
    check(revision.steps[0].chain_position===2,'inequality counted');
    await focus(second,2,'=','claim');
    const long='s=uᵀv=1'+'+(0*1*2)'.repeat(11)+'=−2';
    await field.fill(long);
    const later=await submit(true);
    check(later.steps[0].chain_position===3,'long input');
    await field.evaluate(el=>el.scrollTop=0);
    await focus(long,3,'=','long');
    check(await field.evaluate(el=>el.scrollHeight<=el.clientHeight+1||el.scrollTop>0),'caret outside long textarea');
    await field.fill('v·u=1−1−2=−2，故不正交');
    const done=await submit(true);
    check(done.goal_reached&&done.first_issue===null,'failed correction');
    await btn('进入独立检验').waitFor();
    check(!await page.locator('.equality-locate').count()&&!done.steps[0].chain_position,'stale sign on correct step');
    check(!errors.length,JSON.stringify(errors));
    check(submissions===1&&!cloud&&!checks,'unexpected network operations');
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
