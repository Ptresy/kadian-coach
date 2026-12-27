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
    await page.screenshot({path:'output/playwright/draft-location-'+name+'.png',animations:'disabled'});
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
    const row=n=>page.getByRole('textbox',{name:'第 '+n+' 步',exact:true});
    const open=async()=>{await btn('打开 AI 答疑').tap();await btn('只给下一步').waitFor();};
    const checkNow=async (name,steps)=>{
      const req=response('ai-chat/check');
      await btn(name).tap();
      const res=await req;
      const raw=res.request().postDataJSON();
      check(Object.keys(raw.context).sort().join()==='exercise_id,steps'&&
        JSON.stringify(raw.context.steps)===JSON.stringify(steps)&&!raw.question,'editor state went over wire');
      return await res.json();
    };
    const go=async (button,n)=>{
      const item=btn(button);
      await item.scrollIntoViewIfNeeded();
      const r=await item.boundingBox();
      check(r&&r.width>=44&&r.height>=44&&r.x>=0&&r.x+r.width<=321,'return control clipped');
      await item.tap();
      await page.waitForFunction(n=>document.activeElement?.id==='work-step-'+(n-1),n);
      await page.waitForTimeout(180);
      check(!await page.getByRole('dialog',{name:'AI 答疑'}).count(),'dialog left open');
      check(await row(n).evaluate(el=>{
        const r=el.getBoundingClientRect();
        const header=document.querySelector('.topbar')?.getBoundingClientRect().bottom||0;
        const nav=document.querySelector('.mobile-rail')?.getBoundingClientRect();
        return r.top>=header-1&&r.bottom<=Math.min(innerHeight,nav?.height?nav.top:innerHeight)+1;
      }),'editor hidden');
    };
    await open();
    await checkNow('只给下一步',[]);
    await go('回到原稿继续写',1);
    await row(1).fill('1=1');
    await row(1).press('Enter');
    await row(2).press('Enter');
    await row(3).fill('1=2');
    await row(3).press('Enter');
    await row(4).fill('1=2');
    const compact=['1=1','1=2','1=2'];
    await open();
    await btn('题目和步骤').tap();
    const question=page.getByLabel('输入你的问题');
    await question.fill('我跳过了一步，请帮我看看');
    await page.locator('.chat-scope').tap();
    await page.locator('.chat-preview').getByText(/原稿第 3 步/).waitFor();
    await btn('返回对话').tap();
    const action=await checkNow('只给下一步',compact);
    check(action.line===2,'expected the first inconsistent equality');
    const card=page.locator('.next-hint');
    await card.getByText(/原稿第 3 步（答疑第 2 步）/).waitFor();
    check((await card.locator('blockquote').innerText())==='1=2','wrong quote');
    await save('numbering');
    await go('回到原稿第 3 步',3);
    await page.setViewportSize({width:320,height:395});
    await page.waitForTimeout(180);
    check(await row(3).evaluate(el=>el===document.activeElement&&el.getBoundingClientRect().bottom<=innerHeight),'lost focus on keyboard resize');
    await save('edit');
    await row(3).fill('2=2');
    check(await row(2).inputValue()===''&&await row(4).inputValue()==='1=2','changed another row');
    await open();
    check(await question.inputValue()==='我跳过了一步，请帮我看看','lost chat draft');
    const checked=await checkNow('核对草稿',['1=1','2=2','1=2']);
    check(checked.check.line===3,'stale link');
    await page.locator('.site-check .chat-check').getByText(/原稿第 4 步（答疑第 3 步）/).waitFor();
    await save('compact');
    check(await btn('回到原稿第 4 步').evaluate(el=>{
      const box=el.getBoundingClientRect();
      const frame=el.closest('.chat-body').getBoundingClientRect();
      return box.top>=frame.top-1&&box.bottom<=frame.bottom+1;
    }),'return button obscured by keyboard');
    await go('回到原稿第 4 步',4);
    await row(4).fill('det(A)=5');
    await page.setViewportSize({width:320,height:720});
    await open();
    await btn('只带题目').tap();
    await checkNow('只给下一步',[]);
    await btn('回到原稿继续写').waitFor();
    check(!await page.locator('.site-check blockquote').count(),'draft leaked to question-only');
    await btn('返回修改').tap();
    await btn('自由提问').tap();
    await question.fill('求 [1 2;3 4] 的逆矩阵');
    const free=response('ai-chat/check');
    await btn('只给下一步').tap();
    check((await (await free).json()).kind==='hint','free hint unavailable');
    await page.locator('.next-hint').waitFor();
    check(!await page.locator('.chat-work-link').count(),'free mode bound to worksheet');
    await btn('收起 AI 答疑').tap();
    check(await row(4).inputValue()==='det(A)=5'&&!errors.length,'lost work or page errors');
    check(checks===5&&!cloud&&!submissions,'unexpected POSTs');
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
