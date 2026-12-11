# كاشف الأسلوب · Style Check

أنا سامي، طالب علوم حاسب. البرنامج ده بتلزق فيه نص خبر، فيديك تقدير من **طريقة
الكتابة**: أسلوبه أقرب لأخبار موثوقة ولا لأخبار غير موثوقة، ومعاه رقم بيقول قوة
التقدير ده.

مش برنامج بيكشف الكدب. البرنامج مبيعرفش إذا كان الخبر صح ولا غلط، ومبيحاولش يعرف.
اللي بيعمله إنه بيقرا الكلمات وطريقة الصياغة ويقول رأيه في الأسلوب، وبس.

عربي وإنجليزي. مجاني ومفتوح المصدر (MIT)، مفيش نت، مفيش حساب، مفيش تتبّع.

![نافذة البرنامج](docs/shots/app-ar.png)

## ليه عملته

المشروع بدأ كنوتبوك على بيانات Kaggle: 44 ألف مقال، TF-IDF، وثلاث موديلات
بتتقارن، وطلعت نتيجة في التسعينات. أول ما قعدت أبص في النتيجة لقيت المشكلة
المعروفة في الداتا دي: كل المقالات "الحقيقية" فيها من رويترز، والكاذبة من مواقع
تانية. يعني الموديل مكنش بيتعلم "الكلام ده صح ولا غلط"، كان بيتعلم "الكلام ده
مكتوب بأسلوب رويترز ولا لأ". ودي حاجة مختلفة تمامًا.

فالبرنامج ده نسخة تانية من نفس الفكرة، بس الأرقام فيه مقاسة ومكتوبة، ومش
مستخبية.

## التحميل

1. افتح صفحة التنزيل: <https://github.com/samygamalelshaeir-lab/style-check/releases/latest>
2. نزّل `StyleCheck.exe` من خانة Assets.
3. دوس عليه مرتين. البرنامج بيفتح على طول، مفيش تثبيت.

> **قبل ما تشغّله:** الملف مش موقّع رقميًا، فـ SmartScreen ممكن يقول "Windows
> protected your PC": دوس **More info** وبعدين **Run anyway**. على أجهزة فيها
> Smart App Control شغال، ويندوز ممكن يمنعه خالص من غير زرار "Run anyway".
> متغيّرش إعدادات حماية جهازك عشان تشغّل برنامج من حد مش عارفه.

### التحقق من الملف (SHA-256)

بصمة ملف `StyleCheck.exe` في النسخة v1.0.2:

```
c42c5de17def17099ca5e679c0d0d8e155e8e37fb5e0fd70a278cd52b64bb344
```

في PowerShell:

```
Get-FileHash .\StyleCheck.exe -Algorithm SHA256
```

لازم تطلع نفس البصمة بالحرف.

## إيه اللي بيعمله، وإيه اللي مش بيعمله

بيعمل:
- بياخد نص عربي أو إنجليزي، ويقولك تقدير من الأسلوب، ومعاه رقم لقوة التقدير.
- لو النص قصير، بيقولك إن التقدير على نص قصير أضعف.
- لو النص مش عربي ولا إنجليزي، بيقولك كده و**مبيديكش رقم**، لأن الرقم ساعتها
  هيبقى تخمين متجمّل في صورة نسبة.
- لو النص عربي، بيقولك إنه **مش بيدي تقدير عربي** دلوقتي، ويقولك السبب. مفيش رقم
  عربي في البرنامج، لأن اللي كان بيطلعه كان بيقيس زي التخمين.

مش بيعمل:
- مش بيتحقق من الحقائق. مفيش أي بحث، مفيش أي مصدر بيتفتح.
- مش بيتحقق من المصدر ولا الكاتب ولا تاريخ النشر.
- مش بيقول "الخبر ده كاذب". بيقول "أسلوب الكتابة قريب من كذا".
- مفيش فيه نسبة "صحة". الرقم اللي على الشاشة هو قوة تقدير الموديل على النص،
  مش احتمال إن الخبر صح.

## الأرقام، بصراحة

كل رقم هنا متقاس على بيانات مقسومة: الموديل ما شافش نص الاختبار قبل كده. وكل
لغة متقاسة لوحدها، مفيش دمج بين العربي والإنجليزي.

### إنجليزي: ISOT (Kaggle)

25,000 مقال تدريب، 8,972 مقال اختبار:

| المقياس | القيمة |
|---|---|
| macro-F1 | 0.9869 |
| الدقة (accuracy) | 0.9870 |
| Brier (معايرة الاحتمال) | 0.0102 |
| ECE | 0.0023 |

الرقم ده حقيقي، بس لازم تقراه مع اللي بعده.

### المشكلة الأصلية، مقاسة

نفس الداتا، نفس التقسيم، نموذج كلمات (TF-IDF) بدل حروف، وثلاث حالات:

| الحالة | macro-F1 |
|---|---|
| النص زي ما هو (عنوان + متن) | 0.9959 |
| بعد شيل أسماء الجهات والوكالات والتواريخ الصحفية وسطور الحقوق | 0.9842 |
| نسخة التطبيق (المتن بس، بعد الشيل) | 0.9832 |

شيل بصمة الناشر كلّف حوالي 1.2 نقطة بس. يعني حتى بعد ما شيلنا "رويترز" وأسماء
المواقع، الفئتين لسه بيتفرقوا بسهولة من الكلام نفسه. جزء من ده أسلوب حقيقي
مختلف، وجزء ممكن يكون بصمة ناشر لسه ما شلناهاش. مش هقول إن المشكلة اتحلت.

### إنجليزي: نصوص حقيقية من بره الداتا

23 مقال حالي من BBC وGuardian وAl Jazeera English وNPR (مش رويترز، وده المقصود):

| الجهة | مقالات | اتقال عليها "غير موثوق" |
|---|---|---|
| The Guardian | 6 | 0 |
| Al Jazeera English | 6 | 1 |
| BBC News | 6 | 2 |
| NPR | 5 | 2 |
| **الإجمالي** | **23** | **21.7%** |

يعني تقريبًا كل خمس مقالات حقيقية من صحافة محترمة، واحدة بتتقال عليها "غير
موثوق". ده الرقم اللي بيوصف البرنامج أحسن من أي رقم تاني في الصفحة.

### عربي: مشكلة أكبر، وها هي مكشوفة

مفيش داتا عربية كبيرة فيها حكم على كل مقال لوحده وبرخصة واضحة. اللي موجود داتا
تحقق من صحة الادعاءات، وكل جهة تحقق بتكتب بأسلوبها، فالموديل بيتعلم أسلوب الجهة
مش حكمها.

الموديل العربي اتدرب على 5,775 بند من منصة "متصدقش" المصرية، والنتيجة على
اختبار من نفس المنصة: macro-F1 = 0.9922. الرقم ده مش نتيجة، وده السبب:

اختبار "سيب جهة بره" (leave-one-source-out): الموديل بيتدرب على كل الجهات ما عدا
واحدة، ويتقاس على اللي اتشالت. ست جهات: متصدقش، مسبار، فتبينوا، FactuelAFP،
Verify-sy، مهارات:

| الجهة اللي اتشالت | macro-F1 |
|---|---|
| متصدقش | 0.400 |
| FactuelAFP | 0.493 |
| مسبار | 0.491 |
| Verify-sy | 0.492 |
| فتبينوا | 0.516 |
| مهارات | 0.407 |

0.5 يعني زي التخمين في مسألة بفئتين. وجربنا نفس الاختبار بموديل كلمات بدل حروف،
وطلعت نفس النتيجة تقريبًا (0.377 إلى 0.518). المشكلة في الداتا نفسها، مش في
طريقة التمثيل.

وحاجة كمان: على 12 مقال عربي حقيقي من BBC Arabic وAl Jazeera Arabic، البرنامج
قال "موثوق" على كلهم (متوسط احتمال 0.999). يبان كويس، بس على بيانات AraFacts
من جهات تحقق تانية: قال "غير موثوق" على 67.7% من الادعاءات الكاذبة، وبرضه على
64.1% من الادعاءات الصحيحة. يعني الحكم مش بيتحرك مع الحقيقة.

**فالبرنامج مبيديش رقم عربي خالص.** الشاشة بتقول كده، والسبب مكتوب جنبه. ده
قرار مقصود: رقم بيقيس زي التخمين مش تقدير، ومش هينزل للناس في صورة نسبة.

الخطوة الجاية في العربي مكتوبة في آخر الصفحة: موديل تاني (transformer بدل
TF-IDF)، وداتا أكبر، وتقييم بنفس الطريقة اللي بتسيب جهة كاملة بره. لو الرقم ما
طلعش بعيد عن التخمين بفرق حقيقي، العربي هيفضل من غير رقم.

### مقارنة التمثيل: حروف ولا كلمات

نفس الصفوف بالظبط (12,000 تدريب، 3,000 اختبار، إنجليزي، LinearSVC):

| التمثيل | macro-F1 |
|---|---|
| كلمات 1-2 gram، 5,000 خاصية | 0.9800 |
| حروف 2-4 gram (على حدود الكلمة)، 10,000 خاصية | 0.9840 |

الحروف كسبت بفرق صغير، وكمان بتشتغل مع العربي اللي الصرف فيه معقّد، فالاتنين
بيستخدموا نفس النوع. الاختيار ده متقاس، مش مزاج.

## الرقم اللي على الشاشة معناه إيه

الرقم مش احتمال إن الخبر صح. الرقم هو قوة تقدير الموديل، ومعاير (Platt scaling)
على بيانات ما اتدربش عليها، وده اللي بيخليه يستاهل إنه يتعرض:

- ECE إنجليزي: 0.0023. ECE عربي: 0.0042.
- يعني في التوزيع اللي اتدرب عليه، لما البرنامج يقول 70%، بيطلع صح في حوالي 70%
  من الحالات.
- بره التوزيع ده الرقم بيفقد معناه بسرعة، وده اللي بيحصل مع أي مقال حقيقي من
  موقع مش في الداتا.

عشان كده الشاشة بتقول "قوة التقدير"، مش "نسبة الصحة".

## إزاي بيشتغل

- النص بيتنضف: اللينكات، سطور الحقوق، صيغ التاريخ الصحفي، أسماء الجهات، وأسماء
  العلم (في الإنجليزي) بتتشال، والعربي بيتشال منه التشكيل والتطويل وأسماء المواقع.
- بعد كده النص بيتحول لـ TF-IDF على حروف (2-4) على حدود الكلمة.
- موديل LinearSVC بيرجّع مسافة من الحد الفاصل.
- سيجمويد معاير بيحول المسافة لاحتمال. البرنامج بياخد الاحتمال ده، ويطلع منه
  التقدير وقوته.
- الموديلات متصدّرة JSON (0.3 و0.4 ميجا)، والتطبيق بيحسب بيها بـ Python عادي من
  غير scikit-learn. فيه اختبار (`tests/test_parity.py`) بيتأكد إن الحساب اليدوي
  ده مطابق لـ scikit-learn لحد 3.5e-07، وده اللي بيخلي الـ exe صغير (حوالي 60
  ميجا) بدل 240.

## الحدود، بصراحة

- **مش فحص حقائق.** أي حاجة البرنامج بيقولها هي رأي في الأسلوب.
- **إنجليزي**: حوالي واحد من كل خمس مقالات حقيقية من مواقع محترمة بيتقال عليه
  "غير موثوق". متستخدمهوش عشان تحكم على خبر حد.
- **عربي**: مفيش تقدير عربي. الموديل اللي كان موجود ما بيفرّقش بين الصحيح والكاذب
  لما يتجرّب على جهة تحقق تانية، فاتشال من الشاشة بدل ما يعرض رقم مضلل.
- **نص قصير**: أقل من 40 كلمة، التقدير أضعف بكتير.
- **لغات تانية**: مفيش تقدير خالص، والبرنامج بيقولك إنه بيفهم عربي وإنجليزي بس.
- **المواضيع**: الداتا الإنجليزية كلها سياسة وأخبار عالمية من 2016-2017. خبر رياضة
  أو تكنولوجيا ممكن يتقيّم غلط حتى لو أسلوبه عادي.
- **الملف مش موقّع**، فـ SmartScreen هيشتكي أول تشغيل.

## التشغيل من السورس

```bash
git clone https://github.com/samygamalelshaeir-lab/style-check.git
cd style-check
pip install -r requirements.txt
python app/main.py
```

## الاختبارات

```bash
pip install -r requirements-dev.txt
python tests/test_parity.py
```

الاختبار ده بيقارن الحساب اليدوي في `app/scorer.py` بنتيجة scikit-learn على 200
مقال لكل لغة. لو الفرق أكبر من 1e-4، الاختبار بيفشل، لأن معنى كده إن الأرقام
اللي في الصفحة دي مش من نفس الموديل اللي في التطبيق.

## إعادة التدريب

```bash
python training/train_shipped.py --lang en --data-dir data --out models/model_en.json
python training/train_shipped.py --lang ar --data-dir data --out models/model_ar.json
python training/probe_articles.py --lang en --per-outlet 8
python training/build_arabic.py --loso --data-dir data
```

الداتا مش في المستودع (حجمها كبير ومش من حقي أرفعها). بتجيبها كده:

- إنجليزي: Kaggle، `clmentbisaillon/fake-and-real-news-dataset` (`Fake.csv` و`True.csv`).
- عربي: `HeshamHaroon/Arabic_fake_news_dataset` على HuggingFace (Apache-2.0، من
  منصة متصدقش)، و`arbml/AraFacts` (بيانات تحقق من صحة الادعاءات).

### داتاستات شوفتها ورفضتها

- **SANAD** (190 ألف مقال عربي): نسخ HuggingFace فيها تصنيف موضوع بس، مفيش
  fake/real. الأصل على Mendeley بيصنّف بحسب الموقع الناشر، وده مش حكم على المقال.
- **AraFacts** كتدريب: 4,037 "كاذب" مقابل 198 "صحيح". مش متوازن، فبيتدرب عليه
  كاختبار مش كتدريب.
- **WELFake** (72,134 مقال إنجليزي): كان هيدوّب مشكلة رويترز، بس مفيش رخصة واضحة
  ليه، فسبته.
- **Nahla-yasmine/arabic_fake_news** و**sanaa-11/fake-real-arabic-news**: مفيش
  رخصة ومفيش مصدر واضح.

## بناء الـ exe

```bash
pip install pyinstaller PySide6
pyinstaller --noconfirm --onefile --windowed --name StyleCheck --add-data "models;models" app/main.py
```

النتيجة في `dist/StyleCheck.exe`. فيه GitHub Actions بيبني الـ exe ويرفعه على
Releases أوتوماتيك لما أعمل Release جديد، فمش محتاج ويندوز عشان تعمل نسخة.

## الخصوصية

- مفيش نت بعد التنزيل. البرنامج مش بيبعت النص ولا أي حاجة لأي سيرفر.
- مفيش حساب، مفيش تتبّع، مفيش لوج.
- كل حاجة بتحصل على جهازك.

## مشاكل شائعة

| المشكلة | الحل |
|---|---|
| ويندوز منع الملف | More info ثم Run anyway، أو Smart App Control بيقفلها خالص |
| البرنامج بيفتح ببطء أول مرة | ملف واحد مضغوط، أول تشغيل بياخد من 5 لـ 15 ثانية |
| النص العربي مش بيتقرا | الصق نص عربي حقيقي؛ البرنامج بيحدد اللغة من الحروف |
| التقدير دايماً "مش واضح" | النص قصير أو الأسلوب بين الاتنين، وده رد صادق |
| الرقم ثابت 99% | معاير ومقصود، بس متقراهوش كأنه تأكيد |

## الترخيص

MIT (شوف `LICENSE`). الداتا نفسها بتراخيص أصحابها، ومش موجودة في المستودع.

## إزاي تكلمني

أي سؤال أو مشكلة أو اقتراح: افتح Issue في المستودع ده، أو ابعتلي على جيت هاب
[@samygamalelshaeir-lab](https://github.com/samygamalelshaeir-lab) أو على
[LinkedIn](https://www.linkedin.com/in/samy-gamal-elshaeir-181b48357).

## عني

أنا سامي جمال، طالب علوم حاسب في جامعة الملك سلمان الدولية، سنة تالتة، متخرج
2028. بابني تطبيقات صغيرة كاملة من أول الفكرة لحد النسخة اللي الناس تنزّلها،
وبستخدم بايثون وFlutter.

بدوّر على تدريب (internship) في Flutter أو الويب أو الأمن السيبراني، عن بعد أو في
مصر.

---

## English

I am Samy Gamal, a computer science student at King Salman International
University (third year, graduating 2028).

Style Check takes a news article in Arabic or English and gives you an estimate
based on **how it is written**: does the style sit closer to reliable news or to
unreliable news, with a figure for how strong that estimate is. It does not
fact-check, it does not look at the source, the author or the date, and it never
tells you a story is true or false. There is no "truth score" anywhere in the
interface, on purpose.

**The honest part.** The original notebook scored in the high nineties on the
ISOT/Kaggle dataset, where every "real" article is from Reuters. That score
mostly measured "does this read like a wire story". Stripping datelines, agency
names, bylines and credit lines costs only about 1.2 F1 points, so the
separation was not only the publisher, but some of it certainly was.

Measured, English, 25,000 train / 8,972 held out: macro-F1 0.9869, Brier 0.0102,
ECE 0.0023. Then 23 current articles from BBC, Guardian, Al Jazeera English and
NPR (deliberately not Reuters): **21.7% of them were called unreliable**. That
second number is the one that describes the tool.

Measured, Arabic: 0.9922 macro-F1 on the same platform it was trained on, and
about 0.5 (chance) when a fact-checking source is held out entirely, with both
character and word features. So the Arabic estimate is experimental, and the
window says so before you press the button.

Features are character n-grams for both languages because a head-to-head on
identical rows put them slightly ahead of word n-grams (0.9840 against 0.9800),
and Arabic morphology makes word features brittle.

**Run it:** Python 3.10+, `pip install -r requirements.txt`, then
`python app/main.py`. Download page:
<https://github.com/samygamalelshaeir-lab/style-check/releases/latest>

**Contact:** open an issue here, or reach me on GitHub at
[@samygamalelshaeir-lab](https://github.com/samygamalelshaeir-lab). I am looking
for an internship in Flutter, web or security, remote or in Egypt.
