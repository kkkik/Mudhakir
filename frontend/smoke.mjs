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
  await page.click('#theme');
  await page.click('[data-kind=flashcards]');
  await page.click('.cardFace');
  await page.waitForSelector('.flipped');
  await page.click('[data-kind=quiz]');
  await page.locator('.option').first().click();
  await page.waitForSelector('.option.correct');
  await page.click('#ask');
  await page.setInputFiles('#file', ['examples/sample_ar.pdf', 'examples/geometry.md']);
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
