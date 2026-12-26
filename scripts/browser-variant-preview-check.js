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
    await page.screenshot({path:'output/playwright/variant-preview-'+name+'.png',animations:'disabled'});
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
    await btn('开始一次练习').tap();
    await page.getByLabel('选择练习题目').selectOption('linear-systems-01');
    await page.getByRole('textbox',{name:'第 1 步',exact:true}).fill('解得 x=1，y=2');
    const submitted=response('/sessions');
    await btn('找到我的卡点').tap();
    check((await (await submitted).json()).diagnosis.goal_reached,'short coordinates');
    const issue=response('/variant');
    await btn('进入独立检验').tap();
    const variant=await (await issue).json();
    const [a,b,c,d,f,g]=variant.latex.match(/-?\d+/g).map(Number);
    const x=(f*d-b*g)/(a*d-b*c),y=(a*g-f*c)/(a*d-b*c);
    check(Number.isInteger(x)&&Number.isInteger(y),'exact random task');
    const answer=page.getByRole('textbox',{name:'你的答案',exact:true});
    const button=page.getByRole('button',{name:/先看读法|重新预览/});
    const reading=page.locator('.variant-reading');
    const select=async text=>{
      await answer.fill(text);
      const posted=response('/preview');
      await button.tap();
      return posted;
    };
    check(await button.isDisabled(),'blank preview');
    // Do not let a late response for an older draft overwrite the latest reading.
    let resume;
    const blocked=new Promise(resolve=>{resume=resolve;});
    let hit;
    const sent=new Promise(resolve=>{hit=resolve;});
    await page.route('**/api/variants/*/preview',async route=>{
      const response=await route.fetch();
      hit();await blocked;
      await route.fulfill({response});
    },{times:1});
    await answer.fill('5,8');
    await button.tap();
    await sent;
    await answer.fill('23,17');
    const pending=response('/preview');
    resume();await pending;
    await page.waitForTimeout(130);
    check(!await reading.count(),'stale response');
    const transposed=await select('[[1,2]]');
    check(transposed.status()===422,'wrong orientation');
    await reading.getByText(/2 行 × 1 列.*1 行 × 2 列/).waitFor();
    await save('orientation');
    await btn('返回填写').tap();
    check(await answer.evaluate(el=>el===document.activeElement)&&await answer.inputValue()==='[[1,2]]','refocus');
    await answer.fill('0,0');
    check(!await reading.count(),'stale errors');
    const wrong=await (await select('0,0')).json();
    check(wrong.reading==='x=[[0],[0]]'&&Object.keys(wrong).sort().join()==='layout,reading','preview leaked grader data');
    await reading.locator('.katex').waitFor();
    await reading.getByText(/尚未判对错/).waitFor();
    const proper='解得 y='+y+'，x='+x;
    const preview=await (await select(proper)).json();
    check(preview.reading==='x=[['+x+'],['+y+']]','order');
    await reading.locator('.katex').waitFor();
    await save('column');
    check(await reading.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&!el.querySelector('.katex-error')),'mobile readback');
    const post=response('/answer');
    await btn('提交我的答案').tap();
    const result=await (await post).json();
    check(result.correct&&result.first_correct&&result.attempts===1,'wrong score');
    await btn('已完成本题').waitFor();
    check(!await reading.count()&&!await button.count(),'stale preview after grade');
    await save('submitted');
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
