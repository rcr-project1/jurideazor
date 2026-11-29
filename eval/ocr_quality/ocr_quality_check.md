# OCR quality check — JORADP

## Méthodologie

- **Échantillon :** pages extraites du JORADP (Journal Officiel), scannées (PDF images).
- **Référence (gold) :** transcription manuelle à partir de l'image du PDF, fautes d'origine conservées.
- **OCR comparé :** sortie de `text_v2/` (Tesseract avec détection colonne).
- **Normalisation (identique des deux côtés) :** apostrophes et tirets unifiés, césures de fin de ligne recollées, espaces normalisées. Les tirets dans les numéros (90-11, 22-16) sont **préservés**.
- **Normalisation arabe :** chiffres arabes (٠-٩) convertis en 0-9, diacritiques retirés, tatweel retiré.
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
| loi_90_11 | 490 | FR | 684 | 2 | 0.29% | 0.35% | 0/50 (0.0%) | 0/26 | 0/15 |
| loi_90_11 | 491 | FR | 667 | 9 | 1.35% | 0.95% | 0/50 (0.0%) | 1/27 | 0/17 |
| loi_90_11 | 492 | FR | 629 | 6 | 0.95% | 0.31% | 0/30 (0.0%) | 0/16 | 0/14 |
| loi_90_11 | 493 | FR | 593 | 12 | 2.02% | 0.43% | 0/27 (0.0%) | 0/15 | 0/11 |
| loi_90_11 | 494 | FR | 658 | 5 | 0.76% | 0.27% | 1/31 (3.2%) | 1/16 | 0/11 |
| loi_90_11 | 562 | AR | 446 | 76 | 17.04% | 19.92% | 25/260 (9.6%) | 17/101 | 0/2 |
| loi_90_11 | 564 | AR | 486 | 122 | 25.10% | 20.50% | 13/27 (48.1%) | 8/14 | 1/11 |
| loi_90_11 | 565 | AR | 406 | 47 | 11.58% | 9.39% | 8/46 (17.4%) | 4/22 | 2/15 |
| **TOTAL** | | | 4569 | 279 | **6.11%** | **4.92%** | **47/521 (9.0%)** | **31/237** | **3/96** |


## loi_90_11 — page 490 (FR)
**Erreurs mots** (contexte | gold → OCR)
- `par l'une ou` | **l'autre** → **d'autre** (replace)
- `pénibles dangereux ou` | **impliquant** → **impliquent** (replace)

**Erreurs numériques (tokens)** : aucune

**Digit error rate** : 0/50 (0.0%)

**Mots à scripts mélangés (homoglyphes)** : aucun


## loi_90_11 — page 491 (FR)
**Erreurs mots** (contexte | gold → OCR)
- `` | **∅** → **En Cr er RQ COS ES** (insert)
- `3 Travail posté` | **Art** → **Ârt** (replace)
- `roulement les structures` | **et** → **et'** (replace)
- `qui s'étend du` | **1er** → **1** (replace)

**Erreurs numériques (tokens)** : 1er→1

**Digit error rate** : 0/50 (0.0%)

**Mots à scripts mélangés (homoglyphes)** : aucun


## loi_90_11 — page 492 (FR)
**Erreurs mots** (contexte | gold → OCR)
- `la détermination de` | **la** → **Ja** (replace)
- `spéciales payées ou` | **autorisées** → **auto risées** (replace)
- `Art 51 Le` | **programme** → **programmé** (replace)
- `de départ en` | **congé** → **eongé** (replace)
- `autorisations d'absences spéciales` | **non** → **nor** (replace)

**Erreurs numériques (tokens)** : aucune

**Digit error rate** : 0/30 (0.0%)

**Mots à scripts mélangés (homoglyphes)** : aucun


## loi_90_11 — page 493 (FR)
**Erreurs mots** (contexte | gold → OCR)
- `l'employeur Section 2` | **De la** → **Dela** (replace)
- `des périodes de` | **maintien** → **maiñtien** (replace)
- `droit de grève` | **∅** → **_** (insert)
- `par l'effet de` | **la** → **ja** (replace)
- `à durée déterminée` | **la** → **ja** (replace)
- `avec l'organisme employeur` | **présente** → **pré sente** (replace)
- `à une compression` | **d'effectifs** → **'d'effectifs** (replace)
- `travail à de` | **nouveaux** → **nouveaüx** (replace)
- `nouveaux recrutements dans` | **les catégories** → **les_catégories** (replace)

**Erreurs numériques (tokens)** : aucune

**Digit error rate** : 0/27 (0.0%)

**Mots à scripts mélangés (homoglyphes)** : aucun


## loi_90_11 — page 494 (FR)
**Erreurs mots** (contexte | gold → OCR)
- `` | **∅** → **RS** (insert)
- `est calculé sur` | **la** → **l4** (replace)
- `résulte de la` | **classification** → **classifica 'tion** (replace)
- `de nuit et` | **l'indemnité** → **indemnité** (replace)

**Erreurs numériques (tokens)** : ∅→l4

**Digit error rate** : 1/31 (3.2%)

**Mots à scripts mélangés (homoglyphes)** : aucun


## loi_90_11 — page 562 (AR)
**Erreurs mots** (contexte | gold → OCR)
- `` | **قوانين** → **قواتن** (replace)
- `يتعلق بعلاقات العمل` | **∅** → **1 8 ل** (insert)
- `ان رئيس الجمهورية` | **∅** → **0 1** (insert)
- `الجمهورية بناء على` | **الدستور** → **الدستورء** (replace)
- `52 و53 و54` | **و113** → **و1113** (replace)
- `و113 و115 و117` | **منه** → **منهة ا** (replace)
- `رقم 66 156` | **المؤرخ** → **الؤرخ** (replace)
- `في 18 صفر` | **عام 1386 الموافق 8 يونيو سنة 1966 المعدل والمتمم** → **∅** (delete)
- `المؤرخ في 28` | **∅** → **اه** (insert)
- `سنة 1971 المتعلق` | **بالتسيير الاشتراكي للمؤسسات** → **∅** (delete)
- `في 17 ربيع` | **∅** → **ب** (insert)
- `1395 الموافق 29` | **ابريل سنة** → **أبريل سنة'** (replace)
- `12 المؤرخ في` | **اول** → **أول ب** (replace)
- `1978 المتضمن القانون` | **الاساسي** → **الأساسي** (replace)
- `المؤرخ في 24` | **شعبان** → **0 شتعبان** (replace)
- `1401 الموافق 27` | **يونيو** → **يوني** (replace)
- `1988 المتضمن القانون` | **التوجيهي** → **التوجيهى** (replace)
- `في 22 جمادى` | **∅** → **و** (insert)
- `الموافق 12 يناير` | **سنة** → **سنة'** (replace)
- `1988 المتعلق بالتخطيط` | **وبمقتضى** → **زائرية الغدد 17 أول شوال عام 1410 ه 0 يها وبمقضى** (replace)
- `في 22 جمادى` | **الاولى** → **الأولى** (replace)
- `المؤرخ في 26` | **سبتمبر** → **سبثمبر** (replace)
- `1975 المتضمن القانون` | **التجاري والذي** → **التجاريء والذى** (replace)
- `في 22 جمادى` | **الاولى** → **الاوك** (replace)
- `جمادى الاولى عام` | **1408** → **12408 1** (replace)
- `عام 1408 الموافق` | **12** → **2** (replace)
- `يناير سنة 1988` | **المتعلق بنظام البنوك والقرض** → **∅** (delete)
- `سنة 1990 المتعلق` | **بمفتشية العمل** → **∅** (delete)
- `1410 الموافق 6` | **فبراير** → **فبرأير** (replace)
- `بالنزاعات الفردية للعمل` | **∅** → **ش** (insert)
- `وبناء على ما` | **اقره** → **أقره** (replace)
- `التالي نصه الباب` | **الاول** → **الأول** (replace)
- `ومجال التطبيق المادة` | **الاولى** → **الأولى** (replace)
- `2 يعتبر عمالا` | **اجراء** → **اجراءء** (replace)
- `كل الأشخاص الذين` | **يأدون** → **يؤدون** (replace)
- `أو فكريا مقابل` | **مرتب** → **مرتبء** (replace)
- `التنظيم ولحساب شخص` | **آخر** → **آخرء** (replace)
- `معنوي عمومي أو` | **خاص** → **خاصء** (replace)
- `خاص يدعى المستخدم` | **∅** → **'** (insert)
- `الوطني والقضاة والموظفون` | **والاعوان** → **والأعوان** (replace)
- `العمومية ذات الطابع` | **الاداري** → **الاداري2** (replace)
- `تشريعية وتنظيمية خاصة` | **∅** → **' 1** (insert)

**Erreurs numériques (tokens)** : ∅→1 8 0 1, و113→و1113, 1386 8 1966→∅, ∅→0, ∅→17 1410 0, 1408 12→12408 1 2, ∅→الاداري2 1

**Digit error rate** : 25/260 (9.6%)

**Mots à scripts mélangés (homoglyphes)** : aucun


## loi_90_11 — page 564 (AR)
**Erreurs mots** (contexte | gold → OCR)
- `حال بمجرد العمل` | **لحساب مستخدم ما وتنشأ عنها** → **وتنشا عنها'** (replace)
- `المعنيين وواجباتهم وفق` | **ما يحدده** → **مايحدده** (replace)
- `التشريع والتنظيم والاتفاقيات` | **أو الاتفاقات** → **أوالاتفاقات** (replace)
- `الجماعية وعقد العمل` | **∅** → **0** (insert)
- `بأية وسيلة كانت` | **∅** → **أ** (insert)
- `انعدام عقد عمل` | **مكتوب** → **مكتوبء** (replace)
- `يفترض أن تكون` | **∅** → **1** (insert)
- `الجزئي في الحالات` | **النصوص** → **المنصوص** (replace)
- `عليها صراحة أدناه` | **عندما يوظف العامل لتنفيذ عمل مرتبط بعقود أشغال** → **تت أاشغال** (replace)
- `الامر باستخلاف عامل` | **مثبت** → **مثيبت** (replace)
- `عامل مثبت في` | **منصب تغيب عنه مؤقتا ويجب على المستخدم أن يحتفظ بمنصب العمل لصاحبه عندما يتطلب الامر من الهيئة المستخدمة اجراء أشغال** → **1 اشغال** (replace)
- `أو أسباب موسمية` | **ويبين بدقة عقد العمل في جميع هذه الحالات مدة** → **∅** (delete)
- `وأسباب المدة المقررة` | **∅** → **1** (insert)
- `في الحالتين التاليتين` | **اذا كان حجم العمل المتوفر لايسمح باستخدام العامل** → **العامل'** (replace)
- `العامل كامل الوقت` | **∅** → **0ش** (insert)
- `طلب العامل الممارس` | **ذلك** → **ذلكء** (replace)
- `لاسباب عائلية أو` | **لاعتبارات شخصية ووافق المستخدم** → **ئرية العدد 17 أول شوال عام 1410 ه** (replace)
- `المستخدم ولايمكن أن` | **يقل** → **يقلء** (replace)
- `أي حال من` | **الاحوال** → **الاحوالء** (replace)
- `من الاحوال الوقت` | **الجزئي** → **الجزئى** (replace)
- `المادة 14 يعتبر` | **عقد** → **غقد** (replace)
- `المبرم لمدة محدودة` | **خلافا لما تنص عليه أحكام هذا القانون عقد عمل لمدة غير** → **∅** (delete)
- `غير محدودة دون` | **الاخلاق** → **الاخلال** (replace)
- `وكيفياته المادة 15` | **لايمكن** → **لايمكنء** (replace)
- `الا في الحالات` | **التي** → **التى** (replace)
- `في اطار عقود` | **التمهين التي** → **التمهينء التى** (replace)
- `الاشغال الخطيرة أو` | **التي تندم فيها النظافة أو تضر صحته أو تمس أخلاقياته المادة 16 يجب على المؤسسات المستخدمة ان تخصص مناصب عمل للاشخاص المعوقين وفق كيفيات** → **∅** (delete)
- `تمييز بين العمال` | **كيفما** → **كيقما** (replace)
- `مجال الشغل والأجرة` | **أو** → **أى** (replace)
- `والأجرة أو ظروف` | **العمل** → **العملء** (replace)
- `لاتتعدى ستة 06` | **أشهر** → **اشهرء** (replace)
- `هذه المدة الى` | **اثني** → **اثنى** (replace)
- `يشغلون مناصب عمل` | **مماثلة** → **ممائلة** (replace)
- `عندما يثبت في` | **منصبه** → **منصبهء** (replace)

**Erreurs numériques (tokens)** : ∅→0, ∅→1, ∅→1 1, ∅→0ش 17 1410, 16→∅

**Digit error rate** : 13/27 (48.1%)

**Mots à scripts mélangés (homoglyphes)** : aucun


## loi_90_11 — page 565 (AR)
**Erreurs mots** (contexte | gold → OCR)
- `تعويض ومن غير` | **اشعار مسبق** → **∅** (delete)
- `الثالث مدة العمل` | **∅** → **03** (insert)
- `العمل الفرع الاول` | **∅** → **ر** (insert)
- `كاملة على الاقل` | **المادة** → **الملدة** (replace)
- `الاسبوعية كما يأتي` | **∅** → **_** (insert)
- `بدنية أو عصبية` | **وأن** → **وان** (replace)
- `لبعض مناصب العمل` | **المتضمنة** → **المتضمئة** (replace)
- `تخفيض العمل أو` | **رفعها** → **رقعها 1** (replace)
- `المدة القانونية للعمل` | **الرجعي** → **المرجعي** (replace)
- `ساعة في السنة` | **توزع على فترات وحسب ضروريات المنطقة أو النشاط** → **∅** (delete)
- `لاتتعدى ساعة واحدة` | **ويعتبر** → **ويعتير** (replace)
- `المادة 26 لايجوز` | **أن** → **ان** (replace)
- `عشرة ساعة 12` | **في** → **ل** (replace)
- `12 في اليوم` | **∅** → **ظ** (insert)
- `ليلا والساعة الخامسة` | **صباحا** → **صباحاء** (replace)
- `صباحا عملا ليليا` | **∅** → **ئة للجمهورية الجزائزية العدد 17 565** (insert)
- `عندما تبرر ذلك` | **∅** → **ما** (insert)
- `وخصوصيات منصب العمل` | **∅** → **ش** (insert)
- `ينظم العمل على` | **أساس فرق متعاقبة أو عمل تناوبي اذا اقتضت ذلك حاجات** → **∅** (delete)
- `في التعويض الفرع` | **الرابع** → **الزايع** (replace)
- `الحالة يجوز للمستخدم` | **ان** → **أن** (replace)
- `أحكام المادة 26` | **أعلاه** → **اعلاه** (replace)
- `العطل والراحة القانونية` | **المادة** → **لمادة** (replace)
- `المادة 33 حق` | **العامل** → **الغامل** (replace)

**Erreurs numériques (tokens)** : ∅→03, ∅→1, ∅→17 565

**Digit error rate** : 8/46 (17.4%)

**Mots à scripts mélangés (homoglyphes)** : aucun
