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
    await page.screenshot({path:'output/playwright/math-input-'+name+'.png',animations:'disabled'});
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
    await page.getByLabel('选择练习题目').selectOption('linear-systems-01');
    await button('填格作答').click();
    const a=input('结果第 1 行第 1 列'), b=input('结果第 2 行第 1 列');
    await a.fill('1.0');await b.fill('2²');
    check(await button('写入推导').isDisabled()&&await b.getAttribute('aria-invalid')==='true','flattened superscript');
    await a.fill('－１／−１');await b.fill('２．００');
    check(await a.evaluate(el=>el.scrollWidth<=el.clientWidth+1),'fraction clipped');
    const preview=page.locator('.solve-preview').filter({hasText:'x = [[1/1],[2]]'});
    await preview.waitFor();
    await preview.evaluate(el=>el.scrollIntoView({block:'center',behavior:'instant'}));
    await capture('cells');
    await button('写入推导').click();
    check(await input('第 1 步').inputValue()==='x = [[1/1],[2]]','converted a grid value');
    await input('第 1 步').fill('x₂=2');
    await input('第 2 步').fill('x₁=1');
    const first=response('/sessions');
    await button('找到我的卡点').click();
    const run=await (await first).json();
    check(run.diagnosis.goal_reached&&run.diagnosis.steps[1].interpreted_as==='x=[[1],[2]]','components');
    await page.locator('.reading-line').scrollIntoViewIfNeeded();
    await capture('vector');
    const task=response('/variant');
    await button('进入独立检验').click();
    const variant=await (await task).json();
    const answer=input('你的答案');
    await answer.fill('x1=4,x1=2');
    const invalid=response('/answer');
    await button('提交我的答案').click();
    check((await invalid).status()===422,'format charged');
    await page.locator('#variant-response').getByText(/不计作答.*同一个下标/).waitFor();
    check(!(await page.locator('#variant-format').innerText()).includes('分行'),'one-line hint');
    check(await answer.inputValue()==='x1=4,x1=2' && await answer.getAttribute('aria-invalid')==='true','draft lost');
    await page.getByText('已尝试 0 次',{exact:true}).waitFor();
    await capture('retry');
    // Solve this generated 2x2 system from public givens only.
    const numbers=variant.latex.match(/-?\d+/g).map(Number);
    const [u,v,w,z,p,q]=numbers;
    const det=u*z-w*v;
    check(numbers.length===6 && det!==0,'unexpected task');
    const x=(z*p-v*q)/det, y=(u*q-w*p)/det;
    await answer.fill('x=('+x+','+y+')ᵀ');
    check(!await page.locator('#variant-response').count(),'old verdict while editing');
    const fixed=response('/answer');
    await button('提交我的答案').click();
    const graded=await (await fixed).json();
    check(graded.correct&&graded.first_correct&&graded.attempts===1,'first attempt lost');
    await page.getByText('已尝试 1 次',{exact:true}).waitFor();
    await capture('graded');
    check(!errors.length,errors.join('/'));
    return {grid:true,grouped:true,formatPreserved:true,firstCorrect:true};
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
