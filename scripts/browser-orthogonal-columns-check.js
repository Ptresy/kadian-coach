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
    await page.screenshot({path:'output/playwright/orthogonal-columns-'+name+'.png',animations:'disabled'});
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
  await page.setViewportSize({width:320,height:735});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    const original='A=[1 0;1 1;1 2]';
    const draft=page.getByLabel('输入你的问题');
    const card=page.locator('.site-check');
    const menu=card.getByRole('group',{name:'选择矩阵运算'});
    const factors=card.getByRole('group',{name:'查看分解结果'});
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
    const math=async prefix=>{
      const formula=card.locator('.qr-factor .katex annotation');
      await formula.waitFor({state:'attached'});
      check((await formula.textContent()).startsWith(prefix+'='),'wrong matrix '+prefix);
      check(!await card.locator('.katex-error').count(),'math error '+prefix);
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
    const qr=await inspect('QR 分解');
    check(qr.qr.rank===2&&qr.qr.skipped.length===0,'wrong rank');
    await factors.waitFor();
    await math('Q');
    await factors.scrollIntoViewIfNeeded();
    await capture('q');
    await press('R · 系数');
    await math('R');
    check(await btn('R · 系数').getAttribute('aria-pressed')==='true','selected R');
    await capture('r');
    await press('看演算');
    await press('查看第 2 列');
    await walk.getByText(/每个系数都要除以/).waitFor();
    await walk.locator('.katex').waitFor();
    check((await walk.locator('annotation').textContent()).includes('\\frac{3}{3}=1'),'coefficient');
    await capture('column');
    await press('下一步验算');
    await walk.getByText(/减去投影/).waitFor();
    await press('核对正交性和乘积');
    await walk.getByText(/非对角项都是/).waitFor();
    await press('下一步验算');
    await walk.getByText(/乘回去检查/).waitFor();
    check(await btn('下一步验算').isDisabled(),'invalid final step');
    await capture('checked');
    await inspect('同一矩阵，换个运算');
    await menu.waitFor();
    const gs=await inspect('施密特正交化');
    check(gs.qr.factors[0].startsWith('U='),'wrong basis');
    await math('U');
    await btn('返回修改').tap();
    check(await draft.inputValue()===original+'，求施密特正交化','matrix changed or previous operation accumulated');
    await draft.fill('B=[1 2 0;1 2 1;0 0 1]，求 QR 分解');
    const reduced=await inspect('本站验算');
    check(reduced.qr.rank===2&&reduced.qr.skipped.join()==='2','dependent column');
    await factors.waitFor();
    await press('看演算');
    await press('查看第 2 列，没有新方向');
    await press('下一步验算');
    await walk.getByText(/不能除以零/).waitFor();
    await capture('dependent');
    await press('查看第 3 列');
    await walk.getByText(/第 3 列/).waitFor();
    check(!errors.length&&!await page.locator('.katex-error').count(),'errors');
    await btn('返回修改').tap();
    await draft.fill('求 [0 0;0 0] 的 QR 分解');
    const zero=await inspect('本站验算');
    check(zero.qr.rank===0&&!zero.qr.factors.length,'zero space');
    await walk.waitFor();
    await card.getByText(/基为空/).waitFor();
    check(!await factors.count()&&!await btn('核对正交性和乘积').count(),'invented a column');
    await capture('zero');
    check(!errors.length&&!await page.locator('.katex-error').count(),'rendering');
    check(checks===6&&!submissions&&!cloud,'extra math requests or cloud calls');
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
