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
    await page.screenshot({path:'output/playwright/linear-evidence-'+name+'.png',animations:'disabled'});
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
    const equationCard=page.getByRole('region',{name:'独立方程核对'});
    const evidence=async (used,total)=>{
      await equationCard.waitFor();
      await equationCard.scrollIntoViewIfNeeded();
      check((await equationCard.innerText()).includes(used+' / '+total+' 条'),'wrong number of independent rows');
      check(await equationCard.locator('.confirmed').count()===used,'indicator disagrees');
    };
    const jump=async (n)=>{
      const k=btn('回看第 '+n+' 步');
      await k.scrollIntoViewIfNeeded();
      const b=await k.boundingBox();
      check(b.height>=44&&b.width>=44,'small revisit target');
      await k.tap();
      check(await field(n).evaluate(el=>el.closest('.step-item')===document.activeElement),'focused an editor or wrong row');
      const t=await field(n).boundingBox();
      check(t.y>=0&&t.y+t.height<=page.viewportSize().height,'jump off screen');
    };
    await btn('开始一次练习').tap();
    await page.getByLabel('选择练习题目').selectOption('linear-systems-01');
    await field(1).fill('x₁+x₂=3');
    await btn('再写一步').tap();await field(2).fill('2x₁+2x₂=6');
    await btn('再写一步').tap();await field(3).fill('x=(1,2)');
    const partial=await submit(false);
    check(partial.goal_reached&&partial.coach.process==='result_only','duplicate earned full method');
    await evidence(1,2);
    await equationCard.getByText(/不重复计数/).waitFor();
    await save('partial');
    await jump(1);
    await field(2).fill('x₂=3');
    check(!await equationCard.count(),'stale evidence after editing');
    const wrong=await submit(true);
    check(wrong.first_issue===1&&wrong.final_check?.correct&&!wrong.goal_reached,'incorrect elimination hidden');
    await page.getByText('末行答案正确',{exact:true}).first().waitFor();
    await save('error');
    await field(2).fill('x₂=2');
    const good=await submit(true);
    check(good.goal_reached&&good.coach.process==='supported','corrected derivation not acknowledged');
    await evidence(2,2);
    check(!await btn('补写关键一步').count(),'unnecessary request to fill steps');
    await save('complete');
    await jump(2);
    check((await field(1).inputValue())==='x₁+x₂=3'&&(await field(2).inputValue())==='x₂=2','rewrote manuscript');
    await save('revisit');
    check(!errors.length,'browser errors');
    check(!checks&&submissions===1&&!cloud,'traffic');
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
