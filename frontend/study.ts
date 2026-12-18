export type Source = { chunk: string; heading: string; page: number | null };
export type Passage = { file: string; source: Source; text: string };
export type Card = { question: string; answer: string; source: Source };
export type Question = {
  question: string;
  choices: string[];
  correct: number;
  explanation: string;
  source: Source;
};
export type Study = {
  language: string;
  style: string;
  summary: { text: string; source: Source }[];
  glossary: { term: string; definition: string; source: Source }[];
  flashcards: Card[];
  quiz: Question[];
};
export type Bundle = { study: Study; md: string; warnings: string[]; passages: Passage[] };
export type Answer = { answer: string; generated: boolean; citations: Passage[] };

const error = (msg: string) => new Error(msg);
const clean = (s: string) =>
  s
    .replace(/[\u0000\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]/gu, '')
    .replace(/[\ufb50-\ufdff\ufe70-\ufefc]/gu, (c) => c.normalize('NFKC'))
    .normalize('NFC')
    .replace(/([ء-غف-ي])[-\u00ad][ \t]*\r?\n[ \t]*([ء-غف-ي])/gu, '$1$2');
export function key(s: string): string {
  return clean(s)
    .toLowerCase()
    .replace(/[\u0640\u064b-\u065f\u0670]/gu, '')
    .replace(/[أإآٱ]/g, 'ا')
    .replace(/[ىئ]/g, 'ي')
    .replace(/ة/g, 'ه')
    .replace(/ؤ/g, 'و')
    .replace(/[٠-٩۰-۹]/g, (c) => String(c.charCodeAt(0) % 16))
    .replace(/\s+/g, ' ')
    .trim();
}
const split = (s: string) =>
  s
    .split(/(?<=[.!؟?؛])\s+|\n+/u)
    .map((s) => s.trim())
    .filter(Boolean);
const label = (s: Source) => (s.page ? 'p.' + s.page + ' · ' : '') + s.chunk;

export function passages(name: string, pages: string[], pdf = false): Passage[] {
  const rows = pages.map((page) =>
    clean(page)
      .split(/\r?\n/)
      .map((x) => x.trim())
      .filter(Boolean),
  );
  const edge = (s: string) => key(s).replace(/\d+/g, '#');
  for (const pos of [0, -1]) {
    const counts = new Map<string, number>();
    for (const lines of rows) {
      if (lines.length < 3) continue;
      const k = edge(lines.at(pos)!);
      counts.set(k, (counts.get(k) ?? 0) + 1);
    }
    for (const lines of rows) {
      if (lines.length < 3) continue;
      const s = lines.at(pos)!;
      const n = counts.get(edge(s)) ?? 0;
      if (s.length < 100 && n >= 2 && 3 * n >= 2 * pages.length)
        lines[pos === 0 ? 0 : lines.length - 1] = '';
    }
  }
  const result: Passage[] = [];
  let heading = '';
  rows.forEach((lines, index) => {
    let body: string[] = [];
    const flush = () => {
      const words = body.join(' ').split(/\s+/).filter(Boolean);
      for (let i = 0; i < words.length; i += 415) {
        const chunk = 'c' + String(result.length + 1).padStart(4, '0');
        result.push({
          file: name,
          source: { chunk, heading, page: pdf ? index + 1 : null },
          text: words.slice(i, i + 450).join(' '),
        });
        if (i + 450 >= words.length) break;
      }
      body = [];
    };
    for (const line of lines) {
      if (!line) continue;
      if (
        /^#{1,6}\s|\s*#{1,6}$/.test(line) ||
        (line.length < 85 && (/^(الفصل|الوحدة|المبحث|الدرس)\s/.test(line) || line.endsWith(':')))
      ) {
        flush();
        heading = line.replace(/^#+|[:#]+$/g, '').trim();
      } else body.push(line);
    }
    flush();
  });
  if (!result.length)
    throw error(
      'لا يوجد نص قابل للقراءة. للصفحات المصورة استخدم OCR في نسخة Python. / No readable text.',
    );
  return result;
}

// PDF.js can emit each Arabic presentation glyph as a separate run, in
// left-to-right drawing order. Preserve the logical text inside every run.
type Glyph = { str: string; dir: string; transform: number[]; hasEOL: boolean };
export function pageText(items: Glyph[]): string {
  let runs: Glyph[] = [];
  const lines: string[] = [];
  function flush() {
    if (!runs.length) return;
    const vote = runs.reduce((n, r) => n + (r.dir === 'rtl' ? 1 : -1) * r.str.trim().length, 0);
    const order = vote > 0 ? -1 : 1;
    if (order * (runs.at(-1)!.transform[4] - runs[0].transform[4]) < 0) runs.reverse();
    lines.push(runs.map((r) => r.str).join(''));
    runs = [];
  }
  for (const item of items) {
    if (item.str) runs.push(item);
    if (item.hasEOL) flush();
  }
  flush();
  return lines.join('\n');
}

async function pdfPages(bytes: Uint8Array): Promise<string[]> {
  const modulePath = './pdf.mjs';
  const pdf: typeof import('pdfjs-dist') = await import(modulePath);
  pdf.GlobalWorkerOptions.workerSrc = new URL('./pdf.worker.mjs', import.meta.url).href;
  const task = pdf.getDocument({
    data: bytes,
    isEvalSupported: false,
    useWasm: false,
    disableFontFace: true,
  });
  try {
    const doc = await task.promise;
    if (doc.numPages > 500) throw error('يتجاوز الملف 500 صفحة / Too many pages');
    const pages: string[] = [];
    for (let i = 1; i <= doc.numPages; i++) {
      const page = await doc.getPage(i);
      const content = await page.getTextContent({ disableNormalization: true });
      pages.push(pageText(content.items.filter((item) => 'str' in item)));
      page.cleanup();
    }
    return pages;
  } finally {
    await task.destroy();
  }
}

async function docxText(bytes: Uint8Array): Promise<string> {
  const modulePath = './fflate.mjs';
  const zip: typeof import('fflate') = await import(modulePath);
  const file = 'word/document.xml';
  const extracted = zip.unzipSync(bytes, {
    filter: (f) => f.name === file && f.originalSize < 25 * 1024 ** 2,
  });
  if (!extracted[file]) throw error('تعذرت قراءة المستند / Invalid DOCX');
  const xml = new DOMParser().parseFromString(zip.strFromU8(extracted[file]), 'application/xml');
  const lines = Array.from(xml.getElementsByTagNameNS('*', 'p'), (p) => {
    const style = p.getElementsByTagNameNS('*', 'pStyle')[0]?.getAttribute('w:val');
    const text = Array.from(p.getElementsByTagNameNS('*', 't'), (n) => n.textContent).join('');
    return (style?.startsWith('Heading') ? '# ' : '') + text;
  });
  return lines.join('\n');
}
export async function readFile(file: File): Promise<Passage[]> {
  if (!file.size || file.size > 25 * 1024 ** 2)
    throw error('اختر ملفًا غير فارغ حتى 25 ميبيبايت / Check file size');
  const ext = file.name.split('.').pop()?.toLowerCase();
  const data = new Uint8Array(await file.arrayBuffer());
  switch (ext) {
    case 'pdf':
      return passages(file.name, await pdfPages(data), true);
    case 'docx':
      return passages(file.name, [await docxText(data)]);
    case 'md':
    case 'txt':
      return passages(file.name, new TextDecoder('utf-8', { fatal: true }).decode(data).split('\f'));
    default:
      throw error('صيغة غير مدعومة في النسخة الثابتة / Unsupported file type');
  }
}

export function offline(parts: Passage[], style: string, count: number): Bundle {
  const doc: Study = { language: 'ar', style, summary: [], glossary: [], flashcards: [], quiz: [] };
  const definitions: Card[] = [],
    gaps: Card[] = [];
  const seen = new Set<string>(),
    terms = new Set<string>();
  for (const part of parts) {
    const { source } = part;
    const points = split(part.text);
    const preferred = new Set<number>([0]);
    for (const [i, sentence] of points.entries()) {
      const k = key(sentence);
      if (!k || seen.has(k)) continue;
      seen.add(k);
      const match = sentence.match(/^(.{2,55}?)\s+(هو|هي|تعني|يعني|is|est)\s+(.+)$/u);
      if (match) {
        preferred.add(i);
        const [, term, link, definition] = match;
        if (terms.has(key(term))) continue;
        terms.add(key(term));
        doc.glossary.push({ term, definition, source });
        definitions.push({ question: '____ ' + link + ' ' + definition, answer: term, source });
      } else if (gaps.length < count * 3) {
        const words = sentence.match(/[\p{L}\p{M}]{4,}/gu) ?? [];
        for (const answer of [...new Set(words)].sort((a, b) => b.length - a.length).slice(0, 2)) {
          gaps.push({ question: sentence.replace(answer, '____'), answer, source });
        }
      }
    }
    const max = style === 'short' ? 1 : style === 'detailed' ? 6 : 3;
    for (const i of points.keys()) preferred.add(i);
    for (const i of [...preferred].slice(0, max).sort((a, b) => a - b)) {
      if (points[i]) doc.summary.push({ source, text: points[i] });
    }
  }
  const cards = [...definitions, ...gaps];
  doc.flashcards = cards.slice(0, count);
  const pool = [...new Map(cards.map((c) => [key(c.answer), c.answer])).values()];
  for (const card of cards) {
    if (doc.quiz.length >= count) break;
    const choices: string[] = [];
    for (const candidate of pool) {
      if (key(candidate) !== key(card.answer) && !key(card.question).includes(key(candidate)))
        choices.push(candidate);
      if (choices.length === 3) break;
    }
    if (choices.length !== 3) continue;
    const correct = (doc.quiz.length * 3 + 1) % 4;
    choices.splice(correct, 0, card.answer);
    doc.quiz.push({
      question: card.question,
      source: card.source,
      correct,
      choices,
      explanation: card.question.replace('____', card.answer),
    });
  }
  const warnings =
    doc.quiz.length < count || doc.flashcards.length < count
      ? ['المادة قصيرة، أعددنا ما يكفيه النص من تمارين مختلفة.']
      : [];
  return { study: doc, warnings, passages: parts, md: markdown(doc) };
}

function markdown(s: Study): string {
  const summary = s.summary
    .map((n) => n.text + ' [' + label(n.source) + ']')
    .join(s.style === 'short' ? ' ' : '\n\n');
  const result = [
    '# الملخص',
    summary,
    '# البطاقات',
    ...s.flashcards.map((c) => c.question + ' — ' + c.answer + ' [' + label(c.source) + ']'),
    '# الاختبار',
    ...s.quiz.map((q, i) =>
      [
        i + 1 + '. ' + q.question,
        ...q.choices.map((c, j) => '   ' + (j + 1) + '. ' + c),
        'الإجابة ' + (q.correct + 1) + ' — ' + q.explanation + ' [' + label(q.source) + ']',
      ].join('\n'),
    ),
    '# المصطلحات',
    ...s.glossary.map((t) => t.term + ' — ' + t.definition + ' [' + label(t.source) + ']'),
  ];
  return result.join('\n\n').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
}

export function anki(s: Study): string {
  const field = (v: string) => '"' + v.replaceAll('"', '""') + '"';
  return s.flashcards
    .map((c) => field(c.question) + ',' + field(c.answer + ' [' + label(c.source) + ']'))
    .join('\r\n');
}

const common = new Set(
  key(
    'ما ماذا لماذا كيف في هو هي التي الذي هل من إلى على عن عند بين هذا هذه أو اشرح عرف what is the of how does are le la les est de que',
  ).split(' '),
);
const tokens = (s: string) =>
  (key(s).match(/[\p{L}\p{N}]+/gu) ?? [])
    .filter((t) => t.length > 1 && !common.has(t))
    .map((t) => t.replace(/^و?ال(?=.{3})/, ''));
export function search(query: string, parts: Passage[]): Answer {
  const q = new Set(tokens(query));
  const score = (s: string) => {
    const words = tokens(s);
    const shared = [...new Set(words)].filter((t) => q.has(t)).length;
    return shared / Math.sqrt(words.length || 1);
  };
  const candidates = parts.flatMap((p) =>
    split(p.text).map((text) => ({ ref: { ...p, text }, weight: score(text) })),
  );
  const unique = new Set<string>();
  const citations: Passage[] = [];
  for (const { ref, weight } of candidates.sort((a, b) => b.weight - a.weight)) {
    if (!weight || citations.length === 3) break;
    if (!unique.has(key(ref.text))) citations.push(ref);
    unique.add(key(ref.text));
  }
  return {
    citations,
    answer: citations[0]?.text ?? 'لم أجد دليلًا كافيًا في المصادر.',
    generated: false,
  };
}
