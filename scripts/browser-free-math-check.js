async (page,base='http://127.0.0.1:18717/')=>{
  if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Local QA only');
  const state=await page.context().storageState();
  if(page.url()!=='about:blank'||state.origins.length||state.cookies.length)throw Error('Use a fresh profile');
  const api=new URL('api/',base).href;
  const guest=page.waitForResponse(r=>r.url()===api+'auth/guest'&&r.ok()&&r.request().method()==='POST');
  const button=name=>page.getByRole('button',{name,exact:true});
  const tap=async name=>button(name).tap();
  const input=page.getByLabel('输入你的问题');
  const check=(test,msg)=>{if(!test)throw Error(msg)};
  const errors=[],questions=[];
  page.on('pageerror',e=>errors.push(e.name));
  const service={available:true,provider:'UniPortAI',model:'deepseek-v4-flash',remaining:6,daily_limit:6};
  await page.route(api+'ai-chat',route=>{
    if(route.request().method()==='GET')return route.fulfill({json:service});
    const body=route.request().postDataJSON();
    questions.push(body);
    const feedback={state:'ok',line:0,title:'逆矩阵',
      detail:'\\[\\begin{pmatrix}\\frac{4}{5}&-\\frac{3}{5}\\\\-\\frac{1}{5}&\\frac{2}{5}\\end{pmatrix}\\]行列式为 5。原矩阵与结果按两种顺序相乘都得到单位矩阵。'};
    return route.fulfill({json:{...service,remaining:6-questions.length,
      answer:'行列式不为零，逆矩阵存在。先交换两个主对角元，再把另外两个元素取相反数，最后除以行列式。',
      ...(questions.length===1?{check:feedback}:{})}});
  });
  const open=async()=>{
    await tap('打开 AI 答疑');
    await page.locator('.chat-top small').filter({hasText:'DeepSeek'}).waitFor({state:'attached'});
  };
  await page.setViewportSize({width:390,height:820});await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'guest required');
  try{
    await open();
    const sample='求 [2 3;1 4] 的逆矩阵';
    await page.locator('.chat-ideas button').filter({hasText:sample}).tap();
    check(await input.inputValue()===sample&&!questions.length,'sample must be editable');
    await tap('发送问题');
    await page.getByText(/附上验算结果供 AI 讲解/).waitFor();
    await tap('确认发送');
    await page.locator('.chat-checked-math .katex').waitFor();
    const note=page.getByRole('region',{name:'数值验算'});
    await note.waitFor();
    for(const [width,height] of [[390,820],[320,568],[360,390]]){
      await page.setViewportSize({width,height});
      await note.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));
      await page.waitForTimeout(160);
      check(await note.evaluate(e=>e.scrollWidth<=e.clientWidth+1),'math note clipped');
      check(await page.locator('.tutor-window').evaluate(e=>e.scrollWidth<=e.clientWidth+1),'chat too wide');
      check(!await page.locator('.katex-error').count()&&!await page.locator('.chat-checked-math .math-error').count(),'broken math');
      await page.screenshot({path:'output/playwright/free-math-'+width+'.png',animations:'disabled'});
    }
    await page.setViewportSize({width:390,height:820});
    await tap('展开步骤');
    check((await input.inputValue()).includes('逐步展开')&&questions.length===1,'quick prompt posted');
    await tap('发送问题');
    await page.locator('.chat-reply').nth(1).waitFor();
    check(!questions[1].context&&questions[1].history.length===1&&!questions[1].history[0].check,'history leak');
    await page.reload();await open();
    await page.locator('.chat-checked-math .katex').waitFor();
    check(await page.locator('.chat-reply').count()===2&&!errors.length,'turns lost on reload');
    return {widths:[390,320,360],messages:questions.length,simulatedProvider:true};
  }finally{
    const clean=await page.evaluate(async({api,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const me=await (await fetch(api+'me',{headers})).json();
      return me.guest&&id===me.id&&(await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})})).ok;
    },{api,id:user.id});
    check(clean,'cleanup failed');
  }
}
