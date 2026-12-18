import { anki, key, offline, readFile, search } from './study.js';
const $ = (id) => document.getElementById(id);
const buttons = (attribute) => Array.from(document.querySelectorAll('button[data-' + attribute + ']'));
const local = document.documentElement.dataset.mode === 'local';
const text = $('text'), query = $('query');
const count = $('count'), fileInput = $('file');
const root = $('content'), dialog = $('sourceDialog');
const runButton = $('run');
const field = (id) => $(id);
const select = (id) => $(id);
const setup = $('setup');
const method = () => (local ? select('provider').value : 'offline');
const cloud = () => method() === 'groq';
const ready = local && document.documentElement.dataset.groq === 'ready';
const summaryOnly = () => !asking && field('only').checked;
let pending;
function controls() {
    const hasPDF = files.some((f) => /\.pdf$/i.test(f.name));
    $('pageSettings').hidden = !(files.length === 1 && hasPDF);
    $('ocrLabel').hidden = !hasPDF;
    $('reading').hidden = asking;
    $('quantity').hidden = summaryOnly();
    $('tabs').hidden = asking || summaryOnly();
    $('difficultyBox').hidden = asking || method() === 'offline' || summaryOnly();
    $('cloud').hidden = !cloud();
    $('cloudOn').hidden = !ready;
    $('cloudOff').hidden = ready;
    $('privacy').textContent = cloud() ? 'Groq · سحابي' : 'معالجة محلية';
    $('privacy').parentElement?.classList.toggle('remote', cloud());
    $('footnote').textContent = cloud()
        ? 'تُرسل المقاطع المختارة إلى Groq عند الموافقة. لا يُرسل ملفك الأصلي.'
        : local
            ? 'تُعالج الملفات في الخادم المحلي على جهازك وتُحذف نسخها المؤقتة.'
            : 'تُعالج الملفات داخل المتصفح دون رفعها إلى خادم.';
    const scope = select('scope').value;
    const limit = Number(scope || { short: 4, medium: 12, detailed: 60 }[style]);
    $('scopeNote').textContent = limit
        ? 'حتى ' + limit + ' نقطة. تُختار مقاطع موزّعة على الكتاب إن تجاوز عددها الحدّ.'
        : 'تُعالَج جميع المقاطع بالتسلسل. قد تستغرق الكتب الكبيرة وقتًا أطول.';
    const calls = limit + (summaryOnly() ? 0 : 2 * Number(count.value));
    $('cloudMessage').textContent =
        (asking
            ? 'سيُرسل سؤالك وأقرب ثلاثة مقاطع إلى Groq.'
            : limit
                ? 'ستُرسل المقاطع المختارة إلى Groq في ما يصل إلى ' + calls + ' طلبًا قبل إعادة المحاولات.'
                : 'ستُرسل كل المقاطع المطابقة إلى Groq. قد يُنشئ الكتاب مئات الطلبات.') +
            ' قد تُحتسب تكلفة. تجنّب المواد الحساسة.';
}
function idleText() {
    return asking ? 'البحث عن الإجابة' : summaryOnly() ? 'إعداد الملخّص' : 'إعداد المراجعة';
}
let asking = false, sample = true, style = 'medium', tab = 'summary', revision = 0;
let files = [], results, answer, sources = [];
let slide = 0, flipped = false, step = 0, chosen = [];
const saved = new Map();
const learned = new Set();
let retry;
let savedOnly = false;
let visibleRows = 40;
const byChunk = new Map();
function clearFilter() {
    savedOnly = false;
    field('filter').value = '';
    visibleRows = 40;
}
function refreshSaved() {
    $('saveNotes').hidden = !saved.size;
    $('savedCount').textContent = 'المحفوظة' + (saved.size ? ' (' + saved.size + ')' : '');
    $('saved').setAttribute('aria-pressed', String(savedOnly));
    $('saved').disabled = !saved.size;
}
let demo = '', toastTimer = 0;
function el(name, value, cls) {
    const element = document.createElement(name);
    if (value !== undefined)
        element.textContent = value;
    if (cls)
        element.className = cls;
    return element;
}
function button(label, action, cls) {
    const b = el('button', label, cls);
    b.onclick = action;
    return b;
}
function toast(message) {
    $('toast').hidden = false;
    $('toast').textContent = message;
    clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => ($('toast').hidden = true), 2800);
}
function showError(err) {
    $('error').hidden = false;
    $('error').textContent =
        err instanceof Error && /[ء-ي]/.test(err.message)
            ? err.message
            : 'تعذّرت القراءة. راجع الصيغة وحجم الملف. / Cannot read input.';
}
function setStyle(value) {
    style = value;
    for (const b of buttons('style'))
        b.setAttribute('aria-pressed', String(b.dataset.style === style));
}
function reset() {
    pending?.abort();
    pending = undefined;
    $('loading').hidden = true;
    field('consent').checked = false;
    controls();
    revision++;
    results = answer = undefined;
    sources = [];
    byChunk.clear();
    saved.clear();
    learned.clear();
    retry = undefined;
    clearFilter();
    refreshSaved();
    $('filterBox').hidden = true;
    runButton.disabled = false;
    $('action').textContent = idleText();
    $('error').hidden = $('notes').hidden = $('exports').hidden = true;
    $('mode').textContent = asking ? 'مراجع متعددة' : 'مادة جديدة';
    $('lesson').textContent = asking ? 'اسأل مصادرك' : 'مراجعة جديدة';
    $('stats').textContent = '';
    $('heading').textContent = asking ? 'الإجابة' : 'نتائج الدراسة';
    root.replaceChildren(el('p', asking ? 'أضف المصادر واكتب سؤالك.' : 'أعدّ المراجعة لعرض النتائج هنا.', 'empty'));
    closeMenu();
}
function fileList() {
    field('pages').value = '';
    controls();
    const box = $('files');
    box.replaceChildren();
    files.forEach((f, i) => {
        const line = el('div', undefined, 'fileTag');
        const remove = button('×', () => {
            files.splice(i, 1);
            reset();
            fileList();
        });
        remove.setAttribute('aria-label', 'إزالة ' + f.name);
        line.append(el('bdi', f.name), remove);
        box.append(line);
    });
    $('paste').hidden = files.length > 0;
    fileInput.multiple = asking;
    $('dropLabel').textContent = asking ? 'اختر حتى 8 ملفات أو اسحبها هنا' : 'اسحب ملفك هنا أو اختر ملفًا';
}
function addFiles(newFiles) {
    if (!newFiles.length)
        return;
    const all = asking ? [...files, ...newFiles] : newFiles;
    if (all.length > (asking ? 8 : 1))
        return showError(new Error('تجاوزت عدد الملفات المسموح / Too many files'));
    if (new Set(all.map((f) => f.name)).size !== all.length)
        return showError(new Error('استخدم أسماء ملفات مختلفة / Duplicate filename'));
    if (!local && all.some((f) => f.size > (/\.pdf$/i.test(f.name) ? 200 : 25) * 1024 ** 2))
        return showError(new Error('الحد 200 ميبيبايت لملف PDF و25 لبقية الصيغ / File too large'));
    files = all;
    sample = false;
    reset();
    fileList();
}
function switchMode(value) {
    if (asking === value)
        return;
    if (!value && files.length > 1 && !confirm('سيُستخدم الملف الأول وحده للمراجعة. هل تريد المتابعة؟'))
        return;
    asking = value;
    files = files.slice(0, 1);
    $('review').setAttribute('aria-pressed', String(!asking));
    $('ask').setAttribute('aria-pressed', String(asking));
    $('title').textContent = asking ? 'اسأل مصادرك' : 'مساحة المراجعة';
    $('subtitle').textContent = asking
        ? 'ابحث في عدة ملفات واقرأ الإجابة مع النص الذي يدعمها.'
        : 'حوّل موادّك الدراسية إلى ملخّص وبطاقات واختبار قصير.';
    $('entryTitle').textContent = asking ? 'مصادر الإجابة' : 'المادة الدراسية';
    $('options').hidden = $('tabs').hidden = asking;
    $('queryBox').hidden = !asking;
    reset();
    fileList();
    if (sample && asking)
        query.value = 'ما هو التبخر؟';
    if (!asking && sample)
        void run(true);
}
function refLabel(s) {
    return (s.page ? 'ص ' + s.page + ' · ' : '') + 'المقطع ' + Number(s.chunk.slice(1));
}
function reference(s, file) {
    const passage = file
        ? sources.find((x) => x.source.chunk === s.chunk && x.file === file)
        : byChunk.get(s.chunk);
    const ref = button(refLabel(s), () => {
        if (!passage)
            return;
        $('origin').textContent = [passage.file, s.heading, refLabel(s)].filter(Boolean).join(' · ');
        $('quote').textContent = passage.text;
        dialog.showModal();
    }, 'ref');
    ref.title = 'عرض النص الأصلي';
    return ref;
}
function nav(index, length, change) {
    const line = el('div', undefined, 'cardNav');
    const prev = button('السابق', () => change(index - 1)), next = button('التالي', () => change(index + 1));
    prev.disabled = index === 0;
    next.disabled = index === length - 1;
    line.append(prev, el('span', String(index + 1) + ' من ' + length), next);
    root.append(line);
}
function drawCards(data) {
    const list = data.study.flashcards, card = list[slide];
    if (!card)
        return;
    const face = button('', () => {
        flipped = !flipped;
        draw();
        root.querySelector('button')?.focus();
    }, flipped ? 'cardFace flipped' : 'cardFace');
    face.append(el('small', flipped ? 'الإجابة' : 'السؤال'), el('span', flipped ? card.answer : card.question), el('small', 'اضغط لقلب البطاقة'));
    const grade = button(learned.has(slide) ? '✓ أتقنتها' : 'وضع علامة إتقان', () => {
        if (learned.has(slide))
            learned.delete(slide);
        else
            learned.add(slide);
        draw();
    }, 'master');
    grade.setAttribute('aria-pressed', String(learned.has(slide)));
    const status = el('div', undefined, 'line cardStatus');
    status.append(grade, el('small', 'أتقنت ' + learned.size + ' من ' + list.length));
    if (learned.size > 0 && learned.size < list.length)
        status.append(button('غير المتقنة', () => {
            for (let offset = 1; offset <= list.length; offset++) {
                const next = (slide + offset) % list.length;
                if (!learned.has(next)) {
                    slide = next;
                    flipped = false;
                    draw();
                    return;
                }
            }
        }, 'link'));
    root.append(face, reference(card.source), status);
    nav(slide, list.length, (n) => {
        slide = n;
        flipped = false;
        draw();
    });
}
function drawQuiz(data) {
    const list = retry ?? data.study.quiz, item = list[step];
    if (!item)
        return;
    if (retry)
        root.append(el('small', 'جولة تصحيح الأخطاء', 'muted'));
    const result = chosen.filter((n, i) => list[i]?.correct === n).length;
    const done = chosen.length === list.length;
    const progress = el('progress');
    progress.max = list.length;
    progress.value = chosen.length;
    progress.setAttribute('aria-label', 'تقدّم الاختبار');
    root.append(progress, el('p', done
        ? 'النتيجة النهائية  ' + result + ' من ' + list.length
        : 'أجبت عن ' + chosen.length + ' من ' + list.length, 'muted'));
    root.append(el('h4', item.question, 'question'));
    const picked = chosen[step];
    item.choices.forEach((choice, i) => {
        const b = button(choice, () => {
            chosen[step] = i;
            draw();
        }, 'option');
        if (picked !== undefined) {
            b.disabled = true;
            if (i === item.correct)
                b.classList.add('correct');
            else if (i === picked)
                b.classList.add('wrong');
        }
        root.append(b);
    });
    if (picked !== undefined) {
        root.append(el('p', (picked === item.correct ? 'صحيح. ' : 'الصحيح هو «' + item.choices[item.correct] + '». ') +
            item.explanation, 'answer'), reference(item.source));
    }
    nav(step, Math.min(list.length, chosen.length + 1), (n) => {
        step = n;
        draw();
    });
    if (done)
        root.append(button('إعادة الاختبار', () => {
            retry = undefined;
            chosen = [];
            step = 0;
            draw();
        }, 'secondary'));
    if (done && result < list.length) {
        root.append(button('تدرّب على الأخطاء (' + (list.length - result) + ')', () => {
            retry = list.filter((item, i) => item.correct !== chosen[i]);
            chosen = [];
            step = 0;
            draw();
        }, 'retry'));
    }
}
function draw() {
    root.replaceChildren();
    $('filterBox').hidden = true;
    if (answer) {
        $('heading').textContent = answer.generated
            ? cloud()
                ? 'إجابة Groq'
                : 'إجابة النموذج المحلي'
            : 'مقتطفات من المصادر';
        if (answer.generated || !answer.citations.length)
            root.append(el('p', answer.answer, 'answer'));
        answer.citations.forEach((hit, i) => {
            const article = el('article'), body = el('div');
            body.append(el('b', hit.file), el('p', hit.text), reference(hit.source, hit.file));
            article.append(el('span', String(i + 1), 'index'), body);
            root.append(article);
        });
        return;
    }
    if (!results)
        return;
    const doc = results.study;
    const headings = {
        summary: 'النقاط الرئيسية',
        flashcards: 'بطاقات المراجعة',
        quiz: 'اختبر معلوماتك',
        glossary: 'قائمة المصطلحات',
    };
    $('heading').textContent = tab === 'summary' && style === 'short' ? 'الملخّص القصير' : headings[tab];
    buttons('kind').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.kind === tab)));
    if (tab === 'flashcards')
        drawCards(results);
    else if (tab === 'quiz')
        drawQuiz(results);
    else {
        let heading = '';
        const list = tab === 'summary' ? doc.summary : doc.glossary;
        $('filterBox').hidden = !list.length;
        const term = key(field('filter').value);
        refreshSaved();
        let matches = 0;
        list.forEach((item, i) => {
            const id = tab + ':' + i;
            const value = 'definition' in item ? item.term + ' — ' + item.definition : item.text;
            if (savedOnly && !saved.has(id))
                return;
            if (term && !key([value, item.source.heading, refLabel(item.source)].join(' ')).includes(term))
                return;
            matches++;
            if (matches > visibleRows)
                return;
            if (tab === 'summary' && style === 'detailed' && heading !== item.source.heading) {
                heading = item.source.heading;
                if (heading)
                    root.append(el('h4', heading));
            }
            const article = el('article'), body = el('div');
            if ('definition' in item)
                body.append(el('b', item.term), el('p', item.definition));
            else
                body.append(el('p', item.text));
            body.append(reference(item.source));
            const pin = button('', () => {
                if (saved.has(id))
                    saved.delete(id);
                else
                    saved.set(id, value + ' [' + refLabel(item.source) + ']');
                if (!saved.size)
                    savedOnly = false;
                if (savedOnly || !saved.size)
                    draw();
                else {
                    refreshSaved();
                    pin.setAttribute('aria-pressed', String(saved.has(id)));
                }
            }, 'pin');
            pin.innerHTML = '<svg aria-hidden="true"><use href="#bookmark"/></svg>';
            pin.setAttribute('aria-label', 'حفظ النقطة ' + (i + 1));
            pin.title = 'حفظ في هذه الجلسة';
            pin.setAttribute('aria-pressed', String(saved.has(id)));
            article.append(el('span', String(i + 1), 'index'), body, pin);
            root.append(article);
        });
        if (matches > visibleRows)
            root.append(button('عرض المزيد · المتبقي ' + (matches - visibleRows), () => {
                visibleRows += 40;
                draw();
            }, 'secondary more'));
        if (!matches && (term || savedOnly))
            root.append(el('p', savedOnly ? 'لا توجد نقاط محفوظة مطابقة في هذا القسم.' : 'لم نجد نتيجة مطابقة.', 'empty'));
    }
    if (!root.children.length)
        root.append(el('p', 'لا تتوفر مادة كافية لهذا القسم. جرّب نصًا أطول يحتوي تعريفات واضحة.', 'empty'));
}
async function post(path, body) {
    if (!local)
        throw new Error('المعالجة المحلية فقط / Local requests only');
    const response = await fetch(path, {
        method: 'POST',
        signal: pending?.signal,
        body,
        headers: { 'X-Mudhakir': 'study' },
    });
    if (!response.ok)
        throw new Error(await response.text());
    return response.json();
}
function amount(n, one, two, few) {
    if (n === 1)
        return one + (one.endsWith('ة') ? ' واحدة' : ' واحد');
    if (n === 2)
        return two;
    return n + ' ' + (n >= 3 && n <= 10 ? few : one);
}
async function run(automatic = false) {
    const send = cloud();
    if (send && (!ready || !field('consent').checked || automatic))
        return showError(new Error('اضبط المفتاح وأكّد موافقتك أولاً / Groq consent and key required'));
    if (send && /^gsk_/i.test(field('groqModel').value.trim())) {
        field('groqModel').value = '';
        field('consent').checked = false;
        return showError(new Error('اكتب معرّف النموذج فقط، المفتاح في بيئة الخادم / Model ID only'));
    }
    const remote = send
        ? { groq: '1', consent: '1', groq_model: field('groqModel').value.trim() }
        : { groq: '0', consent: '0', groq_model: '' };
    reset();
    const ticket = revision;
    const input = files.length
        ? files
        : [new File([text.value.trim()], sample ? 'دورة الماء.md' : 'ملاحظاتي.md', { type: 'text/plain' })];
    const askText = query.value.trim();
    if (!input[0].size ||
        (!asking && !summaryOnly() && (!count.value || !count.checkValidity())) ||
        (asking && !askText)) {
        return showError(new Error('أضف المادة وتحقق من الحقول المطلوبة / Check input'));
    }
    const pages = $('pageSettings').hidden ? '' : field('pages').value.trim();
    const focus = asking ? '' : field('focus').value.trim();
    const scope = select('scope').value;
    const reading = new AbortController();
    pending = reading;
    const meter = $('progress');
    meter.removeAttribute('value');
    $('loading').hidden = false;
    $('status').textContent = send ? 'جارٍ تجهيز المقاطع لـ Groq…' : 'جارٍ قراءة المادة…';
    $('cancel').hidden = false;
    runButton.disabled = true;
    $('action').textContent = 'جارٍ التحضير…';
    try {
        const parts = [];
        let bundle, result;
        for (const item of input) {
            if (local) {
                const params = new URLSearchParams({
                    ext: item.name.split('.').pop().toLowerCase(),
                    style,
                    count: summaryOnly() || asking ? '1' : count.value,
                    read: asking ? '1' : '0',
                    model: method() === 'local' ? '1' : '0',
                    pages,
                    focus,
                    points: scope,
                    summary: summaryOnly() ? '1' : '0',
                    difficulty: select('difficulty').value,
                    ...(!asking ? remote : {}),
                    ocr: $('ocr').checked ? '1' : '0',
                });
                const data = await post('./study?' + params, item);
                for (const passage of data.passages)
                    passage.file = item.name;
                for (const p of data.passages)
                    parts.push(p);
                if (!asking)
                    bundle = data;
            }
            else {
                const loaded = await readFile(item, {
                    pages,
                    signal: reading.signal,
                    progress: (n, total) => {
                        if (ticket !== revision)
                            return;
                        meter.max = total;
                        meter.value = n;
                        $('status').textContent = 'قراءة الصفحات ' + n + ' من ' + total;
                    },
                });
                for (const p of loaded)
                    parts.push(p);
            }
            if (ticket !== revision)
                return;
        }
        if (asking) {
            result = local
                ? await post('./ask?' + new URLSearchParams(remote), JSON.stringify({ question: askText, passages: parts, generate: method() !== 'offline' }))
                : search(askText, parts);
        }
        else if (!local)
            bundle = offline(parts, style, Number(count.value), {
                summaryOnly: summaryOnly(),
                focus,
                points: scope === '' ? undefined : Number(scope),
            });
        if (ticket !== revision)
            return;
        sources = parts;
        if (!asking)
            for (const p of parts)
                byChunk.set(p.source.chunk, p);
        results = bundle;
        answer = result;
        tab = 'summary';
        slide = step = 0;
        flipped = false;
        chosen = [];
        $('mode').textContent = sample ? 'مثال تفاعلي' : asking ? 'سؤال المراجع' : 'مادة دراسية';
        $('lesson').textContent = asking
            ? askText
            : parts[0].source.heading || input[0].name.replace(/\.[^.]+$/, '');
        $('lesson').title = $('lesson').textContent ?? '';
        const total = amount(bundle?.total ?? parts.length, 'مقطع', 'مقطعان', 'مقاطع');
        $('stats').textContent = (bundle
            ? summaryOnly()
                ? [total, amount(bundle.study.summary.length, 'نقطة', 'نقطتان', 'نقاط')]
                : [
                    total,
                    amount(bundle.study.flashcards.length, 'بطاقة', 'بطاقتان', 'بطاقات'),
                    amount(bundle.study.quiz.length, 'سؤال', 'سؤالان', 'أسئلة'),
                ]
            : [amount(input.length, 'ملف', 'ملفان', 'ملفات'), total]).join('  ·  ');
        $('exports').hidden = false;
        buttons('save').find((b) => b.dataset.save === 'csv').hidden = !bundle?.study.flashcards.length;
        $('notes').textContent = bundle?.warnings.join(' · ') ?? '';
        $('notes').hidden = !$('notes').textContent;
        draw();
        if (!automatic && innerWidth <= 850)
            document.querySelector('.output')?.scrollIntoView({ block: 'start' });
    }
    catch (err) {
        if (ticket === revision)
            showError(err);
    }
    finally {
        if (ticket === revision) {
            pending = undefined;
            $('loading').hidden = true;
            runButton.disabled = false;
            $('action').textContent = idleText();
        }
    }
}
function closeMenu() {
    $('menu').hidden = true;
    $('download').setAttribute('aria-expanded', 'false');
}
function report() {
    if (results)
        return results.md;
    if (!answer)
        return '';
    return [
        '# ' + query.value,
        answer.answer,
        ...answer.citations.map((c) => c.file + ' · ' + refLabel(c.source) + '\n' + c.text),
    ].join('\n\n');
}
function save(format) {
    closeMenu();
    if (format === 'print') {
        window.print();
        return;
    }
    const value = format === 'saved'
        ? ['# ' + $('lesson').textContent, ...saved.values()]
            .join('\n\n')
            .replaceAll('<', '&lt;')
            .replaceAll('>', '&gt;')
        : format === 'csv' && results
            ? anki(results.study)
            : format === 'json'
                ? JSON.stringify(results?.study ?? answer, null, 2)
                : report();
    const a = el('a');
    a.download = format === 'saved' ? 'mudhakir-notes.md' : 'mudhakir.' + format;
    a.href = URL.createObjectURL(new Blob([value], { type: 'application/octet-stream' }));
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}
function restore() {
    if (!demo)
        return;
    if ((!sample || files.length) && !confirm('هل تريد استبدال المادة الحالية بالمثال؟'))
        return;
    files = [];
    text.value = demo;
    sample = true;
    query.value = 'ما هو التبخر؟';
    fileList();
    count.value = '4';
    select('provider').value = 'offline';
    field('only').checked = false;
    field('focus').value = '';
    select('scope').value = '';
    select('difficulty').value = 'medium';
    $('ocr').checked = false;
    setStyle('medium');
    void run(true);
}
$('filter').oninput = () => {
    visibleRows = 40;
    draw();
};
$('saved').onclick = () => {
    savedOnly = !savedOnly;
    visibleRows = 40;
    draw();
};
window.addEventListener('beforeprint', () => {
    if (results) {
        visibleRows = Infinity;
        draw();
    }
});
window.addEventListener('afterprint', () => {
    if (results) {
        visibleRows = 40;
        draw();
    }
});
$('run').onclick = () => void run();
$('open').onclick = () => fileInput.click();
fileInput.onchange = () => {
    addFiles(Array.from(fileInput.files ?? []));
    fileInput.value = '';
};
$('drop').ondragover = (e) => {
    e.preventDefault();
    $('drop').classList.add('over');
};
$('drop').ondragleave = () => $('drop').classList.remove('over');
$('drop').ondrop = (e) => {
    e.preventDefault();
    $('drop').classList.remove('over');
    addFiles(Array.from(e.dataTransfer?.files ?? []));
};
$('clear').onclick = () => {
    text.value = '';
    sample = false;
    reset();
    text.focus();
};
text.oninput = () => {
    sample = false;
    reset();
};
query.oninput = reset;
query.onkeydown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        void run();
    }
};
$('review').onclick = () => switchMode(false);
$('ask').onclick = () => switchMode(true);
$('theme').onclick = () => {
    const dark = document.documentElement.classList.toggle('dark');
    $('theme')
        .querySelector('use')
        .setAttribute('href', dark ? '#sun' : '#moon');
    $('theme').setAttribute('aria-pressed', String(dark));
};
$('example').onclick = restore;
$('minus').onclick = () => {
    count.stepDown();
    reset();
};
$('plus').onclick = () => {
    count.stepUp();
    reset();
};
for (const id of [
    'ocr',
    'provider',
    'count',
    'focus',
    'pages',
    'only',
    'scope',
    'difficulty',
    'groqModel',
])
    $(id).oninput = reset;
$('cancel').onclick = () => {
    reset();
    toast(local ? 'أُلغي الطلب. قد يكتمل طلب النموذج الجاري.' : 'أُلغيت القراءة');
};
$('how').onclick = $('groqHelp').onclick = () => setup.showModal();
$('closeSetup').onclick = () => setup.close();
field('consent').onchange = () => {
    $('error').hidden = true;
};
$('groqHelp').hidden = local;
for (const b of buttons('style'))
    b.onclick = () => {
        setStyle(b.dataset.style);
        reset();
    };
for (const b of buttons('kind'))
    b.onclick = () => {
        if (results) {
            clearFilter();
            tab = b.dataset.kind;
            draw();
        }
    };
$('download').onclick = () => {
    $('menu').hidden = !$('menu').hidden;
    $('download').setAttribute('aria-expanded', String(!$('menu').hidden));
};
for (const b of buttons('save'))
    b.onclick = () => save(b.dataset.save);
$('copyBtn').onclick = async () => {
    try {
        await navigator.clipboard.writeText(report());
        toast('تم نسخ المراجعة');
    }
    catch {
        toast('تعذّر النسخ، استخدم التصدير / Copy unavailable');
    }
};
document.addEventListener('click', (e) => {
    if (!$('exports').contains(e.target))
        closeMenu();
});
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape')
        closeMenu();
});
$('close').onclick = () => dialog.close();
if (local) {
    $('localControls').hidden = false;
    fileInput.accept += ',.mp3,.wav,.ogg,.webm,.flac,.m4a';
    $('types').textContent += ' · صوت';
    $('footnote').textContent = 'تُعالج الملفات في الخادم المحلي على جهازك وتُحذف نسخها المؤقتة.';
}
fileList();
reset();
const first = revision;
fetch('./example.md')
    .then((r) => {
    if (!r.ok)
        throw Error();
    return r.text();
})
    .then((s) => {
    demo = s;
    if (revision === first)
        restore();
})
    .catch(() => showError(new Error('تعذّر فتح المثال. استخدم خادم HTTP. / Serve the site over HTTP.')));
