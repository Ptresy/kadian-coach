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
    await page.screenshot({path:'output/playwright/back-substitution-'+name+'.png',animations:'disabled'});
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
    const field=page.getByRole('textbox',{name:'第 1 步',exact:true});
    const submit=async revise=>{
      const req=response(revise?'/revise':'/sessions');
      await btn(revise?'修改好了，再核验':'找到我的卡点').tap();
      return (await (await req).json()).diagnosis;
    };
    const bad='x=1，y=x+2=2';
    await field.fill(bad);
    await btn('打开 AI 答疑').tap();
    await btn('题目和步骤').tap();
    const waiting=response('/ai-chat/check');
    await btn('核对草稿').tap();
    const note=(await (await waiting).json()).check;
    check(note.line===1&&note.state==='issue'&&note.detail.includes('第 2 个式子'),'missed conflicting substitution');
    await page.locator('.site-check blockquote').waitFor();
    check(await page.locator('.site-check blockquote').innerText()===bad,'original formula lost');
    await save('notice');
    await btn('回到原稿第 1 步').tap();
    const conflict=await submit(false);
    check(!conflict.goal_reached&&conflict.first_issue===0&&conflict.steps[0].substitution_check,'last value hid incorrect step');
    await page.getByText(/第 2 个式子的第 1 个等号/).first().waitFor();
    await save('wrong');
    const good='先消元得 y=2，再代入得 x=3−y';
    await field.fill(good);
    const ok=await submit(true);
    check(ok.goal_reached&&ok.coach.process==='result_only'&&ok.steps[0].interpreted_as==='x=[[1],[2]]','invalid point or extra credit');
    check(await field.inputValue()===good,'editor changed the original');
    const req=response('/variant');
    await btn('进入独立检验').tap();
    const variant=await (await req).json();
    const [a,b,c,d,f,g]=variant.latex.match(/-?\d+/g).map(Number);
    const x=(f*d-b*g)/(a*d-b*c),y=(a*g-f*c)/(a*d-b*c);
    check(Number.isInteger(x)&&Number.isInteger(y),'expected integer example');
    const answer=page.getByRole('textbox',{name:'你的答案',exact:true});
    const reading=page.locator('.variant-reading');
    const choice='y='+y+'，故 x=('+String(x+y)+')-y';
    await answer.fill(choice);
    const read=response('/preview');
    await page.getByRole('button',{name:/先看读法/}).tap();
    const preview=await (await read).json();
    check(preview.reading==='x=[['+x+'],['+y+']]'&&Object.keys(preview).sort().join()==='layout,reading','preview disclosed grading');
    await reading.getByText(/尚未判对错/).waitFor();
    await reading.locator('.katex').waitFor();
    await reading.scrollIntoViewIfNeeded();
    check(await reading.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&!el.querySelector('.katex-error')),'reading overflow');
    await save('preview');
    const post=response('/answer');
    await btn('提交我的答案').tap();
    const result=await (await post).json();
    check(result.correct&&result.first_correct&&result.attempts===1,'preview counted or submission failed');
    await btn('已完成本题').waitFor();
    await save('complete');
    check(!errors.length,'page errors');
    check(checks===1&&submissions===1&&!cloud,'unexpected traffic');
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
