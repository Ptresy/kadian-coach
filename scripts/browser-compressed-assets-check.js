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
    await page.screenshot({path:'output/playwright/compressed-assets-'+name+'.png',animations:'disabled'});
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
  await page.setViewportSize({width:360,height:745});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    const resources=()=>page.evaluate(()=>performance.getEntriesByType('resource')
      .filter(r=>/\/assets\/[^/?]+\.(js|css)$/.test(r.name))
      .map(r=>({name:r.name.split('/').pop(),zip:r.encodedBodySize,size:r.decodedBodySize})));
    const compare=items=>{
      check(items.length===2&&items.every(r=>r.zip>0&&r.size>r.zip),'missing gzip '+JSON.stringify(items));
      return {encoded:items.reduce((v,r)=>v+r.zip,0),decoded:items.reduce((v,r)=>v+r.size,0)};
    };
    await btn('打开 AI 答疑').waitFor();
    const initial=await resources();
    const entry=compare(initial.filter(r=>r.name.startsWith('index-')));
    check(entry.encoded<0.5*entry.decoded,'oversized entry '+JSON.stringify(entry));
    check(!initial.some(r=>r.name.startsWith('TutorPanel-')),'loaded chat before tapping');
    await btn('打开 AI 答疑').tap();
    const field=page.getByLabel('输入你的问题');
    await field.fill('求 [1 2;3 4] 的逆矩阵');
    const chat=compare((await resources()).filter(r=>/^(TutorPanel|ai-chat)-/.test(r.name)));
    const next=response('ai-chat/check');
    await btn('只给下一步').tap();
    const hint=await next;
    check((await hint.json()).kind==='hint','unexpected response');
    check(!hint.headers()['content-encoding']&&hint.headers()['cache-control']==='no-store','cached private response');
    await page.locator('.next-hint h4').filter({hasText:'从单位矩阵开始'}).waitFor();
    await save('hint');
    await btn('返回修改').tap();
    const wait=response('ai-chat/check');
    await btn('本站验算').tap();
    const verified=await wait;
    check((await verified.json()).kind==='math','full verification unavailable');
    await page.locator('.site-check .site-answer').first().waitFor();
    check(!errors.length,'page errors');
    console.log('Entry and optional chat JS + CSS bytes',JSON.stringify({entry,chat}));
    check(checks===2&&!cloud&&!submissions,'unexpected requests');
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
