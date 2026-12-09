# OCR quality check — JORADP

## Méthodologie

- **Échantillon :** pages extraites du JORADP (Journal Officiel), scannées (PDF images).
- **Référence (gold) :** transcription manuelle à partir de l'image du PDF, fautes d'origine conservées.
- **OCR comparé :** Qwen2.5-VL-3B, pages 2, 4, 5 de `text_v2/ar/1990/A1990017.txt` (`ocr_pages/loi_90_11_ar_p56X_qwen.txt`).
- **Normalisation (identique des deux côtés) :** apostrophes et tirets unifiés, césures de fin de ligne recollées, espaces normalisées. Les tirets dans les numéros (90-11, 22-16) sont **préservés**.
- **Normalisation arabe :** chiffres arabes (٠-٩) convertis en 0-9, diacritiques retirés, tatweel retiré. **Option `--ar-ortho` active :** أ إ آ → ا, ى → ي, ة → ه (des deux côtés).
- **Métriques :**
  - **WER** (Word Error Rate) : mots erronés / mots gold (tokens `[\w']+`, erreurs = S+D+I via difflib)
  - **CER** (Character Error Rate) : caractères erronés / caractères gold
  - **Digit Error Rate** : edit distance sur la séquence de chiffres seuls (caractère par caractère, indépendant de la position dans le mot)
  - **Chiffres faux** : tokens contenant un chiffre erroné (niveau mot, complément du digit error rate)
  - **N° d'articles faux** : numéros d'articles mal lus (Art. N pour FR, المادة N pour AR)
- **Fichiers gold :** `eval/ocr_quality/gold/`
- **Fichiers OCR :** `eval/ocr_quality/ocr_pages/`

## Résultats

| Fichier | Page | Langue | Mots gold | Mots faux | WER | CER | Digit Error Rate | Chiffres faux | N° art. faux |
|---|---|---|---|---|---|---|---|---|---|
| loi_90_11 | 562 | AR | 446 | 24 | 5.38% | 2.73% | 1/260 (0.4%) | 1/101 | 0/2 |
| loi_90_11 | 564 | AR | 486 | 48 | 9.88% | 3.96% | 0/27 (0.0%) | 0/14 | 0/11 |
| loi_90_11 | 565 | AR | 406 | 30 | 7.39% | 2.60% | 2/46 (4.3%) | 1/22 | 0/15 |
| **TOTAL** | | | 1338 | 102 | **7.62%** | **3.13%** | **3/333 (0.9%)** | **2/137** | **0/28** |


## loi_90_11 — page 562 (AR)
**Erreurs mots** (contexte | gold → OCR)
- `` | **قوانين** → **∅** (delete)
- `يتعلق بعلاقات العمل` | **ان رئيس الجمهوريه** → **∅** (delete)
- `لاسيما المواد 52` | **و53** → **و33** (replace)
- `سنه 1971 المتعلق` | **بالتسيير** → **بالتسير** (replace)
- `المؤرخ في 24` | **شعبان** → **شتنان** (replace)
- `فبراير سنه 1982` | **المتعلق بعلاقات** → **المتضمن العلاقات** (replace)
- `في 22 جمادي` | **الاولي** → **الاول** (replace)
- `في 22 جمادي` | **الاولي** → **الاول** (replace)
- `رقم 88 04` | **المؤرخ** → **المذرخ** (replace)
- `في 22 جمادي` | **الاولي** → **الاول** (replace)
- `يحدد القواعد الخاصه` | **المطبقه** → **المتعلقه** (replace)
- `رقم 88 06` | **المؤرخ** → **المذرخ** (replace)
- `في 22 جمادي` | **الاولي** → **الاول** (replace)
- `رقم 90 02` | **المؤرخ** → **المذرخ** (replace)
- `رقم 90 03` | **المؤرخ** → **المذرخ** (replace)
- `رقم 90 04` | **المؤرخ** → **المذرخ** (replace)
- `الماده 2 يعتبر` | **عمالا** → **عملاء** (replace)
- `كل الاشخاص الذين` | **يادون** → **يؤدون** (replace)
- `التابعون للدفاع الوطني` | **والقضاه** → **والقضاء** (replace)
- `الوطني والقضاه والموظفون` | **والاعوان** → **والاحرار** (replace)
- `في الدوله والولايات` | **والبلديات** → **البلديات** (replace)

**Erreurs numériques (tokens)** : و53→و33

**Digit error rate** : 1/260 (0.4%)

**Mots à scripts mélangés (homoglyphes)** : aucun


## loi_90_11 — page 564 (AR)
**Erreurs mots** (contexte | gold → OCR)
- `` | **وتقوم هذه** → **∅** (delete)
- `هذه العلاقه علي` | **ايه** → **اي** (replace)
- `وواجباتهم وفق ما` | **يحدده** → **يحددده** (replace)
- `والتنظيم والاتفاقيات او` | **الاتفاقات** → **الاتفاقيات** (replace)
- `او الاتفاقات الجماعيه` | **وعقد** → **وقد خال** (replace)
- `التي تتفق عليها` | **الاطراف** → **الطرف** (replace)
- `عقد العمل او` | **علاقته بايه** → **علاقهته بانيه** (replace)
- `لمده غير محدوده` | **الا** → **∅** (delete)
- `الجزئي في الحالات` | **النصوص** → **المنصوص** (replace)
- `تغيب عنه مؤقتا` | **ويجب** → **يجب** (replace)
- `طابع متقطع عندما` | **يبرر** → **يقرر** (replace)
- `او اسباب موسميه` | **ويبين** → **وبين** (replace)
- `حجم العمل المتوفر` | **لايسمح** → **لا يسمح** (replace)
- `شخصيه ووافق المستخدم` | **ولايمكن** → **العربيه لا يمكن** (replace)
- `من الاحوال الوقت` | **الجزئي** → **لجزئي** (replace)
- `غير محدوده دون` | **الاخلاق بالاحكام** → **الاحتفاظ بالحكم** (replace)
- `وكيفياته الماده 15` | **لايمكن** → **لا يمكن** (replace)
- `يقل العمر الادني` | **للتوظيف** → **للتوفيق** (replace)
- `التي تعد وفقا` | **للتشريع** → **لتشريع** (replace)
- `والتنظيم المعمول بهما` | **ولايجوز** → **و لا يجوز** (replace)
- `ولايجوز توظيف القاصر` | **الا بناء** → **الابناء** (replace)
- `الشرعي كما انه` | **لايجوز** → **لا يجوز** (replace)
- `الخطيره او التي` | **تندم** → **تتقدم** (replace)
- `تضر صحته او` | **تمس اخلاقياته** → **تمز باخلاقياته** (replace)
- `المنصوص عليها في` | **∅** → **الاتفاقات او** (insert)
- `عليها في الاتفاقيات` | **او الاتفاقات** → **∅** (delete)
- `ان تؤدي الي` | **تمييز** → **تميز** (replace)
- `تمييز بين العمال` | **كيفما** → **ثغفما** (replace)
- `العائليه والقناعات السياسيه` | **والانتماء** → **والانتمام** (replace)
- `توظيفه لمده تجريبيه` | **لاتتعدي** → **لاتعتد** (replace)
- `عشر 12 شهرا` | **لمناصب** → **لمزايا** (replace)
- `التي يتمتع بها` | **العمال** → **العامل** (replace)
- `الاعتبار في حساب` | **الاقدميه** → **التقديميه** (replace)

**Erreurs numériques (tokens)** : aucune

**Digit error rate** : 0/27 (0.0%)

**Mots à scripts mélangés (homoglyphes)** : aucun


## loi_90_11 — page 565 (AR)
**Erreurs mots** (contexte | gold → OCR)
- `لاحد الطرفين ان` | **يفسخ** → **يفسح** (replace)
- `العمال الاجانب عندما` | **لاتوجد** → **لا يوجد** (replace)
- `عندما لاتوجد يد` | **عامله** → **عمله** (replace)
- `ظروف العمل العاديه` | **وتتوزع** → **وتوزع** (replace)
- `شاقه وخطيره او` | **تترتب** → **تتطلب** (replace)
- `وتحدد الاتفاقيات او` | **الاتفاقات** → **الاتفاقيات** (replace)
- `المده القانونيه للعمل` | **الرجعي** → **المرجعي** (replace)
- `ساعه في السنه` | **توزع** → **وتوزع** (replace)
- `يخصص فتره استراحه` | **لاتتعدي** → **لاتتدي** (replace)
- `لايجوز ان تتعدي` | **بايه** → **باي** (replace)
- `كانت مده العمل` | **اثنتي** → **الثاني** (replace)
- `الخامسه صباحا عملا` | **ليليا** → **ليلا** (replace)
- `طريق الاتفاقيات او` | **الاتفاقات** → **الاتفاقيات** (replace)
- `الجماعيه الماده 28` | **لايجوز** → **لا يجوز** (replace)
- `يقل عمرهم عن` | **تسع عشره 19** → **تسعه عشر** (replace)
- `غير انه يجوز` | **لمفتش** → **للفتش** (replace)
- `المختص اقليميا ان` | **يمنح** → **يمنع** (replace)
- `الفرع الثالث العمل` | **التناوبي** → **التناويبي** (replace)
- `متعاقبه او عمل` | **تناوبي** → **تناويبي** (replace)
- `الانتاج او الخدمه` | **يخول** → **يخلو** (replace)
- `الخدمه يخول العمل` | **التناوبي** → **التناويبي** (replace)
- `كما يجب ان` | **يكتسي** → **يكون** (replace)
- `المذكوره مع مراعاه` | **احكام** → **حكم** (replace)
- `اعلاه الماده 32` | **يخول** → **يخلو** (replace)
- `الحق في زياده` | **لاتقل** → **نقل** (replace)
- `عن 50 من` | **الاجر** → **الاجرا** (replace)

**Erreurs numériques (tokens)** : 19→∅

**Digit error rate** : 2/46 (4.3%)

**Mots à scripts mélangés (homoglyphes)** : aucun
