async (page,base='http://127.0.0.1:18717/') => {
  const state=await page.context().storageState();
  if(!['127.0.0.1','localhost'].includes(new URL(base).hostname)||page.url()!=='about:blank'||
      state.origins.length||state.cookies.length)throw Error('A fresh isolated local context is required');
  const api=new URL('api/',base).href;
  const btn=name=>page.getByRole('button',{name,exact:true});
  const assert=(value,label)=>{if(!value)throw Error(label)};
  const requests=[],errors=[];
  let guests=0,mode='online';
  page.on('pageerror',e=>errors.push(e.name));
  page.on('request',r=>{
    if(r.url()===api+'auth/guest')guests++;
    const path=r.url().slice(api.length);
    if(r.url().startsWith(api)&&r.method()==='GET'&&/^(study-state|progress|sessions|variants|documents)$/.test(path))requests.push(path);
  });
  const route=async r=>{
    if(mode==='online')return r.continue();
    return r.fulfill({status:mode==='legacy'?404:429,json:{detail:'操作有点频繁，请稍后再试。'}});
  };
  await page.route(api+'study-state',route);
  const guest=page.waitForResponse(r=>r.url()===api+'auth/guest'&&r.status()===200);
  await page.setViewportSize({width:360,height:770});
  await page.goto(base);
  const {user}=await (await guest).json();
  assert(user?.guest,'temporary guest required');
  try{
    const ready=()=>btn('开始一次练习').waitFor();
    await ready();
    assert(requests.join()==='study-state','initial read '+requests);
    await btn('开始一次练习').click();
    await page.getByRole('textbox',{name:'第 1 步',exact:true}).fill('det(A)=5');
    const update=page.waitForResponse(r=>r.url()===api+'study-state'&&r.status()===200);
    await btn('找到我的卡点').click();
    const result=await (await update).json();
    assert(result.progress.corrected===1&&result.sessions.length===1&&requests.join()==='study-state,study-state','one write, one refresh');
    mode='legacy';requests.length=0;
    await page.reload();
    await ready();
    assert(requests.sort().join()==='documents,progress,sessions,study-state,variants','legacy server '+requests);
    mode='busy';requests.length=0;
    await page.reload();
    await page.getByText(/操作有点频繁/).first().waitFor();
    assert(requests.join()==='study-state'&&guests===1,'no fan-out during rate limit');
    mode='online';requests.length=0;
    const restored=page.waitForResponse(r=>r.url()===api+'study-state'&&r.status()===200);
    await page.reload();
    await ready();
    const after=await (await restored).json();
    assert(after.sessions[0]?.id===result.sessions[0].id&&guests===1,'identity and work survive a busy connection');
    assert(!errors.length,'page errors');
    return {startup:1,afterSubmission:1,legacyFallback:true,limited:1,guests,restored:true};
  }finally{
    await page.unroute(api+'study-state',route);
    const ok=await page.evaluate(async({id,api})=>{
      const headers={Authorization:'Bearer '+localStorage.getItem('stuck-coach-token'),'Content-Type':'application/json'};
      const owner=await (await fetch(api+'me',{headers})).json();
      return owner.guest&&owner.id===id&&(await fetch(api+'account',{method:'DELETE',headers,body:JSON.stringify({account_id:id})})).ok;
    },{id:user.id,api});
    assert(ok,'temporary guest deletion');
  }
}
