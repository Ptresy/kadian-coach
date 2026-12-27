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
    await page.screenshot({path:'output/playwright/chat-composer-'+name+'.png',animations:'disabled'});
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
    const input=page.getByLabel('输入你的问题');
    const inspectButton=btn('本站验算');
    const draft='A=[1 0;1 1;1 2]，b=(1,2,4)，求最小二乘解';
    await btn('打开 AI 答疑').tap();
    await input.waitFor();
    const measure=async(width,height)=>{
      await page.setViewportSize({width,height});
      await page.waitForTimeout(175);
      return await input.evaluate(el=>{
        const rect=el.getBoundingClientRect();
        const measure=(s)=>Math.round(document.querySelector(s).getBoundingClientRect().height);
        return {width:rect.width,height:rect.height,overflow:el.scrollHeight-el.clientHeight,
          chat:measure('.chat-body'),send:measure('.chat-send'),verify:measure('.chat-inspect'),
          bottom:Math.ceil(document.querySelector('.chat-footnote').getBoundingClientRect().bottom)-innerHeight};
      });
    };
    await input.fill(draft);
    const metrics=[];
    for(const [width,height] of [[320,720],[320,385],[640,330],[390,844],[320,320]]){
      const data=await measure(width,height);
      check(data.width>=Math.min(410,width-44)&&data.overflow<=1,'formula clipped '+JSON.stringify(data));
      check(data.chat>=46&&data.bottom<=1&&Math.min(data.send,data.verify)>=44,'buttons or chat clipped '+JSON.stringify(data));
      if(width===320||height===330)await save('editor-'+height);
      metrics.push(data);
    }
    const paste=text=>input.evaluate((el,text)=>{
      const clipboardData=new DataTransfer();
      clipboardData.setData('text/plain',text);
      return el.dispatchEvent(new ClipboardEvent('paste',{clipboardData,cancelable:true,bubbles:true}));
    },text);
    await input.evaluate(el=>el.setSelectionRange(1,10));
    check(!await paste('甲'.repeat(800)),'oversized paste allowed');
    const hint=page.getByRole('alert').filter({hasText:'已保留原稿'});
    await hint.waitFor();
    check((await input.inputValue())===draft&&await input.evaluate(el=>el.selectionStart===1&&el.selectionEnd===10),'paste changed original');
    check((await measure(320,320)).bottom<=1,'alert pushed send outside');
    await save('paste-limit');
    check(await paste('甲'.repeat(800-draft.length+8)+'\r\n'),'valid replacement blocked');
    await hint.waitFor({state:'hidden'});
    const long='第1步，AᵀAx=Aᵀb。\n'.repeat(55).slice(0,798)+'完';
    await input.fill(long);
    await input.evaluate(el=>el.setSelectionRange(el.value.length,el.value.length));
    const short=await measure(320,385);
    check(short.overflow>0&&await input.evaluate(el=>el.scrollTop+el.clientHeight>=el.scrollHeight-1),'end of long text hidden');
    await input.evaluate(el=>el.setSelectionRange(0,0));
    await measure(390,750);
    check(await input.evaluate(el=>el.scrollTop===0&&el.selectionEnd===0&&el.value.length>650),'start hidden');
    await input.fill(draft);
    await measure(320,385);
    await save('before-check');
    const wait=response('ai-chat/check');
    await inspectButton.tap();
    const result=await (await wait).json();
    check(result.fit?.operation==='least_squares'&&result.answer.includes('frac{5}{6}'),'wrong operation');
    await page.locator('.site-check .site-answer .katex').first().waitFor();
    await btn('返回修改').tap();
    check((await input.inputValue())===draft,'draft changed after check');
    check((await measure(320,720)).overflow===0,'draft clipped on return');
    await btn('收起 AI 答疑').tap();
    await page.addInitScript(()=>Object.defineProperty(window,'ResizeObserver',{value:undefined,configurable:true}));
    await page.reload();
    await btn('打开 AI 答疑').tap();
    await input.waitFor();
    check((await input.inputValue())===draft,'draft lost on reload');
    check((await measure(320,720)).overflow===0,'restored formula clipped without ResizeObserver');
    await btn('收起 AI 答疑').tap();
    await btn('开始一次练习').tap();
    await page.locator('#work-step-0').fill('det(A)=8-3');
    await btn('打开 AI 答疑').tap();
    await input.fill(long);
    await btn('核对草稿').waitFor();
    for(const height of [310,370,510,511,570,571,610]){
      await page.evaluate(height=>{
        Object.defineProperty(visualViewport,'height',{configurable:true,value:height});
        visualViewport.dispatchEvent(new Event('resize'));
      },height);
      await page.waitForTimeout(100);
      const box=await input.evaluate(el=>{
        const bottom=s=>Math.ceil(el.closest('.chat-bottom').querySelector(s).getBoundingClientRect().bottom);
        return {send:bottom('.chat-send'),verify:bottom('.chat-inspect'),footnote:bottom('.chat-footnote')};
      });
      check(Math.max(...Object.values(box))<=height+1,'clipped above keyboard '+height+' '+JSON.stringify(box));
    }
    await save('keyboard-topic');
    check(!errors.length,'page error '+errors.join(','));
    check(checks===1&&submissions===0&&cloud===0,'unexpected post');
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
