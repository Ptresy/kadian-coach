async (page,base='http://127.0.0.1:18717/')=>{
  if(!['localhost','127.0.0.1'].includes(new URL(base).hostname))throw Error('Local QA only');
  const state=await page.context().storageState();
  if(page.url()!=='about:blank'||state.origins.length||state.cookies.length)throw Error('Use a fresh profile');
  const api=new URL('api/',base).href;
  const guest=page.waitForResponse(r=>r.url()===api+'auth/guest'&&r.ok()&&r.request().method()==='POST');
  const button=name=>page.getByRole('button',{name,exact:true});
  const click=async name=>button(name).tap();
  const check=(test,msg)=>{if(!test)throw Error(msg)};
  const input=page.getByLabel('输入你的问题');
  const errors=[],posts=[];
  let submissions=0;
  const open=async()=>{
    await click('打开 AI 答疑');
    await page.locator('.chat-top small').filter({hasText:'DeepSeek'}).waitFor({state:'attached'});
  };
  const shot=async name=>{
    await page.waitForTimeout(260);
    check(await page.locator('.tutor-window').evaluate(dialog=>dialog.scrollWidth<=dialog.clientWidth+1),'wide dialog');
    check(await page.locator('.chat-check').last().evaluate(e=>e.scrollWidth<=e.clientWidth+1),'clipped note');
    await page.screenshot({path:'output/playwright/draft-chat-'+name+'.png',animations:'disabled'});
  };
  page.on('pageerror',e=>errors.push(e.name));
  page.on('request',r=>{if(r.url()===api+'sessions'&&r.method()==='POST')submissions++});
  const options={available:true,provider:'UniPortAI',model:'deepseek-v4-flash',remaining:6,daily_limit:6};
  let siteChecks=0;
  page.on('request',r=>{if(r.url()===api+'ai-chat/check'&&r.method()==='POST')siteChecks++});
  await page.route(api+'ai-chat',async route=>{
    if(route.request().method()==='GET')
      return route.fulfill({json:{...options,remaining:6-posts.length}});
    const payload=route.request().postDataJSON();
    posts.push(payload);
    if(posts.length===1){
      const verified=await page.evaluate(async({api,question})=>{
        const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
        return (await fetch(api+'ai-chat/check',{method:'POST',headers,body:JSON.stringify({question})})).json();
      },{api,question:payload.question});
      const intro='云端讲解中的常数项与本题验算不一致。下面按原题重新计算。';
      const steps=verified.details.map((item,i)=>'**第 '+(i+1)+' 步**  '+item.caption+'\n\\['+item.action+'\\]');
      const answer=[intro,...steps,'按幂次从高到低合并各项。\n\\['+verified.answer+'\\]'].join('\n\n');
      const check={line:0,state:'ok',title:verified.title,detail:'\\['+verified.answer+'\\]'+verified.reason};
      return route.fulfill({json:{...options,remaining:5,answer,truncated:false,check,origin:'site'}});
    }
    return route.fulfill({json:{...options,remaining:4,answer:'代入零，得到原矩阵的行列式。',truncated:false}});
  });
  await page.setViewportSize({width:320,height:680});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'guest required');
  try{
    const marker=page.locator('.chat-source').filter({hasText:'本站重新验算'});
    await open();
    const question='B=[1 1 0;0 2 1;0 0 3]，求det(B-tI)';
    await input.fill(question);await click('发送问题');await click('确认发送');
    await marker.waitFor();
    await page.locator('.chat-reply .katex').nth(5).waitFor({state:'attached'});
    check(!await page.locator('.chat-source').filter({hasText:'AI 讲解'}).count(),'replaced explanation attributed to AI');
    await marker.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));
    await shot('recomputed');
    await page.reload();await open();await marker.waitFor();
    await page.setViewportSize({width:390,height:844});
    await page.locator('.chat-reply .katex').last().scrollIntoViewIfNeeded();await shot('recomputed-end');
    await input.fill('为什么常数项就是行列式？');await click('发送问题');
    if(!posts[1]&&await button('确认发送').isVisible())await click('确认发送');
    await page.locator('.chat-reply').nth(1).waitFor();
    check(posts.length===2&&siteChecks===1&&submissions===0,'unexpected requests');
    const old=posts[1].history[0];
    check(old.question===question&&old.answer.includes('按原题重新计算')&&!old.check&&!old.origin,'wrong history');
    check(!errors.length&&!await page.locator('.katex-error').count(),'rendering error');
    return {recomputed:true,reload:true,continued:true,submissions};
  }finally{
    const clean=await page.evaluate(async({api,id})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const me=await (await fetch(api+'me',{headers})).json();
      return me.guest&&id===me.id&&(await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})})).ok;
    },{api,id:user.id});
    check(clean,'cleanup failed');
  }
}
