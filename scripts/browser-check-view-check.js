async (page,base='http://127.0.0.1:18717/',blocked=true)=>{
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
    await page.screenshot({path:'output/playwright/check-view-'+name+'.png',animations:'disabled'});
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
  let release;
  try{
    const pattern=/\/(?:assets\/CheckDetails-[^/]+\.js|src\/CheckDetails\.tsx)(?:\?.*)?$/;
    let requests=0;
    const held=new Promise(resolve=>{release=resolve});
    const mathFiles=/\/(?:assets\/RenderedMath-[^/]+\.js|src\/RenderedMath\.tsx)(?:\?.*)?$/;
    await page.route(mathFiles,async route=>{await held;return route.continue()});
    await page.route(pattern,async route=>{
      requests++;
      if(requests===1) {
        await held;
        if(blocked)return route.abort('failed');
      }
      return route.continue();
    });
    const input=page.getByLabel('输入你的问题');
    await btn('打开 AI 答疑').tap();
    await btn('刷新').waitFor();
    await btn('本站验算').tap();
    await btn('解方程组 x+y=3，2x+3y=8').tap();
    const question=await input.inputValue();
    check(question.includes('2x+3y=8')&&!requests&&!checks,'a sample loaded results or submitted');
    const req=response('/ai-chat/check');
    await btn('本站验算').tap();
    const actual=await (await req).json();
    check(actual.kind==='math'&&actual.frames.length>1,'expected a solution');
    const card=page.locator('.site-check');
    await card.getByText('正在加载互动演算…').waitFor();
    await card.getByText(actual.title,{exact:true}).first().waitFor();
    const text=await card.locator('.site-answer').innerText();
    check(!text.includes('\\quad')&&text.replace(/\s/g,'').includes('x=1,y=2'),'unreadable formula while loading');
    await card.getByText('查看文字步骤').tap();
    await card.getByText(actual.frames[0].caption,{exact:true}).first().waitFor();
    check(requests===1&&checks===1&&!submissions&&!cloud,'calculation not independent of the diagram');
    await save('plain');
    release();
    const again=btn(blocked?'重新加载演算':'切换到互动演算');
    await again.waitFor();
    check(await card.locator('details[open]').count()===1,'reading interrupted');
    await again.scrollIntoViewIfNeeded();
    await save(blocked?'notice':'ready');
    await card.getByText('核对本次原文').tap();
    check((await card.innerText()).includes(question),'fallback missing original');
    await save('blocked');
    await again.tap();
    await card.locator('.site-board').waitFor();
    check(checks===1&&requests===(blocked?2:1),'view retry submitted the question again');
    await btn('下一步验算').tap();
    await save('recovered');
    await btn('返回修改').tap();
    check(await input.inputValue()===question,'draft changed');
    await input.fill('求 [2 3;1 4] 的逆矩阵');
    await btn('本站验算').tap();
    await card.getByText('逆矩阵',{exact:true}).first().waitFor();
    check(requests===(blocked?2:1)&&checks===2&&!submissions&&!cloud,'unexpected repeated download or grading');
    check(!errors.length,JSON.stringify(errors));
    return {checks,submissions,cloud,requests};
  } finally {
    release?.();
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
