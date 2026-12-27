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
    await page.screenshot({path:'output/playwright/review-guard-'+name+'.png',animations:'disabled'});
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
  await page.setViewportSize({width:320,height:720});
  await page.goto(base);
  const {user}=await (await guest).json();
  check(user?.guest,'QA guest required');
  try{
    let requests=0,consented=false,expectedId=null;
    const proof='p 属于列空间，p=A(-1,1)ᵀ。残差 b−p=(1,1,-1)ᵀ，Aᵀ(b−p)=(0,0)ᵀ，与每一列都正交。';
    await page.route(api+'ai-review',async route=>{
      const r=route.request();
      if(r.method()==='GET')return route.fulfill({json:{available:true,remaining:2,provider:'本地模拟',model:'模拟模型'}});
      requests++;
      const body=r.postDataJSON();
      if(!consented||requests!==1||!body.analyze_steps||!body.consent||body.id!==expectedId||body.version!==0){
        errors.push('unexpected cloud request');return route.abort();
      }
      return route.fulfill({json:{
        provider:'本地模拟',model:'模拟模型',
        analysis:{step:0,finding:'clear',paper:false,equivalence:proof,steps:[{number:1,text:'p=a₂-a₁',state:'verified'}],withheld:true,withheld_reason:'numeric_conflict'},
        feedback:{strength:proof,issue:'AI 讲解里的数值或正交关系与本站验算不符，已隐藏。请以本站核验和原稿为准。',
          explanation:'正交投影要同时满足两个条件。投影向量在目标子空间内，残差与整个子空间正交。残差可以非零。',
          next_step:'把 b 写成 p 与残差的和，再把残差与每个方向向量分别做点积。'}
      }});
    });
    await btn('开始一次练习').tap();
    await page.getByLabel('选择练习题目').selectOption('orthogonality-03');
    await page.getByRole('textbox',{name:'第 1 步',exact:true}).fill('p=a₂-a₁');
    const pending=response('/sessions');
    await btn('找到我的卡点').tap();
    const session=await (await pending).json();
    expectedId=session.id;
    check(session.diagnosis.goal_reached,'initial answer incorrect');
    const toggle=page.getByRole('button',{name:/AI 分析解题思路/});
    await toggle.tap();await btn('确认发送本题').waitFor();
    check(!requests,'requested before consent');await btn('暂不发送').tap();
    await toggle.tap();await btn('确认发送本题').waitFor();
    check(!requests,'toggle requested AI');consented=true;
    await btn('确认发送本题').tap();
    const notice=page.getByRole('complementary',{name:'未采用 AI 讲解的原因'});
    await notice.waitFor();await notice.scrollIntoViewIfNeeded();
    await save('withheld');
    const card=page.locator('.ai-review');
    const content=await card.innerText();
    check(content.includes('数值或正交关系')&&!content.includes('AI 参考意见'),'attribution');
    check(content.split('Aᵀ(b−p)').length===2&&content.split('已隐藏').length===2,'duplicate fallback');
    await page.getByText('对照全部 1 步原稿').tap();
    check((await card.innerText()).includes('p=a₂-a₁'),'source changed');
    await toggle.tap();await toggle.tap();await notice.waitFor();
    await btn('进入独立检验').waitFor();
    check(requests===1&&!errors.length,'resubmitted review');
    check(checks===0&&submissions===1&&cloud===0,'unexpected traffic');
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
