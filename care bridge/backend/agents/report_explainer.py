"""
Report Explainer
================
Turns the raw text of a discharge summary / prescription into a
plain-language explanation in English AND Hindi.

It is rule-based (no external AI service needed), so it works offline and
never invents medical facts: every explanation comes from the vetted
dictionaries below. Anything it does not recognise is shown in the
original wording instead of being guessed.

Main entry point:  explain_report(text) -> dict
"""

import re
from datetime import date, datetime, timedelta

DISCLAIMER = {
    "en": (
        "This explanation is generated automatically to help you understand "
        "your report. It is not medical advice. Always follow your doctor's "
        "instructions and ask them if anything is unclear."
    ),
    "hi": (
        "यह व्याख्या आपकी रिपोर्ट को समझने में मदद के लिए अपने-आप बनाई गई है। "
        "यह चिकित्सीय सलाह नहीं है। हमेशा अपने डॉक्टर के निर्देशों का पालन करें "
        "और कुछ भी स्पष्ट न हो तो उनसे पूछें।"
    ),
}

MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July",
             "August", "September", "October", "November", "December"]
MONTHS_HI = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई",
             "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]


# ============================================================
# DATES
# ============================================================

_MONTH_LOOKUP = {}
for _i, _m in enumerate(MONTHS_EN, start=1):
    _MONTH_LOOKUP[_m.lower()] = _i
    _MONTH_LOOKUP[_m[:3].lower()] = _i
_MONTH_LOOKUP["sept"] = 9

_MONTH_RE = "|".join(sorted(_MONTH_LOOKUP.keys(), key=len, reverse=True))

_DATE_PATTERNS = [
    # 25 September 2026 / 25th Sep, 2026
    re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH_RE})\.?,?\s+(\d{{4}})\b", re.I),
    # September 25, 2026
    re.compile(rf"\b({_MONTH_RE})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})\b", re.I),
    # 25/09/2026, 25-09-2026 (Indian day-first format)
    re.compile(r"\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})\b"),
    # 2026-09-25
    re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"),
]


def find_date(text):
    """Return the first date found in text as a datetime.date, or None."""
    if not text:
        return None

    best = None  # (position, date)

    for index, pattern in enumerate(_DATE_PATTERNS):
        match = pattern.search(text)
        if not match:
            continue

        try:
            a, b, c = match.groups()
            if index == 0:
                parsed = date(int(c), _MONTH_LOOKUP[b.lower()], int(a))
            elif index == 1:
                parsed = date(int(c), _MONTH_LOOKUP[a.lower()], int(b))
            elif index == 2:
                day, month, year = int(a), int(b), int(c)
                if month > 12 and day <= 12:   # clearly month-first
                    day, month = month, day
                parsed = date(year, month, day)
            else:
                parsed = date(int(a), int(b), int(c))
        except (ValueError, KeyError):
            continue

        if best is None or match.start() < best[0]:
            best = (match.start(), parsed)

    return best[1] if best else None


def format_date(value, lang):
    if not value:
        return None
    months = MONTHS_HI if lang == "hi" else MONTHS_EN
    name = months[value.month - 1]
    if lang != "hi":
        name = name[:3]
    return f"{value.day} {name} {value.year}"


# ============================================================
# DICTIONARIES  (all medical content is reviewed wording)
# ============================================================

# ---- Diagnosis glossary: regex -> plain names + meaning -------------------
GLOSSARY = [
    (r"hypertension|high blood pressure", {
        "en": ("High blood pressure", "The force of blood pushing on your blood vessels is higher than normal. Over time it can strain the heart, brain and kidneys, so it needs regular medicine and monitoring."),
        "hi": ("उच्च रक्तचाप (हाई बीपी)", "आपकी नसों में खून का दबाव सामान्य से ज़्यादा रहता है। समय के साथ यह दिल, दिमाग़ और गुर्दों पर असर डाल सकता है, इसलिए नियमित दवा और जाँच ज़रूरी है।")}),
    (r"dehydration", {
        "en": ("Dehydration", "Your body had lost more water than it took in. This can cause weakness, dizziness and a dry mouth. Drinking enough fluids helps you recover."),
        "hi": ("शरीर में पानी की कमी (डिहाइड्रेशन)", "शरीर से पानी ज़्यादा निकल गया था और कम पानी अंदर गया। इससे कमज़ोरी, चक्कर और मुँह सूखना हो सकता है। पर्याप्त तरल पदार्थ पीने से आराम मिलता है।")}),
    (r"diabetes|diabetic|type\s*2 dm|t2dm|\bdm\b", {
        "en": ("Diabetes", "Your body cannot keep blood sugar at a healthy level. Medicines, food choices and regular sugar checks keep it under control."),
        "hi": ("डायबिटीज़ (मधुमेह)", "आपका शरीर खून में शुगर को सही स्तर पर नहीं रख पाता। दवा, सही खान-पान और नियमित शुगर जाँच से इसे नियंत्रण में रखा जाता है।")}),
    (r"pneumonia", {
        "en": ("Pneumonia", "An infection of the lungs that can cause cough, fever and breathlessness. It is treated with medicines and rest."),
        "hi": ("निमोनिया", "फेफड़ों का संक्रमण, जिसमें खाँसी, बुखार और साँस फूलना हो सकता है। इसका इलाज दवा और आराम से होता है।")}),
    (r"fracture", {
        "en": ("Broken bone (fracture)", "A bone has cracked or broken. It needs support (cast or surgery), rest and time to heal."),
        "hi": ("हड्डी टूटना (फ्रैक्चर)", "हड्डी में दरार आई है या वह टूट गई है। ठीक होने के लिए सहारा (प्लास्टर या ऑपरेशन), आराम और समय चाहिए।")}),
    (r"appendicitis|appendectomy|appendicectomy", {
        "en": ("Appendix problem", "The appendix (a small pouch in the lower right belly) was inflamed or removed. Recovery usually needs wound care and rest."),
        "hi": ("अपेंडिक्स की समस्या", "पेट के निचले दाएँ हिस्से की छोटी थैली (अपेंडिक्स) में सूजन थी या उसे निकाला गया। ठीक होने के लिए घाव की देखभाल और आराम चाहिए।")}),
    (r"cholecystectomy|gallstone|cholelithiasis|cholecystitis", {
        "en": ("Gallbladder problem", "Stones or inflammation in the gallbladder, often treated by removing it. Oily food may upset your stomach for a while."),
        "hi": ("पित्ताशय (गॉलब्लैडर) की समस्या", "पित्ताशय में पथरी या सूजन, जिसका इलाज अक्सर उसे निकालकर किया जाता है। कुछ समय तक तैलीय खाना पेट को परेशान कर सकता है।")}),
    (r"hernia", {
        "en": ("Hernia", "Part of the gut pushes through a weak spot in the belly wall. Avoid heavy lifting while it heals."),
        "hi": ("हर्निया", "आंत का कोई हिस्सा पेट की कमज़ोर दीवार से बाहर उभर आता है। ठीक होने तक भारी सामान उठाने से बचें।")}),
    (r"urinary tract infection|\buti\b", {
        "en": ("Urine infection (UTI)", "An infection in the bladder or urinary passage causing burning or frequent urination. Antibiotics and plenty of water help."),
        "hi": ("पेशाब का संक्रमण (यूटीआई)", "मूत्राशय या पेशाब की नली में संक्रमण, जिससे जलन या बार-बार पेशाब आता है। एंटीबायोटिक और खूब पानी से आराम मिलता है।")}),
    (r"anemia|anaemia", {
        "en": ("Anaemia (low blood count)", "Your blood has less haemoglobin than normal, which can cause tiredness and paleness. Iron-rich food and supplements often help."),
        "hi": ("एनीमिया (खून की कमी)", "आपके खून में हीमोग्लोबिन सामान्य से कम है, जिससे थकान और पीलापन हो सकता है। आयरन वाला खाना और सप्लीमेंट अक्सर मदद करते हैं।")}),
    (r"asthma", {
        "en": ("Asthma", "The air passages in the lungs become narrow and swollen, causing wheezing and breathlessness. Inhalers keep it controlled."),
        "hi": ("दमा (अस्थमा)", "फेफड़ों की साँस की नलियाँ सिकुड़ जाती हैं और सूज जाती हैं, जिससे घरघराहट और साँस फूलती है। इन्हेलर से इसे नियंत्रण में रखा जाता है।")}),
    (r"copd|chronic obstructive", {
        "en": ("COPD (long-term lung disease)", "A long-term lung condition that makes breathing difficult. Not smoking and taking inhalers regularly are very important."),
        "hi": ("सीओपीडी (फेफड़ों की लंबी बीमारी)", "फेफड़ों की लंबे समय की बीमारी जिसमें साँस लेना मुश्किल होता है। धूम्रपान न करना और इन्हेलर नियमित लेना बहुत ज़रूरी है।")}),
    (r"myocardial infarction|heart attack|\bmi\b|\bstemi\b|nstemi", {
        "en": ("Heart attack", "Blood flow to part of the heart was blocked. Regular medicines, a healthy lifestyle and follow-up visits protect your heart."),
        "hi": ("हार्ट अटैक (दिल का दौरा)", "दिल के एक हिस्से में खून का बहाव रुक गया था। नियमित दवा, स्वस्थ जीवनशैली और फॉलो-अप जाँच दिल की सुरक्षा करते हैं।")}),
    (r"angina", {
        "en": ("Angina (heart-related chest pain)", "Chest pain caused by the heart not getting enough blood during effort or stress."),
        "hi": ("एंजाइना (दिल से जुड़ा सीने का दर्द)", "मेहनत या तनाव के समय दिल को पर्याप्त खून न मिलने से होने वाला सीने का दर्द।")}),
    (r"coronary artery disease|\bcad\b|angioplasty|stent|bypass|cabg", {
        "en": ("Heart artery blockage", "The arteries that feed the heart are narrowed. It may have been treated with a stent or bypass surgery, and needs lifelong care."),
        "hi": ("दिल की नसों में रुकावट", "दिल को खून पहुँचाने वाली नसें सँकरी हो गई हैं। इसका इलाज स्टेंट या बाईपास सर्जरी से हुआ हो सकता है, और आगे भी देखभाल चाहिए।")}),
    (r"heart failure|cardiac failure|\bchf\b", {
        "en": ("Heart failure (weak pumping)", "The heart is not pumping as strongly as it should, which can cause swelling and breathlessness. Medicines and limiting salt and fluids help."),
        "hi": ("हार्ट फेल्योर (दिल की कमज़ोर पंपिंग)", "दिल उतनी मज़बूती से खून पंप नहीं कर पा रहा, जिससे सूजन और साँस फूल सकती है। दवा और नमक व तरल कम रखने से मदद मिलती है।")}),
    (r"stroke|cerebrovascular|\bcva\b", {
        "en": ("Stroke", "Blood supply to part of the brain was interrupted. Medicines, therapy and controlling blood pressure are key to recovery."),
        "hi": ("स्ट्रोक (लकवा / ब्रेन अटैक)", "दिमाग़ के एक हिस्से में खून की आपूर्ति रुक गई थी। दवा, थेरेपी और बीपी पर नियंत्रण रिकवरी के लिए ज़रूरी हैं।")}),
    (r"typhoid|enteric fever", {
        "en": ("Typhoid fever", "A bacterial infection from contaminated food or water causing long fever and stomach trouble. Complete the full antibiotic course."),
        "hi": ("टाइफाइड बुखार", "दूषित खाने या पानी से होने वाला बैक्टीरिया का संक्रमण, जिसमें लंबा बुखार और पेट की परेशानी होती है। एंटीबायोटिक का पूरा कोर्स करें।")}),
    (r"dengue", {
        "en": ("Dengue fever", "A mosquito-borne viral fever. Rest, fluids and watching platelet counts are important."),
        "hi": ("डेंगू बुखार", "मच्छर से फैलने वाला वायरल बुखार। आराम, खूब तरल पदार्थ और प्लेटलेट की जाँच ज़रूरी है।")}),
    (r"malaria", {
        "en": ("Malaria", "A mosquito-borne infection causing fever with chills. Finish the full course of medicines."),
        "hi": ("मलेरिया", "मच्छर से फैलने वाला संक्रमण, जिसमें कँपकँपी के साथ बुखार आता है। दवा का पूरा कोर्स करें।")}),
    (r"gastroenteritis|acute diarrh", {
        "en": ("Stomach infection (gastroenteritis)", "An upset stomach with loose motions or vomiting, usually from infection. Fluids and ORS are the most important part of treatment."),
        "hi": ("पेट का संक्रमण (गैस्ट्रोएंटेराइटिस)", "पेट की गड़बड़ी जिसमें दस्त या उल्टी होती है, आमतौर पर संक्रमण से। तरल पदार्थ और ओआरएस इलाज का सबसे ज़रूरी हिस्सा हैं।")}),
    (r"hypothyroid", {
        "en": ("Underactive thyroid", "The thyroid gland makes too little hormone, which can cause tiredness and weight gain. A daily tablet corrects it."),
        "hi": ("थायरॉइड की कमी (हाइपोथायरॉइडिज़्म)", "थायरॉइड ग्रंथि कम हार्मोन बनाती है, जिससे थकान और वज़न बढ़ना हो सकता है। रोज़ की एक गोली इसे ठीक रखती है।")}),
    (r"chronic kidney disease|\bckd\b|renal failure|kidney failure", {
        "en": ("Kidney disease", "The kidneys are not filtering the blood as well as they should. Careful diet, medicines and regular tests protect them."),
        "hi": ("गुर्दे की बीमारी", "गुर्दे खून को उतनी अच्छी तरह साफ़ नहीं कर पा रहे। सही खान-पान, दवा और नियमित जाँच उन्हें बचाती है।")}),
    (r"acute kidney injury|\baki\b", {
        "en": ("Sudden kidney injury", "The kidneys suddenly worked less well, often from illness or dehydration. Many people recover with treatment."),
        "hi": ("गुर्दों को अचानक नुकसान", "गुर्दों ने अचानक कम काम किया, अक्सर बीमारी या पानी की कमी से। इलाज से कई लोग ठीक हो जाते हैं।")}),
    (r"sepsis|septicemia|septicaemia", {
        "en": ("Serious blood infection (sepsis)", "A serious body-wide reaction to infection. You needed hospital treatment; complete all medicines and attend follow-ups."),
        "hi": ("खून का गंभीर संक्रमण (सेप्सिस)", "संक्रमण के प्रति शरीर की गंभीर प्रतिक्रिया। आपको अस्पताल में इलाज चाहिए था; सभी दवाएँ पूरी करें और फॉलो-अप पर जाएँ।")}),
    (r"cellulitis", {
        "en": ("Skin infection (cellulitis)", "A bacterial infection of the skin that causes redness, warmth and swelling. Antibiotics and keeping the area clean help."),
        "hi": ("त्वचा का संक्रमण (सेल्युलाइटिस)", "त्वचा का बैक्टीरिया संक्रमण, जिससे लालिमा, गर्माहट और सूजन होती है। एंटीबायोटिक और सफ़ाई से आराम मिलता है।")}),
    (r"caesarean|cesarean|c-section|lscs", {
        "en": ("Caesarean delivery", "Your baby was delivered through a surgical cut in the belly. Rest, wound care and avoiding heavy lifting are important."),
        "hi": ("सिज़ेरियन डिलीवरी", "पेट में चीरा लगाकर बच्चे का जन्म कराया गया। आराम, घाव की देखभाल और भारी सामान न उठाना ज़रूरी है।")}),
    (r"knee replacement|hip replacement|arthroplasty", {
        "en": ("Joint replacement surgery", "A damaged joint was replaced with an artificial one. Physiotherapy and careful walking help you regain movement."),
        "hi": ("जोड़ प्रत्यारोपण (जॉइंट रिप्लेसमेंट)", "ख़राब जोड़ को कृत्रिम जोड़ से बदला गया। फ़िज़ियोथेरेपी और सावधानी से चलना दोबारा हलचल पाने में मदद करता है।")}),
    (r"cataract", {
        "en": ("Cataract", "The lens of the eye became cloudy. Eye drops and protecting the eye after surgery are important."),
        "hi": ("मोतियाबिंद", "आँख का लेंस धुँधला हो गया। सर्जरी के बाद आँखों की बूँदें और आँख की सुरक्षा ज़रूरी है।")}),
    (r"kidney stone|renal calcul|ureteric calcul|nephrolithiasis|urolithiasis", {
        "en": ("Kidney stone", "A hard stone formed in the kidney or urine passage. Drinking plenty of water helps prevent more stones."),
        "hi": ("गुर्दे की पथरी", "गुर्दे या पेशाब की नली में सख़्त पथरी बन गई। खूब पानी पीने से नई पथरी बनने से बचाव होता है।")}),
    (r"jaundice|hepatitis", {
        "en": ("Liver problem (jaundice / hepatitis)", "The liver is inflamed or not working normally, which can turn the skin and eyes yellow. Rest and a light diet are advised."),
        "hi": ("लिवर की समस्या (पीलिया / हेपेटाइटिस)", "लिवर में सूजन है या वह सामान्य रूप से काम नहीं कर रहा, जिससे त्वचा और आँखें पीली हो सकती हैं। आराम और हल्का खाना सुझाया जाता है।")}),
    (r"pancreatitis", {
        "en": ("Pancreas inflammation", "The pancreas became inflamed, causing severe upper belly pain. Avoid alcohol and fatty food."),
        "hi": ("अग्न्याशय (पैंक्रियास) में सूजन", "पैंक्रियास में सूजन आई, जिससे पेट के ऊपरी हिस्से में तेज़ दर्द होता है। शराब और चिकनाई वाले खाने से बचें।")}),
    (r"tuberculosis|\btb\b", {
        "en": ("Tuberculosis (TB)", "A bacterial infection, most often of the lungs. It is curable, but only if you take every dose for the full months prescribed."),
        "hi": ("टीबी (क्षय रोग)", "बैक्टीरिया का संक्रमण, आमतौर पर फेफड़ों का। यह ठीक हो सकता है, पर तभी जब बताए गए पूरे महीनों तक हर खुराक ली जाए।")}),
    (r"covid|sars-cov", {
        "en": ("COVID-19", "A viral infection that mainly affects breathing. Rest, fluids and monitoring oxygen and fever are advised."),
        "hi": ("कोविड-19", "एक वायरल संक्रमण जो मुख्य रूप से साँस को प्रभावित करता है। आराम, तरल पदार्थ और ऑक्सीजन व बुखार की निगरानी सुझाई जाती है।")}),
    (r"viral fever|viral infection", {
        "en": ("Viral fever", "A fever caused by a virus. It usually settles with rest, fluids and fever medicine."),
        "hi": ("वायरल बुखार", "वायरस से होने वाला बुखार। आमतौर पर आराम, तरल पदार्थ और बुखार की दवा से ठीक हो जाता है।")}),
    (r"post[- ]?operative|post[- ]?op\b|surgery|operation", {
        "en": ("Recovery after surgery", "You are healing after an operation. Wound care, rest, medicines and follow-up visits help you recover safely."),
        "hi": ("ऑपरेशन के बाद की रिकवरी", "आप ऑपरेशन के बाद ठीक हो रहे हैं। घाव की देखभाल, आराम, दवा और फॉलो-अप जाँच सुरक्षित रिकवरी में मदद करते हैं।")}),
]

# ---- Medicines: name -> purpose (+ optional tip) --------------------------
DRUGS = {
    "paracetamol": ("Reduces fever and relieves mild to moderate pain.", "बुखार कम करती है और हल्के से मध्यम दर्द में आराम देती है।",
                    "Do not take more than the prescribed amount.", "बताई गई मात्रा से ज़्यादा न लें।"),
    "acetaminophen": ("Reduces fever and relieves mild to moderate pain.", "बुखार कम करती है और हल्के से मध्यम दर्द में आराम देती है।",
                      "Do not take more than the prescribed amount.", "बताई गई मात्रा से ज़्यादा न लें।"),
    "amlodipine": ("Lowers blood pressure.", "ब्लड प्रेशर कम करती है।",
                   "Take at the same time every day. Do not stop suddenly.", "रोज़ एक ही समय पर लें। अचानक बंद न करें।"),
    "telmisartan": ("Lowers blood pressure and protects the heart and kidneys.", "ब्लड प्रेशर कम करती है और दिल व गुर्दों की रक्षा करती है।",
                    "Do not stop on your own.", "अपने-आप बंद न करें।"),
    "losartan": ("Lowers blood pressure and protects the kidneys.", "ब्लड प्रेशर कम करती है और गुर्दों की रक्षा करती है।",
                 "Do not stop on your own.", "अपने-आप बंद न करें।"),
    "metoprolol": ("Controls blood pressure and heart rate.", "ब्लड प्रेशर और दिल की धड़कन को नियंत्रित करती है।",
                   "Do not stop suddenly.", "अचानक बंद न करें।"),
    "atenolol": ("Controls blood pressure and heart rate.", "ब्लड प्रेशर और दिल की धड़कन को नियंत्रित करती है।",
                 "Do not stop suddenly.", "अचानक बंद न करें।"),
    "ramipril": ("Lowers blood pressure and protects the heart.", "ब्लड प्रेशर कम करती है और दिल की रक्षा करती है।", None, None),
    "furosemide": ("A water tablet that removes extra fluid and reduces swelling.", "पानी निकालने वाली गोली, जो शरीर का अतिरिक्त पानी निकालकर सूजन कम करती है।", None, None),
    "ors": ("Replaces the water and salts your body lost.", "शरीर से निकले पानी और नमक की पूर्ति करता है।",
            "Mix with clean water exactly as written on the packet.", "पैकेट पर लिखे अनुसार साफ़ पानी में घोलें।"),
    "amoxicillin": ("An antibiotic that treats bacterial infections.", "एंटीबायोटिक, जो बैक्टीरिया के संक्रमण का इलाज करती है।",
                    "Finish the full course even if you feel better.", "बेहतर महसूस होने पर भी पूरा कोर्स करें।"),
    "augmentin": ("An antibiotic that treats bacterial infections.", "एंटीबायोटिक, जो बैक्टीरिया के संक्रमण का इलाज करती है।",
                  "Finish the full course even if you feel better.", "बेहतर महसूस होने पर भी पूरा कोर्स करें।"),
    "azithromycin": ("An antibiotic that treats bacterial infections.", "एंटीबायोटिक, जो बैक्टीरिया के संक्रमण का इलाज करती है।",
                     "Finish the full course even if you feel better.", "बेहतर महसूस होने पर भी पूरा कोर्स करें।"),
    "cefixime": ("An antibiotic that treats bacterial infections.", "एंटीबायोटिक, जो बैक्टीरिया के संक्रमण का इलाज करती है।",
                 "Finish the full course even if you feel better.", "बेहतर महसूस होने पर भी पूरा कोर्स करें।"),
    "ciprofloxacin": ("An antibiotic that treats bacterial infections.", "एंटीबायोटिक, जो बैक्टीरिया के संक्रमण का इलाज करती है।",
                      "Finish the full course even if you feel better.", "बेहतर महसूस होने पर भी पूरा कोर्स करें।"),
    "cefuroxime": ("An antibiotic that treats bacterial infections.", "एंटीबायोटिक, जो बैक्टीरिया के संक्रमण का इलाज करती है।",
                   "Finish the full course even if you feel better.", "बेहतर महसूस होने पर भी पूरा कोर्स करें।"),
    "metformin": ("Controls blood sugar in diabetes.", "डायबिटीज़ में ब्लड शुगर को नियंत्रित करती है।",
                  "Usually taken with or after food.", "आमतौर पर खाने के साथ या बाद में ली जाती है।"),
    "glimepiride": ("Lowers blood sugar in diabetes.", "डायबिटीज़ में ब्लड शुगर कम करती है।",
                    "Do not skip meals after taking it.", "इसे लेने के बाद भोजन न छोड़ें।"),
    "insulin": ("Controls blood sugar in diabetes.", "डायबिटीज़ में ब्लड शुगर को नियंत्रित करती है।",
                "Use the exact dose your doctor told you.", "डॉक्टर द्वारा बताई गई सही मात्रा ही लें।"),
    "atorvastatin": ("Lowers cholesterol and protects the heart.", "कोलेस्ट्रॉल कम करती है और दिल की रक्षा करती है।",
                     "Often taken at night.", "अक्सर रात में ली जाती है।"),
    "rosuvastatin": ("Lowers cholesterol and protects the heart.", "कोलेस्ट्रॉल कम करती है और दिल की रक्षा करती है।",
                     "Often taken at night.", "अक्सर रात में ली जाती है।"),
    "aspirin": ("Thins the blood to help prevent clots.", "खून को पतला करती है ताकि थक्के न बनें।",
                "Take after food.", "खाने के बाद लें।"),
    "clopidogrel": ("Thins the blood to help prevent clots, for example after a stent.", "खून को पतला करती है ताकि थक्के न बनें, जैसे स्टेंट के बाद।",
                    "Never stop without asking your doctor.", "डॉक्टर से पूछे बिना कभी बंद न करें।"),
    "warfarin": ("Thins the blood to prevent clots.", "खून को पतला करती है ताकि थक्के न बनें।",
                 "Needs regular blood tests. Keep your diet steady.", "नियमित खून की जाँच ज़रूरी है। खान-पान एक-सा रखें।"),
    "pantoprazole": ("Reduces stomach acid and protects the stomach.", "पेट में एसिड कम करती है और पेट की रक्षा करती है।",
                     "Best taken on an empty stomach, before food.", "खाली पेट, खाने से पहले लेना बेहतर है।"),
    "omeprazole": ("Reduces stomach acid and protects the stomach.", "पेट में एसिड कम करती है और पेट की रक्षा करती है।",
                   "Best taken on an empty stomach, before food.", "खाली पेट, खाने से पहले लेना बेहतर है।"),
    "rabeprazole": ("Reduces stomach acid and protects the stomach.", "पेट में एसिड कम करती है और पेट की रक्षा करती है।",
                    "Best taken on an empty stomach, before food.", "खाली पेट, खाने से पहले लेना बेहतर है।"),
    "ranitidine": ("Reduces stomach acid.", "पेट में एसिड कम करती है।", None, None),
    "ondansetron": ("Prevents nausea and vomiting.", "मितली और उल्टी रोकती है।", None, None),
    "domperidone": ("Helps with nausea and stomach fullness.", "मितली और पेट भारी लगने में मदद करती है।",
                    "Usually taken before food.", "आमतौर पर खाने से पहले ली जाती है।"),
    "ibuprofen": ("Relieves pain, swelling and fever.", "दर्द, सूजन और बुखार में आराम देती है।",
                  "Take after food to protect the stomach.", "पेट की सुरक्षा के लिए खाने के बाद लें।"),
    "diclofenac": ("Relieves pain and swelling.", "दर्द और सूजन में आराम देती है।",
                   "Take after food to protect the stomach.", "पेट की सुरक्षा के लिए खाने के बाद लें।"),
    "tramadol": ("A stronger pain-relief medicine.", "दर्द दूर करने वाली तेज़ दवा।",
                 "Can cause drowsiness. Do not drive after taking it.", "नींद आ सकती है। लेने के बाद गाड़ी न चलाएँ।"),
    "gabapentin": ("Relieves nerve pain.", "नसों के दर्द में आराम देती है।",
                   "Can cause drowsiness.", "नींद आ सकती है।"),
    "cetirizine": ("Relieves allergy symptoms such as sneezing and itching.", "छींक और खुजली जैसी एलर्जी के लक्षणों में आराम देती है।",
                   "May cause sleepiness.", "नींद आ सकती है।"),
    "montelukast": ("Helps control asthma and allergies.", "अस्थमा और एलर्जी को नियंत्रित रखने में मदद करती है।", None, None),
    "salbutamol": ("Opens the air passages to ease breathing.", "साँस की नलियाँ खोलकर साँस लेना आसान बनाती है।", None, None),
    "prednisolone": ("A steroid that reduces inflammation.", "स्टेरॉयड, जो सूजन कम करती है।",
                     "Do not stop suddenly. Take after food.", "अचानक बंद न करें। खाने के बाद लें।"),
    "levothyroxine": ("Replaces the thyroid hormone your body lacks.", "थायरॉइड हार्मोन की कमी पूरी करती है।",
                      "Take on an empty stomach in the morning.", "सुबह खाली पेट लें।"),
    "enoxaparin": ("A blood thinner injection that prevents clots.", "खून पतला करने वाला इंजेक्शन, जो थक्के बनने से रोकता है।", None, None),
    "folic acid": ("A vitamin that helps make healthy blood cells.", "विटामिन, जो स्वस्थ रक्त कोशिकाएँ बनाने में मदद करता है।", None, None),
    "ferrous": ("Iron supplement for low blood count.", "खून की कमी के लिए आयरन सप्लीमेंट।", None, None),
    "iron": ("Iron supplement for low blood count.", "खून की कमी के लिए आयरन सप्लीमेंट।", None, None),
    "calcium": ("Supplement that strengthens bones.", "हड्डियों को मज़बूत करने वाला सप्लीमेंट।", None, None),
    "vitamin": ("A vitamin supplement.", "विटामिन सप्लीमेंट।", None, None),
    "cholecalciferol": ("Vitamin D supplement for strong bones.", "मज़बूत हड्डियों के लिए विटामिन डी सप्लीमेंट।", None, None),
    "multivitamin": ("A vitamin supplement.", "विटामिन सप्लीमेंट।", None, None),
}

# ---- Symptoms for "go to hospital if ..." --------------------------------
SYMPTOMS = [
    (r"(?:blood )?sugar (?:below|less than|under|<)\s*\d+|low (?:blood )?sugar|hypoglyc", "low blood sugar", "ब्लड शुगर बहुत कम होना"),
    (r"(?:blood )?sugar (?:above|more than|over|>)\s*\d+|high (?:blood )?sugar|hyperglyc", "very high blood sugar", "ब्लड शुगर बहुत ज़्यादा होना"),
    (r"(?:blood pressure|bp) (?:above|more than|over|>)\s*\d+|high (?:blood pressure|bp)", "very high blood pressure", "ब्लड प्रेशर बहुत ज़्यादा होना"),
    (r"chest pain|chest discomfort|chest tightness", "chest pain", "सीने में दर्द"),
    (r"breathing difficulty|difficulty (in )?breathing|shortness of breath|breathlessness|trouble breathing", "difficulty breathing", "साँस लेने में तकलीफ़"),
    (r"dizziness|giddiness", "dizziness", "चक्कर आना"),
    (r"vomiting|vomit", "vomiting", "उल्टी होना"),
    (r"nausea", "nausea", "मितली आना"),
    (r"fever|temperature", "fever", "बुखार"),
    (r"bleeding", "bleeding", "ख़ून बहना"),
    (r"swelling", "swelling", "सूजन"),
    (r"redness", "redness", "लालिमा"),
    (r"pus|discharge from (the )?wound", "pus or discharge from the wound", "घाव से मवाद या पानी निकलना"),
    (r"abdominal pain|stomach pain|belly pain", "belly pain", "पेट में दर्द"),
    (r"pain", "pain", "दर्द"),
    (r"confusion", "confusion", "भ्रम या उलझन"),
    (r"fainting|loss of consciousness|blackout", "fainting", "बेहोशी"),
    (r"palpitations?", "a racing or irregular heartbeat", "दिल की धड़कन तेज़ या अनियमित होना"),
    (r"headache", "headache", "सिरदर्द"),
    (r"blurred vision|blurring of vision|vision loss", "blurred vision", "धुँधला दिखना"),
    (r"weakness", "weakness", "कमज़ोरी"),
    (r"rash", "rash", "त्वचा पर चकत्ते"),
    (r"diarrh(o)?ea|loose motions?", "diarrhoea", "दस्त"),
    (r"black stools?|blood in stool", "black or bloody stools", "काले या ख़ून वाले दस्त"),
    (r"reduced urine|less urine|no urine", "passing very little urine", "पेशाब बहुत कम आना"),
    (r"seizure|convulsion|fits", "seizure", "दौरे पड़ना"),
    (r"cough", "cough", "खाँसी"),
    (r"sweating", "heavy sweating", "बहुत पसीना आना"),
]

_SYMPTOM_MODIFIERS = [
    (r"severe|intense|extreme|unbearable", "severe", "तेज़"),
    (r"persistent|continuous|continued|ongoing|prolonged", "persistent", "लगातार"),
    (r"high|very high", "high", "तेज़"),
    (r"sudden", "sudden", "अचानक"),
    (r"worsening|increasing|increased", "worsening", "बढ़ता हुआ"),
    (r"excessive|heavy", "heavy", "ज़्यादा"),
]

# ---- Things to avoid ------------------------------------------------------
AVOID_OBJECTS = [
    (r"excess(ive)? salt|too much salt|high[- ]salt|salt", "too much salt", "ज़्यादा नमक"),
    (r"strenuous (activity|activities|exercise)|vigorous (activity|exercise)", "strenuous activity", "थकाने वाली भारी गतिविधि"),
    (r"heavy exercise|heavy workouts?", "heavy exercise", "भारी व्यायाम"),
    (r"lifting heavy (weights?|objects?|things?|loads?)|heavy lifting|lifting", "lifting heavy things", "भारी सामान उठाना"),
    (r"alcohol|drinking", "alcohol", "शराब"),
    (r"smoking|tobacco|cigarettes?", "smoking and tobacco", "धूम्रपान और तंबाकू"),
    (r"driv(?:e|ing)|riding|ride a (?:bike|scooter|two[- ]wheeler)", "driving or riding", "गाड़ी चलाना"),
    (r"spicy (food|foods|meals)", "spicy food", "मसालेदार खाना"),
    (r"oily|fried|fatty|junk (food|foods)", "oily, fried or fatty food", "तला-भुना और चिकनाई वाला खाना"),
    (r"sugar|sweets|sugary", "sugar and sweets", "चीनी और मिठाई"),
    (r"wetting (the )?(wound|dressing|incision)|water on (the )?(wound|dressing)", "getting the wound wet", "घाव को गीला करना"),
    (r"stress", "stress", "तनाव"),
    (r"nsaids?|painkillers? (other|without)|self[- ]medication", "taking other painkillers on your own", "अपने मन से दूसरी दर्द की दवाएँ लेना"),
    (r"heavy work|physical exertion|exertion|physical activity", "heavy physical work", "भारी शारीरिक काम"),
    (r"travel|travelling|traveling", "long travel", "लंबी यात्रा"),
    (r"crowd(s|ed places)?", "crowded places", "भीड़-भाड़ वाली जगहें"),
]

_DURATION_SUFFIX = [
    (r"for (the )?next (few|couple of) days", "for the next few days", "अगले कुछ दिनों तक"),
    (r"for (the )?next (\d+) (days?|weeks?)", None, None),  # handled dynamically
    (r"until (advised|told)[^.]*|until (the )?(doctor|review)[^.]*", "until your doctor says it is safe", "जब तक डॉक्टर सुरक्षित न बताएँ"),
]

# ---- Things to monitor ----------------------------------------------------
MONITOR_OBJECTS = [
    (r"blood pressure|\bbp\b", "your blood pressure", "अपना ब्लड प्रेशर"),
    (r"blood sugar|glucose|sugar levels?", "your blood sugar", "अपनी ब्लड शुगर"),
    (r"temperature|fever", "your temperature", "अपना बुखार / तापमान"),
    (r"pulse|heart rate", "your pulse", "अपनी नब्ज़"),
    (r"weight", "your weight", "अपना वज़न"),
    (r"wound|incision|dressing|stitches", "your wound", "अपना घाव"),
    (r"urine output|urine", "how much urine you pass", "पेशाब की मात्रा"),
    (r"oxygen|spo2", "your oxygen level", "अपना ऑक्सीजन स्तर"),
    (r"swelling", "any swelling", "किसी भी सूजन"),
    (r"pain", "your pain", "अपना दर्द"),
]

_FREQUENCY = [
    (r"once (a |per )?day|once daily|daily|every day|each day", "once a day", "रोज़ एक बार"),
    (r"twice (a |per )?day|twice daily|two times (a |per )?day", "twice a day", "दिन में दो बार"),
    (r"three times (a |per )?day|thrice daily|3 times (a |per )?day", "three times a day", "दिन में तीन बार"),
    (r"every (\d+) hours?", None, None),
]


# ============================================================
# TEXT HELPERS
# ============================================================

_ABBR = {"Dr.": "Dr\u2024", "Mr.": "Mr\u2024", "Mrs.": "Mrs\u2024", "Ms.": "Ms\u2024", "Prof.": "Prof\u2024", "No.": "No\u2024"}
_FOOTER_RE = re.compile(
    r"(?im)^\s*(?:note|disclaimer|signature|doctor'?s? signature|authori[sz]ed|printed on|prepared by|generated|page\s*\d)\b.*", re.S)


def _protect(text):
    for key, value in _ABBR.items():
        text = text.replace(key, value)
    return text


def _unprotect(text):
    return text.replace("\u2024", ".")


def _strip_footer(text):
    m = _FOOTER_RE.search(text or "")
    return text[:m.start()] if m else (text or "")


def _clean(s):
    return re.sub(r"\s+", " ", (s or "")).strip(" \t\r\n-•*·–—:;,.")


def _cap(s):
    s = s.strip()
    return s[:1].upper() + s[1:] if s else s


# ============================================================
# SECTION SPLITTING
# ============================================================

_HEADINGS = [
    ("diagnosis", r"final diagnosis|provisional diagnosis|diagnosis|diagnoses|reason for admission|impression"),
    ("medications", r"discharge medications?|medications?(?: on discharge)?|medicines?|prescriptions?|drugs|treatment advised|rx"),
    ("followup", r"follow[- ]?up appointments?|follow[- ]?up (?:plan|advice|visits?)|follow[- ]?ups?|appointments?|review (?:on|after|date)|next visit"),
    ("instructions", r"care instructions?|discharge (?:instructions?|advice)|instructions?|advice|precautions?|home care|general advice|dos and don'?ts"),
    ("symptoms", r"presenting (?:complaints?|symptoms?)|symptoms?|complaints?|chief complaints?"),
    ("procedure", r"procedures? performed|procedures?|operation(?: performed)?|surgery performed"),
    ("course", r"hospital course|course in hospital|clinical summary|summary of stay"),
    ("investigations", r"investigations?|lab(?:oratory)? (?:results?|reports?)|test results?"),
]

def split_sections(text):
    """Return {name: text}. Works for line-based and flat (OCR) text."""
    sections = {}
    hits = []

    for match in re.finditer(
        rf"(?im)^[ \t]*(?:\d+[.)]\s*)?(?P<h>{'|'.join(p for _, p in _HEADINGS)})[ \t]*(?::|\n|$)",
        text,
    ):
        hits.append((match.start("h"), match.end(), match.group("h")))

    for match in re.finditer(
        rf"(?i)(?<![A-Za-z])(?P<h>{'|'.join(p for _, p in _HEADINGS)})[ \t]*:",
        text,
    ):
        if not any(abs(match.start("h") - h[0]) < 3 for h in hits):
            hits.append((match.start("h"), match.end(), match.group("h")))

    hits.sort(key=lambda h: h[0])

    def classify(label):
        for name, pat in _HEADINGS:
            if re.fullmatch(pat, label.strip(), re.I):
                return name
        for name, pat in _HEADINGS:
            if re.match(pat, label.strip(), re.I):
                return name
        return None

    for index, (start, end, label) in enumerate(hits):
        name = classify(label)
        if not name:
            continue
        stop = hits[index + 1][0] if index + 1 < len(hits) else len(text)
        body = text[end:stop]
        # "Follow-up Appointments" style heading: body starts right after label
        if name in sections:
            sections[name] += "\n" + body
        else:
            sections[name] = body

    return sections


# ============================================================
# PATIENT INFO
# ============================================================

def extract_patient_info(text):
    info = {"name": None, "age": None, "hospital": None,
            "admission_date": None, "discharge_date": None, "doctor": None}

    stop = r"(?=\s+(?:Age|Sex|Gender|Patient ID|UHID|Hospital|Diagnosis|Admission|Discharge|Doctor|Ward|Medications?)\b|\n|$)"

    m = re.search(rf"Patient\s*Name\s*:?\s*([A-Za-z][A-Za-z .'-]{{1,60}}?){stop}", text, re.I)
    if m:
        info["name"] = _clean(m.group(1))

    m = re.search(r"\bAge\s*:?\s*(\d{1,3})", text, re.I)
    if m:
        info["age"] = int(m.group(1))

    m = re.search(
        r"Hospital\s*(?:Name)?\s*:\s*([A-Za-z][A-Za-z0-9 .,&'-]{2,70}?)"
        r"(?=\s+(?:Age|Sex|Gender|Patient|UHID|Diagnosis|Admission|Discharge|Doctor|Ward|Medications?)\b|\n|$)",
        text, re.I)
    if m:
        info["hospital"] = _clean(m.group(1))

    m = re.search(r"Admission\s*Date\s*:?\s*([^\n]{4,40})", text, re.I)
    if m:
        info["admission_date"] = find_date(m.group(1))

    m = re.search(r"Discharge\s*Date\s*:?\s*([^\n]{4,40})", text, re.I)
    if m:
        info["discharge_date"] = find_date(m.group(1))

    m = re.search(r"(?:Consultant|Doctor|Attending Physician|Treating Doctor)\s*:?\s*(Dr\.?\s*[A-Za-z .]{2,40})", text, re.I)
    if m:
        info["doctor"] = _clean(m.group(1))

    return info


# ============================================================
# MEDICINES
# ============================================================

_DOSE_RE = re.compile(
    r"(?P<name>[A-Za-z][A-Za-z0-9\-]{1,30})\s*(?:\(\w+\))?\s*"
    r"(?P<dose>\d+(?:\.\d+)?\s?(?:mg|mcg|µg|ug|g|ml|iu|units?))\b",
    re.I,
)

_NAME_STOP = {
    "tablet", "tab", "cap", "capsule", "syrup", "inj", "injection", "medicine", "medicines",
    "dosage", "dose", "schedule", "duration", "daily", "take", "taking", "of", "and", "with",
    "after", "before", "for", "the", "a", "an", "once", "twice", "age", "weight", "bp",
    "each", "per", "every", "days", "day", "total", "max", "maximum", "up", "to", "is", "are",
}

_DURATION_RE = re.compile(r"(?:for\s+)?(\d+)\s*(days?|weeks?|months?)\b", re.I)
_HEADING_TAIL_RE = re.compile(
    r"(?i)\b(symptoms?|instructions?|follow[- ]?up|diagnosis|advice|care instructions?|investigations?|note)\b\s*:?.*$"
)


def extract_medicines(text, sections):
    source = sections.get("medications")
    if not source or not _DOSE_RE.search(source):
        source = text

    flat = re.sub(r"\s+", " ", source)
    medicines = []
    matches = list(_DOSE_RE.finditer(flat))

    for index, match in enumerate(matches):
        name = match.group("name")
        if name.lower() in _NAME_STOP:
            continue

        end = match.end()
        nxt = matches[index + 1].start() if index + 1 < len(matches) else len(flat)
        tail = flat[end:nxt]
        tail = _HEADING_TAIL_RE.sub("", tail)
        tail = tail[:110]

        duration = None
        dm = _DURATION_RE.search(tail)
        if dm:
            duration = f"{dm.group(1)} {dm.group(2).lower()}"
            tail = tail[:dm.start()] + " " + tail[dm.end():]

        # Next medicine's name sits at the end of this tail (table layout) - strip it.
        if index + 1 < len(matches):
            next_name = matches[index + 1].group("name")
            tail = re.sub(rf"\b{re.escape(next_name)}\b\s*$", "", tail.strip(), flags=re.I)

        schedule = _clean(tail)
        if len(schedule) > 70:
            schedule = ""

        dosage = re.sub(r"\s+", " ", match.group("dose")).strip()
        dosage = re.sub(r"(\d)([A-Za-z])", r"\1 \2", dosage)

        entry = {
            "name": name if name.isupper() and len(name) <= 4 else name.capitalize() if name.islower() or name.isupper() else name,
            "dosage": dosage,
            "schedule": schedule,
            "duration": duration or "",
        }

        if not any(e["name"].lower() == entry["name"].lower() and e["dosage"] == entry["dosage"] for e in medicines):
            medicines.append(entry)

    # Medicines written without a dose (e.g. "ORS sachets") are not guessed.
    return medicines


_ABBREV_SCHEDULE = [
    (r"\b1\s*-\s*1\s*-\s*1\b", "three times a day (morning, afternoon, night)", "दिन में तीन बार (सुबह, दोपहर, रात)"),
    (r"\b1\s*-\s*0\s*-\s*1\b", "twice a day (morning and night)", "दिन में दो बार (सुबह और रात)"),
    (r"\b1\s*-\s*0\s*-\s*0\b", "once a day in the morning", "रोज़ सुबह एक बार"),
    (r"\b0\s*-\s*1\s*-\s*0\b", "once a day in the afternoon", "रोज़ दोपहर में एक बार"),
    (r"\b0\s*-\s*0\s*-\s*1\b", "once a day at night", "रोज़ रात को एक बार"),
    (r"\b(od|qd)\b", "once a day", "रोज़ एक बार"),
    (r"\b(bd|bid)\b", "twice a day", "दिन में दो बार"),
    (r"\b(tds|tid)\b", "three times a day", "दिन में तीन बार"),
    (r"\bqid\b", "four times a day", "दिन में चार बार"),
    (r"\b(hs|at bedtime|bedtime|at night|night)\b", "at night before sleeping", "रात को सोने से पहले"),
    (r"\b(sos|prn|as needed|if needed|when required|if required)\b", "only when needed", "सिर्फ़ ज़रूरत पड़ने पर"),
    (r"\bone (?:time|dose) only|single dose|stat\b", "a single dose", "सिर्फ़ एक खुराक"),
]

_FREQ_SCHEDULE = [
    (r"twice (?:a |per )?day|twice daily|two times (?:a |per )?day|2 times (?:a |per )?day|2x daily", "twice a day", "दिन में दो बार"),
    (r"three times (?:a |per )?day|thrice|3 times (?:a |per )?day|three times daily|3x daily", "three times a day", "दिन में तीन बार"),
    (r"four times (?:a |per )?day|4 times (?:a |per )?day|four times daily", "four times a day", "दिन में चार बार"),
    (r"once (?:a |per )?day|once daily|daily once|every day|everyday|\bdaily\b|1 time (?:a |per )?day", "once a day", "रोज़ एक बार"),
    (r"in the morning|morning", "in the morning", "सुबह"),
    (r"in the afternoon|afternoon", "in the afternoon", "दोपहर में"),
    (r"in the evening|evening", "in the evening", "शाम को"),
]

_TIMING = [
    (r"after breakfast", "after breakfast", "नाश्ते के बाद"),
    (r"before breakfast", "before breakfast", "नाश्ते से पहले"),
    (r"after (?:meals?|food|eating|lunch|dinner)", "after meals", "खाने के बाद"),
    (r"before (?:meals?|food|eating|lunch|dinner)", "before meals", "खाने से पहले"),
    (r"empty stomach", "on an empty stomach", "खाली पेट"),
    (r"with (?:meals?|food|milk)", "with food", "खाने के साथ"),
]


def localize_schedule(raw, lang):
    """Turn 'Once daily after breakfast' / '1-0-1' / 'BD' into plain words."""
    raw = (raw or "").strip()
    if not raw:
        return ""

    low = raw.lower()
    hi = lang == "hi"
    parts = []

    m = re.search(r"every (\d+)\s*hours?|(\d+)\s*hourly", low)
    if m:
        n = m.group(1) or m.group(2)
        parts.append(f"हर {n} घंटे में" if hi else f"every {n} hours")
    else:
        # Specific patterns first (1-0-1, BD, at night ...), then general wording.
        for pat, en, hindi in _ABBREV_SCHEDULE + _FREQ_SCHEDULE:
            if re.search(pat, low):
                parts.append(hindi if hi else en)
                break

    for pat, en, hindi in _TIMING:
        if re.search(pat, low):
            parts.append(hindi if hi else en)
            break

    if not parts:
        return raw  # unknown wording: show exactly what the report says

    return ", ".join(parts)


def localize_duration(raw, lang):
    raw = (raw or "").strip()
    if not raw:
        return ""
    m = re.match(r"(\d+)\s*(day|week|month)s?", raw, re.I)
    if not m:
        return raw
    n, unit = int(m.group(1)), m.group(2).lower()
    if lang == "hi":
        word = {"day": "दिन", "week": "हफ़्ते", "month": "महीने"}[unit]
        return f"{'एक' if n == 1 else n} {word} तक"
    word = unit + ("" if n == 1 else "s")
    return f"for {n} {word}"


def describe_medicine(med, lang):
    key = med["name"].lower()
    entry = DRUGS.get(key)
    if not entry:
        for drug, value in DRUGS.items():
            if key.startswith(drug) or drug in key.split("-"):
                entry = value
                break

    purpose = tip = None
    if entry:
        if lang == "hi":
            purpose, tip = entry[1], entry[3]
        else:
            purpose, tip = entry[0], entry[2]

    return {
        "name": med["name"],
        "dosage": med["dosage"],
        "schedule": localize_schedule(med.get("schedule"), lang),
        "schedule_original": med.get("schedule") or "",
        "duration": localize_duration(med.get("duration"), lang),
        "purpose": purpose,
        "tip": tip,
    }


# ============================================================
# FOLLOW-UPS
# ============================================================

def extract_followups(text, sections, discharge_date):
    source = sections.get("followup")
    items = []

    def split_items(block):
        block = _protect(_strip_footer(block.replace("\r", "")))
        parts = re.split(r"\n\s*(?:\d+[.)]|[•\-*·])\s*|\n{2,}", "\n" + block)
        out = []
        for part in parts:
            part = _clean(part)
            if not part:
                continue
            # Flat text: split on sentence ends that are followed by a capital.
            for piece in re.split(r"(?<=[a-z0-9\)])\.\s+(?=[A-Z0-9])", part):
                piece = _clean(_unprotect(piece))
                if len(piece) > 3:
                    out.append(piece)
        return out

    if source:
        items = split_items(source)
    else:
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", _protect(_strip_footer(text))):
            if re.search(r"follow[- ]?up|review (?:on|after|in)|revisit|appointment|opd visit|next visit", sentence, re.I):
                sentence = _clean(_unprotect(sentence))
                if sentence:
                    items.append(sentence)

    results = []
    for raw in items[:8]:
        if re.match(r"(?i)^(contact|call|visit the hospital if|return|seek)\b", raw):
            continue  # that is a warning, not an appointment

        when = find_date(raw)
        relative = re.search(r"(?:in|after|within)\s+(\d+)\s*(day|week|month)s?", raw, re.I)
        approximate = False

        if not when and relative:
            n = int(relative.group(1))
            unit = relative.group(2).lower()
            days = n * {"day": 1, "week": 7, "month": 30}[unit]
            when = (discharge_date or date.today()) + timedelta(days=days)
            approximate = True

        title = raw
        title = re.sub(r"(?i)^follow[- ]?up appointments?\s*(?:is|are)?\s*(?:scheduled|due|planned)?\s*", "Follow-up appointment ", title).strip()
        title = re.sub(rf"\s*(?:on|dated|date:?)\s*({'|'.join(p.pattern for p in _DATE_PATTERNS)})\.?$", "", title, flags=re.I).strip()
        title = _clean(title) or raw

        entry = {"title": title, "date": when.isoformat() if when else None,
                 "approximate": approximate}
        if not any(e["title"].lower() == entry["title"].lower() for e in results):
            results.append(entry)

    return results


# ============================================================
# INSTRUCTIONS  ->  dos / donts / warning signs
# ============================================================

def _split_instruction_lines(block):
    block = _protect(_strip_footer((block or "").replace("\r", "")))
    if len(re.findall(r"(?m)^\s*(?:\d+[.)]|[•\-*·✓])\s+", block)) >= 2:
        block = block.replace("\n", "\n\n")      # list layout: every line is its own item
    chunks = re.split(r"\n\s*(?:\d+[.)]|[•\-*·✓])\s*|\n{2,}|(?<=[a-z\)])\.\s+(?=[A-Z])", "\n" + block)
    lines = []
    for chunk in chunks:
        chunk = _clean(_unprotect(chunk))
        if len(chunk) > 3:
            lines.append(chunk)
    return lines


def translate_symptom(raw):
    low = raw.lower()
    mod_en = mod_hi = ""
    for pat, en, hi in _SYMPTOM_MODIFIERS:
        if re.search(rf"\b(?:{pat})\b", low):
            mod_en, mod_hi = en + " ", hi + " "
            break
    for pat, en, hi in SYMPTOMS:
        if re.search(pat, low):
            if en.startswith(("low ", "very high")):
                mod_en = mod_hi = ""          # modifier already part of the phrase
            if mod_hi and "में दर्द" in hi:
                hi_text = hi.replace("में दर्द", f"में {mod_hi.strip()} दर्द")
            else:
                hi_text = (mod_hi + hi).strip()
            return (mod_en + en).strip(), hi_text
    return _clean(raw), _clean(raw)


def _translate_objects(fragment, table):
    """Translate 'excessive salt and strenuous activity' piecewise."""
    pieces = [p for p in re.split(r",|\band\b|\bor\b|/|&", fragment) if p.strip()]
    en_list, hi_list = [], []
    for piece in pieces:
        low = piece.lower().strip()
        found = None
        for pat, en, hi in table:
            if re.search(pat, low):
                found = (en, hi)
                break
        if not found:
            return None
        if found[0] not in en_list:
            en_list.append(found[0])
            hi_list.append(found[1])
    if not en_list:
        return None
    return en_list, hi_list


def _join_en(items):
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _join_hi(items):
    if len(items) <= 1:
        return "".join(items)
    joiner = " तथा " if any(" और " in i for i in items) else " और "
    return ", ".join(items[:-1]) + joiner + items[-1]


def _hi_before_se(text):
    """'गाड़ी चलाना' + 'से' -> 'गाड़ी चलाने से' (infinitive takes -ने before से)."""
    if text.endswith(("उठाना", "चलाना", "करना", "लेना", "जाना", "देना")):
        return text[:-2] + "ने"
    return text


_NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                 "eight": 8, "ten": 10, "twelve": 12, "fourteen": 14}


def _duration_suffix(low):
    m = re.search(r"for (?:the )?(?:next |coming )?(few|couple of)\s+days", low)
    if m:
        return " for the next few days", "अगले कुछ दिनों तक"

    m = re.search(
        r"for (?:the )?(?:next |coming |at least )?(one|two|three|four|five|six|seven|eight|ten|twelve|fourteen|\d+)\s*(day|week|month)s?",
        low)
    if m:
        raw, unit = m.group(1), m.group(2)
        n = int(raw) if raw.isdigit() else _NUMBER_WORDS[raw]
        unit_en = unit + ("" if n == 1 else "s")
        unit_hi = {"day": "दिन", "week": "हफ़्ते", "month": "महीने"}[unit]
        n_hi = "एक" if n == 1 else str(n)
        return f" for {n} {unit_en}", f"{n_hi} {unit_hi} तक"

    m = re.search(r"until (?:advised|told|your doctor|the doctor|review)[^.]*", low)
    if m:
        return " until your doctor says otherwise", "जब तक डॉक्टर अलग न कहें"
    return "", ""


def classify_instruction(line):
    """
    Returns (kind, en, hi, translated) where kind in dos|donts|warnings.
    For warnings, en/hi are lists of symptom strings.
    """
    low = line.lower()

    # ---- Warning signs: "Contact the hospital if ..." --------------------
    if re.search(r"\b(contact|call|visit|return|report|consult|seek|go to|reach|come|rush|emergency|immediately)\b", low) and re.search(r"\b(if|in case|when|should)\b", low):
        tail = re.split(r"\b(?:if|in case of|in case|when)\b", line, maxsplit=1, flags=re.I)
        if len(tail) == 2:
            symptoms_text = re.sub(r"(?i)\b(occurs?|occur|develops?|appears?|happens?|is noticed|are noticed|persists?|arises?)\b\.?$", "", tail[1]).strip()
            parts = [p for p in re.split(r",|\bor\b|\band\b|;", symptoms_text) if _clean(p)]
            en_list, hi_list = [], []
            for part in parts:
                en, hi = translate_symptom(part)
                if en and en not in en_list:
                    en_list.append(en)
                    hi_list.append(hi)
            if en_list:
                return "warnings", en_list, hi_list, True

    # ---- Things to avoid -------------------------------------------------
    m = re.match(r"(?i)^(?:please\s+)?(?:avoid|do not|don'?t|refrain from|limit|no)\s+(.*)$", line)
    if m:
        body = m.group(1)
        suffix_en, suffix_hi = _duration_suffix(body.lower())
        body_core = re.split(r"(?i)\s+for\b|\s+until\b|\s+unless\b", body)[0]
        body_core = re.sub(r"(?i)^(?:eating|taking|doing|having|drinking)\s+", "", body_core)
        translated = _translate_objects(body_core, AVOID_OBJECTS)
        if translated:
            en_list, hi_list = translated
            return ("donts",
                    f"Avoid {_join_en(en_list)}{suffix_en}.",
                    f"{suffix_hi.strip() + ' ' if suffix_hi else ''}{_hi_before_se(_join_hi(hi_list))} से बचें।",
                    True)
        return "donts", _cap(line.rstrip(".")) + ".", _cap(line.rstrip(".")) + ".", False

    # ---- Monitor / check -------------------------------------------------
    m = re.match(r"(?i)^(?:monitor|check|measure|record|keep (?:a )?(?:check|track) of|note)\s+(?:your\s+|the\s+)?(.*)$", line)
    if m:
        body = m.group(1)
        freq_en = freq_hi = ""
        for pat, en, hi in _FREQUENCY:
            if re.search(pat, body.lower()):
                if en:
                    freq_en, freq_hi = f" {en}", f"{hi} "
                break
        else:
            fm = re.search(r"every (\d+) hours?", body.lower())
            if fm:
                freq_en, freq_hi = f" every {fm.group(1)} hours", f"हर {fm.group(1)} घंटे में "
        body_core = re.split(r"(?i)\s+(?:once|twice|daily|every|three times|each)\b", body)[0]
        translated = _translate_objects(body_core, MONITOR_OBJECTS)
        if translated:
            en_list, hi_list = translated
            return ("dos",
                    f"Check {_join_en(en_list)}{freq_en}.",
                    f"{freq_hi}{_join_hi(hi_list)} जाँचें।",
                    True)

    # ---- Fixed phrases ---------------------------------------------------
    unless_en = unless_hi = ""
    if re.search(r"unless (?:otherwise )?(?:advised|told|restricted|instructed)[^.]*", low):
        unless_en = ", unless your doctor has told you otherwise"
        unless_hi = ", जब तक डॉक्टर ने मना न किया हो"

    phrases = [
        (r"drink (?:adequate|sufficient|plenty of|enough|lots of|more)\s*(?:amounts? of )?(?:fluids?|water|liquids?)",
         "Drink enough water and fluids" + unless_en + ".", "पर्याप्त पानी और तरल पदार्थ पिएँ" + unless_hi + "।"),
        (r"(?:take|continue|use) (?:your |all |the )?(?:prescribed )?(?:medicines?|medications?|tablets?|drugs?)[^.]*(?:as prescribed|according to|as advised|as directed|on time|regularly|schedule)|take (?:medicines?|medications?) as prescribed",
         "Take your medicines exactly as prescribed.", "दवाइयाँ डॉक्टर के बताए अनुसार ही लें।"),
        (r"complete (?:the )?(?:full |entire )?course",
         "Complete the full course of medicines.", "दवाओं का पूरा कोर्स पूरा करें।"),
        (r"(?:take )?(?:adequate|plenty of|enough|sufficient|complete|bed) rest|^rest\b|get (?:some )?rest",
         "Get enough rest.", "पर्याप्त आराम करें।"),
        (r"keep (?:the )?(?:wound|dressing|incision|surgical site|stitches)[^.]*(?:clean|dry)",
         "Keep the wound clean and dry.", "घाव को साफ़ और सूखा रखें।"),
        (r"change (?:the )?dressing",
         "Change the wound dressing as shown by the nurse.", "नर्स के बताए अनुसार घाव की पट्टी बदलें।"),
        (r"(?:light |gentle )?walk(?:ing)?",
         "Light walking is good for recovery.", "रिकवरी के लिए हल्की सैर फ़ायदेमंद है।"),
        (r"low[- ]salt diet|reduce salt|less salt|salt[- ]restrict",
         "Eat food with less salt.", "कम नमक वाला खाना खाएँ।"),
        (r"diabetic diet|sugar[- ]free|low[- ]sugar|control sugar",
         "Follow a diet low in sugar.", "कम शुगर वाला खाना खाएँ।"),
        (r"(?:healthy|balanced|light|soft|nutritious|easily digestible) diet|eat (?:healthy|light|soft|fresh)",
         "Eat healthy, light, home-cooked food.", "हल्का, पौष्टिक और घर का बना खाना खाएँ।"),
        (r"physiotherapy|physio|exercises? as (?:taught|shown|advised)",
         "Do your physiotherapy exercises as shown.", "फ़िज़ियोथेरेपी की कसरतें बताए अनुसार करें।"),
        (r"(?:wash|sanitize|clean) (?:your )?hands",
         "Wash your hands regularly.", "हाथ नियमित रूप से धोएँ।"),
        (r"wear (?:a )?mask",
         "Wear a mask in crowded places.", "भीड़ वाली जगहों पर मास्क पहनें।"),
        (r"(?:quit|stop) smoking|stop alcohol",
         "Stay away from smoking and alcohol.", "धूम्रपान और शराब से दूर रहें।"),
        (r"attend (?:all )?follow[- ]?up|come for (?:a )?review|keep (?:your )?(?:follow[- ]?up )?appointments?",
         "Go to all your follow-up visits.", "सभी फॉलो-अप जाँच पर जाएँ।"),
        (r"elevate|keep (?:the )?(?:leg|arm|limb) (?:raised|up)",
         "Keep the affected limb raised to reduce swelling.", "सूजन कम करने के लिए प्रभावित अंग को ऊँचा रखें।"),
        (r"sleep", "Get enough sleep.", "पर्याप्त नींद लें।"),
    ]
    for pat, en, hi in phrases:
        if re.search(pat, low):
            return "dos", en, hi, True

    # ---- Unknown: keep the original wording --------------------------------
    original = _cap(line.rstrip(".")) + "."
    return "dos", original, original, False


# ============================================================
# DIAGNOSIS
# ============================================================

def explain_diagnosis(text, sections):
    source = sections.get("diagnosis") or ""
    summary_text = _clean(source)
    search_in = source if source.strip() else text

    found = []
    used_spans = []
    for pattern, info in GLOSSARY:
        m = re.search(rf"(?i)(?<![A-Za-z]){pattern}(?![A-Za-z])", search_in)
        if not m:
            continue
        # don't let "surgery" inside a more specific term double up
        if any(s <= m.start() < e for s, e in used_spans):
            continue
        used_spans.append((m.start(), m.end()))
        found.append(info)

    # Post-operative generic entry is noisy when a specific surgery term already matched.
    if len(found) > 1:
        found = [f for f in found if f["en"][0] != "Recovery after surgery"] or found

    stable = bool(re.search(r"(?i)\b(stable|improved|recovering|satisfactory)\b", source))

    first_sentence = re.split(r"(?<=[a-z0-9\)])\.\s", summary_text)[0] if summary_text else ""
    return found[:4], _clean(first_sentence), stable


# ============================================================
# MAIN ENTRY POINT
# ============================================================

def explain_report(text, today=None):
    text = (text or "").replace("\x00", "")
    if not text.strip():
        return {"status": "no_data"}

    sections = split_sections(text)
    patient = extract_patient_info(text)
    medicines_raw = extract_medicines(text, sections)
    followups = extract_followups(text, sections, patient.get("discharge_date"))

    instruction_source = sections.get("instructions", "")
    instruction_lines = _split_instruction_lines(instruction_source)

    dos = {"en": [], "hi": []}
    donts = {"en": [], "hi": []}
    warnings = {"en": [], "hi": []}
    untranslated = 0
    original_only = set()

    def add(target, en, hi):
        if en not in target["en"]:
            target["en"].append(en)
            target["hi"].append(hi)

    for line in instruction_lines:
        if re.match(r"(?i)^(review|follow[- ]?up|next visit|revisit|appointment)\b", line):
            continue  # handled under follow-ups
        kind, en, hi, translated = classify_instruction(line)
        if not translated:
            untranslated += 1
            if kind != "warnings":
                original_only.add(en)
        if kind == "warnings":
            for e, h in zip(en, hi):
                add(warnings, _cap(e), h)
        elif kind == "donts":
            add(donts, en, hi)
        else:
            add(dos, en, hi)

    diagnosis_found, diagnosis_text, stable = explain_diagnosis(text, sections)

    doc_type = "discharge_summary" if re.search(r"(?i)discharge", text) else (
        "prescription" if re.search(r"(?i)prescription|\brx\b", text) else "medical_document")

    result = {"status": "ok", "document_type": doc_type, "untranslated_instructions": untranslated}

    for lang in ("en", "hi"):
        diag_items = [{"term": d[lang][0], "meaning": d[lang][1]} for d in diagnosis_found]
        meds = [describe_medicine(m, lang) for m in medicines_raw]

        # ---- Summary paragraph -------------------------------------------
        bits = []
        name = patient.get("name")
        adm = format_date(patient.get("admission_date"), lang)
        dis = format_date(patient.get("discharge_date"), lang)
        hospital = patient.get("hospital")

        if lang == "hi":
            if name and (adm or dis):
                stay = f"{name} जी, आप "
                if hospital:
                    stay += f"{hospital} में "
                if adm and dis:
                    stay += f"{adm} से {dis} तक भर्ती रहे।"
                elif dis:
                    stay += f"{dis} को अस्पताल से घर भेजे गए।"
                else:
                    stay += f"{adm} को भर्ती हुए।"
                bits.append(stay)
            if diag_items:
                bits.append("मुख्य समस्या: " + "; ".join(d["term"] for d in diag_items) + "।")
            elif diagnosis_text:
                bits.append(f"रिपोर्ट में निदान: {diagnosis_text}।")
            if stable:
                bits.append("अस्पताल से छुट्टी के समय आपकी हालत स्थिर थी।")
            counts = []
            if meds:
                counts.append(f"{len(meds)} दवा" if len(meds) == 1 else f"{len(meds)} दवाइयाँ")
            if followups:
                counts.append(f"{len(followups)} फॉलो-अप")
            if counts:
                bits.append("आपके लिए " + " और ".join(counts) + " लिखी गई हैं।")
            if warnings["hi"]:
                bits.append("नीचे दिए ख़तरे के संकेत दिखें तो तुरंत डॉक्टर या अस्पताल से संपर्क करें।")
        else:
            if name and (adm or dis):
                stay = f"{name}, you were "
                if hospital:
                    stay += f"at {hospital} "
                if adm and dis:
                    stay += f"from {adm} to {dis}."
                elif dis:
                    stay += f"discharged on {dis}."
                else:
                    stay += f"admitted on {adm}."
                bits.append(stay[0].upper() + stay[1:])
            if diag_items:
                bits.append("Main problem: " + "; ".join(d["term"] for d in diag_items) + ".")
            elif diagnosis_text:
                bits.append(f"Diagnosis in the report: {diagnosis_text}.")
            if stable:
                bits.append("You were stable when you left the hospital.")
            counts = []
            if meds:
                counts.append(f"{len(meds)} medicine" + ("" if len(meds) == 1 else "s"))
            if followups:
                counts.append(f"{len(followups)} follow-up" + ("" if len(followups) == 1 else "s"))
            if counts:
                bits.append("Your plan has " + " and ".join(counts) + ".")
            if warnings["en"]:
                bits.append("Contact your doctor or hospital straight away if you notice any of the warning signs below.")

        result[lang] = {
            "summary": " ".join(bits),
            "patient": {
                "name": name,
                "age": patient.get("age"),
                "hospital": hospital,
                "admission_date": adm,
                "discharge_date": dis,
                "doctor": patient.get("doctor"),
            },
            "diagnosis": diag_items,
            "diagnosis_text": diagnosis_text,
            "medicines": meds,
            "followups": [
                {"title": f["title"], "date": f["date"], "approximate": f["approximate"]}
                for f in followups
            ],
            "dos": dos[lang],
            "donts": donts[lang],
            "original_only": [t for t in (dos[lang] + donts[lang]) if t in original_only],
            "warning_signs": warnings[lang],
            "disclaimer": DISCLAIMER[lang],
        }

    result["found_anything"] = bool(
        medicines_raw or followups or diagnosis_found or dos["en"] or donts["en"] or warnings["en"]
    )

    # Clean, language-neutral lists used to pre-fill the editable care plan.
    result["structured"] = {
        "medicines": medicines_raw,
        "followups": [{"title": f["title"], "date": f["date"]} for f in followups],
        "instructions": dos["en"] + donts["en"],
    }

    return result


# ============================================================
# Helpers for other routes (medicines list etc.)
# ============================================================

def localize_schedule_text(raw, lang):
    """
    Localize a stored schedule such as 'Once daily after breakfast · 30 days'.
    Unknown wording is returned unchanged.
    """
    raw = (raw or "").strip()
    if not raw:
        return ""

    duration = ""
    m = _DURATION_RE.search(raw)
    if m:
        duration = f"{m.group(1)} {m.group(2).lower()}"
        raw = (raw[:m.start()] + " " + raw[m.end():]).strip(" ·-,;")

    parts = [localize_schedule(raw, lang)] if raw else []
    if duration:
        parts.append(localize_duration(duration, lang))
    return " · ".join(p for p in parts if p)


def medicine_to_dict(medicine):
    """Medicine row + English/Hindi versions of its schedule."""
    return {
        "id": medicine.id,
        "user_id": medicine.user_id,
        "name": medicine.name,
        "dosage": medicine.dosage,
        "schedule": medicine.schedule,
        "taken": medicine.taken,
        "schedule_en": localize_schedule_text(medicine.schedule, "en"),
        "schedule_hi": localize_schedule_text(medicine.schedule, "hi"),
    }
