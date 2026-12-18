# مُذاكِر

ملخصات وبطاقات وأسئلة من محاضراتك العربية، مع مرجع لكل إجابة. يعمل محليًا على Python 3.11 أو أحدث. [English](README.en.md)

![مخرجات أمر تلخيص دورة الماء مع المراجع](docs/cli.png)

بعد [تنزيل المشروع](https://github.com/kkkik/Mudhakir/archive/refs/heads/main.zip) وفكّه، افتح الطرفية في مجلده وثبّت الحزمة.

```sh
pip install -e .
```

جرّب الملخص ثم أنشئ ثلاث بطاقات في مجلد `out` دون تنزيل نموذج.

```sh
mudhakir summarize examples/sample_ar.pdf --offline
mudhakir flashcards examples/sample_ar.pdf --offline --count 3 --format anki --out out
```

## الأوامر

```sh
mudhakir summarize examples/sample_ar.pdf --style detailed --lang ar
mudhakir flashcards examples/water.md --count 5 --format anki
mudhakir quiz examples/sample_ar.pdf --count 3 --difficulty medium
mudhakir export examples/water.md --format md --out ./out/
mudhakir config set provider ollama
mudhakir doctor
```

- **المصادر** · PDF نصي وTXT وMD وDOCX. يشير `p.1 · c0002` إلى المقطع الثاني على الصفحة الأولى.
- **الملخص** · `short` فقرة، `medium` نقاط، `detailed` بحسب العناوين. تتدرج صعوبة الأسئلة من `easy` إلى `medium` و`hard`.
- **النموذج** · يتصل الأمر افتراضيًا بـ Ollama على جهازك. شغّل `ollama pull qwen2.5:3b` لتحميل النموذج إن أردت. عند غياب الخادم يستخرج البرنامج جملًا وتمارين إكمال من النص. يستغني `--offline` عن الاتصال كليًا.
- **الحفظ** · اختر `md` أو `json` أو `anki` لملف CSV بعمودين. يعرض الأمر النص في الطرفية ما لم تحدد مجلدًا باستخدام `--out`. راجع الإجابات قبل اعتمادها.

**الخصوصية** · تبقى المادة محلية افتراضيًا. لا تستخدم `--allow-remote` مع ملفات خاصة. يحفظ التطبيق نتائج النموذج في ذاكرة محلية غير مشفّرة، ويمكن تعطيلها بـ `--no-cache`.

[الخيارات والمزوّدون](docs/usage.md) · [المعمارية](docs/architecture.md) · [التقييم](docs/evaluation.md) · [المساهمة](CONTRIBUTING.md) · [MIT](LICENSE)
