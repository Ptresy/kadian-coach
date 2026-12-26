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
  const checked=[];
  let submissions=0, available=true;
  page.on('request',r=>{
    if(r.url()===api+'ai-chat/check'&&r.method()==='POST')checked.push(r.postDataJSON());
    if(r.url()===api+'sessions'&&r.method()==='POST')submissions++;
  });
  await page.route(api+'ai-chat',route=>{
    if(route.request().method()==='GET')return route.fulfill({json:{available,model:'deepseek-v4-flash',remaining:available?5:0,daily_limit:6}});
    questions.push(route.request().postDataJSON());
    return route.fulfill({json:{available:true,remaining:4,daily_limit:6,answer:'模拟的另一道矩阵题 A=[0 1;1 0]。'}});
  });
  const snap=async name=>{
    await page.waitForTimeout(200);
    const overflow=await page.evaluate(()=>[...document.querySelectorAll(
      '.tutor-window,.chat-sheet,.site-check,.site-walk,.site-answer,.chat-confirm,.chat-bottom,.chat-bottom form'
    )].filter(e=>e.clientWidth>0&&e.scrollWidth>e.clientWidth+1).map(e=>e.className));
    check(!overflow.length,'horizontal overflow '+overflow.join(','));
    check(await page.locator('.katex-error').count()===0,'invalid math');
    await page.screenshot({path:'output/playwright/site-check-'+name+'.png',animations:'disabled'});
  };
  let releaseMath;
  const mathReady=new Promise(resolve=>{releaseMath=resolve});
  await page.route('**/assets/RenderedMath-*.js',async route=>{await mathReady;await route.continue()});
  await page.setViewportSize({width:390,height:844});await page.goto(base);
  const {user}=await (await guest).json();check(user?.guest,'guest required');
  try{
    const open=async()=>{
      await tap('打开 AI 答疑');
      await page.locator('.chat-top small').filter({hasText:'DeepSeek'}).waitFor({state:'attached'});
    };
    await open();
    const menu=page.getByRole('group',{name:'选择矩阵运算'});
    const answer=page.locator('.site-answer');
    const raw='B=[2 1\n1 2]';
    await input.fill(raw);await tap('本站验算');
    await menu.waitFor();
    check((await page.locator('.matrix-choice td').allTextContents()).join()==='2,1,1,2','initial numbers');
    check(!(await page.locator('.matrix-choice').innerText()).includes('\\begin'),'raw TeX');
    const top=(await menu.boundingBox()).y;
    check(!await answer.count()&&await menu.locator('button').count()>=10,'matrix without goal');
    check(!questions.length && checked.length===1,'provider request or duplicate site request');
    await snap('menu');
    releaseMath();
    await page.waitForTimeout(320);
    check(Math.abs((await menu.boundingBox()).y-top)<1,'matrix operations moved');
    await page.setViewportSize({width:320,height:650});await snap('menu320');
    check(await menu.locator('button').evaluateAll(a=>a.every(b=>b.clientHeight>=44&&b.clientWidth>=80)),'tap targets');
    await tap('特征多项式');await answer.locator('.katex').waitFor();
    check((await answer.locator('annotation').textContent()).includes('4 \\lambda + 3'),'wrong polynomial');
    await tap('看演算');await tap('下一步验算');
    await page.locator('.site-walk').getByText(/矩阵的迹/).waitFor();
    await snap('characteristic320');
    await tap('下一步验算');
    await page.locator('.site-walk').getByText(/常数项/).waitFor();
    await tap('同一矩阵，换个运算');await menu.waitFor();await tap('特征方程');
    await answer.locator('.katex').waitFor();
    check((await answer.locator('annotation').textContent()).endsWith('=0'),'missing equation');
    await tap('同一矩阵，换个运算');await menu.waitFor();
    await tap('特征值');
    const choices=page.getByRole('group',{name:'按特征值求特征向量'});
    await choices.waitFor();
    check(await choices.locator('button').count()===2,'two distinct roots');
    check(await choices.locator('button').evaluateAll(items=>items.every(b=>b.clientHeight>=44)),'root tap targets');
    await snap('eigen-picks320');
    check(await choices.evaluate(group=>group.getBoundingClientRect().bottom<=group.closest('.chat-body').getBoundingClientRect().bottom+1),'target clipped below chat');
    await tap('求 λ=3 的特征向量');
    await answer.getByText('指定特征值的特征空间',{exact:true}).waitFor();
    check(checked.at(-1).question===raw+'，求λ=3 对应的特征向量','incorrect target or lost matrix formatting');
    await answer.locator('.katex').first().waitFor();
    check((await answer.locator('annotation').first().textContent()).includes('(1,1)'),'missing eigenvector');
    await tap('看演算');await page.locator('.site-walk').getByText(/主对角线/).waitFor();
    await snap('eigenspace320');
    await tap('同一矩阵，换个运算');await menu.waitFor();
    await tap('逆矩阵');await answer.locator('.katex').waitFor();
    await snap('choice320');
    check(checked.at(-1).question===raw+'，求逆矩阵'&&!questions.length,'lost original input');
    await tap('同一矩阵，换个运算');await menu.waitFor();await tap('秩');
    await answer.getByText('矩阵的秩',{exact:true}).waitFor();
    await tap('请 AI 讲解');
    await button('确认发送').waitFor();
    check(!questions.length,'cloud invoked without consent');
    await tap('确认发送');await page.locator('.chat-reply').waitFor();
    check(questions[0].question===raw+'，求秩','wrong operation passed to AI');
    await input.fill('那它的行列式呢？');await tap('发送问题');
    await page.locator('.chat-reply').nth(1).waitFor();
    await page.reload();await open();
    await input.fill('继续求原矩阵的迹');await tap('本站验算');
    await answer.getByText('矩阵的迹',{exact:true}).waitFor();
    check((await answer.locator('.katex annotation').textContent())==='4','wrong matrix reused');
    check(JSON.stringify(checked.at(-1).previous)===JSON.stringify([raw+'，求秩','那它的行列式呢？']),'history scope');
    await page.locator('.site-original summary').tap();await snap('followup');
    await tap('返回修改');
    check((await input.inputValue())==='继续求原矩阵的迹','changed the question');
    const rectangular='\\begin{bmatrix}1&2&3\\\\0&0&0\\end{bmatrix}';
    await input.fill(rectangular);await tap('本站验算');await menu.waitFor();
    check(!checked.at(-1).previous&&!await button('逆矩阵').count()&&!await button('行列式').count()&&
      !await button('特征多项式').count()&&!await button('特征方程').count(),'non-square suggestions');
    await tap('零空间');await answer.locator('.katex').waitFor();
    await tap('返回修改');
    check((await input.inputValue())===rectangular+'，求零空间','raw TeX replaced');
    check(questions.length===2&&submissions===0&&!errors.length,'unexpected posts or browser errors');
    return {siteChecks:checked.length,confirmedMockTurns:questions.length,reselected:true,resumed:true};
  }finally{
    releaseMath();
    const clean=await page.evaluate(async({api,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const me=await (await fetch(api+'me',{headers})).json();
      return me.guest&&id===me.id&&(await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})})).ok;
    },{api,id:user.id});
    check(clean,'cleanup failed');
  }
}
