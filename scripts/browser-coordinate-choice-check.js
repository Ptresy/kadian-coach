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
    await page.screenshot({path:'output/playwright/coordinate-choice-'+name+'.png',animations:'disabled'});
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
  await page.setViewportSize({width:320,height:690});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    const field=n=>page.getByRole('textbox',{name:'第 '+n+' 步',exact:true});
    const submit=async revise=>{
      const req=response(revise?'/revise':'/sessions');
      await btn(revise?'修改好了，再核验':'找到我的卡点').tap();
      return (await (await req).json()).diagnosis;
    };
    const selected=page.getByRole('group',{name:'这组解的取值'});
    const jump=async()=>{
      const locate=selected.getByRole('button',{name:'回看第 1 步的取值 x₃=0'});
      await locate.scrollIntoViewIfNeeded();
      const box=await locate.boundingBox();
      check(box.height>=44&&box.width>=44,'small revisit target');
      await locate.tap();
      check(await field(1).evaluate(el=>el.closest('.step-item')===document.activeElement),'wrong focus');
      const step=await field(1).boundingBox();
      check(step.y>=0&&step.y+step.height<=page.viewportSize().height,'step off screen');
    };
    await btn('开始一次练习').tap();
    await page.getByLabel('选择练习题目').selectOption('linear-systems-02');
    await field(1).fill('取 x₃=0');
    const first=await submit(false);
    check(first.status==='in_progress'&&!first.goal_reached&&!first.coach.equations,'a choice is not the answer');
    await page.getByText('可以这样取，继续回代',{exact:true}).first().waitFor();
    await selected.scrollIntoViewIfNeeded();
    await save('pending');
    const keys=page.locator('.answer-sheet .math-keys');
    await jump();
    check(!await keys.isVisible(),'reviewing a row reopened the keyboard');
    await btn('再写一步').tap();
    await field(2).fill('x=(1,0,2)');
    check(!await selected.count(),'stale choice after edit');
    const wrong=await submit(true);
    check(wrong.first_issue===1&&!wrong.goal_reached&&wrong.steps[1].choice_check,'contradiction not reported');
    const message=page.getByText(/这组向量单独代回符合题意/).first();
    await message.waitFor();
    await message.scrollIntoViewIfNeeded();
    check((await message.innerText()).includes('x₃=0'),'missing value in feedback');
    await save('mistake');
    await field(2).tap();
    await keys.waitFor();
    await btn('再写一步').tap();
    await field(3).waitFor();
    await btn('删除第 3 步').tap();
    check(!await field(3).count()&&await field(2).inputValue()==='x=(1,0,2)','append/remove moved the answer');
    await field(2).fill('x=(1,2,0)');
    const done=await submit(true);
    check(done.goal_reached&&!done.coach.equations&&done.coach.process==='result_only','choice counted as independent equation');
    await page.getByText('取值和答案一致',{exact:true}).first().waitFor();
    await selected.scrollIntoViewIfNeeded();
    check(!await keys.isVisible(),'keys stayed open after a fresh grade');
    await save('complete');
    await jump();
    check(await field(1).inputValue()==='取 x₃=0'&&await field(2).inputValue()==='x=(1,2,0)','lost original work');
    check(!errors.length&&!await page.locator('.katex-error').count(),'rendering');
    check(submissions===1&&!cloud&&!checks,'unexpected traffic');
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
