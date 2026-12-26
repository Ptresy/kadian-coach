async (page,base='http://127.0.0.1:18717/')=>{
  const state=await page.context().storageState();
  if(page.url()!=='about:blank'||state.origins.length||state.cookies.length)throw Error('A new context is required');
  const api=new URL('api/',base).href;
  const response=path=>page.waitForResponse(r=>r.url().startsWith(api)&&r.url().endsWith(path)&&r.request().method()==='POST');
  const guest=response('auth/guest');
  const check=(test,message)=>{if(!test)throw Error(message)};
  const button=name=>page.getByRole('button',{name,exact:true});
  const input=name=>page.getByRole('textbox',{name,exact:true});
  const capture=async(name)=>{
    await page.waitForTimeout(190);
    check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'horizontal overflow '+name);
    await page.screenshot({path:'output/playwright/multiline-'+name+'.png',animations:'disabled'});
  };
  const errors=[];
  page.on('pageerror',e=>errors.push(e.name));
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.setViewportSize({width:360,height:780});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    await button('开始一次练习').click();
    await page.getByLabel('选择练习题目').selectOption('row-01');
    const first=input('第 1 步'),second=input('第 2 步');
    await first.fill('[1 2');await first.press('Enter');await second.fill('0 1]');
    const submit=response('/sessions');
    await button('找到我的卡点').click();
    const current=await (await submit).json();
    check(current.diagnosis.goal_reached&&current.diagnosis.steps[1].interpreted_as==='A=[[1,2],[0,1]]','missing result');
    check(await first.inputValue()==='[1 2'&&await second.inputValue()==='0 1]','changed source lines');
    await page.locator('.reading-line').scrollIntoViewIfNeeded();await capture('rows');
    const task=response('/variant');
    await button('进入独立检验').click();
    const variant=await (await task).json();
    const numbers=variant.latex.match(/-?\d+/g).map(Number);
    const factor=Number(variant.prompt.match(/−\s*(\d+)R₁/)[1]);
    check(numbers.length===4&&factor>0,'public row task');
    const [a,b,c,d]=numbers;
    const answer=input('你的答案');
    let submissions=0;
    page.on('request',r=>{if(r.method()==='POST'&&r.url().endsWith('/answer'))submissions++});
    const top='['+a+' '+b;
    await answer.fill(top);await answer.press('End');await answer.press('Enter');
    await answer.pressSequentially(String(c-factor*a)+' '+String(d-factor*b)+']');
    const expected=top+'\n'+String(c-factor*a)+' '+String(d-factor*b)+']';
    check(await answer.inputValue()===expected && !submissions,'line break lost or early submission');
    await page.setViewportSize({width:320,height:680});
    check(await page.locator('.practice-paper .math-keys button').evaluateAll(keys=>{
      const widths=keys.map(key=>key.getBoundingClientRect().width);
      return keys.length===6 && Math.min(...widths)>=40 && Math.max(...widths)-Math.min(...widths)<2 &&
        keys.every(el=>el.getBoundingClientRect().height>=42);
    }),'narrow or uneven math keyboard on phone');
    await answer.focus();await answer.press('End');
    await page.locator('.practice-paper').getByRole('button',{name:'插入 /',exact:true}).click();
    check(await answer.inputValue()===expected+'/','keyboard edit');
    await answer.press('Backspace');
    check(await answer.inputValue()===expected,'corrupted original matrix');
    await answer.evaluate(el=>el.scrollIntoView({block:'center',behavior:'instant'}));
    await capture('variant320');
    const graded=response('/answer');
    await button('提交我的答案').click();
    const result=await (await graded).json();
    check(result.first_correct && result.correct && result.attempts===1 && submissions===1,'did not pass on first try');
    check(!errors.length,errors.join(','));
    return {joined:true,guarded:true,firstCorrect:true,submissions};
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
