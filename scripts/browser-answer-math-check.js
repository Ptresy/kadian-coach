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
  const reply=[
    '**解为 \\(x=5,\\ y=3\\)**','','## 消元与回代','',
    '原方程组','\\[','\\begin{cases}','x+y=8\\\\[2mm]','x-y=2','\\end{cases}','\\]',
    '**相加，消去 $y$**','两式相加得到 \\(2x=10\\)，所以 \\(x=5\\)。',
    '将 $x=5$ 代入第一式，得 $y=3$。','','### 检验',
    '- 代入第一式，$5+3=8$。','- 代入第二式，$5-3=2$。','',
    '\\[\\underbrace{1+1+1+1+1}_{x}+\\underbrace{1+1+1}_{y}=5+3=8\\]',
    '<i>纯文本</i> [外部链接](#)',
  ].join('\n');
  await page.addInitScript(()=>{
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async v=>{window.copied=v}}});
  });
  await page.route(api+'ai-chat',route=>{
    if(route.request().method()==='GET')return route.fulfill({json:service});
    questions.push(route.request().postDataJSON());
    return route.fulfill({json:{...service,remaining:6-questions.length,
      answer:questions.length===1?reply:'根据加法消元。'}});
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
    await input.fill('解 x+y=8，x-y=2');
    await tap('发送问题');
    await tap('确认发送');
    const answer=page.locator('.chat-reply .answer-math').first();
    await answer.locator('strong .katex').first().waitFor();
    await answer.getByRole('heading',{name:'消元与回代'}).waitFor();
    check(!await answer.locator('i, a, .katex-error').count(),'untrusted markup or math error');
    check(!/##|\*\*|\\\(/.test(await answer.innerText()),'raw delimiters visible');
    const count=await answer.locator('.katex').count();
    check(count>=8,'formulas missing');
    for(const [width,height] of [[390,820],[320,600]]){
      await page.setViewportSize({width,height});
      await answer.evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}));
      await page.waitForTimeout(130);
      check(await answer.evaluate(e=>e.scrollWidth<=e.clientWidth+1),'answer overflow');
      check(await page.locator('.tutor-window').evaluate(e=>e.scrollWidth<=e.clientWidth+1),'window overflow');
      await page.screenshot({path:'output/playwright/answer-'+width+'.png',animations:'disabled'});
    }
    await tap('复制回答');
    await button('已复制').waitFor();
    check(await page.evaluate(()=>window.copied)===reply,'copy must preserve the original text');
    await page.reload();await open();
    await answer.locator('strong .katex').first().waitFor();
    check(await answer.locator('.katex').count()===count,'rendering changed after reload');
    await input.fill('为什么可以相加？');await tap('发送问题');
    if(await button('确认发送').isVisible())await tap('确认发送');
    await page.locator('.chat-reply').nth(1).waitFor();
    check(questions[1].history?.[0].answer===reply,'follow-up context changed');
    check(!errors.length,'browser errors');
    return {widths:[320,390],count,copy:true,history:true,simulatedProvider:true};
  }finally{
    const clean=await page.evaluate(async({api,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const me=await (await fetch(api+'me',{headers})).json();
      return me.guest&&id===me.id&&(await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})})).ok;
    },{api,id:user.id});
    check(clean,'cleanup failed');
  }
}
