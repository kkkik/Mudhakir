# المساهمة

اختر [مسألة مناسبة للبدء](https://github.com/kkkik/Mudhakir/labels/good-first-issue)، ثم أنشئ فرعًا قصير العمر. ابدأ بحالة عربية صغيرة مرخّصة. تجنّب رفع محاضرات حقيقية أو مفاتيح أو نتائج ذاكرة التخزين.

```sh
pip install -e '.[dev]'
pre-commit install
ruff format .
ruff check .
mypy --strict
pytest -q --cov
```

استخدم MockProvider في اختبارات النماذج. لا تعتمد على الشبكة. زِد version عند تعديل أي قالب، وسجّل سبب كل اعتمادية جديدة وترخيصها في docs/adr. التزم بصيغة Conventional Commits وأرفق اختبارًا يثبت التصحيح. تندرج المساهمات تحت MIT.
