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
    await page.screenshot({path:'output/playwright/next-hint-'+name+'.png',animations:'disabled'});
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
    const draft=page.getByLabel('输入你的问题');
    const original='x+y=3，2x+2y=6，我算 x=2 对吗？';
    const panel=page.getByRole('region',{name:'本站提示'});
    const askHint=async fragment=>{
      const wait=response('ai-chat/check');
      await btn('只给下一步').tap();
      const raw=await wait;
      const sent=raw.request().postDataJSON(), data=await raw.json();
      check(sent.hint===true,'missing hint request');
      check(data.kind==='hint'&&Object.keys(data).sort().join()==='action,kind,line,prompt,title','unexpected response');
      check(!/[xy]\s*[=＝]\s*\d|结果正确|sample_steps|正确答案|本题答案/.test(JSON.stringify(data)),'solution in hint');
      await panel.locator('.next-hint h4').waitFor();
      check((await panel.innerText()).includes(fragment),'wrong instruction '+fragment);
      check(!await panel.locator('.site-answer,.site-walk,.site-feedback').count(),'answers in hint');
      check(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&el.closest('.chat-body').scrollWidth<=el.closest('.chat-body').clientWidth+1),'card overflow');
      return sent;
    };
    await btn('打开 AI 答疑').tap();
    await btn('只给下一步').tap();
    await panel.getByText('先填一道数值题').waitFor();
    await btn('返回修改').tap();
    await draft.fill(original);
    for(const width of [375,390,391,411,412,540,720,1024,320]){
      await page.setViewportSize({width,height:720});
      await page.waitForTimeout(125);
      const shape=await page.locator('.chat-bottom form button').evaluateAll(els=>els.map(el=>{
        const r=el.getBoundingClientRect();
        return r.height>=44&&r.width>=44&&r.left>=0&&r.right<=innerWidth+1&&
          el.scrollWidth<=el.clientWidth+1&&el.scrollHeight<=el.clientHeight+1;
      }));
      check(shape.length===3&&shape.every(Boolean),'clipped controls at '+width+' '+shape);
    }
    await save('entry');
    const firstHint=await askHint('沿用你选定的值');
    check(firstHint.question===original&&!firstHint.context,'wrong free scope');
    const summary=panel.locator('summary').filter({hasText:'做完这一步，怎么自检？'});
    check(!await panel.locator('details[open]').count(),'self check expanded by default');
    await summary.tap();
    await panel.getByText(/其他行也能同时满足吗/).waitFor();
    await save('free');
    await btn('返回修改').tap();
    check(await draft.inputValue()===original,'draft lost');
    const ordinary=response('ai-chat/check');
    await btn('本站验算').tap();
    const regular=await ordinary;
    check(!regular.request().postDataJSON().hint&&(await regular.json()).partialTrial.feasible,'ordinary exact check broken');
    await btn('返回修改').tap();
    await btn('收起 AI 答疑').tap();
    await btn('开始一次练习').tap();
    await page.getByLabel('选择练习题目').selectOption('det-01');
    const first=page.getByRole('textbox',{name:'第 1 步',exact:true});
    await first.fill('1=2');
    await btn('打开 AI 答疑').tap();
    await btn('只带题目').tap();
    const scope=await askHint('仅根据题目');
    check(scope.context.exercise_id==='det-01'&&!scope.context.steps.length&&!scope.question,'draft leaked to question-only');
    check((await panel.innerText()).includes('对角线')&&!(await panel.innerText()).includes('1=2'),'unexpected step');
    await save('question');
    await btn('返回修改').tap();
    await btn('题目和步骤').tap();
    const steps=await askHint('先回看第 1 步');
    check(steps.context.steps.join()==='1=2'&&!steps.question,'wrong submitted steps');
    check((await panel.locator('blockquote').innerText())==='1=2','missing step');
    await summary.tap();
    await save('draft');
    await btn('收起 AI 答疑').tap();
    check(await first.inputValue()==='1=2'&&!errors.length,'lost original work or page errors');
    check(checks===4&&!cloud&&!submissions,'unexpected requests');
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
