import { chromium } from 'playwright-core';
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { unzipSync } from 'fflate';

const zip = unzipSync(await readFile('dist/mudhakir-web.zip'));
const origin = 'https://offline.test/sub/path/';
const executablePath =
  process.env.CHROMIUM || ['/usr/bin/google-chrome', '/usr/bin/chromium'].find(existsSync);
const browser = await chromium.launch({ executablePath });
try {
  const context = await browser.newContext({ offline: true, serviceWorkers: 'block' });
  const page = await context.newPage();
  page.setDefaultTimeout(6500);
  const errors = [];
  const mime = {
    js: 'text/javascript',
    mjs: 'text/javascript',
    css: 'text/css',
    html: 'text/html',
    woff2: 'font/woff2',
    md: 'text/plain',
    svg: 'image/svg+xml',
  };
  await context.route('**/*', async (route) => {
    const req = route.request();
    const name = req.url().slice(origin.length) || 'index.html';
    if (req.method() !== 'GET' || !req.url().startsWith(origin) || !Object.hasOwn(zip, name)) {
      errors.push([req.method(), req.url()]);
      await route.abort();
    } else {
      await route.fulfill({
        contentType: mime[name.split('.').at(-1)] + '',
        body: Buffer.from(zip[name]),
      });
    }
  });
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(origin);
  await page.waitForSelector('article');
  assert.equal(await page.locator('article').count(), 6);
  for (const width of [320, 390, 540, 768, 860, 1040, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  }
  await page.locator('.pin').first().click();
  await page.click('#saved');
  assert.equal(await page.locator('article').count(), 1);
  await page.click('#download');
  const download = page.waitForEvent('download');
  await page.click('#saveNotes');
  const notes = await readFile(await (await download).path(), 'utf8');
  assert.match(notes, /المقطع 1/);
  assert.doesNotMatch(notes, /الجريان/);
  await page.click('#saved');
  await page.fill('#filter', 'التَّبخُّر');
  assert.equal(await page.locator('article').count(), 1);
  await page.fill('#filter', '');
  await page.click('#theme');
  await page.click('[data-kind=flashcards]');
  await page.click('.cardFace');
  await page.waitForSelector('.flipped');
  await page.click('.master');
  assert.match(await page.innerText('.cardStatus'), /أتقنت 1/);
  await page.click('.cardStatus .link');
  assert.equal(await page.locator('.flipped').count(), 0);
  await page.click('[data-kind=quiz]');
  await page.locator('.option').first().click();
  await page.waitForSelector('.option.correct');
  for (let i = 1; i < 4; i++) {
    await page.click('.cardNav button:last-child');
    await page.locator('.option').first().click();
  }
  assert.match(await page.innerText('#content'), /النتيجة النهائية/);
  await page.click('.retry');
  assert.match(await page.innerText('#content'), /جولة تصحيح الأخطاء/);
  assert.equal(await page.locator('#content progress').getAttribute('max'), '3');
  await page.click('#groqHelp');
  assert.match(await page.innerText('#setup'), /GROQ_API_KEY/);
  await page.click('#closeSetup');
  await page.click('#review');
  await page.setInputFiles('#file', 'examples/sample_ar.pdf');
  await page.fill('#pages', '2-1');
  await page.click('#run');
  await page.waitForSelector('#error');
  assert.match(await page.innerText('#error'), /Invalid page range/);
  await page.fill('#pages', '١');
  await page.click('#reading summary');
  await page.check('#only');
  await page.click('#run');
  await page.waitForSelector('article');
  assert.ok(await page.isHidden('#tabs'));
  assert.match(await page.innerText('#content'), /التبخر/);
  await page.click('#ask');
  assert.equal(await page.locator('.fileTag').count(), 1);
  await page.setInputFiles('#file', 'examples/geometry.md');
  assert.equal(await page.locator('.fileTag').count(), 2);
  await page.fill('#query', 'ما هو التبخر؟');
  await page.click('#run');
  await page.waitForSelector('article');
  const answer = await page.innerText('#content');
  assert.match(answer, /تحوّل الماء/);
  assert.match(answer, /sample_ar.pdf/);
  assert.doesNotMatch(answer, /geometry.md/);
  await page.locator('.ref').first().click();
  assert.match(await page.innerText('#quote'), /التكاثف/);
  await page.click('#close');
  await page.fill('#query', 'ما هو القطر؟');
  await page.click('#run');
  await page.waitForSelector('article');
  assert.match(await page.innerText('#content'), /geometry.md/);
  assert.deepEqual(errors, []);
  console.log('Static ZIP passed PDF, multi-document search, RTL, quiz and no-network tests.');
} finally {
  await browser.close();
}
