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
    await page.screenshot({path:'output/playwright/partial-system-'+name+'.png',animations:'disabled'});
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
    const original='x+y+z=3，y+z=2，我先算 x=1，这步对吗？';
    const draft=page.getByLabel('输入你的问题');
    const card=page.locator('.site-check');
    const walk=card.getByRole('region',{name:'验算过程'});
    const inspect=async name=>{
      const wait=response('ai-chat/check');
      await btn(name).tap();
      return (await wait).json();
    };
    const press=async name=>{
      const item=btn(name);
      await item.scrollIntoViewIfNeeded();
      const box=await item.boundingBox();
      check(box&&box.width>=44&&box.height>=44,'small control '+name);
      await item.tap();
    };
    const capture=async name=>{
      check(await card.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&el.closest('.chat-body').scrollWidth<=el.closest('.chat-body').clientWidth+1),'overflow in chat '+name);
      await save(name);
    };
    await btn('打开 AI 答疑').tap();
    await draft.fill(original);
    const given=await inspect('本站验算');
    const fullyShown=async (locator,message)=>{
      check(await locator.evaluate(el=>{
        const area=el.closest('.chat-body').getBoundingClientRect();
        const rect=el.getBoundingClientRect();
        return rect.top>=area.top&&rect.bottom<=area.bottom+1;
      }),message);
    };
    const cell=k=>page.getByRole('textbox',{name:'填写 '+k+' 的值',exact:true});
    const read=async()=>Promise.all(['x','y','z'].map(k=>cell(k).inputValue()));
    await btn('接着填其余变量').waitFor();
    check(given.partialTrial.remaining===1&&given.partialTrial.forced[0]==='x','partial evidence');
    await capture('forced');
    await press('接着填其余变量');
    await cell('z').waitFor();
    check((await read()).join()==='1,,','do not solve blank cells');
    await cell('x').fill('');
    await press('代回核验');
    await card.getByRole('alert').filter({hasText:'至少填一个值'}).waitFor();
    await cell('x').fill('1');
    await cell('y').fill('1/0');
    await press('代回核验');
    await card.getByRole('alert').filter({hasText:'分母不能为 0'}).waitFor();
    check((await read()).join()==='1,1/0,','preserve malformed cell');
    await capture('invalid');
    await fullyShown(card.getByRole('alert'),'denominator message hidden');
    await cell('y').fill('0');
    const more=await inspect('代回核验');
    await btn('接着填其余变量').waitFor();
    check(more.partialTrial.remaining===0&&more.partialTrial.variable.join()==='y'&&more.partialTrial.missing.join()==='z','0 is real');
    await capture('mixed');
    await fullyShown(btn('接着填其余变量'),'continue below fold');
    await press('接着填其余变量');
    check((await read()).join()==='1,0,','restored zero');
    await cell('z').fill('2');
    const done=await inspect('代回核验');
    await btn('第 2 式，成立').waitFor();
    check(!done.issue&&done.equationTrial.unique===false&&done.equationTrial.matches.every(Boolean),'valid point only');
    await press('修改数值再验');
    await cell('x').fill('');
    await cell('z').fill('3');
    const conflict=await inspect('代回核验');
    await card.getByText('这些值不能同时成立',{exact:true}).waitFor();
    check(conflict.issue&&!conflict.partialTrial.inconsistent&&conflict.partialTrial.conflict.join()==='2','incompatible choices');
    await capture('conflict');
    await press('下一步验算');
    await walk.getByText(/第 2 式按下面的系数组合/).waitFor();
    await press('修改数值再验');
    check((await read()).join()===',0,3','must not recover removed variable');
    await press('取消填写');
    await inspect('恢复原提问');
    await btn('接着填其余变量').waitFor();
    await press('返回修改');
    check(await draft.inputValue()===original,'proposal changed original draft');
    await draft.fill('x₁+x₂+x₃+x₄=6，x₁=1');
    await inspect('本站验算');
    await press('代入我算的值');
    for(const k of ['x₁','x₂','x₃','x₄']){
      const input=cell(k);
      await input.waitFor();
      const b=await input.boundingBox();
      check(b&&b.width>=80&&b.height>=44&&await input.inputValue()==='','bad field '+k);
    }
    await cell('x₄').tap();
    await page.setViewportSize({width:320,height:429});
    await page.waitForTimeout(280);
    const rect=await cell('x₄').boundingBox(),submit=await btn('代回核验').boundingBox();
    check(rect&&submit&&rect.y>0&&rect.y+rect.height<=submit.y,'covered by keyboard');
    await cell('x₄').fill('1');
    await press('± 正负号');
    await press('/ 分数线');
    check(await cell('x₄').inputValue()==='-1/','signed fraction controls');
    await page.setViewportSize({width:320,height:720});
    await cell('x₄').fill('-1/2');
    await capture('fields');
    const fraction=await inspect('代回核验');
    await btn('接着填其余变量').waitFor();
    check(fraction.system.entries.join()===',,,-1/2'&&fraction.partialTrial.feasible,'indexed fraction');
    check(!errors.length&&!await page.locator('.katex-error').count(),'rendering');
    check(checks===7&&!cloud&&!submissions,'unexpected requests');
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
