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
    await page.screenshot({path:'output/playwright/variant-entry-'+name+'.png',animations:'disabled'});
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
    await page.getByLabel('选择练习题目').selectOption('det-01');
    await page.getByRole('textbox',{name:'第 1 步',exact:true}).fill('5');
    const prepare=response('/sessions');
    await btn('找到我的卡点').tap();
    await prepare;
    const req=response('/variant');
    await btn('进入独立检验').tap();
    const variant=await (await req).json();
    const answer=page.getByRole('textbox',{name:'你的答案',exact:true});
    const bounds=async name=>{
      await page.waitForTimeout(235);
      const info=await answer.evaluate(el=>{
        const r=el.getBoundingClientRect();
        const header=document.querySelector('.topbar').getBoundingClientRect();
        const rail=document.querySelector('.mobile-rail').getBoundingClientRect();
        return {visible:r.top>=header.bottom-1&&r.bottom<=rail.top+1,
          height:el.clientHeight, needed:el.scrollHeight, top:el.scrollTop, at:el.selectionStart, end:el.selectionEnd};
      });
      check(info.visible,'invisible '+name+' '+JSON.stringify(info));
      return info;
    };
    await answer.tap();
    await answer.fill('5');
    const small=await bounds('short');
    check(small.height<95&&!await btn('到末尾').count(),'short entry');
    const medium='50'+'-1'.repeat(45);
    await answer.fill(medium);
    const normal=await bounds('medium');
    check(normal.height>small.height&&normal.needed<=normal.height+1&&normal.top===0,'clipped expression');
    await save('auto');
    const long=Array.from({length:24},(_,i)=>'第'+(i+1)+'行 (1/2) − 3').join('\n');
    await answer.fill(long);
    await btn('到末尾').waitFor();
    await page.setViewportSize({width:320,height:380});
    const compact=await bounds('keyboard');
    check(compact.height<210&&compact.needed>compact.height,'unbounded entry');
    check(compact.at===long.length&&compact.top+compact.height>=compact.needed-2,'keyboard hides caret');
    check(await page.locator('.variant-jump').evaluate(el=>el.getBoundingClientRect().bottom<=
      document.querySelector('.mobile-rail').getBoundingClientRect().top+1),'navigation covered');
    const jump=async (end,suffix)=>{
      const button=btn(end?'到末尾':'到开头');
      const rect=await button.boundingBox();
      check(rect.width>=44&&rect.height>=44,'small tap target');
      await button.tap();
      const info=await bounds(suffix);
      check(info.at===info.end&&info.at===(end?long.length:0),'wrong caret '+suffix);
      check(end?info.top+info.height>=info.needed-2:info.top===0,'wrong visible portion '+suffix);
      check(await answer.evaluate(el=>el===document.activeElement),'lost focus');
      check(await answer.inputValue()===long,'jump changed the answer');
      await save(suffix);
    };
    await jump(false,'start');
    await jump(true,'end');
    await btn('插入 +').tap();
    await page.waitForTimeout(180);
    check(await answer.inputValue()===long+'+','math key inserted at wrong position');
    await page.setViewportSize({width:360,height:735});
    await page.reload();
    await btn('继续独立练习').tap();
    await answer.waitFor();
    await btn('到开头').waitFor();
    check(await answer.inputValue()===long+'+','draft did not survive reload');
    await answer.fill('5');
    const shortAgain=await bounds('shrink');
    check(shortAgain.height===small.height&&!await btn('到开头').count(),'stale long entry');
    const [a,b,c,d]=variant.latex.match(/-?\d+/g).map(Number);
    const valid=String(a*d-b*c+30)+'-1'.repeat(30);
    await answer.fill(valid);
    const preview=response('/preview');
    await page.getByRole('button',{name:/先看读法/}).tap();
    check((await (await preview).json()).reading,'preview failed');
    await btn('返回填写').tap();
    await bounds('return');
    check(await answer.inputValue()===valid,'return changed value');
    const grade=response('/answer');
    await btn('提交我的答案').tap();
    const result=await (await grade).json();
    check(result.first_correct&&result.attempts===1,'jump or reload submitted');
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
