// In a new local browser context, hold a completed OCR job until a different
// exercise is open. Only use a synthetic image and a disposable guest.
async (page, base = 'http://127.0.0.1:8765/') => {
  if (!['localhost', '127.0.0.1'].includes(new URL(base).hostname)) throw Error('Local QA only');
  const state = await page.context().storageState();
  if (page.url() !== 'about:blank' || state.origins.length || state.cookies.length)
    throw Error('A fresh browser context is required');
  const endpoint = new URL('api/', base).href;
  const account = page.waitForResponse(
    (r) => r.url() === endpoint + 'auth/guest' && r.ok() && r.request().method() === 'POST',
  );
  const button = (name) => page.getByRole('button', { name, exact: true });
  const click = async (name) => button(name).click();
  const check = (x, why) => {
    if (!x) throw Error(why);
  };
  const first = page.getByRole('textbox', { name: '第 1 步', exact: true });
  const mode = page.getByRole('combobox', { name: '识别方式' });
  const topic = page.getByLabel('选择练习题目');
  const polling = endpoint + 'jobs/*';
  let release, observed, settle;
  const handled = new Promise(resolve => { settle = resolve; });
  let active = false;
  const gate = new Promise(resolve => { release = resolve; });
  const held = new Promise(resolve => { observed = resolve; });
  let submissions = 0;
  const errors = [];
  page.on('pageerror', err => errors.push(err.name));
  page.on('request', req => {
    if (req.method() === 'POST' && /\/(sessions|ai-chat|ai-review)$/.test(req.url())) submissions++;
  });
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.setViewportSize({width:390, height:830});
  await page.goto(base);
  const {user} = await (await account).json();
  check(user?.guest, 'QA guest required');
  try {
    await click('开始一次练习');
    await first.waitFor();
    await click('拍照');
    await mode.selectOption('formula');
    await page.route(polling, async route => {
      const response = await route.fetch();
      const job = await response.json();
      if (job.status !== 'done' && job.status !== 'failed') return route.fulfill({response});
      active = true;
      observed(job.status === 'done' && !!job.result?.steps?.length);
      await gate;
      try {
        await route.fulfill({response});
        settle(true);
      } catch {
        settle(false);
      }
    });
    const upload = page.locator('.answer-sheet input[type=file]');
    await upload.setInputFiles('evaluation/formula-ocr/images/structure-fractions-clean.png');
    check(await Promise.race([held, page.waitForTimeout(45000).then(() => false)]), 'No completed formula to delay');
    await click('手机导航：首页');
    const rail = page.getByRole('navigation',{name:'手机快捷导航'});
    await rail.waitFor();
    await page.waitForTimeout(120);
    const pill = await page.locator('.activity-pill').boundingBox();
    const nav = await rail.boundingBox();
    check(pill && nav && pill.y+pill.height<=nav.y, 'Busy message overlaps navigation');
    check(await page.locator('.activity-pill').evaluate(el=>getComputedStyle(el).pointerEvents==='none'), 'Status intercepts taps');
    await click('手机导航：题库');
    const task = page.locator('.exercise-tile').filter({hasText:'矩阵乘法可以交换吗'});
    await task.getByRole('button',{name:'开始推导'}).click();
    await page.getByRole('dialog').getByRole('button',{name:'确认',exact:true}).click({timeout:4000});
    await topic.waitFor();
    check(await topic.inputValue() === 'product-01' && !(await first.inputValue()), 'Unexpected initial draft');
    const fresh = 'AB=[[2,4],[1,5]]';
    check(await first.isEnabled() && !await page.locator('.activity-pill').count(), 'Old job still locks the new draft');
    await first.fill(fresh);
    release();
    check(await handled, 'Poll did not arrive');
    await page.locator('.activity-pill').waitFor({state:'hidden',timeout:15000});
    await page.waitForTimeout(250);
    const result = {
      selected:await topic.inputValue(), step:await first.inputValue(),
      oldImageCount:await page.getByRole('img',{name:'本次练习原稿，可拖动选择识别区域'}).count(),
    };
    const passed = result.selected==='product-01' && result.step===fresh && !result.oldImageCount;
    check(passed && !submissions && !errors.length, 'Old job affected the new exercise');
    return {...result,passed};
  } finally {
    release();
    if (active) await handled;
    await page.unroute(polling);
    const cleaned = await page.evaluate(
      async ({ endpoint, id }) => {
        const headers = {
          Authorization: 'Bearer ' + localStorage.getItem('stuck-coach-token'),
          'Content-Type': 'application/json',
        };
        const owner = await (await fetch(endpoint + 'me', { headers })).json();
        if (owner.id !== id || !owner.guest) return false;
        const deleted = await fetch(endpoint + 'account', {
          method: 'DELETE',
          headers,
          body: JSON.stringify({ account_id: id }),
        });
        if (deleted.ok) localStorage.removeItem('stuck-coach-token');
        return deleted.ok;
      },
      { endpoint, id: user.id },
    );
    check(cleaned, 'QA guest cleanup failed');
  }
};
