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
    await page.screenshot({path:'output/playwright/long-sum-'+name+'.png',animations:'disabled'});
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
    const field=page.getByRole('textbox',{name:'第 1 步',exact:true});
    const submit=async revise=>{
      const wait=response(revise?'/revise':'/sessions');
      await btn(revise?'修改好了，再核验':'找到我的卡点').tap();
      return (await (await wait).json()).diagnosis;
    };
    const flat='50'+'-1'.repeat(45);
    await field.fill('det(A)='+flat+'=6');
    const broken=await submit(false);
    check(!broken.goal_reached&&broken.steps[0].chain_position===2,'last equals unchecked');
    const locate=btn('定位第 1 步原稿中的第 2 个等号');
    await locate.scrollIntoViewIfNeeded();
    await save('last');
    await locate.tap();
    check(await field.evaluate(el=>el===document.activeElement&&el.selectionStart===el.value.lastIndexOf('=')+1),'selection');
    const tooLong='1+'.repeat(51)+'1';
    await field.fill('det(A)='+tooLong);
    const blocked=await submit(true);
    check(blocked.status==='uncertain'&&blocked.steps[0].format_issue,'complexity limit');
    await page.locator('.step-item').getByText(/拆成/).first().waitFor();
    await save('split');
    await field.fill('det(A)='+flat+'=5');
    check((await submit(true)).goal_reached,'valid expression');
    const req=response('/variant');
    await btn('进入独立检验').tap();
    const variant=await (await req).json();
    const [a,b,c,d]=variant.latex.match(/-?\d+/g).map(Number);
    const val=a*d-b*c;
    const answer=page.getByRole('textbox',{name:'你的答案',exact:true});
    const preview=async text=>{
      await answer.fill(text);
      const pending=response('/preview');
      await page.getByRole('button',{name:/先看读法|重新预览/}).tap();
      return await (await pending).json();
    };
    check((await preview(tooLong)).detail?.includes('拆成'),'unclear repair');
    const valid=String(val+25)+'-1'.repeat(25);
    const read=await preview(valid);
    check(read.reading&&!('correct' in read),'preview graded');
    await page.locator('.variant-reading').first().scrollIntoViewIfNeeded();
    await save('preview');
    const grade=response('/answer');
    await btn('提交我的答案').tap();
    const result=await (await grade).json();
    check(result.first_correct&&result.correct&&result.attempts===1,'incorrect first attempt');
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
