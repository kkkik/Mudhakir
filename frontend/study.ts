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
export type Bundle = {
  total?: number;
  study: Study;
  md: string;
  warnings: string[];
  passages: Passage[];
};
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

export function passages(name: string, pages: string[], pdf = false, numbers?: number[]): Passage[] {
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
          source: { chunk, heading, page: pdf ? (numbers?.[index] ?? index + 1) : null },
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
  if (!result.length && !numbers)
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

export type ReadOptions = {
  pages?: string;
  progress?: (n: number, total: number) => void;
  signal?: AbortSignal;
};

export function selectedPages(spec: string, total: number): number[] {
  if (!spec.trim()) spec = '1-';
  const pages = new Set<number>();
  for (const token of spec.replaceAll('،', ',').split(',')) {
    const match = token
      .replace(/[٠-٩۰-۹]/g, (c) => String(c.charCodeAt(0) % 16))
      .trim()
      .match(/^(\d{1,8})(?:\s*[-–]\s*(\d{0,8}))?$/);
    const first = Number(match?.[1]);
    const last = match?.[2] === undefined ? first : Number(match[2] || total);
    if (!match || first < 1 || last < first || last > total)
      throw error('تحقق من نطاق الصفحات بين 1 و' + total + ' / Invalid page range');
    for (let n = first; n <= last; n++) {
      pages.add(n);
      if (pages.size > 3000) throw error('اختر حتى 3000 صفحة في كل مرة / Select up to 3000 pages');
    }
  }
  return [...pages].sort((a, b) => a - b);
}

async function pdfPages(file: File, options: ReadOptions): Promise<Passage[]> {
  const modulePath = './pdf.mjs';
  const pdf: typeof import('pdfjs-dist') = await import(modulePath);
  pdf.GlobalWorkerOptions.workerSrc = new URL('./pdf.worker.mjs', import.meta.url).href;
  const block = 256 * 1024;
  const bytes = async (a: number, b: number) => new Uint8Array(await file.slice(a, b).arrayBuffer());
  const range = new pdf.PDFDataRangeTransport(file.size, await bytes(0, block));
  const { signal } = options;
  signal?.throwIfAborted();
  let stopped = false;
  range.abort = () => {
    stopped = true;
  };
  range.requestDataRange = (a, b) => {
    void bytes(a, b)
      .then((data) => {
        if (!stopped) range.onDataRange(a, data);
      })
      .catch(() => void task.destroy());
  };
  const task = pdf.getDocument({
    range,
    rangeChunkSize: block,
    disableAutoFetch: true,
    disableStream: true,
    isEvalSupported: false,
    useWasm: false,
    disableFontFace: true,
  });
  const abort = () => {
    void task.destroy();
  };
  signal?.addEventListener('abort', abort, { once: true });
  try {
    const doc = await task.promise;
    const indices = selectedPages(options.pages ?? '', doc.numPages);
    const parts: Passage[] = [];
    let lines: string[] = [],
      numbers: number[] = [],
      chars = 0;
    const flush = () => {
      if (!numbers.length) return;
      const rows = passages(file.name, lines, true, numbers);
      for (const p of rows) {
        p.source.chunk = 'c' + String(parts.length + 1).padStart(4, '0');
        parts.push(p);
      }
      lines = [];
      numbers = [];
    };
    for (const [i, number] of indices.entries()) {
      signal?.throwIfAborted();
      if (numbers.length && (numbers.length === 32 || numbers.at(-1)! + 1 !== number)) flush();
      const page = await doc.getPage(number);
      try {
        const content = await page.getTextContent({ disableNormalization: true });
        const text = pageText(content.items.filter((item) => 'str' in item));
        chars += text.length;
        if (chars > 12000000) throw error('النص طويل، حدّد نطاقًا أصغر / Select fewer pages');
        lines.push(text);
        numbers.push(number);
      } finally {
        page.cleanup();
      }
      options.progress?.(i + 1, indices.length);
    }
    flush();
    if (!parts.length)
      throw error('لا يوجد نص. استخدم OCR في نسخة Python للصفحات المصوّرة. / No readable PDF text');
    return parts;
  } finally {
    signal?.removeEventListener('abort', abort);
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
export async function readFile(file: File, options: ReadOptions = {}): Promise<Passage[]> {
  const ext = file.name.split('.').pop()?.toLowerCase();
  const limit = ext === 'pdf' ? 200 : 25;
  if (!file.size || file.size > limit * 1024 ** 2)
    throw error('اختر ملفًا غير فارغ حتى ' + limit + ' ميبيبايت / File too large or empty');
  if (ext === 'pdf') return pdfPages(file, options);
  const data = new Uint8Array(await file.arrayBuffer());
  switch (ext) {
    case 'docx':
      return passages(file.name, [await docxText(data)]);
    case 'md':
    case 'txt':
      return passages(file.name, new TextDecoder('utf-8', { fatal: true }).decode(data).split('\f'));
    default:
      throw error('صيغة غير مدعومة في النسخة الثابتة / Unsupported file type');
  }
}

export type StudyOptions = { focus?: string; points?: number; summaryOnly?: boolean };
export function offline(
  parts: Passage[],
  style: string,
  count: number,
  opts: StudyOptions = {},
): Bundle {
  const total = parts.length;
  if (opts.focus?.trim()) {
    const terms = key(opts.focus).match(/[\p{L}\p{N}]+/gu) ?? [];
    parts = parts.filter((p) => {
      const s = key(p.source.heading + ' ' + p.text);
      return terms.some((t) => s.includes(t));
    });
    if (!parts.length) throw error('لم نجد موضوع التركيز / No matching passages');
  }
  const budget = opts.points ?? (style === 'short' ? 4 : style === 'detailed' ? 60 : 12);
  const subset = new Set<number>();
  if (budget && parts.length > budget) {
    for (let i = 0; i < budget; i++) {
      let at =
        i === 0 ? 0 : i === budget - 1 ? parts.length - 1 : Math.floor((i * parts.length) / budget);
      if (i > 0 && i < budget - 1) {
        const end = Math.floor(((i + 1) * parts.length) / budget);
        for (let candidate = at; candidate < end; candidate++)
          if (/ (هو|هي|تعني|يعني|is|est) /.test(parts[candidate].text)) {
            at = candidate;
            break;
          }
      }
      subset.add(at);
    }
  }
  const cap = style === 'short' ? 1 : style === 'detailed' ? 6 : 3;
  const max = budget ? Math.min(cap, Math.max(1, Math.floor(budget / parts.length))) : cap;
  const summaries = new Set<string>();
  const doc: Study = { language: 'ar', style, summary: [], glossary: [], flashcards: [], quiz: [] };
  const definitions: Card[] = [],
    gaps: Card[] = [];
  const seen = new Set<string>(),
    terms = new Set<string>();
  for (const [pos, part] of parts.entries()) {
    const include = !subset.size || subset.has(pos);
    if (!include && opts.summaryOnly) continue;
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
        if (opts.summaryOnly) continue;
        const [, term, link, definition] = match;
        if (terms.has(key(term))) continue;
        terms.add(key(term));
        doc.glossary.push({ term, definition, source });
        definitions.push({ question: '____ ' + link + ' ' + definition, answer: term, source });
      } else if (!opts.summaryOnly && gaps.length < count * 3) {
        const words = sentence.match(/[\p{L}\p{M}]{4,}/gu) ?? [];
        for (const answer of [...new Set(words)].sort((a, b) => b.length - a.length).slice(0, 2)) {
          gaps.push({ question: sentence.replace(answer, '____'), answer, source });
        }
      }
    }
    if (!include) continue;
    for (const i of points.keys()) preferred.add(i);
    const picks = [...preferred]
      .filter((i) => points[i] && !summaries.has(key(points[i])))
      .slice(0, max);
    for (const i of picks.sort((a, b) => a - b)) {
      const id = key(points[i]);
      if (summaries.has(id)) continue;
      summaries.add(id);
      doc.summary.push({ source, text: points[i] });
    }
  }
  const cards = [...definitions, ...gaps];
  if (cards.length > count && parts.length > count) {
    const use = new Set(
      Array.from({ length: count }, (_, i) =>
        Math.round((i * (cards.length - 1)) / Math.max(1, count - 1)),
      ),
    );
    const first = cards.filter((_, i) => use.has(i)),
      rest = cards.filter((_, i) => !use.has(i));
    cards.length = 0;
    for (const c of first) cards.push(c);
    for (const c of rest) cards.push(c);
  }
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
    !opts.summaryOnly && (doc.quiz.length < count || doc.flashcards.length < count)
      ? ['المادة قصيرة، أعددنا ما يكفيه النص من تمارين مختلفة.']
      : [];
  if (subset.size)
    warnings.unshift(
      'ملخّص انتقائي من ' +
        subset.size +
        ' من أصل ' +
        parts.length +
        ' مقطعًا. اختر «كل المقاطع» لتوسيع التغطية.',
    );
  return { total, study: doc, warnings, passages: parts, md: markdown(doc) };
}

function markdown(s: Study): string {
  const summary = s.summary
    .map((n) => n.text + ' [' + label(n.source) + ']')
    .join(s.style === 'short' ? ' ' : '\n\n');
  const result = [
    '# الملخص',
    summary,
    ...(s.flashcards.length ? ['# البطاقات'] : []),
    ...s.flashcards.map((c) => c.question + ' — ' + c.answer + ' [' + label(c.source) + ']'),
    ...(s.quiz.length ? ['# الاختبار'] : []),
    ...s.quiz.map((q, i) =>
      [
        i + 1 + '. ' + q.question,
        ...q.choices.map((c, j) => '   ' + (j + 1) + '. ' + c),
        'الإجابة ' + (q.correct + 1) + ' — ' + q.explanation + ' [' + label(q.source) + ']',
      ].join('\n'),
    ),
    ...(s.glossary.length ? ['# المصطلحات'] : []),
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
