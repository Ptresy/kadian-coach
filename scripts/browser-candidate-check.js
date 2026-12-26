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
    await page.screenshot({path:'output/playwright/candidate-'+name+'.png',animations:'disabled'});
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
  await page.setViewportSize({width:320,height:670});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    await btn('打开 AI 答疑').tap();
    const query=page.getByLabel('输入你的问题');
    const sample='B=[7 0;5 4]，λ=7，v=(3,5) 对吗？';
    await btn('本站验算').tap(); await btn(sample).tap();
    check(await query.inputValue()===sample,'sample');
    await btn('本站验算').tap();
    const card=page.locator('.site-answer');
    const checkMath=async (name,section=card)=>{
      await section.locator('.katex').first().waitFor();
      await section.scrollIntoViewIfNeeded();await save(name);
      check(!await page.locator('.katex-error').count(),'invalid math');
      check(await page.evaluate(()=>[...document.querySelectorAll('.chat-body,.chat-sheet,.site-check,.site-walk,.site-answer,.site-source')].every(el=>el.scrollWidth<=el.clientWidth+1)),'panel overflow');
    };
    await card.getByText('核验通过 · 特征向量').waitFor();
    check(await page.locator('.site-source .math-block').count()===3,'candidate data missing');
    await checkMath('valid-vector');
    const neutral=await card.evaluate(el=>getComputedStyle(el).backgroundColor);
    await btn('返回修改').tap();
    check(await query.inputValue()===sample,'original lost');
    await query.fill('B=[7 0;5 4]，λ=7，v=(1,1) 对吗？');
    await btn('本站验算').tap();
    await card.getByText(/第 2 行不相等。左边是 9，右边是 7/).waitFor();
    await checkMath('mismatch');
    check(await card.evaluate((el,neutral)=>el.classList.contains('issue')&&getComputedStyle(el).backgroundColor!==neutral,neutral),'same tone for a failed check');
    await btn('看演算').tap();await btn('下一步验算').tap();await btn('下一步验算').tap();
    await page.locator('.site-walk').getByText(/把第 2 行/).waitFor();
    await checkMath('candidate-row',page.locator('.site-walk'));
    await btn('返回修改').tap();
    await query.fill('A=[1 2;2 1],λ=3,v=(1,-1),对吗？');
    await btn('本站验算').tap();await card.getByText(/对应的是 -1/).waitFor();
    await checkMath('another-root');
    await btn('返回修改').tap();
    await query.fill('A=[0 0;0 1]，v=(0,0)是特征向量吗？');
    await btn('本站验算').tap();await card.getByText(/必须非零/).waitFor();
    check(!errors.length,JSON.stringify(errors));
    check(checks===4&&cloud===0&&submissions===0,'unexpected requests');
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
