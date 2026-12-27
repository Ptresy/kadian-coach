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
    await page.screenshot({path:'output/playwright/reply-review-'+name+'.png',animations:'disabled'});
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
  await page.setViewportSize({width:320,height:740});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    const mock={available:true,model:'deepseek-v4-flash',provider:'UniPortAI',remaining:5,daily_limit:6};
    const matrix='B=[7 0;5 4]，求λ=7对应的特征向量';
    const vector='v=[0;1] 对吗？';
    const which='我写的这个向量对应哪个特征值？';
    const bad='4 对应你给的向量。即 λ=7 不是该矩阵的特征值。';
    const draft='没有准备发送的草稿';
    const seen=[];
    let sends=0;
    // Only mock the model endpoint. The audit runs against the actual server.
    await page.route(api+'ai-chat',route=>{
      if(route.request().method()==='GET')return route.fulfill({json:mock});
      const answer=['本轮外的回复一','本轮外的回复二',bad,'残差平方和=1/3。','r=Ax-b=(-1/6,1/3,-1/6)。','Aᵀb=(7,12)ᵀ。'][sends++];
      return route.fulfill({json:{...mock, answer}});
    });
    page.on('request',r=>{
      if(r.method()==='POST'&&r.url()===api+'ai-chat/check')seen.push(r.postDataJSON());
    });
    const open=async()=>{
      await btn('打开 AI 答疑').tap();
      await page.locator('.chat-top small').filter({hasText:'DeepSeek'}).waitFor({state:'attached'});
    };
    const draftBox=page.getByLabel('输入你的问题');
    await open();
    for(const [i,q] of [matrix,vector,which].entries()){
      await draftBox.fill(q);
      await btn('发送问题').tap();
      if(!i)await btn('确认发送').tap();
      await page.locator('.chat-reply').nth(i).waitFor();
    }
    await draftBox.fill(draft);
    await page.reload();
    await open();
    const turn=page.locator('.chat-reply').last();
    check(await draftBox.inputValue()===draft&&sends===3,'reload');
    await turn.getByRole('button',{name:'复核讲解'}).tap();
    const audit=turn.getByRole('region',{name:'本站复核讲解'});
    await audit.getByText('查看将复核的文字').tap();
    const preview=await audit.innerText();
    check([matrix,vector,which,bad].every(s=>preview.includes(s))&&!preview.includes('本轮外')&&!preview.includes(draft),'preview');
    check(!seen.length,'automatic audit');
    await audit.getByText('查看将复核的文字').tap();
    await save('consent');
    await btn('发送到本站复核').tap();
    await audit.getByText('发现矛盾 · 本站重新验算').waitFor();
    check(seen.length===1&&seen[0].question===which&&seen[0].reply===bad&&
      JSON.stringify(seen[0].previous)===JSON.stringify([matrix,vector])&&
      Object.keys(seen[0]).sort().join()==='previous,question,reply','payload');
    await audit.locator('.katex:visible').first().waitFor();
    check(!await page.locator('.katex-error').count()&&(await audit.innerText()).includes('7 是 B 的特征值'),'source');
    await save('corrected');
    await audit.getByText('查看复核所用的题目数据').tap();
    check(await audit.locator('.audit-source .math-block').count()===2,'source terms');
    check(await audit.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&el.closest('.chat-body').scrollWidth<=el.closest('.chat-body').clientWidth+1),'overflow');
    await btn('关闭复核').tap();
    check((await turn.innerText()).includes(bad)&&await draftBox.inputValue()===draft,'changed original');
    await turn.getByRole('button',{name:'复核讲解'}).tap();
    await audit.getByText('发现矛盾 · 本站重新验算').waitFor();
    check(seen.length===1&&sends===3&&!errors.length,'unexpected traffic');
    await btn('关闭复核').tap();
    const fit='A=[1 0;1 1;1 2]，b=(1,2,4)，我的x=(5/6,3/2)对吗？';
    for(const [i,prompt] of [fit,'那残差呢？','求正规方程'].entries()){
      await draftBox.fill(prompt);
      await btn('发送问题').tap();
      if(!i)await btn('确认发送').tap();
      const next=page.locator('.chat-reply').nth(i+3);
      await next.getByRole('button',{name:'复核讲解'}).tap();
      const panel=next.getByRole('region',{name:'本站复核讲解'});
      await panel.getByText('发送到本站复核').tap();
      if(!i){
        await panel.getByText(/云端讲解中的残差平方和/).first().waitFor();
        await panel.locator('.katex:visible').first().waitFor();
        check(!await panel.locator('.katex-error').count()&&!await panel.getByText(/1\/3 是/).count(),'unsafe correction');
        check(seen[1].question===fit&&!seen[1].previous,'old question leaked');
      }else if(i===1){
        await panel.getByText(/不同系数可以得到同一投影/).waitFor();
        check(!await panel.locator('.audit-conflict').count()&&JSON.stringify(seen[2].previous).includes(fit),'sign convention');
      }else{
        await panel.getByText(/云端讲解中的Aᵀb/).first().waitFor();
        check(!await panel.locator('.katex-error').count()&&(await panel.innerText()).includes('0×1 + 1×2 + 2×4 = 10'),'column proof');
      }
      check(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&el.closest('.chat-body').scrollWidth<=el.closest('.chat-body').clientWidth+1),'overflow in fit audit');
      await save(['fit','reversed','normal'][i]);
      await btn('关闭复核').tap();
    }
    check(!errors.length&&seen.length===4&&sends===6,'unexpected audit traffic');
    check(checks===4&&submissions===0&&cloud===6,'unexpected requests');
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
