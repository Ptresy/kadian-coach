async (page,base='http://127.0.0.1:18717/')=>{
  if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Local QA only');
  const state=await page.context().storageState();
  if(page.url()!=='about:blank'||state.origins.length||state.cookies.length)throw Error('Use a fresh profile');
  const api=new URL('api/',base).href;
  const guest=page.waitForResponse(r=>r.url()===api+'auth/guest'&&r.ok()&&r.request().method()==='POST');
  const button=name=>page.getByRole('button',{name,exact:true});
  const tap=async name=>button(name).tap();
  const input=page.getByLabel('输入你的问题');
  const check=(test,msg)=>{if(!test)throw Error(msg)};
  const errors=[],questions=[];
  page.on('pageerror',e=>errors.push(e.name));
  const checked=[];
  let submissions=0, available=false;
  page.on('request',r=>{
    if(r.url()===api+'ai-chat/check'&&r.method()==='POST')checked.push(r.postDataJSON());
    if(r.url()===api+'sessions'&&r.method()==='POST')submissions++;
  });
  await page.route(api+'ai-chat',route=>{
    if(route.request().method()==='GET')return route.fulfill({json:{available,remaining:available?5:0,daily_limit:6}});
    questions.push(route.request().postDataJSON());
    return route.fulfill({json:{available:true,remaining:4,daily_limit:6,answer:'已按你的提问核对第二行。'}});
  });
  const snap=async name=>{
    await page.waitForTimeout(200);
    const overflow=await page.evaluate(()=>[...document.querySelectorAll(
      '.tutor-window,.chat-sheet,.site-check,.site-walk,.site-answer,.chat-confirm,.chat-bottom,.chat-bottom form'
    )].filter(e=>e.clientWidth>0&&e.scrollWidth>e.clientWidth+1).map(e=>e.className));
    check(!overflow.length,'horizontal overflow '+overflow.join(','));
    check(await page.locator('.katex-error').count()===0,'invalid math');
    await page.screenshot({path:'output/playwright/site-check-'+name+'.png',animations:'disabled'});
  };
  await page.setViewportSize({width:390,height:844});await page.goto(base);
  const {user}=await (await guest).json();check(user?.guest,'guest required');
  try{
    await tap('打开 AI 答疑');await button('刷新').waitFor();
    await tap('本站验算');
    const example='A=[1 2 3;2 4 6]，求 Ax=0 的基础解系';
    await tap(example);
    check(await input.inputValue()===example&&!checked.length,'sample sent or replaced prematurely');
    await tap('本站验算');
    const answer=page.locator('.site-answer');
    await answer.locator('.katex').waitFor();
    check((await answer.innerText()).includes('2 个基向量'),'nullity');
    await snap('basis');
    const walk=page.locator('.site-walk');
    const next=button('下一步验算');
    let steps=0;
    while(await next.isEnabled()){
      await next.tap(); steps++;
      check(steps<=7 && !await walk.locator('.katex-error').count(),'step math');
    }
    check(steps===5 && (await walk.innerText()).includes('已经张成全部解'),'incomplete walkthrough');
    await walk.scrollIntoViewIfNeeded(); await snap('basis-end');
    await tap('上一步验算');
    check((await walk.innerText()).includes('第 3 个未知数'),'back after elimination');
    await tap('返回修改');
    check(await input.inputValue()===example,'lost question');
    await page.setViewportSize({width:320,height:622});
    for(const [q,marker,name] of [
      ['求 [2 1;0 2] 的特征值与特征向量','几何重数为 1','jordan'],
      ['求 [2 1;1 2] 的相似对角化','AP=PD','diagonal'],
      ['求 [1 1;1 0] 的特征向量','可在实数域上对角化','radical'],
      ['求 [0 -1;1 0] 的对角化','不能在实数域上对角化','complex'],
      ['求 [1 0;0 1] 的零空间','基是空集','trivial'],
    ]){
      await input.fill(q);
      await tap('本站验算');
      await answer.locator('.katex').waitFor();
      check((await answer.innerText()).includes(marker),'wrong statement '+name);
      await answer.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));
      await snap(name+'320');
      await tap('看演算');
      await walk.waitFor();
      for(let i=0;await next.isEnabled();i++){
        await next.tap();
        check(i<12 && !await walk.locator('.katex-error').count(),'walkthrough '+name);
      }
      await tap('返回修改');
    }
    await input.fill('提示 [2 1;0 2] 能否对角化');await tap('本站验算');
    await page.getByText('暂时无法验算，已保留原文',{exact:true}).waitFor();
    check(!await answer.count()&&!questions.length&&checked.length===7&&!submissions,'unrequested answers');
    check(!errors.length,errors.join(','));
    return {checked:checked.length,steps,submissions,providerCalls:questions.length};
  }finally{
    const clean=await page.evaluate(async({api,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const me=await (await fetch(api+'me',{headers})).json();
      return me.guest&&id===me.id&&(await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})})).ok;
    },{api,id:user.id});
    check(clean,'cleanup failed');
  }
}
