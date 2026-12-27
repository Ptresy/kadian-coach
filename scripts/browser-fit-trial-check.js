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
    await page.screenshot({path:'output/playwright/fit-trial-'+name+'.png',animations:'disabled'});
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
    const original='A=[1 0;1 1;1 2]，b=(1,2,4)';
    const draft=page.getByLabel('输入你的问题');
    const card=page.locator('.site-check');
    const group=card.getByRole('group',{name:'选择矩阵运算'});
    let count=0;
    const field=i=>page.getByRole('textbox',{name:'向量第 '+i+' 个分量',exact:true});
    const press=async name=>{
      const button=btn(name);
      await button.scrollIntoViewIfNeeded();
      const box=await button.boundingBox();
      check(box&&box.width>=44&&box.height>=44,'small target '+name);
      await button.tap();
    };
    const inspect=async(name,want,issue=false)=>{
      const promised=response('ai-chat/check');
      await btn(name).tap();
      const payload=await (await promised).json();
      count++;
      if(want==='menu'){
        check(payload.kind==='fit'&&payload.actions.length===6&&!payload.answer,'answer shown before checking');
        await group.waitFor();
        await btn('系数 x').waitFor();
      }else{
        check(payload.fit?.operation===want&&!!payload.issue===issue,'unexpected check '+JSON.stringify(payload).slice(0,140));
        await card.locator('.site-answer h3').filter({hasText:payload.title}).waitFor();
        await card.locator('.site-answer .katex').first().waitFor();
        check(!await card.locator('.katex-error').count(),'render failed '+want);
      }
      return payload;
    };
    const paste=async entries=>{
      const input=field(1);
      await input.focus();
      const handled=await input.evaluate((el,entries)=>{
        const data=new DataTransfer();data.setData('text/plain','('+entries.join('，')+')ᵀ');
        return !el.dispatchEvent(new ClipboardEvent('paste',{clipboardData:data,cancelable:true,bubbles:true}));
      },entries);
      check(handled,'vector paste ignored');
      for(let j=0;j<entries.length;j++)check(await field(j+1).inputValue()===entries[j],'incorrect component '+j);
    };
    await btn('打开 AI 答疑').tap();
    await draft.fill(original);
    await inspect('本站验算','menu');
    await save('menu');
    await press('系数 x');
    await field(2).waitFor();
    check(!await field(3).count()&&!await field(1).inputValue(),'wrong coefficient size or leaked solution');
    await field(1).fill('1/0');
    await field(2).fill('0');
    await press('代回核验');
    await card.getByText(/分母不能为 0/).waitFor();
    await field(1).fill('1');
    const incorrect=await inspect('代回核验','check_x',true);
    check(incorrect.reason.includes('第 1 列')&&!incorrect.answer.includes('frac{5}{6}'),'should name the failing condition only');
    await save('wrong');
    await press('修改 x 再验');
    check(await field(1).inputValue()==='1'&&await field(2).inputValue()==='0','lost candidate');
    await page.setViewportSize({width:320,height:390});
    await paste(['5/6','3/2']);
    await save('typing');
    const fixed=await inspect('代回核验','check_x');
    check(fixed.title.includes('不是精确解')&&fixed.title.includes('最小二乘'),'confused exact and fitted');
    await page.waitForTimeout(180);
    for (const control of await page.locator('.chat-confirm button').all()) {
      const box=await control.boundingBox();
      check(box&&box.x>=0&&box.x+box.width<=321&&box.y+box.height<=391&&box.height>=44,'hidden footer button');
    }
    check(await page.locator('.chat-confirm').getByText('恢复原提问').count()===1,'draft recovery not pinned');
    await page.setViewportSize({width:320,height:720});
    await save('correct');
    await inspect('恢复原提问','menu');
    await press('投影 p');
    await paste(['1','2','4']);
    const outside=await inspect('代回核验','check_projection',true);
    check(outside.title.includes('不在列空间')&&outside.details.some(d=>d.caption.includes('线性组合')),'missing membership');
    await save('outside');
    await press('修改 p 再验');
    await paste(['5/6','7/3','23/6']);
    await inspect('代回核验','check_projection');
    await inspect('恢复原提问','menu');
    await press('残差 r');
    await paste(['-1/6','1/3','-1/6']);
    check(await btn('两种都查').getAttribute('aria-pressed')==='true','notation default');
    const both=await inspect('代回核验','check_residual');
    check(both.title.includes('反向')&&both.reason.includes('Ax−b'),'did not recognize reverse convention');
    await press('修改 r 再验');
    await press('b − Ax');
    const mismatch=await inspect('代回核验','check_residual',true);
    check(mismatch.title.includes('方向'),'wrong sign ignored');
    await press('修改 r 再验');
    check(await btn('b − Ax').getAttribute('aria-pressed')==='true','direction not preserved');
    await press('Ax − b');
    await save('direction');
    await inspect('代回核验','check_residual');
    await inspect('恢复原提问','menu');
    await btn('返回修改').tap();
    check((await draft.inputValue())===original,'original changed');
    check(!errors.length,'browser errors');
    check(checks===count&&count===11&&!cloud&&!submissions,'unexpected posts');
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
