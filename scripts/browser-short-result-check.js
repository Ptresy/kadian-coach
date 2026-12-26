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
    await page.screenshot({path:'output/playwright/short-result-'+name+'.png',animations:'disabled'});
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
    await page.getByLabel('选择练习题目').selectOption('det-01');
    const first=page.getByRole('textbox',{name:'第 1 步',exact:true});
    await first.fill('矩阵 A 的行列式为 5，');
    const submit=response('/sessions');
    await btn('找到我的卡点').tap();
    const run=await (await submit).json();
    check(run.diagnosis.goal_reached&&run.diagnosis.coach.process==='result_only','short answer');
    check(run.diagnosis.steps[0].interpreted_as==='det(A)=5','interpreted');
    await btn('进入独立检验').waitFor();
    await save('correct');
    const make=response('/variant');
    await btn('进入独立检验').tap();
    const data=await (await make).json();
    const nums=data.latex.match(/-?\d+/g).map(Number);
    check(nums.length===4,'matrix');
    const [a,b,c,d]=nums;
    const det=a*d-b*c;
    const answer=page.getByRole('textbox',{name:'你的答案',exact:true});
    const attempt=async text=>{
      await answer.fill(text);
      const posted=response('/answer');
      await btn('提交我的答案').tap();
      return posted;
    };
    const wrong='|A|='+det+'='+(det+1);
    const retry=await attempt(wrong);
    check(retry.status()===422,'contradiction charged');
    await page.getByText(/本次不计作答.*不相等/).waitFor();
    check(await answer.inputValue()===wrong,'cleared wrong input');
    await page.locator('#variant-response').scrollIntoViewIfNeeded();
    await save('chain-retry');
    const label='行列式等于 '+a+'*('+d+') - ('+b+')*('+c+') = '+det;
    const result=await (await attempt(label)).json();
    check(result.correct&&result.first_correct&&result.attempts===1,'attempt count');
    await save('chain-ok');
    check(!errors.length,JSON.stringify(errors));
    check(checks===0&&cloud===0&&submissions===1,'unexpected requests');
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
