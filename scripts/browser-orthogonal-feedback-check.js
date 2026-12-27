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
    await page.screenshot({path:'output/playwright/orthogonal-feedback-'+name+'.png',animations:'disabled'});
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
    await page.getByLabel('选择练习题目').selectOption('orthogonality-03');
    const first=page.getByRole('textbox',{name:'第 1 步',exact:true});
    const submit=async revise=>{
      const req=response(revise?'/revise':'/sessions');
      await btn(revise?'修改好了，再核验':'找到我的卡点').tap();
      return (await (await req).json()).diagnosis;
    };
    const draft=async (example,needed,snap)=>{
      await first.fill(example);
      await btn('打开 AI 答疑').tap();
      const preview=response('/ai-chat/check');
      await btn('核对草稿').tap();
      const note=(await (await preview).json()).check;
      check(note.detail.includes(needed),'missing evidence '+snap);
      const card=page.locator('.site-check .chat-check');
      await card.waitFor();
      check((await card.innerText()).includes(needed),'draft text '+snap);
      await save(snap);
      await btn('收起 AI 答疑').tap();
      check(await first.inputValue()===example,'changed original');
      return note;
    };
    const outside=await draft('(1,2,0)','nᵀp=-3','outside');
    check(outside.state==='issue'&&outside.line===1,'outside space');
    const broken=await submit(false);
    check(!broken.goal_reached&&broken.coach.label==='投影所属空间','unchecked position');
    const error=page.locator('.step-item').first();
    await error.getByText(/nᵀp=-3/).first().waitFor();
    await error.scrollIntoViewIfNeeded();
    await save('membership');
    await first.fill('p=(0,0,0)');
    const wrong=await submit(true);
    check(!wrong.goal_reached&&wrong.coach.label==='残差正交','unchecked residual');
    await error.getByText(/第 1 列内积为 1/).first().waitFor();
    await error.scrollIntoViewIfNeeded();
    await save('residual');
    await first.fill('AᵀA=[[2,4],[3,6]]');
    await btn('再写一步').tap();
    await page.getByRole('textbox',{name:'第 2 步',exact:true}).fill('p=(0,1,1)');
    const partial=await submit(true);
    check(!partial.goal_reached&&partial.final_check?.correct&&partial.coach.detail.includes('第 1 行第 2 列'),'right last value cleared an error');
    await page.getByText('末行答案正确',{exact:true}).first().waitFor();
    await first.fill('AᵀA=[[2,3],[3,6]]');
    const ok=await submit(true);
    check(ok.goal_reached&&ok.first_issue===null,'fixed result');
    await btn('进入独立检验').waitFor();
    const verified=await draft('AᵀA=[[2,3],[3,6]]','Aᵀ(b−p)=(0,0)ᵀ','checked');
    check(verified.state==='ok','missing proof of orthogonality');
    check(!errors.length,JSON.stringify(errors));
    check(checks===2&&submissions===1&&cloud===0,'unexpected traffic');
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
