async (page,base='http://127.0.0.1:18717/')=>{
  if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Local QA only');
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
    await page.screenshot({path:'output/playwright/vector-group-'+name+'.png',animations:'disabled'});
  };
  const errors=[];
  page.on('pageerror',e=>errors.push(e.name));
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.setViewportSize({width:320,height:680});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    await button('开始一次练习').click();
    const select=page.getByLabel('选择练习题目');
    const first=input('第 1 步');
    const press=async name=>button('插入 '+name).tap();
    const preview=page.locator('.reading-line').last();
    const math=page.locator('.math-keys .notation-keys');
    const again=async id=>{
      await button('手机导航：首页').tap();
      await button('开始一次练习').tap();
      await select.selectOption(id);
    };
    const submit=async revise=>{
      const req=response(revise?'/revise':'/sessions');
      await button(revise?'修改好了，再核验':'找到我的卡点').tap();
      const data=await (await req).json();
      check(data.diagnosis,'missing diagnosis');
      return data.diagnosis;
    };
    await select.selectOption('eigenvalues-04');
    await first.tap();await press('t³');await first.pressSequentially('-8');await press('t²');
    await first.pressSequentially('+26');await press('t');await first.pressSequentially('-24');
    check(await first.inputValue()==='t³-8t²+26t-24','key placement');
    await math.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));await capture('polynomial-keys');
    const bad=await submit(false);
    check(bad.status==='needs_revision'&&bad.coach.detail.includes('迹'),'trace feedback');
    await page.locator('.method-check').scrollIntoViewIfNeeded();await capture('polynomial-review');
    await first.fill('det(A-λI)=(2-λ)(3-λ)(4-λ)');
    check(await button('插入 λ²').count()===1,'symbol did not follow the input');
    const ok=await submit(true);
    check(ok.goal_reached&&ok.steps[0].reversed_determinant,'different determinant convention');
    await preview.locator('.katex').waitFor();
    await preview.scrollIntoViewIfNeeded();await capture('polynomial-convention');
    const req=response('/variant');await button('进入独立检验').tap();
    const q=await (await req).json();
    const field=input('你的答案');await field.fill('t³+λ+1');
    const malformed=response('/answer');await button('提交我的答案').tap();
    check((await malformed).status()===422,'ambiguous variables charged');
    await page.locator('#variant-response').getByText(/不计作答.*同一个字母/).waitFor();
    const [a,b,c,d,e,f,g,h,i]=q.latex.match(/-?\d+/g).map(Number);
    const coeffs=[-(a+e+i),a*e-b*d+a*i-c*g+e*i-f*h,-a*(e*i-f*h)+b*(d*i-f*g)-c*(d*h-e*g)];
    await field.fill('t³'+coeffs.map((n,j)=>(n>=0?'+':'')+n+['t²','t',''][j]).join(''));
    const fixed=response('/answer');await button('提交我的答案').tap();
    const grade=await (await fixed).json();
    check(grade.attempts===1&&grade.first_correct,'independent check failed');
    await page.setViewportSize({width:390,height:812});
    await again('eigenvalues-04');
    await first.fill('(t-2)(t-3)(t-4)');
    check((await submit(false)).goal_reached,'unexpanded factors');
    check(!errors.length&&!await page.locator('.katex-error').count(),'display errors');
    return {coefficient:true,reverseSign:true,firstTry:true,factors:true};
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
