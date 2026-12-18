# دليل التشغيل

## خيارات الدراسة

تتشارك أوامر summarize وflashcards وquiz وexport خيارات الاتصال والمعالجة. يأخذ كل أمر مسار ملف، وتؤثر خيارات الأسئلة والملخص في المهمة المعنية فقط.

| الخيار | الاستخدام |
|---|---|
| `--count` | من 1 إلى 500، الافتراضي 10 لكل نوع من البطاقات والأسئلة. قد يقل العدد مع تنبيه عند نقص المادة |
| `--lang` | ar أو en أو fr، والترجمة تحتاج إلى نموذج |
| `--chunk-size` و`--overlap` | 450 و35 كلمة افتراضيًا، التداخل أصغر من المقطع |
| `--keep-digits` و`--keep-marks` | استعادة رسم الأعداد والتشكيل غير الملتبس |
| `--max-mb` | 25 ميبيبايت افتراضيًا |
| `--out` | مجلد الإخراج. تُستبدل نتيجة الأمر السابقة بنفس الاسم |
| `--no-cache` | تخطّي قراءة ذاكرة النتائج والكتابة فيها. لحذفها أغلق البرنامج ثم احذف `~/.cache/mudhakir/results.db` |

يولّد export جميع المهام. عند اختيار anki أو csv يصدّر بطاقات فقط. يستورد Anki الملف بترميز UTF-8 بفاصل الفاصلة دون عنوان. الحقل الأول هو السؤال والثاني الجواب ومرجعه. يمثل correct في JSON فهرسًا يبدأ بصفر.

## الإعدادات

الأولوية للخيارات ثم البيئة ثم `~/.config/mudhakir/config.toml` ثم القيم المدمجة. استبدل الشرطة بشرطة سفلية في الملف، وأضف بادئة MUDHAKIR_ وأحرفًا كبيرة للبيئة مثل MUDHAKIR_CHUNK_SIZE. الخيارات المحفوظة هي provider وmodel وbase_url وlang وallow_remote وcache وkeep_digits وkeep_marks وchunk_size وoverlap وmax_mb.

```sh
mudhakir config set overlap 20
mudhakir summarize examples/water.md --provider openai --base-url http://127.0.0.1:1234/v1 --model local-model
mudhakir summarize examples/water.md --provider openai --base-url http://localhost:8000/v1 --model local-model
```

استبدل local-model بمعرّف النموذج الفعلي في LM Studio أو vLLM. يلزم دعم JSON Schema. للاتصال الخارجي اختر `--provider openai` أو `--provider anthropic` وحدّد النموذج وأضف `--allow-remote` فقط إن وافقت على إرسال النص. استخدم OPENAI_API_KEY أو ANTHROPIC_API_KEY للخوادم الرسمية، وMUDHAKIR_API_KEY للعناوين المخصّصة. لا تحفظ المفاتيح داخل TOML. استخدم خادمًا محليًا تثق بأنه لا يمرّر البيانات خارجيًا.

## Docker

```sh
docker compose build
docker compose run --rm study summarize sample_ar.pdf --offline
docker compose --profile llm up -d ollama
docker compose exec ollama ollama pull qwen2.5:3b
```

حاوية study معزولة عن الشبكة وتقرأ examples فقط. خدمة Ollama الاختيارية متاحة للأداة المثبتة على المضيف عبر localhost. قد يلزم تعديل صلاحيات مجلد الإخراج عند ربط مجلدات أخرى.

## سؤال المراجع

```sh
mudhakir ask "ما هو الهطول؟" examples/sample_ar.pdf examples/geometry.md --limit 2 --format json
mudhakir ask "ما علاقة القطر بنصف القطر؟" examples/geometry.md --generate
mudhakir ask "ما مصدر طاقة التبخر؟" examples/water.md --embed-model bge-m3 --generate
```

يدعم الأمر من ملف واحد إلى ثمانية بأسماء مختلفة. حدّد `--limit` بين 1 و8. الوضع المعتاد يعرض جملة مقتبسة ومكانها. تقارن نسخة Python المصطلحات عبر أوزان TF-IDF، وتبحث النسخة الثابتة في الجمل بالكلمات المشتركة. قد تفوت المرادفات، لذا جرّب كلمات قريبة من صياغة الكتاب.

يتطلّب `--generate` نموذجًا محليًا يعمل بالفعل، ويقتصر سياق الإجابة على المقاطع المختارة. لا يُضمن استناد كل ادعاء إلى النص لمجرد صحة رقم المرجع. يتيح `--embed-model` نموذج تضمين محليًا عبر [واجهة Ollama](https://docs.ollama.com/api/embed). يجب تنزيل أوزانه صراحة قبل الاستخدام مثل `ollama pull bge-m3`. يمكن حفظ اسمه عبر `mudhakir config set embed_model bge-m3` ومسحه عبر `mudhakir config set embed_model ""`. تتأثر به أسئلة الويب المحلي أيضًا. لا تتصل نسخة الاستضافة بخدمة النماذج.

## استيراد البطاقات في Anki

1. نفّذ `mudhakir flashcards examples/water.md --offline --count 4 --format anki --out out`.
2. من Anki اختر **File → Import** وحدّد `out/water.flashcards.csv`. استخدم ترميز UTF-8 والفاصلة فاصلًا، وعطّل تفسير HTML.
3. اختر نوع الملاحظة Basic واربط العمود الأول بحقل Front والثاني بحقل Back. أول صف بطاقة فعلية.
4. في المعاينة تأكّد من ظهور «____ هو تحوّل الماء من الحالة السائلة إلى بخار» في الوجه، و«التبخر» مع مرجعه في الظهر. إن اختل اتجاه السطر العربي فاضبط اتجاه قالب البطاقة إلى `rtl` في التنسيق.

[دليل Anki الرسمي للملفات النصية](https://docs.ankiweb.net/importing/text-files.html)
