<p align="center"><img src="src/mudhakir/web/icon.svg" width="68" alt=""></p>
<h1 align="center">مُذاكِر</h1>
<p align="center" dir="rtl">حوّل محاضراتك إلى ملخّص وبطاقات واختبار. اسأل عدة مراجع وافتح المقطع الذي استندت إليه الإجابة.</p>
<p align="center">
  <a href="https://raw.githubusercontent.com/kkkik/Mudhakir/main/downloads/mudhakir-web.zip"><strong>تنزيل الواجهة الجاهزة</strong></a> ·
  <a href="docs/deploy.md">دليل النشر</a> ·
  <a href="README.en.md">English</a> ·
  <a href="LICENSE">MIT</a>
</p>

![مراجعة درس دورة الماء في مُذاكِر مع أرقام المقاطع](docs/web.png)

## ابدأ على جهازك

فكّ ضغط [المشروع الكامل](https://github.com/kkkik/Mudhakir/archive/refs/heads/main.zip)، وافتح الطرفية في مجلده. تحتاج إلى Python 3.11 أو أحدث.

```sh
pip install -e .
mudhakir web
```

افتح [الواجهة المحلية](http://127.0.0.1:8765). جرّب قلب بطاقة من درس دورة الماء، ثم افتح رقم المقطع لمراجعة النص الأصلي.

## أي نسخة تناسبك؟

| | [واجهة TypeScript الثابتة](https://raw.githubusercontent.com/kkkik/Mudhakir/main/downloads/mudhakir-web.zip) | [تطبيق Python](docs/usage.md) |
|---|---|---|
| التشغيل | متصفح حديث على استضافة ثابتة | طرفية أو واجهة على جهازك |
| المستندات | PDF نصي وDOCX وTXT وMD | نفس الصيغ مع [الصوت والمسح الضوئي](docs/media.md) |
| سؤال المصادر | البحث بالكلمات وعرض الاقتباس | بحث موزون وتضمينات وتوليد محلي اختياري |
| التصدير | Markdown وJSON وAnki والطباعة | يضيف DOCX وPDF عبر الطرفية |

**لنشر الواجهة** فكّ ضغط ملف الواجهة وارفع محتوياته بحيث يكون `index.html` في جذر الموقع. تُقرأ المستندات داخل المتصفح دون رفعها إلى الاستضافة. [تفاصيل النشر وإعادة البناء](docs/deploy.md)

## سؤال من ملفين

في نافذة طرفية ثانية من مجلد المشروع، جرّب هذا الأمر دون تشغيل نموذج.

```sh
mudhakir ask "ما هو التبخر؟" examples/geometry.md examples/sample_ar.pdf
```

> التبخر هو تحوّل الماء من الحالة السائلة إلى بخار.<br>
> المصدر · `sample_ar.pdf` · الصفحة 1 · المقطع `c0001`

[معاينة الإجابة ومصدرها](docs/ask.png) · [الوضع الداكن على الهاتف](docs/mobile.png)

## أدوات المراجعة

```sh
mudhakir summarize examples/sample_ar.pdf --offline --style detailed
mudhakir flashcards examples/water.md --offline --count 4 --format anki --out out
mudhakir quiz examples/water.md --offline --count 3
mudhakir glossary examples/water.md
mudhakir doctor
```

يعمل `--offline` بالاستخراج من النص. تستخدم أوامر التوليد Ollama المحلي افتراضيًا، وتعود إلى الاستخراج عند غياب الخادم. راجع الإجابات مع مصادرها قبل اعتمادها. [الخصوصية والتخزين](SECURITY.md)

[دليل الأوامر](docs/usage.md) · [المعمارية](docs/architecture.md) · [التقييم](docs/evaluation.md) · [المساهمة](CONTRIBUTING.md) · [الاختبارات](https://github.com/kkkik/Mudhakir/actions/workflows/ci.yml)
