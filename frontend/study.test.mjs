import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { key, search, passages, offline, anki, pageText } from '../src/mudhakir/web/study.js';
const example = readFileSync('examples/water.md', 'utf8');
const water = passages('الدورة.md', [example]);
test('Arabic display and comparison are separate', () => {
  assert.equal(key('أُولى تَجْرِبة ١۲'), 'اولي تجربه 12');
  assert.equal(water.length, 2);
  assert.equal(water[0].source.heading, 'دورة الماء');
  assert.match(water[1].text, /بَرَد/);
});
test('PDF runs are reassembled without splitting ligatures or reversing English', () => {
  const run = (str, dir, x, hasEOL = false) => ({ str, dir, transform: [1, 0, 0, 1, x, 0], hasEOL });
  assert.equal(
    pageText([
      run('ل', 'rtl', 1),
      run('ّ', 'ltr', 4),
      run('و', 'rtl', 3),
      run('تح', 'rtl', 6, true),
      run('Al', 'ltr', 1),
      run('pha', 'ltr', 2),
    ]),
    'تحوّل\nAlpha',
  );
});
test('Header removal and citations preserve the original page number', () => {
  const p = passages(
    'الدرس.pdf',
    ['المقرر\nالمحا-\nضرة الأولى\n١', 'المقرر\nالنص الثاني هنا.\n٢'],
    true,
  );
  assert.equal(p[0].text, 'المحاضرة الأولى');
  assert.equal(p[1].source.page, 2);
});
test('Local practice has four unique choices and exports citations', () => {
  const { study, md } = offline(water, 'medium', 4);
  assert.equal(study.summary.length, 6);
  assert.equal(study.glossary.length, 5);
  assert.equal(study.quiz.length, 4);
  study.quiz.forEach((q) => {
    assert.equal(new Set(q.choices.map(key)).size, 4);
    assert.ok(q.explanation.includes(q.choices[q.correct]));
  });
  assert.match(anki(study), /c0001/);
  assert.match(md, /c0002/);
});
test('Search returns evidence or abstains', () => {
  const parts = [
    ...passages('الرياضيات.md', ['نصف القطر هو المسافة بين مركز الدائرة وأي نقطة عليها.']),
    ...water,
  ];
  assert.equal(search('ما هو التبخر؟', parts).citations[0].file, 'الدورة.md');
  assert.equal(search('ما هو قطر الدائرة؟', parts).citations[0].file, 'الرياضيات.md');
  assert.deepEqual(search('الانصهار', parts).citations, []);
});
test('Short inputs yield no invented options', () => {
  const result = offline(passages('short.txt', ['الماء سائل.']), 'short', 5);
  assert.equal(result.study.quiz.length, 0);
  assert.ok(result.warnings.length);
  assert.throws(() => passages('empty.pdf', [''], true));
});

import { selectedPages } from '../src/mudhakir/web/study.js';
test('Arabic page ranges preserve physical page numbers', () => {
  assert.deepEqual(selectedPages('٢–٤، ۳, 9-', 10), [2, 3, 4, 9, 10]);
  assert.deepEqual(selectedPages('', 2), [1, 2]);
  assert.equal(selectedPages('4501-5000', 5000).length, 500);
  for (const spec of ['4-2', '0', '5001', '3,,5', '1-5000'])
    assert.throws(() => selectedPages(spec, 5000));
  assert.equal(passages('عربي.pdf', ['نص عربي'], true, [808])[0].source.page, 808);
});
test('Long outlines include the end, can cover all chunks and support focused reading', () => {
  const parts = passages(
    'عربي.pdf',
    Array.from({ length: 640 }, (_, i) => 'الطاقة في تجربة رقم ' + i + '.'),
    true,
  );
  const doc = offline(parts, 'medium', 8, { summaryOnly: true });
  assert.equal(doc.study.summary.length, 12);
  assert.equal(doc.study.summary.at(-1).source.page, 640);
  assert.equal(doc.study.flashcards.length, 0);
  assert.doesNotMatch(doc.md, /البطاقات/);
  assert.equal(offline(parts, 'medium', 4, { points: 0 }).study.summary.length, 640);
  assert.throws(() => offline(water, 'medium', 2, { focus: 'الفضاء' }));
  assert.equal(offline(water, 'medium', 2, { focus: 'التسرّب' }).study.summary[0].source.chunk, 'c0002');
});
