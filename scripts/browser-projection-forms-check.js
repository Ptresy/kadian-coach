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
    await page.screenshot({path:'output/playwright/projection-forms-'+name+'.png',animations:'disabled'});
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
    await btn('开始一次练习').tap();
    await page.getByLabel('选择练习题目').selectOption('orthogonality-03');
    const first=page.getByRole('textbox',{name:'第 1 步',exact:true});
    const submit=async revise=>{
      const req=response(revise?'/revise':'/sessions');
      await btn(revise?'修改好了，再核验':'找到我的卡点').tap();
      return (await (await req).json()).diagnosis;
    };
    const press=async label=>{
      const key=btn('插入 '+label);
      await key.scrollIntoViewIfNeeded();
      const box=await key.boundingBox();
      check(box.width>=43.8&&box.height>=43.8,'key size '+label+' '+JSON.stringify(box));
      await key.tap();
      await page.waitForTimeout(55);
    };
    await first.fill('p=');
    await press('a₁');await press('−');await press('a₂');
    check(await first.inputValue()==='p=a₁-a₂','order in draft');
    await save('keys');
    const bad=await submit(false);
    check(!bad.goal_reached&&bad.coach.label==='残差正交','accepted reversed columns');
    await first.fill('p=A(1,-1)ᵀ=a₂-a₁');
    const chain=await submit(true);
    check(chain.steps[0].chain_position===2&&!chain.goal_reached,'silenced an earlier calculation');
    const locator=btn('定位第 1 步原稿中的第 2 个等号');
    await locator.scrollIntoViewIfNeeded();
    await save('chain');
    await first.fill('p=a₂−a₁');
    const ok=await submit(true);
    check(ok.goal_reached&&ok.steps[0].interpreted_as==='p=[[0],[1],[1]]','simplified result');
    await page.getByText(/Aᵀ\(b−p\)=\(0,0\)ᵀ/).first().waitFor();
    await page.locator('.step-item').first().scrollIntoViewIfNeeded();
    await save('reading');
    const req=response('/variant');
    await btn('进入独立检验').tap();
    const variant=await (await req).json();
    const data=variant.latex.match(/-?\d+/g).map(Number);
    check(data.length===9&&!('answer' in variant),'public givens');
    const [a,b,c,d,e,f,g,h,j]=data;
    const left=a*a+c*c+e*e,middle=a*b+c*d+e*f,right=b*b+d*d+f*f;
    const u=a*g+c*h+e*j,v=b*g+d*h+f*j,det=left*right-middle*middle;
    check(det>0,'dependent columns');
    const x=u*right-v*middle,y=v*left-u*middle;
    const answer=page.getByRole('textbox',{name:'你的答案',exact:true});
    const preview=async()=>{
      const pending=response('/preview');
      await page.getByRole('button',{name:/先看读法|重新预览/}).tap();
      return await (await pending).json();
    };
    await answer.fill('p=A(1,2,3)ᵀ');
    check((await preview()).detail?.includes('2 行 1 列'),'shape warning');
    await answer.fill('p=');
    await press('A');
    await answer.pressSequentially('('+x+'/'+det+','+y+'/'+det+')');
    const read=await preview();
    check(read.layout==='3 行 × 1 列'&&read.reading.startsWith('p=[[')&&!('correct' in read),'preview conflated coefficients and output');
    await page.locator('.variant-reading').first().scrollIntoViewIfNeeded();
    await page.locator('.variant-reading .katex').first().waitFor();
    check(!await page.locator('.variant-reading .katex-error').count(),'broken matrix rendering');
    await save('preview');
    const grade=response('/answer');
    await btn('提交我的答案').tap();
    const result=await (await grade).json();
    check(result.first_correct&&result.attempts===1,'generated instance');
    check(!errors.length,JSON.stringify(errors));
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
