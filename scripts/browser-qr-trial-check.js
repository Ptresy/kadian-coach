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
    await page.screenshot({path:'output/playwright/qr-trial-'+name+'.png',animations:'disabled'});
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
  await page.setViewportSize({width:320,height:700});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    const original='B=[1 1;1 -1]';
    const draft=page.getByLabel('输入你的问题');
    const card=page.locator('.site-check');
    const menu=card.getByRole('group',{name:'选择矩阵运算'});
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
    await menu.waitFor();
    check(given.kind==='matrix'&&!given.answer,'unsolicited result');
    const left=page.getByLabel('填写矩阵 Q',{exact:true});
    const right=page.getByLabel('填写矩阵 R',{exact:true});
    const pair='1/√2 [-1 1;-1 -1]';
    await press('核验我的 QR');
    await left.waitFor();
    check(await left.inputValue()==='' && await right.inputValue()==='','do not reveal solutions');
    const symbols=await btn('插入根号').boundingBox();
    const footer=await btn('代回核验').boundingBox();
    check(symbols&&footer&&symbols.y+symbols.height<=footer.y,'root key clipped');
    await capture('empty');
    await press('代回核验');
    await card.getByRole('alert').filter({hasText:'先填写 Q'}).waitFor();
    await left.fill('1/');
    await press('插入根号');
    check(await left.inputValue()==='1/√','root insertion');
    await left.fill(pair);
    await right.fill('√2 0\n0 1/0');
    await press('代回核验');
    await card.getByRole('alert').filter({hasText:'第 2 行第 2 列'}).waitFor();
    check(await left.inputValue()===pair,'cleared valid field');
    await capture('invalid');
    await right.fill('√2 0\n0 √2');
    const incorrect=await inspect('代回核验');
    check(incorrect.issue && incorrect.qrTrial.failure==='product','should catch missing sign');
    await btn('乘积还原，需检查').waitFor();
    await card.locator('.site-answer .katex').waitFor();
    await capture('mismatch');
    await press('乘积还原，需检查');
    await walk.getByText(/QR 第 1 行第 1 列/).waitFor();
    await press('修改 Q、R 再核对');
    await left.waitFor();
    check(await left.inputValue()===pair && await right.inputValue()==='[√2 0;0 √2]','revision');
    await right.fill('-√2 0\n0 √2');
    const corrected=await inspect('代回核验');
    check(!corrected.issue && corrected.qrTrial.steps.join()==='pass,pass,pass,pass','equivalent sign was rejected');
    await btn('乘积还原，通过').waitFor();
    await capture('accepted');
    await press('列正交归一，通过');
    await walk.getByText(/不同列内积为 0/).waitFor();
    await press('修改 Q、R 再核对');
    await left.waitFor();
    await press('取消填写');
    await btn('乘积还原，通过').waitFor();
    await inspect('恢复原提问');
    await menu.waitFor();
    await press('返回修改');
    check(await draft.inputValue()===original,'original changed after trial');
    check(!errors.length&&!await page.locator('.katex-error').count(),'rendering');
    check(checks===4 && !submissions && !cloud,'unexpected network activity');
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
