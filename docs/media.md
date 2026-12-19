# الوسائط والواجهة

## تثبيت اختياري

```sh
pip install -e '.[full]'
```

يمكن اختيار `.[ocr]` أو `.[audio]` أو `.[pdf]` منفردة. يتطلب OCR تثبيت Tesseract وحزمة العربية وPoppler. يتطلب PDF مكتبات Pango وخطًا عربيًا محليًا. على Debian أو Ubuntu يمكن تثبيتها كما يلي.

```sh
sudo apt install tesseract-ocr tesseract-ocr-ara poppler-utils fonts-noto-core libpango-1.0-0 libpangoft2-1.0-0
mudhakir doctor
mudhakir summarize examples/scan_ar.pdf --ocr --offline
mudhakir export examples/water.md --offline --format pdf --out out
mudhakir export examples/water.md --offline --format docx --out out
```

يُشغَّل OCR للعربية فقط على صفحات PDF الخالية من النص مع `--ocr`. يتجاهل الصور داخل صفحة لها طبقة نصية. راجع الأرقام والمصطلحات من الصورة قبل المذاكرة. يمكن توليد DOCX بالتثبيت الأساسي. يذهب الإخراج الثنائي إلى out افتراضيًا.

## تفريغ تسجيل محلي

نزّل بنفسك نموذجًا متعدد اللغات متوافقًا مع faster-whisper، مثل [tiny للتجربة](https://huggingface.co/Systran/faster-whisper-tiny/tree/main). راجع رخصة النموذج. ضع ملفات model.bin وconfig.json وtokenizer.json وvocabulary.txt في مجلد واحد. يدعم القارئ WAV وMP3 وM4A وFLAC وOGG وWebM. يحدد lang لغة التسجيل والمخرجات.

```sh
mudhakir summarize lecture.mp3 --whisper-model ./models/whisper --lang ar --offline
mudhakir config set whisper_model /absolute/path/to/models/whisper
```

تتبع المراجع ترتيب المقاطع المنطوقة. لا يجلب البرنامج نموذجًا ناقصًا تلقائيًا. تفريغ tiny مناسب لاختبار التشغيل، وقد تتغيّر المصطلحات والتواريخ في التفريغ. راجع التسجيل أو اختر نموذجًا أكبر.

## مراجعة تفاعلية

شغّل `mudhakir web --port 8765` وافتح العنوان الذي يطبعه الأمر على الجهاز ذاته. افتح المثال أو اختر ملفًا أو الصق نصًا وأعدّ المراجعة. اختر بطاقة لإظهار جوابها، أو أجب عن سؤال لقراءة تفسيره. تتيح قائمة «تصدير» اختيار Markdown وJSON وبطاقات Anki والطباعة. تتطلب التسجيلات ضبط whisper_model قبل التشغيل.

تتقيّد الواجهة بعنوان 127.0.0.1 وتقبل عمليات المعالجة من نفس الأصل فقط. تبقى الملفات مؤقتًا إلى انتهاء العملية، دون ذاكرة نتائج دائمة. يتطلب [Groq](groq.md) ضبط المفتاح في البيئة واختيار الخدمة والموافقة عند كل طلب. أوقف الخادم عبر Ctrl+C. لتشغيل أدوات المراجعة على الهاتف مباشرةً من المتصفح استخدم [النسخة الثابتة](deploy.md) التي تعمل دون OCR أو صوت.

## تهيئة OCR على macOS

مع وجود Homebrew شغّل الأوامر التالية.

```sh
brew install tesseract tesseract-lang poppler
tesseract --list-langs
mudhakir doctor
```

ابحث عن `ara`. إذا غابت، تحقّق من تثبيت [حزمة اللغات](https://formulae.brew.sh/formula/tesseract-lang) إلى جانب [Tesseract](https://formulae.brew.sh/formula/tesseract). إذا كان TESSDATA_PREFIX يشير إلى مجلد قديم، جرّب `unset TESSDATA_PREFIX` في جلسة الطرفية ثم أعد الفحص. يوفر [Poppler](https://formulae.brew.sh/formula/poppler) برنامج pdftoppm.
