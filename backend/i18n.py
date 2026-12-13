"""Every phrase Vaido speaks or shows, in Telugu, Hindi, English and Kannada.

Medical answers are built ONLY from these templates + prescription.json.
The LLM never writes what the patient hears.

NOTE: te / hi / kn text was written by the build team — native speaker to verify.
"""

LANGS = {
    "te": {"code": "te-IN", "name": "తెలుగు", "english": "Telugu"},
    "hi": {"code": "hi-IN", "name": "हिन्दी", "english": "Hindi"},
    "en": {"code": "en-IN", "name": "English", "english": "English"},
    "kn": {"code": "kn-IN", "name": "ಕನ್ನಡ", "english": "Kannada"},
}
DEFAULT_LANG = "te"

CONJ = {
    "and": {"en": "and", "te": "మరియు", "hi": "और", "kn": "ಮತ್ತು"},
    "or": {"en": "or", "te": "లేదా", "hi": "या", "kn": "ಅಥವಾ"},
}

FOOD = {
    "after": {"en": "after food", "te": "భోజనం తర్వాత", "hi": "खाने के बाद", "kn": "ಊಟದ ನಂತರ"},
    "before": {"en": "before food", "te": "భోజనానికి ముందు", "hi": "खाने से पहले", "kn": "ಊಟಕ್ಕೆ ಮುಂಚೆ"},
    "any": {
        "en": "before or after food, either is fine",
        "te": "భోజనానికి ముందు లేదా తర్వాత, ఎప్పుడైనా పర్వాలేదు",
        "hi": "खाने से पहले या बाद, कभी भी ठीक है",
        "kn": "ಊಟಕ್ಕೆ ಮುಂಚೆ ಅಥವಾ ನಂತರ, ಯಾವಾಗಲಾದರೂ ಪರವಾಗಿಲ್ಲ",
    },
}

# Part of day, used to say times naturally ("రాత్రి 8 గంటలకు", "रात 8 बजे").
DAYPART = {
    "morning": {"en": "AM", "te": "ఉదయం", "hi": "सुबह", "kn": "ಬೆಳಿಗ್ಗೆ"},
    "afternoon": {"en": "PM", "te": "మధ్యాహ్నం", "hi": "दोपहर", "kn": "ಮಧ್ಯಾಹ್ನ"},
    "evening": {"en": "PM", "te": "సాయంత్రం", "hi": "शाम", "kn": "ಸಂಜೆ"},
    "night": {"en": "PM", "te": "రాత్రి", "hi": "रात", "kn": "ರಾತ್ರಿ"},
}

# Spoken phrases. {placeholders} are filled by schedule.py.
PHRASES = {
    "say_language": {
        "en": "Say or tap your language.",
        "te": "మీ భాష చెప్పండి, లేదా నొక్కండి.",
        "hi": "अपनी भाषा बोलिए, या दबाइए.",
        "kn": "ನಿಮ್ಮ ಭಾಷೆ ಹೇಳಿ, ಅಥವಾ ಒತ್ತಿ.",
    },
    "welcome": {
        "en": "Namaste, {patient}. I am Vaido. I will help you with your medicines.",
        "te": "నమస్కారం {patient}. నేను వైదో. మీ మందుల గురించి నేను మీకు చెబుతాను.",
        "hi": "नमस्ते {patient}. मैं वैदो हूँ. आपकी दवाइयों में मैं आपकी मदद करूँगी.",
        "kn": "ನಮಸ್ಕಾರ {patient}. ನಾನು ವೈದೋ. ನಿಮ್ಮ ಮಾತ್ರೆಗಳ ಬಗ್ಗೆ ನಾನು ಹೇಳುತ್ತೇನೆ.",
    },
    "reminder_one": {
        "en": "It's {time}. Time for the {meds}, {food}. Have you taken it?",
        "te": "ఇప్పుడు {time}. {meds} వేసుకునే సమయం అయింది, {food}. వేసుకున్నారా?",
        "hi": "अभी {time} हैं. {meds} लेने का समय हो गया है, {food}. क्या आपने ले ली?",
        "kn": "ಈಗ {time}. {meds} ತೆಗೆದುಕೊಳ್ಳುವ ಸಮಯ, {food}. ತೆಗೆದುಕೊಂಡಿರಾ?",
    },
    "reminder_many": {
        "en": "It's {time}. Time for the {meds}, {food}. Have you taken them?",
        "te": "ఇప్పుడు {time}. {meds} వేసుకునే సమయం అయింది, {food}. వేసుకున్నారా?",
        "hi": "अभी {time} हैं. {meds} लेने का समय हो गया है, {food}. क्या आपने ले लीं?",
        "kn": "ಈಗ {time}. {meds} ತೆಗೆದುಕೊಳ್ಳುವ ಸಮಯ, {food}. ತೆಗೆದುಕೊಂಡಿರಾ?",
    },
    "reminder_mixed": {
        "en": "It's {time}. Time for the {meds}. Have you taken them?",
        "te": "ఇప్పుడు {time}. {meds} వేసుకునే సమయం అయింది. వేసుకున్నారా?",
        "hi": "अभी {time} हैं. {meds} लेने का समय हो गया है. क्या आपने ले लीं?",
        "kn": "ಈಗ {time}. {meds} ತೆಗೆದುಕೊಳ್ಳುವ ಸಮಯ. ತೆಗೆದುಕೊಂಡಿರಾ?",
    },
    "confirm_taken": {
        "en": "You said you took them. Is that right?",
        "te": "మీరు వేసుకున్నాను అన్నారు. సరేనా?",
        "hi": "आपने कहा कि आपने ले ली है. सही है?",
        "kn": "ನೀವು ತೆಗೆದುಕೊಂಡೆ ಎಂದಿರಿ. ಸರಿಯಾ?",
    },
    "confirm_missed": {
        "en": "You said you have not taken them yet. Is that right?",
        "te": "మీరు ఇంకా వేసుకోలేదు అన్నారు. సరేనా?",
        "hi": "आपने कहा कि अभी नहीं ली है. सही है?",
        "kn": "ನೀವು ಇನ್ನೂ ತೆಗೆದುಕೊಂಡಿಲ್ಲ ಎಂದಿರಿ. ಸರಿಯಾ?",
    },
    "reask": {
        "en": "Okay. Have you taken your medicines? Please say yes or no.",
        "te": "సరే. మందులు వేసుకున్నారా? అవును లేదా లేదు అని చెప్పండి.",
        "hi": "ठीक है. क्या आपने दवा ले ली? हाँ या नहीं बोलिए.",
        "kn": "ಸರಿ. ಮಾತ್ರೆ ತೆಗೆದುಕೊಂಡಿರಾ? ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ.",
    },
    "logged_taken": {
        "en": "Very good. I have noted it.",
        "te": "చాలా మంచిది. నేను రాసుకున్నాను.",
        "hi": "बहुत अच्छा. मैंने लिख लिया है.",
        "kn": "ತುಂಬಾ ಒಳ್ಳೆಯದು. ನಾನು ಬರೆದುಕೊಂಡೆ.",
    },
    "logged_missed": {
        "en": "Please take them now, {food}. I'll ask again in 15 minutes.",
        "te": "దయచేసి ఇప్పుడే వేసుకోండి, {food}. 15 నిమిషాల తర్వాత మళ్ళీ అడుగుతాను.",
        "hi": "कृपया अभी ले लीजिए, {food}. मैं 15 मिनट बाद फिर पूछूँगी.",
        "kn": "ದಯವಿಟ್ಟು ಈಗಲೇ ತೆಗೆದುಕೊಳ್ಳಿ, {food}. 15 ನಿಮಿಷದ ನಂತರ ಮತ್ತೆ ಕೇಳುತ್ತೇನೆ.",
    },
    "not_caught": {
        "en": "Sorry, I didn't catch that. Please say it again, or tap the button.",
        "te": "క్షమించండి, నాకు వినిపించలేదు. మళ్ళీ చెప్పండి, లేదా బటన్ నొక్కండి.",
        "hi": "माफ़ कीजिए, मैं सुन नहीं पाई. फिर से बोलिए, या बटन दबाइए.",
        "kn": "ಕ್ಷಮಿಸಿ, ನನಗೆ ಕೇಳಿಸಲಿಲ್ಲ. ಮತ್ತೆ ಹೇಳಿ, ಅಥವಾ ಬಟನ್ ಒತ್ತಿ.",
    },
    "tap_only": {
        "en": "That's okay. Please tap a button below.",
        "te": "పర్వాలేదు. కింద ఉన్న బటన్ నొక్కండి.",
        "hi": "कोई बात नहीं. नीचे वाला बटन दबाइए.",
        "kn": "ಪರವಾಗಿಲ್ಲ. ಕೆಳಗಿನ ಬಟನ್ ಒತ್ತಿ.",
    },
    "out_of_scope": {
        "en": "I can only help with this prescription. Please ask your pharmacist or doctor.",
        "te": "నేను ఈ ప్రిస్క్రిప్షన్ గురించి మాత్రమే చెప్పగలను. దయచేసి మీ ఫార్మసిస్ట్ లేదా డాక్టర్‌ని అడగండి.",
        "hi": "मैं सिर्फ़ इस पर्चे के बारे में बता सकती हूँ. कृपया अपने फ़ार्मासिस्ट या डॉक्टर से पूछिए.",
        "kn": "ನಾನು ಈ ಪ್ರಿಸ್ಕ್ರಿಪ್ಷನ್ ಬಗ್ಗೆ ಮಾತ್ರ ಹೇಳಬಲ್ಲೆ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ ಅಥವಾ ಡಾಕ್ಟರ್‌ರನ್ನು ಕೇಳಿ.",
    },
    "unclear": {
        "en": "Sorry, I didn't understand. You can ask, for example: which tablet at night?",
        "te": "క్షమించండి, అర్థం కాలేదు. ఉదాహరణకు: రాత్రి ఏ మాత్ర? అని అడగండి.",
        "hi": "माफ़ कीजिए, समझ नहीं आया. जैसे पूछिए: रात को कौन सी गोली?",
        "kn": "ಕ್ಷಮಿಸಿ, ಅರ್ಥವಾಗಲಿಲ್ಲ. ಉದಾಹರಣೆಗೆ: ರಾತ್ರಿ ಯಾವ ಮಾತ್ರೆ? ಎಂದು ಕೇಳಿ.",
    },
    "clarify": {
        "en": "Do you mean the {options}?",
        "te": "{options}? ఏ మందు గురించి అడుగుతున్నారు?",
        "hi": "{options}? आप किस दवा के बारे में पूछ रहे हैं?",
        "kn": "{options}? ಯಾವುದರ ಬಗ್ಗೆ ಕೇಳುತ್ತಿದ್ದೀರಿ?",
    },
    "ans_which_at_time": {
        "en": "{time}, take the {meds}, {food}.",
        "te": "{time} {meds} వేసుకోవాలి, {food}.",
        "hi": "{time} {meds} लेनी है, {food}.",
        "kn": "{time} {meds} ತೆಗೆದುಕೊಳ್ಳಿ, {food}.",
    },
    "ans_which_at_time_mixed": {
        "en": "{time}, take the {meds}.",
        "te": "{time} {meds} వేసుకోవాలి.",
        "hi": "{time} {meds} लेनी है.",
        "kn": "{time} {meds} ತೆಗೆದುಕೊಳ್ಳಿ.",
    },
    "ans_none_at_time": {
        "en": "There is no medicine {time}.",
        "te": "{time} మందులు ఏమీ లేవు.",
        "hi": "{time} कोई दवा नहीं है.",
        "kn": "{time} ಯಾವ ಮಾತ್ರೆಯೂ ಇಲ್ಲ.",
    },
    "ans_food": {
        "en": "Take the {meds} {food}.",
        "te": "{meds} {food} వేసుకోండి.",
        "hi": "{meds} {food} लीजिए.",
        "kn": "{meds} {food} ತೆಗೆದುಕೊಳ್ಳಿ.",
    },
    "ans_food_any": {
        "en": "You can take the {meds} before or after food, either is fine.",
        "te": "{meds} భోజనానికి ముందు లేదా తర్వాత, ఎప్పుడైనా వేసుకోవచ్చు.",
        "hi": "{meds} खाने से पहले या बाद, कभी भी ले सकते हैं.",
        "kn": "{meds} ಊಟಕ್ಕೆ ಮುಂಚೆ ಅಥವಾ ನಂತರ, ಯಾವಾಗ ಬೇಕಾದರೂ ತೆಗೆದುಕೊಳ್ಳಬಹುದು.",
    },
    "ans_purpose": {
        "en": "The {med} is for {purpose}.",
        "te": "{med} {purpose} కోసం.",
        "hi": "{med} {purpose} के लिए है.",
        "kn": "{med} ಅನ್ನು {purpose} ಗಾಗಿ ಕೊಟ್ಟಿದ್ದಾರೆ.",
    },
    "ans_days_course": {
        "en": "Take the {med} for {days} days in total. {left} days left, including today.",
        "te": "{med} మొత్తం {days} రోజులు వేసుకోవాలి. ఈ రోజుతో కలిపి ఇంకా {left} రోజులు.",
        "hi": "{med} कुल {days} दिन लेना है. आज मिलाकर {left} दिन बाकी हैं.",
        "kn": "{med} ಒಟ್ಟು {days} ದಿನ ತೆಗೆದುಕೊಳ್ಳಬೇಕು. ಇಂದು ಸೇರಿ ಇನ್ನೂ {left} ದಿನ ಇದೆ.",
    },
    "ans_days_done": {
        "en": "The {days}-day course of the {med} is finished.",
        "te": "{med} {days} రోజుల కోర్సు పూర్తయింది.",
        "hi": "{med} का {days} दिन का कोर्स पूरा हो गया है.",
        "kn": "{med} {days} ದಿನದ ಕೋರ್ಸ್ ಮುಗಿದಿದೆ.",
    },
    "ans_days_ongoing": {
        "en": "The {med} is a daily medicine. Keep taking it every day, as your doctor said.",
        "te": "{med} రోజూ వేసుకునే మందు. డాక్టర్ చెప్పినట్లు రోజూ వేసుకోండి.",
        "hi": "{med} रोज़ की दवा है. डॉक्टर के कहे अनुसार रोज़ लीजिए.",
        "kn": "{med} ದಿನಾ ತೆಗೆದುಕೊಳ್ಳುವ ಮಾತ್ರೆ. ಡಾಕ್ಟರ್ ಹೇಳಿದಂತೆ ದಿನಾ ತೆಗೆದುಕೊಳ್ಳಿ.",
    },
    "ans_missed_dose": {
        "en": "If you missed a dose, please ask your pharmacist or doctor before taking anything extra.",
        "te": "మందు మిస్ అయితే, అదనంగా వేసుకునే ముందు మీ ఫార్మసిస్ట్ లేదా డాక్టర్‌ని అడగండి.",
        "hi": "अगर कोई ख़ुराक छूट गई है, तो ज़्यादा लेने से पहले अपने फ़ार्मासिस्ट या डॉक्टर से पूछिए.",
        "kn": "ಮಾತ್ರೆ ತಪ್ಪಿದರೆ, ಹೆಚ್ಚು ತೆಗೆದುಕೊಳ್ಳುವ ಮೊದಲು ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ ಅಥವಾ ಡಾಕ್ಟರ್‌ರನ್ನು ಕೇಳಿ.",
    },
    "med_intro": {
        "en": "The {look}. This is {name} {strength}, for {purpose}. Take one {times}, {food}. {duration}",
        "te": "{look}. ఇది {name} {strength}, {purpose} కోసం. {times} ఒకటి చొప్పున వేసుకోండి, {food}. {duration}",
        "hi": "{look}. यह {name} {strength} है, {purpose} के लिए. {times} एक-एक लीजिए, {food}. {duration}",
        "kn": "{look}. ಇದು {name} {strength}, {purpose} ಗಾಗಿ. {times} ಒಂದೊಂದು ತೆಗೆದುಕೊಳ್ಳಿ, {food}. {duration}",
    },
    "duration_ongoing": {"en": "Every day.", "te": "ప్రతి రోజూ.", "hi": "हर रोज़.", "kn": "ಪ್ರತಿ ದಿನ."},
    "duration_course": {
        "en": "For {days} days only. {left} days left.",
        "te": "{days} రోజులు మాత్రమే. ఇంకా {left} రోజులు.",
        "hi": "सिर्फ़ {days} दिन. {left} दिन बाकी.",
        "kn": "{days} ದಿನ ಮಾತ್ರ. ಇನ್ನೂ {left} ದಿನ.",
    },
    "listen_intro": {
        "en": "You have {n} medicines. After each one, say next, or repeat.",
        "te": "మీకు {n} మందులు ఉన్నాయి. ప్రతి దాని తర్వాత, తర్వాత అని లేదా మళ్ళీ అని చెప్పండి.",
        "hi": "आपकी {n} दवाइयाँ हैं. हर एक के बाद अगला, या फिर से, बोलिए.",
        "kn": "ನಿಮಗೆ {n} ಮಾತ್ರೆಗಳಿವೆ. ಪ್ರತಿಯೊಂದರ ನಂತರ ಮುಂದೆ, ಅಥವಾ ಮತ್ತೆ, ಎಂದು ಹೇಳಿ.",
    },
    "listen_done": {
        "en": "That's all your medicines.",
        "te": "మీ మందులు అన్నీ ఇవే.",
        "hi": "बस, यही आपकी सारी दवाइयाँ हैं.",
        "kn": "ನಿಮ್ಮ ಎಲ್ಲಾ ಮಾತ್ರೆಗಳು ಇಷ್ಟೇ.",
    },
    "phone_keys_yesno": {
        "en": "Say yes or no. Or press 1 for yes, 2 for no.",
        "te": "అవును లేదా లేదు అని చెప్పండి. లేదా అవును అయితే 1, లేదు అయితే 2 నొక్కండి.",
        "hi": "हाँ या नहीं बोलिए. या हाँ के लिए 1, नहीं के लिए 2 दबाइए.",
        "kn": "ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ. ಅಥವಾ ಹೌದು ಎಂದರೆ 1, ಇಲ್ಲ ಎಂದರೆ 2 ಒತ್ತಿ.",
    },
    "phone_question": {
        "en": "Do you have a question about your medicines? Ask now. Or press 9 to end the call.",
        "te": "మీ మందుల గురించి ఏదైనా సందేహం ఉందా? ఇప్పుడు అడగండి. లేకపోతే కాల్ ముగించడానికి 9 నొక్కండి.",
        "hi": "अपनी दवाइयों के बारे में कोई सवाल है? अभी पूछिए. या कॉल ख़त्म करने के लिए 9 दबाइए.",
        "kn": "ನಿಮ್ಮ ಮಾತ್ರೆಗಳ ಬಗ್ಗೆ ಏನಾದರೂ ಪ್ರಶ್ನೆ ಇದೆಯಾ? ಈಗ ಕೇಳಿ. ಅಥವಾ ಕರೆ ಮುಗಿಸಲು 9 ಒತ್ತಿ.",
    },
    "phone_bye": {
        "en": "Thank you. Take care. Goodbye.",
        "te": "ధన్యవాదాలు. జాగ్రత్తగా ఉండండి. ఉంటాను.",
        "hi": "धन्यवाद. अपना ख़याल रखिए. नमस्ते.",
        "kn": "ಧನ್ಯವಾದಗಳು. ಜಾಗ್ರತೆಯಾಗಿರಿ. ಹೋಗಿ ಬರುತ್ತೇನೆ.",
    },
    "week_summary": {
        "en": "This week you took {taken} of {total} doses.",
        "te": "ఈ వారం {total} లో {taken} మోతాదులు వేసుకున్నారు.",
        "hi": "इस हफ़्ते आपने {total} में से {taken} ख़ुराक लीं.",
        "kn": "ಈ ವಾರ {total} ರಲ್ಲಿ {taken} ಡೋಸ್ ತೆಗೆದುಕೊಂಡಿದ್ದೀರಿ.",
    },
    "week_missed": {
        "en": "{missed} were missed.",
        "te": "{missed} మిస్ అయ్యాయి.",
        "hi": "{missed} छूट गईं.",
        "kn": "{missed} ತಪ್ಪಿವೆ.",
    },
    "week_perfect": {
        "en": "Well done, you did not miss any.",
        "te": "చాలా బాగుంది, ఒక్కటి కూడా మిస్ కాలేదు.",
        "hi": "बहुत बढ़िया, एक भी नहीं छूटी.",
        "kn": "ತುಂಬಾ ಚೆನ್ನಾಗಿದೆ, ಒಂದೂ ತಪ್ಪಿಲ್ಲ.",
    },
    "alert_repeat_miss": {
        "en": "{patient} missed the {med} twice in a row ({time}).",
        "te": "{patient} {med} వరుసగా రెండు సార్లు మిస్ అయ్యారు ({time}).",
        "hi": "{patient} की {med} लगातार दो बार छूट गई ({time}).",
        "kn": "{patient} ಅವರ {med} ಸತತ ಎರಡು ಬಾರಿ ತಪ್ಪಿದೆ ({time}).",
    },
    "alert_many_missed": {
        "en": "{patient} missed {count} doses in the last 2 days.",
        "te": "{patient} గత 2 రోజుల్లో {count} మోతాదులు మిస్ అయ్యారు.",
        "hi": "{patient} की पिछले 2 दिनों में {count} ख़ुराक छूट गईं.",
        "kn": "{patient} ಕಳೆದ 2 ದಿನಗಳಲ್ಲಿ {count} ಡೋಸ್ ತಪ್ಪಿಸಿದ್ದಾರೆ.",
    },
}

# On-screen labels (short; always shown next to an icon).
UI = {
    "tap_to_start": {"en": "Tap to start", "te": "ప్రారంభించడానికి నొక్కండి", "hi": "शुरू करने के लिए दबाइए", "kn": "ಪ್ರಾರಂಭಿಸಲು ಒತ್ತಿ"},
    "nav_meds": {"en": "Medicines", "te": "మందులు", "hi": "दवाइयाँ", "kn": "ಮಾತ್ರೆಗಳು"},
    "nav_checkin": {"en": "Dose time", "te": "మందు సమయం", "hi": "दवा का समय", "kn": "ಮಾತ್ರೆ ಸಮಯ"},
    "nav_ask": {"en": "Ask", "te": "అడగండి", "hi": "पूछिए", "kn": "ಕೇಳಿ"},
    "nav_week": {"en": "My week", "te": "నా వారం", "hi": "मेरा हफ़्ता", "kn": "ನನ್ನ ವಾರ"},
    "listen_all": {"en": "Listen", "te": "వినండి", "hi": "सुनिए", "kn": "ಕೇಳಿಸಿಕೊಳ್ಳಿ"},
    "repeat": {"en": "Repeat", "te": "మళ్ళీ", "hi": "फिर से", "kn": "ಮತ್ತೆ"},
    "next": {"en": "Next", "te": "తర్వాత", "hi": "अगला", "kn": "ಮುಂದೆ"},
    "stop": {"en": "Stop", "te": "ఆపండి", "hi": "रुकिए", "kn": "ನಿಲ್ಲಿಸಿ"},
    "yes": {"en": "Yes", "te": "అవును", "hi": "हाँ", "kn": "ಹೌದು"},
    "no": {"en": "No", "te": "లేదు", "hi": "नहीं", "kn": "ಇಲ್ಲ"},
    "pretend_time": {"en": "Pretend the time is", "te": "సమయం ఇది అనుకోండి", "hi": "मान लीजिए समय है", "kn": "ಸಮಯ ಇದು ಎಂದುಕೊಳ್ಳಿ"},
    "hold_to_talk": {"en": "Hold and speak", "te": "నొక్కి పట్టి మాట్లాడండి", "hi": "दबाकर बोलिए", "kn": "ಒತ್ತಿ ಹಿಡಿದು ಮಾತನಾಡಿ"},
    "listening": {"en": "Listening…", "te": "వింటున్నాను…", "hi": "सुन रही हूँ…", "kn": "ಕೇಳುತ್ತಿದ್ದೇನೆ…"},
    "thinking": {"en": "One moment…", "te": "ఒక్క క్షణం…", "hi": "एक पल…", "kn": "ಒಂದು ಕ್ಷಣ…"},
    "you_said": {"en": "You said", "te": "మీరు అన్నది", "hi": "आपने कहा", "kn": "ನೀವು ಹೇಳಿದ್ದು"},
    "try_saying": {"en": "Try asking", "te": "ఇలా అడగండి", "hi": "ऐसे पूछिए", "kn": "ಹೀಗೆ ಕೇಳಿ"},
    "ask_again_now": {"en": "15 minutes later: ask again", "te": "15 నిమిషాల తర్వాత: మళ్ళీ అడుగు", "hi": "15 मिनट बाद: फिर पूछो", "kn": "15 ನಿಮಿಷದ ನಂತರ: ಮತ್ತೆ ಕೇಳು"},
    "hear_summary": {"en": "How did I do?", "te": "నేను ఎలా చేశాను?", "hi": "मैंने कैसा किया?", "kn": "ನಾನು ಹೇಗೆ ಮಾಡಿದೆ?"},
    "taken": {"en": "Taken", "te": "వేసుకున్నారు", "hi": "ली", "kn": "ತೆಗೆದುಕೊಂಡರು"},
    "missed": {"en": "Missed", "te": "మిస్", "hi": "छूटी", "kn": "ತಪ್ಪಿದೆ"},
    "pending": {"en": "Not yet", "te": "ఇంకా లేదు", "hi": "अभी नहीं", "kn": "ಇನ್ನೂ ಇಲ್ಲ"},
    "today": {"en": "Today", "te": "ఈ రోజు", "hi": "आज", "kn": "ಇಂದು"},
    "no_doses": {"en": "No medicine at this time", "te": "ఈ సమయంలో మందు లేదు", "hi": "इस समय कोई दवा नहीं", "kn": "ಈ ಸಮಯದಲ್ಲಿ ಮಾತ್ರೆ ಇಲ್ಲ"},
    "days_left": {"en": "{n} days left", "te": "ఇంకా {n} రోజులు", "hi": "{n} दिन बाकी", "kn": "ಇನ್ನೂ {n} ದಿನ"},
    "every_day": {"en": "Every day", "te": "ప్రతి రోజూ", "hi": "हर रोज़", "kn": "ಪ್ರತಿ ದಿನ"},
    "food_after": {"en": "After food", "te": "భోజనం తర్వాత", "hi": "खाने के बाद", "kn": "ಊಟದ ನಂತರ"},
    "food_before": {"en": "Before food", "te": "భోజనానికి ముందు", "hi": "खाने से पहले", "kn": "ಊಟಕ್ಕೆ ಮುಂಚೆ"},
    "food_any": {"en": "Any time", "te": "ఎప్పుడైనా", "hi": "कभी भी", "kn": "ಯಾವಾಗಲಾದರೂ"},
    "family_notified": {"en": "Family has been told", "te": "కుటుంబానికి తెలియజేశాం", "hi": "परिवार को बता दिया है", "kn": "ಕುಟುಂಬಕ್ಕೆ ತಿಳಿಸಲಾಗಿದೆ"},
    "no_voice": {"en": "No {lang} voice in this browser: reading on screen", "te": "ఈ బ్రౌజర్‌లో తెలుగు గొంతు లేదు: తెరపై చదవండి", "hi": "इस ब्राउज़र में हिन्दी आवाज़ नहीं: स्क्रीन पर पढ़िए", "kn": "ಈ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಕನ್ನಡ ಧ್ವನಿ ಇಲ್ಲ: ಪರದೆಯ ಮೇಲೆ ಓದಿ"},
    "no_mic": {"en": "Voice input not available here: please tap", "te": "ఇక్కడ మైక్ పని చేయదు: బటన్ నొక్కండి", "hi": "यहाँ माइक नहीं चलता: बटन दबाइए", "kn": "ಇಲ್ಲಿ ಮೈಕ್ ಇಲ್ಲ: ಬಟನ್ ಒತ್ತಿ"},
    "your_turn": {"en": "Your turn: speak now", "te": "మీ వంతు: ఇప్పుడు మాట్లాడండి", "hi": "अब आप बोलिए", "kn": "ನಿಮ್ಮ ಸರದಿ: ಈಗ ಮಾತನಾಡಿ"},
    "hearing": {"en": "I'm listening…", "te": "వింటున్నాను…", "hi": "सुन रही हूँ…", "kn": "ಕೇಳುತ್ತಿದ್ದೇನೆ…"},
    "pharmacist_checked": {"en": "Checked by your pharmacist", "te": "మీ ఫార్మసిస్ట్ సరిచూశారు", "hi": "आपके फ़ार्मासिस्ट ने जाँचा है", "kn": "ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ ಪರಿಶೀಲಿಸಿದ್ದಾರೆ"},
    "tap_to_hear": {"en": "Tap a card to hear it", "te": "వినడానికి కార్డు నొక్కండి", "hi": "सुनने के लिए कार्ड दबाइए", "kn": "ಕೇಳಲು ಕಾರ್ಡ್ ಒತ್ತಿ"},
    "tap_or_hold": {"en": "Tap and speak", "te": "నొక్కి మాట్లాడండి", "hi": "दबाइए और बोलिए", "kn": "ಒತ್ತಿ ಮಾತನಾಡಿ"},
    "or_tap": {"en": "or tap", "te": "లేదా నొక్కండి", "hi": "या दबाइए", "kn": "ಅಥವಾ ಒತ್ತಿ"},
    "family_title": {"en": "{patient}'s medicines", "te": "{patient} మందులు", "hi": "{patient} की दवाइयाँ", "kn": "{patient} ಅವರ ಮಾತ್ರೆಗಳು"},
    "alerts": {"en": "Alerts", "te": "హెచ్చరికలు", "hi": "सूचनाएँ", "kn": "ಎಚ್ಚರಿಕೆಗಳು"},
    "no_alerts": {"en": "No alerts. All good.", "te": "హెచ్చరికలు లేవు. అంతా బాగుంది.", "hi": "कोई सूचना नहीं. सब ठीक है.", "kn": "ಯಾವ ಎಚ್ಚರಿಕೆಯೂ ಇಲ್ಲ. ಎಲ್ಲಾ ಚೆನ್ನಾಗಿದೆ."},
    "today_doses": {"en": "Today's doses", "te": "ఈ రోజు మోతాదులు", "hi": "आज की ख़ुराक", "kn": "ಇಂದಿನ ಡೋಸ್"},
    "this_week": {"en": "This week", "te": "ఈ వారం", "hi": "इस हफ़्ते", "kn": "ಈ ವಾರ"},
    "back": {"en": "Back", "te": "వెనక్కి", "hi": "वापस", "kn": "ಹಿಂದೆ"},
    "reset_demo": {"en": "Reset demo data", "te": "డెమో డేటా రీసెట్", "hi": "डेमो डेटा रीसेट", "kn": "ಡೆಮೊ ಡೇಟಾ ರೀಸೆಟ್"},
    "basic_phone": {"en": "Basic phone call demo", "te": "సాధారణ ఫోన్ కాల్ డెమో", "hi": "साधारण फ़ोन कॉल डेमो", "kn": "ಸಾಮಾನ್ಯ ಫೋನ್ ಕರೆ ಡೆಮೊ"},
    "basic_phone_note": {"en": "Works on any phone: the same check-in as a voice call with keypad answers.", "te": "ఏ ఫోన్‌లోనైనా పని చేస్తుంది: కాల్‌లో మాట్లాడి లేదా బటన్ నొక్కి జవాబు.", "hi": "किसी भी फ़ोन पर: कॉल पर बोलकर या बटन दबाकर जवाब.", "kn": "ಯಾವುದೇ ಫೋನ್‌ನಲ್ಲಿ: ಕರೆಯಲ್ಲಿ ಮಾತನಾಡಿ ಅಥವಾ ಬಟನ್ ಒತ್ತಿ ಉತ್ತರ."},
    "calling": {"en": "is calling…", "te": "కాల్ చేస్తోంది…", "hi": "कॉल कर रहा है…", "kn": "ಕರೆ ಮಾಡುತ್ತಿದೆ…"},
    "answer_call": {"en": "Answer", "te": "ఎత్తండి", "hi": "उठाइए", "kn": "ಎತ್ತಿ"},
    "decline_call": {"en": "Decline", "te": "వద్దు", "hi": "काटिए", "kn": "ಬೇಡ"},
    "end_call": {"en": "End call", "te": "కాల్ ముగించు", "hi": "कॉल ख़त्म", "kn": "ಕರೆ ಮುಗಿಸಿ"},
    "call_ended": {"en": "Call ended", "te": "కాల్ ముగిసింది", "hi": "कॉल ख़त्म हुई", "kn": "ಕರೆ ಮುಗಿಯಿತು"},
    "call_again": {"en": "Call again", "te": "మళ్ళీ కాల్", "hi": "फिर से कॉल", "kn": "ಮತ್ತೆ ಕರೆ"},
    "updated": {"en": "Updated", "te": "నవీకరించబడింది", "hi": "अपडेट", "kn": "ನವೀಕರಿಸಲಾಗಿದೆ"},
    "family": {"en": "Family", "te": "కుటుంబం", "hi": "परिवार", "kn": "ಕುಟುಂಬ"},
    "no_advice": {
        "en": "Vaido does not give medical advice. It repeats what your doctor and pharmacist decided.",
        "te": "వైదో వైద్య సలహా ఇవ్వదు. మీ డాక్టర్ మరియు ఫార్మసిస్ట్ నిర్ణయించినదే మళ్ళీ చెబుతుంది.",
        "hi": "वैदो कोई डॉक्टरी सलाह नहीं देता. यह वही दोहराता है जो आपके डॉक्टर और फ़ार्मासिस्ट ने तय किया है.",
        "kn": "ವೈದೋ ವೈದ್ಯಕೀಯ ಸಲಹೆ ನೀಡುವುದಿಲ್ಲ. ನಿಮ್ಮ ಡಾಕ್ಟರ್ ಮತ್ತು ಫಾರ್ಮಸಿಸ್ಟ್ ನಿರ್ಧರಿಸಿದ್ದನ್ನೇ ಮತ್ತೆ ಹೇಳುತ್ತದೆ.",
    },
    "phone_mode": {"en": "Basic phone", "te": "సాధారణ ఫోన్", "hi": "साधारण फ़ोन", "kn": "ಸಾಮಾನ್ಯ ಫೋನ್"},
}

# Vaido: what the patient hears at the counter and on calls. Built only from these templates plus the
# medicine rows the pharmacist confirmed. No dose advice, no disease name in a call's first sentence.
VAIDO = {
    "consent_line": {
        "en": "This is {pharmacy}. With your permission, we will call this phone to remind you about your medicines "
              "and refills. If you agree, we will also tell your family when needed. You can stop the calls any time "
              "by pressing 9 on any call. Is that okay?",
        "te": "ఇది {pharmacy}. మీ అనుమతితో, మీ మందులు మరియు రీఫిల్ గురించి గుర్తు చేయడానికి ఈ ఫోన్‌కు కాల్ చేస్తాము. "
              "మీరు ఒప్పుకుంటే, అవసరమైనప్పుడు మీ కుటుంబానికి కూడా తెలియజేస్తాము. ఏ కాల్‌లోనైనా 9 నొక్కి ఎప్పుడైనా ఆపవచ్చు. మీకు సరేనా?",
        "hi": "यह {pharmacy} है. आपकी अनुमति से, हम आपकी दवाइयों और रीफ़िल की याद दिलाने के लिए इस फ़ोन पर कॉल करेंगे. "
              "आप चाहें तो ज़रूरत पड़ने पर आपके परिवार को भी बताएँगे. किसी भी कॉल पर 9 दबाकर आप कभी भी रोक सकते हैं. क्या यह ठीक है?",
        "kn": "ಇದು {pharmacy}. ನಿಮ್ಮ ಅನುಮತಿಯೊಂದಿಗೆ, ನಿಮ್ಮ ಮಾತ್ರೆಗಳು ಮತ್ತು ರೀಫಿಲ್ ಬಗ್ಗೆ ನೆನಪಿಸಲು ಈ ಫೋನ್‌ಗೆ ಕರೆ ಮಾಡುತ್ತೇವೆ. "
              "ನೀವು ಒಪ್ಪಿದರೆ, ಅಗತ್ಯವಿದ್ದಾಗ ನಿಮ್ಮ ಕುಟುಂಬಕ್ಕೂ ತಿಳಿಸುತ್ತೇವೆ. ಯಾವುದೇ ಕರೆಯಲ್ಲಿ 9 ಒತ್ತಿ ಯಾವಾಗ ಬೇಕಾದರೂ ನಿಲ್ಲಿಸಬಹುದು. ನಿಮಗೆ ಸರಿಯೇ?",
    },
    "sched_intro": {
        "en": "{pharmacy}. Here is your medicine schedule, as your doctor and pharmacist decided.",
        "te": "{pharmacy}. మీ డాక్టర్ మరియు ఫార్మసిస్ట్ నిర్ణయించిన ప్రకారం, మీ మందుల వివరాలు ఇవి.",
        "hi": "{pharmacy}. आपके डॉक्टर और फ़ार्मासिस्ट ने जो तय किया है, उसके अनुसार आपकी दवाइयाँ ये हैं.",
        "kn": "{pharmacy}. ನಿಮ್ಮ ಡಾಕ್ಟರ್ ಮತ್ತು ಫಾರ್ಮಸಿಸ್ಟ್ ನಿರ್ಧರಿಸಿದಂತೆ, ನಿಮ್ಮ ಮಾತ್ರೆಗಳ ವಿವರ ಇಲ್ಲಿದೆ.",
    },
    "sched_med": {
        "en": "{name}: {times}, {food}, {duration}.",
        "te": "{name}: {times}, {food}, {duration}.",
        "hi": "{name}: {times}, {food}, {duration}.",
        "kn": "{name}: {times}, {food}, {duration}.",
    },
    "part_morning": {"en": "morning", "te": "ఉదయం", "hi": "सुबह", "kn": "ಬೆಳಿಗ್ಗೆ"},
    "part_afternoon": {"en": "afternoon", "te": "మధ్యాహ్నం", "hi": "दोपहर", "kn": "ಮಧ್ಯಾಹ್ನ"},
    "part_night": {"en": "night", "te": "రాత్రి", "hi": "रात", "kn": "ರಾತ್ರಿ"},
    "part_count": {"en": "{part}, {n} tablets", "te": "{part} {n} మాత్రలు", "hi": "{part} {n} गोलियाँ",
                   "kn": "{part} {n} ಮಾತ್ರೆಗಳು"},
    "every_day": {"en": "every day", "te": "ప్రతి రోజూ", "hi": "हर रोज़", "kn": "ಪ್ರತಿ ದಿನ"},
    "for_days": {"en": "for {n} days", "te": "{n} రోజుల పాటు", "hi": "{n} दिन तक", "kn": "{n} ದಿನಗಳವರೆಗೆ"},
    # Rule: antibiotics are always "exactly as prescribed for N days", never "stop when you feel better".
    "antibiotic_exact": {
        "en": "Take {name} exactly as your doctor prescribed, for {n} days.",
        "te": "{name} మీ డాక్టర్ రాసినట్లే సరిగ్గా {n} రోజులు వేసుకోండి.",
        "hi": "{name} डॉक्टर ने जैसा लिखा है, ठीक वैसे ही {n} दिन तक लीजिए.",
        "kn": "{name} ನಿಮ್ಮ ಡಾಕ್ಟರ್ ಬರೆದಂತೆಯೇ ಸರಿಯಾಗಿ {n} ದಿನ ತೆಗೆದುಕೊಳ್ಳಿ.",
    },
    "sched_outro_calls": {
        "en": "Vaido will call you on this phone. If you have a problem, press 2 on the call and your pharmacist "
              "will call you.",
        "te": "వైదో ఈ ఫోన్‌కు కాల్ చేస్తుంది. ఏదైనా సమస్య ఉంటే, కాల్‌లో 2 నొక్కండి, మీ ఫార్మసిస్ట్ మీకు కాల్ చేస్తారు.",
        "hi": "वैदो इस फ़ोन पर कॉल करेगा. कोई परेशानी हो तो कॉल पर 2 दबाइए, आपके फ़ार्मासिस्ट आपको कॉल करेंगे.",
        "kn": "ವೈದೋ ಈ ಫೋನ್‌ಗೆ ಕರೆ ಮಾಡುತ್ತದೆ. ಏನಾದರೂ ತೊಂದರೆ ಇದ್ದರೆ, ಕರೆಯಲ್ಲಿ 2 ಒತ್ತಿ, ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ ನಿಮಗೆ ಕರೆ ಮಾಡುತ್ತಾರೆ.",
    },
    "sched_outro_nocalls": {
        "en": "If anything is unclear, please ask your pharmacist.",
        "te": "ఏదైనా అర్థం కాకపోతే, దయచేసి మీ ఫార్మసిస్ట్‌ను అడగండి.",
        "hi": "कुछ भी समझ न आए तो कृपया अपने फ़ार्मासिस्ट से पूछिए.",
        "kn": "ಏನಾದರೂ ಅರ್ಥವಾಗದಿದ್ದರೆ, ದಯವಿಟ್ಟು ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ ಅವರನ್ನು ಕೇಳಿ.",
    },
    # ---- calls. Rule: open with pharmacy + pharmacist, say it is automated, no disease name in sentence one.
    "call_open": {
        "en": "Namaskaram, this is an automated call from {pharmacy}, on behalf of pharmacist {pharmacist}.",
        "te": "నమస్కారం, ఇది {pharmacy} నుండి ఆటోమేటిక్ కాల్, ఫార్మసిస్ట్ {pharmacist} తరపున.",
        "hi": "नमस्कार, यह {pharmacy} की तरफ़ से एक ऑटोमैटिक कॉल है, फ़ार्मासिस्ट {pharmacist} की ओर से.",
        "kn": "ನಮಸ್ಕಾರ, ಇದು {pharmacy} ಇಂದ ಸ್ವಯಂಚಾಲಿತ ಕರೆ, ಫಾರ್ಮಸಿಸ್ಟ್ {pharmacist} ಅವರ ಪರವಾಗಿ.",
    },
    "call_purpose_dose": {
        "en": "This is your medicine reminder.",
        "te": "ఇది మీ మందుల రిమైండర్.",
        "hi": "यह आपकी दवा की याद दिलाने वाली कॉल है.",
        "kn": "ಇದು ನಿಮ್ಮ ಮಾತ್ರೆಗಳ ನೆನಪಿನ ಕರೆ.",
    },
    "call_purpose_welcome": {
        "en": "You are now registered for reminder calls from your pharmacy.",
        "te": "మీ ఫార్మసీ నుండి రిమైండర్ కాల్స్‌కు మీరు ఇప్పుడు నమోదు అయ్యారు.",
        "hi": "अब आप अपनी फ़ार्मेसी की रिमाइंडर कॉल के लिए जुड़ गए हैं.",
        "kn": "ನಿಮ್ಮ ಫಾರ್ಮಸಿಯ ನೆನಪಿನ ಕರೆಗಳಿಗೆ ನೀವು ಈಗ ನೋಂದಾಯಿಸಿಕೊಂಡಿದ್ದೀರಿ.",
    },
    "menu_dose": {
        "en": "Press 1 if you took today's medicines. Press 2 if there is a problem. Press 3 to hear your schedule again.",
        "te": "ఈ రోజు మందులు వేసుకుంటే 1 నొక్కండి. ఏదైనా సమస్య ఉంటే 2 నొక్కండి. మీ మందుల వివరాలు మళ్ళీ వినడానికి 3 నొక్కండి.",
        "hi": "आज की दवाइयाँ ले लीं तो 1 दबाइए. कोई परेशानी है तो 2 दबाइए. अपनी दवाइयाँ फिर से सुनने के लिए 3 दबाइए.",
        "kn": "ಇಂದಿನ ಮಾತ್ರೆ ತೆಗೆದುಕೊಂಡಿದ್ದರೆ 1 ಒತ್ತಿ. ಏನಾದರೂ ತೊಂದರೆ ಇದ್ದರೆ 2 ಒತ್ತಿ. ನಿಮ್ಮ ಮಾತ್ರೆಗಳ ವಿವರ ಮತ್ತೆ ಕೇಳಲು 3 ಒತ್ತಿ.",
    },
    # ---- the welcome call: the patient's own consent first, then the standard menu (any key may be pressed)
    "welcome_consent_ask": {
        "en": "Your pharmacist has registered you for reminder calls. We will remind you to take your medicines, tell you "
              "before they finish, and help you reach your pharmacist. We do not give medical advice.",
        "te": "మీ ఫార్మసిస్ట్ మిమ్మల్ని రిమైండర్ కాల్స్‌కు నమోదు చేశారు. మందులు వేసుకోవాలని గుర్తు చేస్తాం, మందులు అయిపోయే "
              "ముందు చెబుతాం, మీ ఫార్మసిస్ట్‌తో మాట్లాడే వీలు కల్పిస్తాం. మేము వైద్య సలహా ఇవ్వము.",
        "hi": "आपके फ़ार्मासिस्ट ने आपको रिमाइंडर कॉल के लिए जोड़ा है. हम आपको दवा लेने की याद दिलाएँगे, दवा ख़त्म होने से "
              "पहले बताएँगे, और आपके फ़ार्मासिस्ट से बात करवाएँगे. हम कोई डॉक्टरी सलाह नहीं देते.",
        "kn": "ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ ನಿಮ್ಮನ್ನು ನೆನಪಿನ ಕರೆಗಳಿಗೆ ನೋಂದಾಯಿಸಿದ್ದಾರೆ. ಮಾತ್ರೆ ತೆಗೆದುಕೊಳ್ಳಲು ನೆನಪಿಸುತ್ತೇವೆ, ಮಾತ್ರೆ "
              "ಮುಗಿಯುವ ಮೊದಲು ತಿಳಿಸುತ್ತೇವೆ, ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ ಜೊತೆ ಮಾತನಾಡಲು ಸಹಾಯ ಮಾಡುತ್ತೇವೆ. ನಾವು ವೈದ್ಯಕೀಯ ಸಲಹೆ ನೀಡುವುದಿಲ್ಲ.",
    },
    "menu_consent": {
        "en": "To agree to these calls, press 1. To hear this again, press 2. If you do not want any calls, press 9.",
        "te": "ఈ కాల్స్‌కు మీరు ఒప్పుకుంటే 1 నొక్కండి. మళ్ళీ వినడానికి 2 నొక్కండి. కాల్స్ వద్దనుకుంటే 9 నొక్కండి.",
        "hi": "इन कॉल के लिए आप सहमत हैं तो 1 दबाइए. फिर से सुनने के लिए 2 दबाइए. कोई कॉल नहीं चाहिए तो 9 दबाइए.",
        "kn": "ಈ ಕರೆಗಳಿಗೆ ನೀವು ಒಪ್ಪಿದರೆ 1 ಒತ್ತಿ. ಮತ್ತೆ ಕೇಳಲು 2 ಒತ್ತಿ. ಕರೆಗಳು ಬೇಡವಾದರೆ 9 ಒತ್ತಿ.",
    },
    "say_consent_thanks": {
        "en": "Thank you. Your agreement is recorded. You can stop these calls any time by pressing 9.",
        "te": "ధన్యవాదాలు. మీ అంగీకారం నమోదు అయింది. ఎప్పుడైనా 9 నొక్కి ఈ కాల్స్ ఆపవచ్చు.",
        "hi": "धन्यवाद. आपकी सहमति दर्ज हो गई है. कभी भी 9 दबाकर ये कॉल बंद कर सकते हैं.",
        "kn": "ಧನ್ಯವಾದಗಳು. ನಿಮ್ಮ ಒಪ್ಪಿಗೆ ದಾಖಲಾಗಿದೆ. ಯಾವಾಗ ಬೇಕಾದರೂ 9 ಒತ್ತಿ ಈ ಕರೆಗಳನ್ನು ನಿಲ್ಲಿಸಬಹುದು.",
    },
    "menu_welcome": {
        "en": "Press 1 to hear your tablets and when to take them. Press 2 to know when we will call you. Press 3 for "
              "refills. Press 4 to talk to your pharmacist. Press 5 to hear what to eat and avoid. Press 0 to hear these choices again. Press 9 to stop all calls.",
        "te": "మీ మాత్రలు, ఎప్పుడు వేసుకోవాలో వినడానికి 1 నొక్కండి. మేము ఎప్పుడు కాల్ చేస్తామో తెలుసుకోవడానికి 2 నొక్కండి. "
              "మందులు మళ్ళీ తీసుకోవడం, అంటే రీఫిల్ కోసం 3 నొక్కండి. మీ ఫార్మసిస్ట్‌తో మాట్లాడటానికి 4 నొక్కండి. ఏమి తినాలి, ఏమి మానాలి వినడానికి 5 నొక్కండి. ఈ ఎంపికలు "
              "మళ్ళీ వినడానికి 0 నొక్కండి. అన్ని కాల్స్ ఆపడానికి 9 నొక్కండి.",
        "hi": "अपनी गोलियाँ और उन्हें कब लेना है, सुनने के लिए 1 दबाइए. हम आपको कब कॉल करेंगे, जानने के लिए 2 दबाइए. "
              "दवा दोबारा लेने, यानी रीफ़िल के लिए 3 दबाइए. अपने फ़ार्मासिस्ट से बात करने के लिए 4 दबाइए. क्या खाना है और किससे बचना है, सुनने के लिए 5 दबाइए. ये विकल्प फिर से "
              "सुनने के लिए 0 दबाइए. सभी कॉल बंद करने के लिए 9 दबाइए.",
        "kn": "ನಿಮ್ಮ ಮಾತ್ರೆಗಳು ಮತ್ತು ಯಾವಾಗ ತೆಗೆದುಕೊಳ್ಳಬೇಕು ಎಂದು ಕೇಳಲು 1 ಒತ್ತಿ. ನಾವು ಯಾವಾಗ ಕರೆ ಮಾಡುತ್ತೇವೆ ಎಂದು ತಿಳಿಯಲು "
              "2 ಒತ್ತಿ. ಮಾತ್ರೆ ಮತ್ತೆ ಪಡೆಯಲು, ಅಂದರೆ ರೀಫಿಲ್‌ಗಾಗಿ 3 ಒತ್ತಿ. ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ ಜೊತೆ ಮಾತನಾಡಲು 4 ಒತ್ತಿ. ಏನು ತಿನ್ನಬೇಕು, ಏನು ಬಿಡಬೇಕು ಕೇಳಲು 5 ಒತ್ತಿ. ಈ "
              "ಆಯ್ಕೆಗಳನ್ನು ಮತ್ತೆ ಕೇಳಲು 0 ಒತ್ತಿ. ಎಲ್ಲ ಕರೆಗಳನ್ನು ನಿಲ್ಲಿಸಲು 9 ಒತ್ತಿ.",
    },
    "say_call_times": {
        "en": "We call a short time after your dose time to check that you took your tablets, and 3 days before a "
              "medicine finishes, for your refill. Every call comes from {pharmacy}.",
        "te": "మీరు మాత్ర వేసుకునే సమయం తర్వాత కొద్దిసేపటికి, వేసుకున్నారో లేదో అడగడానికి కాల్ చేస్తాం. మందు అయిపోవడానికి "
              "3 రోజుల ముందు రీఫిల్ కోసం కాల్ చేస్తాం. ప్రతి కాల్ {pharmacy} నుండే వస్తుంది.",
        "hi": "दवा लेने के समय के थोड़ी देर बाद हम कॉल करके पूछेंगे कि आपने गोली ली या नहीं. दवा ख़त्म होने से 3 दिन पहले "
              "रीफ़िल के लिए कॉल करेंगे. हर कॉल {pharmacy} से ही आएगी.",
        "kn": "ನೀವು ಮಾತ್ರೆ ತೆಗೆದುಕೊಳ್ಳುವ ಸಮಯದ ಸ್ವಲ್ಪ ಹೊತ್ತಿನ ನಂತರ, ತೆಗೆದುಕೊಂಡಿರಾ ಎಂದು ಕೇಳಲು ಕರೆ ಮಾಡುತ್ತೇವೆ. ಮಾತ್ರೆ "
              "ಮುಗಿಯುವ 3 ದಿನ ಮೊದಲು ರೀಫಿಲ್‌ಗಾಗಿ ಕರೆ ಮಾಡುತ್ತೇವೆ. ಪ್ರತಿಯೊಂದು ಕರೆಯೂ {pharmacy} ಇಂದಲೇ ಬರುತ್ತದೆ.",
    },
    "say_refill_info": {
        "en": "When a medicine is about to finish, we will call you 3 days before. Then press 1, and {pharmacy} will keep "
              "it ready for you.",
        "te": "మందు అయిపోవడానికి 3 రోజుల ముందు మేము కాల్ చేస్తాం. అప్పుడు 1 నొక్కితే {pharmacy} మీ కోసం మందు సిద్ధంగా ఉంచుతుంది.",
        "hi": "दवा ख़त्म होने से 3 दिन पहले हम कॉल करेंगे. तब 1 दबाने पर {pharmacy} आपकी दवा तैयार रखेगी.",
        "kn": "ಮಾತ್ರೆ ಮುಗಿಯುವ 3 ದಿನ ಮೊದಲು ನಾವು ಕರೆ ಮಾಡುತ್ತೇವೆ. ಆಗ 1 ಒತ್ತಿದರೆ {pharmacy} ನಿಮಗಾಗಿ ಮಾತ್ರೆ ಸಿದ್ಧವಾಗಿಡುತ್ತದೆ.",
    },
    "say_invalid_key": {
        "en": "Sorry, that number is not one of the choices. On this call you can hear your tablets, when we will call "
              "you, about refills or what to eat, or talk to your pharmacist.",
        "te": "క్షమించండి, ఆ నంబర్ ఎంపికల్లో లేదు. ఈ కాల్‌లో మీ మాత్రల వివరాలు, మేము ఎప్పుడు కాల్ చేస్తామో, రీఫిల్ గురించి "
              "వినవచ్చు, లేదా మీ ఫార్మసిస్ట్‌తో మాట్లాడవచ్చు.",
        "hi": "माफ़ कीजिए, यह नंबर विकल्पों में नहीं है. इस कॉल पर आप अपनी गोलियों के बारे में, हम कब कॉल करेंगे, या रीफ़िल "
              "के बारे में सुन सकते हैं, या अपने फ़ार्मासिस्ट से बात कर सकते हैं.",
        "kn": "ಕ್ಷಮಿಸಿ, ಆ ಸಂಖ್ಯೆ ಆಯ್ಕೆಗಳಲ್ಲಿ ಇಲ್ಲ. ಈ ಕರೆಯಲ್ಲಿ ನಿಮ್ಮ ಮಾತ್ರೆಗಳ ವಿವರ, ನಾವು ಯಾವಾಗ ಕರೆ ಮಾಡುತ್ತೇವೆ, ರೀಫಿಲ್ ಬಗ್ಗೆ "
              "ಕೇಳಬಹುದು, ಅಥವಾ ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ ಜೊತೆ ಮಾತನಾಡಬಹುದು.",
    },
    "say_not_a_choice": {
        "en": "Sorry, that number is not one of the choices.",
        "te": "క్షమించండి, ఆ నంబర్ ఎంపికల్లో లేదు.",
        "hi": "माफ़ कीजिए, यह नंबर विकल्पों में नहीं है.",
        "kn": "ಕ್ಷಮಿಸಿ, ಆ ಸಂಖ್ಯೆ ಆಯ್ಕೆಗಳಲ್ಲಿ ಇಲ್ಲ.",
    },
    "call_purpose_checkin": {
        "en": "This is your weekly check-in.",
        "te": "ఇది మీ వారపు పలకరింపు కాల్.",
        "hi": "यह आपकी हफ़्ते की हालचाल कॉल है.",
        "kn": "ಇದು ನಿಮ್ಮ ವಾರದ ಕ್ಷೇಮ ವಿಚಾರಣೆ ಕರೆ.",
    },
    "menu_checkin": {
        "en": "Compared to last week, if you feel better, press 1. If you feel worse or have a problem, press 2. The same, press 3. To hear your "
              "tablets and food advice, press 4. To stop calls, press 9.",
        "te": "గత వారంతో పోలిస్తే మీకు బాగుంటే 1 నొక్కండి. ఇబ్బందిగా ఉంటే లేదా ఏదైనా సమస్య ఉంటే 2 నొక్కండి. అలాగే ఉంటే 3 నొక్కండి. మీ మాత్రలు, "
              "ఆహార సూచనలు వినడానికి 4 నొక్కండి. కాల్స్ ఆపడానికి 9 నొక్కండి.",
        "hi": "पिछले हफ़्ते से बेहतर लग रहा है तो 1 दबाइए. ख़राब लग रहा है या कोई परेशानी है तो 2 दबाइए. वैसा ही है तो 3 दबाइए. अपनी गोलियाँ और "
              "खाने की सलाह सुनने के लिए 4 दबाइए. कॉल बंद करने के लिए 9 दबाइए.",
        "kn": "ಕಳೆದ ವಾರಕ್ಕಿಂತ ಚೆನ್ನಾಗಿದ್ದರೆ 1 ಒತ್ತಿ. ತೊಂದರೆ ಇದ್ದರೆ ಅಥವಾ ಏನಾದರೂ ಸಮಸ್ಯೆ ಇದ್ದರೆ 2 ಒತ್ತಿ. ಹಾಗೆಯೇ ಇದ್ದರೆ 3 ಒತ್ತಿ. ನಿಮ್ಮ ಮಾತ್ರೆಗಳು ಮತ್ತು ಆಹಾರ "
              "ಸಲಹೆ ಕೇಳಲು 4 ಒತ್ತಿ. ಕರೆಗಳನ್ನು ನಿಲ್ಲಿಸಲು 9 ಒತ್ತಿ.",
    },
    "say_checkin_noted": {
        "en": "Thank you. We have noted how you feel.", "te": "ధన్యవాదాలు. మీ ఆరోగ్యం ఎలా ఉందో నమోదు చేశాం.",
        "hi": "धन्यवाद. आप कैसा महसूस कर रहे हैं, हमने नोट कर लिया है.", "kn": "ಧನ್ಯವಾದಗಳು. ನಿಮ್ಮ ಆರೋಗ್ಯದ ಬಗ್ಗೆ ದಾಖಲಿಸಿಕೊಂಡಿದ್ದೇವೆ.",
    },
    "diet_eat": {
        "en": "Your doctor advised you to eat: {items}.", "te": "మీ డాక్టర్ తినమని చెప్పినవి: {items}.",
        "hi": "आपके डॉक्टर ने खाने को कहा है: {items}.", "kn": "ನಿಮ್ಮ ವೈದ್ಯರು ತಿನ್ನಲು ಹೇಳಿದ್ದು: {items}.",
    },
    "diet_avoid": {
        "en": "Please avoid: {items}. Otherwise the medicines may not work well.",
        "te": "దయచేసి వీటిని మానండి: {items}. లేకపోతే మందులు సరిగ్గా పని చేయకపోవచ్చు.",
        "hi": "कृपया इनसे बचें: {items}. नहीं तो दवाइयाँ ठीक से काम नहीं कर सकतीं.",
        "kn": "ದಯವಿಟ್ಟು ಇವುಗಳನ್ನು ಬಿಡಿ: {items}. ಇಲ್ಲದಿದ್ದರೆ ಮಾತ್ರೆಗಳು ಸರಿಯಾಗಿ ಕೆಲಸ ಮಾಡದಿರಬಹುದು.",
    },
    "say_no_diet": {
        "en": "Your pharmacist has not added food advice.", "te": "మీ ఫార్మసిస్ట్ ఇంకా ఆహార సూచనలు చేర్చలేదు.",
        "hi": "आपके फ़ार्मासिस्ट ने अभी खाने की सलाह नहीं जोड़ी है.", "kn": "ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ ಇನ್ನೂ ಆಹಾರ ಸಲಹೆ ಸೇರಿಸಿಲ್ಲ.",
    },
    "say_no_medicines": {
        "en": "Your pharmacist has not added any medicines yet.",
        "te": "మీ ఫార్మసిస్ట్ ఇంకా మందులు చేర్చలేదు.",
        "hi": "आपके फ़ार्मासिस्ट ने अभी कोई दवा नहीं जोड़ी है.",
        "kn": "ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ ಇನ್ನೂ ಯಾವುದೇ ಮಾತ್ರೆ ಸೇರಿಸಿಲ್ಲ.",
    },
    "say_noted": {"en": "Thank you. We have noted it.", "te": "ధన్యవాదాలు. నమోదు చేశాం.",
                  "hi": "धन्यवाद. हमने नोट कर लिया है.", "kn": "ಧನ್ಯವಾದಗಳು. ನಾವು ದಾಖಲಿಸಿಕೊಂಡಿದ್ದೇವೆ."},
    "say_pharmacist_will_call": {"en": "Your pharmacist will call you.", "te": "మీ ఫార్మసిస్ట్ మీకు కాల్ చేస్తారు.",
                                 "hi": "आपके फ़ार्मासिस्ट आपको कॉल करेंगे.",
                                 "kn": "ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ ನಿಮಗೆ ಕರೆ ಮಾಡುತ್ತಾರೆ."},
    "say_reply_prompt": {
        "en": "If you want, say a short message for your pharmacist now.",
        "te": "కావాలంటే, మీ ఫార్మసిస్ట్‌కు ఒక చిన్న మాట ఇప్పుడు చెప్పండి.",
        "hi": "चाहें तो अपने फ़ार्मासिस्ट के लिए अभी एक छोटा संदेश बोलिए.",
        "kn": "ಬೇಕಿದ್ದರೆ, ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್‌ಗೆ ಒಂದು ಚಿಕ್ಕ ಸಂದೇಶ ಈಗ ಹೇಳಿ.",
    },
    "say_withdrawn": {
        "en": "You will not get any more calls from {pharmacy}. Thank you.",
        "te": "ఇకపై {pharmacy} నుండి మీకు కాల్స్ రావు. ధన్యవాదాలు.",
        "hi": "अब आपको {pharmacy} से कोई कॉल नहीं आएगी. धन्यवाद.",
        "kn": "ಇನ್ನು ಮುಂದೆ {pharmacy} ಇಂದ ನಿಮಗೆ ಕರೆಗಳು ಬರುವುದಿಲ್ಲ. ಧನ್ಯವಾದಗಳು.",
    },
    # ---- Phase 3: refill-due and medicine-ready calls (medicine name only from the confirmed row)
    "call_purpose_refill": {
        "en": "Your {medicine} will finish in about {n} days.",
        "te": "మీ {medicine} సుమారు {n} రోజుల్లో అయిపోతుంది.",
        "hi": "आपकी {medicine} लगभग {n} दिनों में ख़त्म हो जाएगी.",
        "kn": "ನಿಮ್ಮ {medicine} ಸುಮಾರು {n} ದಿನಗಳಲ್ಲಿ ಮುಗಿಯುತ್ತದೆ.",
    },
    "call_purpose_refill_soon": {
        "en": "Your {medicine} will finish very soon.",
        "te": "మీ {medicine} త్వరలోనే అయిపోతుంది.",
        "hi": "आपकी {medicine} बहुत जल्द ख़त्म हो जाएगी.",
        "kn": "ನಿಮ್ಮ {medicine} ಬೇಗನೆ ಮುಗಿಯುತ್ತದೆ.",
    },
    "menu_refill": {
        "en": "Press 1 and we will keep it ready for you. Press 2 if you need delivery. Press 3 to talk to the pharmacist.",
        "te": "మీ కోసం సిద్ధంగా ఉంచాలంటే 1 నొక్కండి. ఇంటికి పంపాలంటే 2 నొక్కండి. ఫార్మసిస్ట్‌తో మాట్లాడాలంటే 3 నొక్కండి.",
        "hi": "हम इसे आपके लिए तैयार रखें, तो 1 दबाइए. घर पर डिलीवरी चाहिए तो 2 दबाइए. फ़ार्मासिस्ट से बात करनी हो तो 3 दबाइए.",
        "kn": "ನಿಮಗಾಗಿ ಸಿದ್ಧವಾಗಿ ಇಡಬೇಕಾದರೆ 1 ಒತ್ತಿ. ಮನೆಗೆ ತಲುಪಿಸಬೇಕಾದರೆ 2 ಒತ್ತಿ. ಫಾರ್ಮಸಿಸ್ಟ್ ಜೊತೆ ಮಾತನಾಡಲು 3 ಒತ್ತಿ.",
    },
    "say_refill_kept": {
        "en": "We will keep your {medicine} ready at {pharmacy}. We will call you when it is ready.",
        "te": "మీ {medicine} ను {pharmacy} లో సిద్ధంగా ఉంచుతాం. సిద్ధమైనప్పుడు మీకు కాల్ చేస్తాం.",
        "hi": "हम आपकी {medicine} {pharmacy} पर तैयार रखेंगे. तैयार होने पर आपको कॉल करेंगे.",
        "kn": "ನಿಮ್ಮ {medicine} ಅನ್ನು {pharmacy} ನಲ್ಲಿ ಸಿದ್ಧವಾಗಿ ಇಡುತ್ತೇವೆ. ಸಿದ್ಧವಾದಾಗ ನಿಮಗೆ ಕರೆ ಮಾಡುತ್ತೇವೆ.",
    },
    "say_refill_delivery": {
        "en": "We will deliver your {medicine} from {pharmacy}. The pharmacy will call you before delivery.",
        "te": "మీ {medicine} ను {pharmacy} నుండి ఇంటికి పంపుతాం. పంపే ముందు ఫార్మసీ మీకు కాల్ చేస్తుంది.",
        "hi": "हम आपकी {medicine} {pharmacy} से घर पहुँचाएँगे. डिलीवरी से पहले फ़ार्मेसी आपको कॉल करेगी.",
        "kn": "ನಿಮ್ಮ {medicine} ಅನ್ನು {pharmacy} ಇಂದ ಮನೆಗೆ ತಲುಪಿಸುತ್ತೇವೆ. ತಲುಪಿಸುವ ಮೊದಲು ಫಾರ್ಮಸಿ ನಿಮಗೆ ಕರೆ ಮಾಡುತ್ತದೆ.",
    },
    "call_purpose_ready": {
        "en": "Your medicine is ready at {pharmacy}.",
        "te": "మీ మందు {pharmacy} లో సిద్ధంగా ఉంది.",
        "hi": "आपकी दवा {pharmacy} पर तैयार है.",
        "kn": "ನಿಮ್ಮ ಮಾತ್ರೆ {pharmacy} ನಲ್ಲಿ ಸಿದ್ಧವಾಗಿದೆ.",
    },
    "call_purpose_ready_delivery": {
        # Phase 10: no promised time; the pharmacy confirms delivery itself
        "en": "Your medicine is ready at {pharmacy}. The pharmacy will call you before delivery.",
        "te": "మీ మందు {pharmacy} లో సిద్ధంగా ఉంది. పంపే ముందు ఫార్మసీ మీకు కాల్ చేస్తుంది.",
        "hi": "आपकी दवा {pharmacy} पर तैयार है. डिलीवरी से पहले फ़ार्मेसी आपको कॉल करेगी.",
        "kn": "ನಿಮ್ಮ ಮಾತ್ರೆ {pharmacy} ನಲ್ಲಿ ಸಿದ್ಧವಾಗಿದೆ. ತಲುಪಿಸುವ ಮೊದಲು ಫಾರ್ಮಸಿ ನಿಮಗೆ ಕರೆ ಮಾಡುತ್ತದೆ.",
    },
    "menu_ready": {
        "en": "Press 1 if you got this message. Press 3 to hear it again.",
        "te": "ఈ సమాచారం అందితే 1 నొక్కండి. మళ్ళీ వినడానికి 3 నొక్కండి.",
        "hi": "यह संदेश मिल गया तो 1 दबाइए. फिर से सुनने के लिए 3 दबाइए.",
        "kn": "ಈ ಮಾಹಿತಿ ಸಿಕ್ಕಿದರೆ 1 ಒತ್ತಿ. ಮತ್ತೆ ಕೇಳಲು 3 ಒತ್ತಿ.",
    },
    # ---- Phase 4: antibiotic course guard. Never "stop when you feel better", never a dose change.
    "course_day": {
        "en": "Today is day {k} of {n} for your {medicine}.",
        "te": "ఈ రోజు మీ {medicine} కి {n} రోజుల్లో {k}వ రోజు.",
        "hi": "आज आपकी {medicine} का {n} में से {k}वाँ दिन है.",
        "kn": "ಇಂದು ನಿಮ್ಮ {medicine} ನ {n} ದಿನಗಳಲ್ಲಿ {k}ನೇ ದಿನ.",
    },
    "last_day_tomorrow": {"en": "Tomorrow is your last day.", "te": "రేపు మీ చివరి రోజు.",
                          "hi": "कल आपका आख़िरी दिन है.", "kn": "ನಾಳೆ ನಿಮ್ಮ ಕೊನೆಯ ದಿನ."},
    "last_day_today": {"en": "Today is your last day.", "te": "ఈ రోజు మీ చివరి రోజు.",
                       "hi": "आज आपका आख़िरी दिन है.", "kn": "ಇಂದು ನಿಮ್ಮ ಕೊನೆಯ ದಿನ."},
    "course_end_done": {
        "en": "Your {n}-day {medicine} course has ended. Thank you for confirming your doses every day.",
        "te": "మీ {medicine} {n} రోజుల కోర్సు ముగిసింది. ప్రతి రోజు మందు వేసుకున్నట్లు చెప్పినందుకు ధన్యవాదాలు.",
        "hi": "आपकी {medicine} का {n} दिन का कोर्स पूरा हो गया है. हर दिन दवा की पुष्टि करने के लिए धन्यवाद.",
        "kn": "ನಿಮ್ಮ {medicine} {n} ದಿನಗಳ ಕೋರ್ಸ್ ಮುಗಿದಿದೆ. ಪ್ರತಿದಿನ ಮಾತ್ರೆ ತೆಗೆದುಕೊಂಡಿದ್ದನ್ನು ತಿಳಿಸಿದ್ದಕ್ಕೆ ಧನ್ಯವಾದಗಳು.",
    },
    "course_end_check": {
        "en": "Your pharmacist will call you about your {medicine}.",
        "te": "మీ {medicine} గురించి మీ ఫార్మసిస్ట్ మీకు కాల్ చేస్తారు.",
        "hi": "आपकी {medicine} के बारे में आपके फ़ार्मासिस्ट आपको कॉल करेंगे.",
        "kn": "ನಿಮ್ಮ {medicine} ಬಗ್ಗೆ ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ ನಿಮಗೆ ಕರೆ ಮಾಡುತ್ತಾರೆ.",
    },
    "menu_course_end": {"en": "Press 3 to hear this again.", "te": "మళ్ళీ వినడానికి 3 నొక్కండి.",
                        "hi": "फिर से सुनने के लिए 3 दबाइए.", "kn": "ಮತ್ತೆ ಕೇಳಲು 3 ಒತ್ತಿ."},
    "say_goodbye": {"en": "Thank you. Goodbye.", "te": "ధన్యవాదాలు. నమస్కారం.", "hi": "धन्यवाद. नमस्ते.",
                    "kn": "ಧನ್ಯವಾದಗಳು. ನಮಸ್ಕಾರ."},
    # ---- Phase 10: refill menu for a store that does not deliver (numbers stay the same: 1 ready, 3 pharmacist)
    "menu_refill_pickup": {
        "en": "Press 1 and we will keep it ready for you. Press 3 to talk to the pharmacist.",
        "te": "మీ కోసం సిద్ధంగా ఉంచాలంటే 1 నొక్కండి. ఫార్మసిస్ట్‌తో మాట్లాడాలంటే 3 నొక్కండి.",
        "hi": "हम इसे आपके लिए तैयार रखें, तो 1 दबाइए. फ़ार्मासिस्ट से बात करनी हो तो 3 दबाइए.",
        "kn": "ನಿಮಗಾಗಿ ಸಿದ್ಧವಾಗಿ ಇಡಬೇಕಾದರೆ 1 ಒತ್ತಿ. ಫಾರ್ಮಸಿಸ್ಟ್ ಜೊತೆ ಮಾತನಾಡಲು 3 ಒತ್ತಿ.",
    },
    # ---- Phase 10: Ask Vaido. The patient gives a missed call; Vaido calls back. First sentence names the pharmacy.
    "callback_open": {
        "en": "Namaskaram, this is {pharmacy}, calling back after your missed call. This is an automated call on behalf of pharmacist {pharmacist}.",
        "te": "నమస్కారం, ఇది {pharmacy}, మీ మిస్డ్ కాల్‌కు తిరిగి కాల్ చేస్తున్నాం. ఫార్మసిస్ట్ {pharmacist} తరపున ఇది ఆటోమేటిక్ కాల్.",
        "hi": "नमस्कार, यह {pharmacy} है, आपकी मिस्ड कॉल पर वापस कॉल कर रहे हैं. यह फ़ार्मासिस्ट {pharmacist} की ओर से एक ऑटोमैटिक कॉल है.",
        "kn": "ನಮಸ್ಕಾರ, ಇದು {pharmacy}, ನಿಮ್ಮ ಮಿಸ್ಡ್ ಕಾಲ್‌ಗೆ ಮರಳಿ ಕರೆ ಮಾಡುತ್ತಿದ್ದೇವೆ. ಇದು ಫಾರ್ಮಸಿಸ್ಟ್ {pharmacist} ಅವರ ಪರವಾಗಿ ಸ್ವಯಂಚಾಲಿತ ಕರೆ.",
    },
    "menu_helpline": {
        "en": "Press 1 to hear your medicines. Press 2 and we will keep your medicines ready. Press 3 to get them home. Press 4 to talk to the pharmacist. Or just say what you need.",
        "te": "మీ మందుల వివరాలు వినడానికి 1 నొక్కండి. మీ మందులు సిద్ధంగా ఉంచాలంటే 2 నొక్కండి. ఇంటికి పంపాలంటే 3 నొక్కండి. ఫార్మసిస్ట్‌తో మాట్లాడాలంటే 4 నొక్కండి. లేదా మీకు ఏం కావాలో చెప్పండి.",
        "hi": "अपनी दवाइयाँ सुनने के लिए 1 दबाइए. दवाइयाँ तैयार रखवानी हों तो 2 दबाइए. घर पर मँगवानी हों तो 3 दबाइए. फ़ार्मासिस्ट से बात करनी हो तो 4 दबाइए. या बस बोलिए कि आपको क्या चाहिए.",
        "kn": "ನಿಮ್ಮ ಮಾತ್ರೆಗಳ ವಿವರ ಕೇಳಲು 1 ಒತ್ತಿ. ನಿಮ್ಮ ಮಾತ್ರೆಗಳನ್ನು ಸಿದ್ಧವಾಗಿ ಇಡಬೇಕಾದರೆ 2 ಒತ್ತಿ. ಮನೆಗೆ ತಲುಪಿಸಬೇಕಾದರೆ 3 ಒತ್ತಿ. ಫಾರ್ಮಸಿಸ್ಟ್ ಜೊತೆ ಮಾತನಾಡಲು 4 ಒತ್ತಿ. ಅಥವಾ ನಿಮಗೆ ಏನು ಬೇಕು ಎಂದು ಹೇಳಿ.",
    },
    "menu_helpline_pickup": {
        "en": "Press 1 to hear your medicines. Press 2 and we will keep your medicines ready. Press 4 to talk to the pharmacist. Or just say what you need.",
        "te": "మీ మందుల వివరాలు వినడానికి 1 నొక్కండి. మీ మందులు సిద్ధంగా ఉంచాలంటే 2 నొక్కండి. ఫార్మసిస్ట్‌తో మాట్లాడాలంటే 4 నొక్కండి. లేదా మీకు ఏం కావాలో చెప్పండి.",
        "hi": "अपनी दवाइयाँ सुनने के लिए 1 दबाइए. दवाइयाँ तैयार रखवानी हों तो 2 दबाइए. फ़ार्मासिस्ट से बात करनी हो तो 4 दबाइए. या बस बोलिए कि आपको क्या चाहिए.",
        "kn": "ನಿಮ್ಮ ಮಾತ್ರೆಗಳ ವಿವರ ಕೇಳಲು 1 ಒತ್ತಿ. ನಿಮ್ಮ ಮಾತ್ರೆಗಳನ್ನು ಸಿದ್ಧವಾಗಿ ಇಡಬೇಕಾದರೆ 2 ಒತ್ತಿ. ಫಾರ್ಮಸಿಸ್ಟ್ ಜೊತೆ ಮಾತನಾಡಲು 4 ಒತ್ತಿ. ಅಥವಾ ನಿಮಗೆ ಏನು ಬೇಕು ಎಂದು ಹೇಳಿ.",
    },
    "say_no_delivery": {
        "en": "Home delivery is not available from {pharmacy}.",
        "te": "{pharmacy} నుండి ఇంటికి పంపే సదుపాయం లేదు.",
        "hi": "{pharmacy} से घर पर डिलीवरी की सुविधा नहीं है.",
        "kn": "{pharmacy} ಇಂದ ಮನೆಗೆ ತಲುಪಿಸುವ ಸೌಲಭ್ಯ ಇಲ್ಲ.",
    },
    # Support answers on the helpline (vaido_support): product questions only, never about medicines
    "sup_who": {
        "en": "This is an automated call from {pharmacy}, for your pharmacist {pharmacist}. We call only because you agreed at the counter, to remind you about your medicines and refills.",
        "te": "ఇది {pharmacy} నుండి ఆటోమేటిక్ కాల్, మీ ఫార్మసిస్ట్ {pharmacist} తరపున. మీరు కౌంటర్ వద్ద ఒప్పుకున్నందుకే, మీ మందులు మరియు రీఫిల్ గురించి గుర్తు చేయడానికి కాల్ చేస్తాము.",
        "hi": "यह {pharmacy} की तरफ़ से एक ऑटोमैटिक कॉल है, आपके फ़ार्मासिस्ट {pharmacist} की ओर से. आपने काउंटर पर अनुमति दी थी, इसलिए हम आपकी दवाइयों और रीफ़िल की याद दिलाने के लिए कॉल करते हैं.",
        "kn": "ಇದು {pharmacy} ಇಂದ ಸ್ವಯಂಚಾಲಿತ ಕರೆ, ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್ {pharmacist} ಅವರ ಪರವಾಗಿ. ನೀವು ಕೌಂಟರ್‌ನಲ್ಲಿ ಒಪ್ಪಿದ್ದರಿಂದಲೇ, ನಿಮ್ಮ ಮಾತ್ರೆಗಳು ಮತ್ತು ರೀಫಿಲ್ ಬಗ್ಗೆ ನೆನಪಿಸಲು ಕರೆ ಮಾಡುತ್ತೇವೆ.",
    },
    "sup_cost": {
        "en": "These calls are free for you; {pharmacy} pays for them. Your medicines are billed at the pharmacy as usual.",
        "te": "ఈ కాల్స్ మీకు ఉచితం; వాటి ఖర్చు {pharmacy} వారు భరిస్తారు. మీ మందుల బిల్లు ఎప్పటిలాగే ఫార్మసీలోనే.",
        "hi": "ये कॉल आपके लिए मुफ़्त हैं; इनका ख़र्च {pharmacy} उठाती है. आपकी दवाइयों का बिल पहले की तरह फ़ार्मेसी में ही बनेगा.",
        "kn": "ಈ ಕರೆಗಳು ನಿಮಗೆ ಉಚಿತ; ಅವುಗಳ ವೆಚ್ಚವನ್ನು {pharmacy} ಅವರು ಭರಿಸುತ್ತಾರೆ. ನಿಮ್ಮ ಮಾತ್ರೆಗಳ ಬಿಲ್ ಎಂದಿನಂತೆ ಫಾರ್ಮಸಿಯಲ್ಲೇ.",
    },
    "sup_privacy": {
        "en": "What you say on these calls goes only to your pharmacist. Your family hears only what you agreed to share.",
        "te": "ఈ కాల్స్‌లో మీరు చెప్పేది మీ ఫార్మసిస్ట్‌కు మాత్రమే వెళ్తుంది. మీరు ఒప్పుకున్నది మాత్రమే మీ కుటుంబానికి తెలియజేస్తాము.",
        "hi": "इन कॉल पर आप जो कहते हैं, वह सिर्फ़ आपके फ़ार्मासिस्ट तक जाता है. आपके परिवार को हम सिर्फ़ वही बताते हैं जिसकी आपने अनुमति दी है.",
        "kn": "ಈ ಕರೆಗಳಲ್ಲಿ ನೀವು ಹೇಳುವುದು ನಿಮ್ಮ ಫಾರ್ಮಸಿಸ್ಟ್‌ಗೆ ಮಾತ್ರ ಹೋಗುತ್ತದೆ. ನೀವು ಒಪ್ಪಿದ್ದನ್ನು ಮಾತ್ರ ನಿಮ್ಮ ಕುಟುಂಬಕ್ಕೆ ತಿಳಿಸುತ್ತೇವೆ.",
    },
    "sup_noted": {
        "en": "I've noted your request. We'll confirm the change with you.",
        "te": "మీ అభ్యర్థనను నమోదు చేశాను. మార్పు గురించి మీకు తెలియజేస్తాము.",
        "hi": "मैंने आपकी बात दर्ज कर ली है. बदलाव के बारे में हम आपको बताएँगे.",
        "kn": "ನಿಮ್ಮ ವಿನಂತಿಯನ್ನು ದಾಖಲಿಸಿದ್ದೇನೆ. ಬದಲಾವಣೆಯ ಬಗ್ಗೆ ನಿಮಗೆ ತಿಳಿಸುತ್ತೇವೆ.",
    },
    "say_stop_by_key": {
        "en": "To stop these calls, press 9.",
        "te": "ఈ కాల్స్ ఆపాలంటే 9 నొక్కండి.",
        "hi": "ये कॉल बंद करने के लिए 9 दबाइए.",
        "kn": "ಈ ಕರೆಗಳನ್ನು ನಿಲ್ಲಿಸಲು 9 ಒತ್ತಿ.",
    },
    # ---- Phase 10: a message the pharmacist wrote or said, translated. Vaido only carries it.
    "pmsg_open": {
        "en": "Namaskaram, this is {pharmacy}. Pharmacist {pharmacist} has sent you a message.",
        "te": "నమస్కారం, ఇది {pharmacy}. ఫార్మసిస్ట్ {pharmacist} మీకు ఒక సందేశం పంపారు.",
        "hi": "नमस्कार, यह {pharmacy} है. फ़ार्मासिस्ट {pharmacist} ने आपके लिए एक संदेश भेजा है.",
        "kn": "ನಮಸ್ಕಾರ, ಇದು {pharmacy}. ಫಾರ್ಮಸಿಸ್ಟ್ {pharmacist} ಅವರು ನಿಮಗೆ ಒಂದು ಸಂದೇಶ ಕಳುಹಿಸಿದ್ದಾರೆ.",
    },
    "menu_message": {
        "en": "Press 1 if you understood. Press 3 to hear it again. Press 4 to talk to the pharmacist.",
        "te": "అర్థమైతే 1 నొక్కండి. మళ్ళీ వినడానికి 3 నొక్కండి. ఫార్మసిస్ట్‌తో మాట్లాడాలంటే 4 నొక్కండి.",
        "hi": "समझ गए हों तो 1 दबाइए. फिर से सुनने के लिए 3 दबाइए. फ़ार्मासिस्ट से बात करनी हो तो 4 दबाइए.",
        "kn": "ಅರ್ಥವಾದರೆ 1 ಒತ್ತಿ. ಮತ್ತೆ ಕೇಳಲು 3 ಒತ್ತಿ. ಫಾರ್ಮಸಿಸ್ಟ್ ಜೊತೆ ಮಾತನಾಡಲು 4 ಒತ್ತಿ.",
    },
    # ---- Phase 11: the owner's closing briefing (numbers only, no patient names) and the family voice note intro
    "brief_open": {
        "en": "Good evening. This is today's Vaido briefing for {scope}.",
        "te": "శుభ సాయంత్రం. {scope} కోసం ఈ రోజు Vaido సమాచారం.",
        "hi": "शुभ संध्या. {scope} के लिए आज की Vaido जानकारी.",
        "kn": "ಶುಭ ಸಂಜೆ. {scope} ಗಾಗಿ ಇಂದಿನ Vaido ಮಾಹಿತಿ.",
    },
    "brief_callbacks": {
        "en": "Patients waiting for your call back: {n}.",
        "te": "మీ కాల్ కోసం ఎదురుచూస్తున్న రోగులు: {n}.",
        "hi": "आपकी कॉल का इंतज़ार कर रहे मरीज़: {n}.",
        "kn": "ನಿಮ್ಮ ಕರೆಗಾಗಿ ಕಾಯುತ್ತಿರುವ ರೋಗಿಗಳು: {n}.",
    },
    "brief_to_pack": {
        "en": "Refills to pack: {n}.",
        "te": "ప్యాక్ చేయవలసిన రీఫిల్స్: {n}.",
        "hi": "पैक करने वाले रीफ़िल: {n}.",
        "kn": "ಪ್ಯಾಕ್ ಮಾಡಬೇಕಾದ ರೀಫಿಲ್‌ಗಳು: {n}.",
    },
    "brief_to_collect": {
        "en": "Packed and waiting to be collected: {n}.",
        "te": "సిద్ధంగా ఉండి, ఇంకా తీసుకెళ్లనివి: {n}.",
        "hi": "तैयार हैं, लेने आना बाकी है: {n}.",
        "kn": "ಸಿದ್ಧವಾಗಿವೆ, ಇನ್ನೂ ತೆಗೆದುಕೊಂಡು ಹೋಗದವು: {n}.",
    },
    "brief_due": {
        "en": "Patients whose medicines run out tomorrow: {n}.",
        "te": "రేపు మందులు అయిపోయే రోగులు: {n}.",
        "hi": "कल जिनकी दवा ख़त्म हो रही है, ऐसे मरीज़: {n}.",
        "kn": "ನಾಳೆ ಔಷಧಿ ಮುಗಿಯುವ ರೋಗಿಗಳು: {n}.",
    },
    "brief_kept": {
        "en": "Refills Vaido brought back this week: {rs} rupees.",
        "te": "ఈ వారం Vaido తిరిగి తెచ్చిన రీఫిల్స్: {rs} రూపాయలు.",
        "hi": "इस हफ़्ते Vaido से वापस आए रीफ़िल: {rs} रुपये.",
        "kn": "ಈ ವಾರ Vaido ಮರಳಿ ತಂದ ರೀಫಿಲ್‌ಗಳು: {rs} ರೂಪಾಯಿ.",
    },
    "brief_lost": {
        "en": "Refills lost this week: {rs} rupees.",
        "te": "ఈ వారం కోల్పోయిన రీఫిల్స్: {rs} రూపాయలు.",
        "hi": "इस हफ़्ते छूटे रीफ़िल: {rs} रुपये.",
        "kn": "ಈ ವಾರ ಕಳೆದುಹೋದ ರೀಫಿಲ್‌ಗಳು: {rs} ರೂಪಾಯಿ.",
    },
    "brief_close": {
        "en": "That is all for today. Good night.",
        "te": "ఈ రోజుకు ఇంతే. శుభ రాత్రి.",
        "hi": "आज के लिए बस इतना. शुभ रात्रि.",
        "kn": "ಇಂದಿಗೆ ಇಷ್ಟೇ. ಶುಭ ರಾತ್ರಿ.",
    },
    "vnote_intro": {
        "en": "A message from your {relation} {who}:",
        "te": "మీ {relation} {who} నుండి ఒక సందేశం:",
        "hi": "आपके लिए {relation} {who} का संदेश:",
        "kn": "ನಿಮ್ಮ {relation} {who} ಅವರಿಂದ ಒಂದು ಸಂದೇಶ:",
    },
    "vnote_intro_plain": {
        "en": "A message from {who}:",
        "te": "{who} నుండి మీకు ఒక సందేశం:",
        "hi": "आपके लिए {who} का संदेश:",
        "kn": "{who} ಅವರಿಂದ ನಿಮಗೆ ಒಂದು ಸಂದೇಶ:",
    },
    # relation words as they sit inside vnote_intro (Hindi in the oblique form: "बेटे सुरेश का")
    "rel_son": {"en": "son", "te": "కొడుకు", "hi": "बेटे", "kn": "ಮಗ"},
    "rel_daughter": {"en": "daughter", "te": "కూతురు", "hi": "बेटी", "kn": "ಮಗಳು"},
    "rel_wife": {"en": "wife", "te": "భార్య", "hi": "पत्नी", "kn": "ಹೆಂಡತಿ"},
    "rel_husband": {"en": "husband", "te": "భర్త", "hi": "पति", "kn": "ಗಂಡ"},
    "rel_brother": {"en": "brother", "te": "సోదరుడు", "hi": "भाई", "kn": "ಸಹೋದರ"},
    "rel_sister": {"en": "sister", "te": "సోదరి", "hi": "बहन", "kn": "ಸಹೋದರಿ"},
    "rel_grandson": {"en": "grandson", "te": "మనవడు", "hi": "पोते", "kn": "ಮೊಮ್ಮಗ"},
    "rel_granddaughter": {"en": "granddaughter", "te": "మనవరాలు", "hi": "पोती", "kn": "ಮೊಮ್ಮಗಳು"},
    # ---- Phase 5: family alerts. Spoken to the family member, in the family member's language.
    # No medicine name, no disease name, no advice: only what happened and that the pharmacist will call.
    "family_call_open": {
        "en": "Namaskaram, this is an automated call from {pharmacy}, for the family of {patient}.",
        "te": "నమస్కారం, ఇది {pharmacy} నుండి ఆటోమేటిక్ కాల్, {patient} గారి కుటుంబం కోసం.",
        "hi": "नमस्कार, यह {pharmacy} की तरफ़ से एक ऑटोमैटिक कॉल है, {patient} जी के परिवार के लिए.",
        "kn": "ನಮಸ್ಕಾರ, ಇದು {pharmacy} ಇಂದ ಸ್ವಯಂಚಾಲಿತ ಕರೆ, {patient} ಅವರ ಕುಟುಂಬಕ್ಕಾಗಿ.",
    },
    "family_reason_no_answer_twice": {
        "en": "{patient} did not answer the last two medicine reminder calls.",
        "te": "{patient} గారు చివరి రెండు మందుల రిమైండర్ కాల్స్‌కు జవాబు ఇవ్వలేదు.",
        "hi": "{patient} जी ने दवा की याद दिलाने वाली पिछली दो कॉल नहीं उठाईं.",
        "kn": "{patient} ಅವರು ಕೊನೆಯ ಎರಡು ಮಾತ್ರೆ ನೆನಪಿನ ಕರೆಗಳಿಗೆ ಉತ್ತರಿಸಲಿಲ್ಲ.",
    },
    "family_reason_missed_doses": {
        "en": "{patient} did not confirm their medicine on two or more days.",
        "te": "{patient} గారు రెండు లేదా అంతకంటే ఎక్కువ రోజులు మందు వేసుకున్నట్టు చెప్పలేదు.",
        "hi": "{patient} जी ने दो या उससे ज़्यादा दिन दवा लेने की पुष्टि नहीं की.",
        "kn": "{patient} ಅವರು ಎರಡು ಅಥವಾ ಹೆಚ್ಚು ದಿನ ಮಾತ್ರೆ ತೆಗೆದುಕೊಂಡಿದ್ದನ್ನು ಖಚಿತಪಡಿಸಲಿಲ್ಲ.",
    },
    "family_reason_refill_not_collected": {
        "en": "{patient}'s medicine refill has not been collected from {pharmacy}.",
        "te": "{patient} గారి మందుల రీఫిల్ ఇంకా {pharmacy} నుండి తీసుకోలేదు.",
        "hi": "{patient} जी की दवा की रीफ़िल अभी तक {pharmacy} से नहीं ली गई है.",
        "kn": "{patient} ಅವರ ಮಾತ್ರೆಗಳ ರೀಫಿಲ್ ಇನ್ನೂ {pharmacy} ಇಂದ ತೆಗೆದುಕೊಂಡಿಲ್ಲ.",
    },
    "family_pharmacist_note": {
        "en": "Pharmacist {pharmacist} will call {patient}.",
        "te": "ఫార్మసిస్ట్ {pharmacist} గారు {patient} గారికి కాల్ చేస్తారు.",
        "hi": "फ़ार्मासिस्ट {pharmacist} जी {patient} जी को कॉल करेंगे.",
        "kn": "ಫಾರ್ಮಸಿಸ್ಟ್ {pharmacist} ಅವರು {patient} ಅವರಿಗೆ ಕರೆ ಮಾಡುತ್ತಾರೆ.",
    },
    "menu_family": {
        "en": "Press 1 to hear this again. Press 2 if you want the pharmacist to call you. Press 9 to stop these family calls.",
        "te": "మళ్ళీ వినడానికి 1 నొక్కండి. ఫార్మసిస్ట్ మీకు కాల్ చేయాలంటే 2 నొక్కండి. ఈ కుటుంబ కాల్స్ ఆపడానికి 9 నొక్కండి.",
        "hi": "फिर से सुनने के लिए 1 दबाइए. फ़ार्मासिस्ट आपको कॉल करें, तो 2 दबाइए. परिवार वाली ये कॉल बंद करने के लिए 9 दबाइए.",
        "kn": "ಮತ್ತೆ ಕೇಳಲು 1 ಒತ್ತಿ. ಫಾರ್ಮಸಿಸ್ಟ್ ನಿಮಗೆ ಕರೆ ಮಾಡಬೇಕಾದರೆ 2 ಒತ್ತಿ. ಈ ಕುಟುಂಬ ಕರೆಗಳನ್ನು ನಿಲ್ಲಿಸಲು 9 ಒತ್ತಿ.",
    },
    "family_say_will_call": {
        "en": "Pharmacist {pharmacist} will call you.",
        "te": "ఫార్మసిస్ట్ {pharmacist} గారు మీకు కాల్ చేస్తారు.",
        "hi": "फ़ार्मासिस्ट {pharmacist} जी आपको कॉल करेंगे.",
        "kn": "ಫಾರ್ಮಸಿಸ್ಟ್ {pharmacist} ಅವರು ನಿಮಗೆ ಕರೆ ಮಾಡುತ್ತಾರೆ.",
    },
    "family_say_stopped": {
        "en": "You will not get family calls from {pharmacy} any more. Thank you.",
        "te": "ఇకపై {pharmacy} నుండి మీకు కుటుంబ కాల్స్ రావు. ధన్యవాదాలు.",
        "hi": "अब आपको {pharmacy} से परिवार वाली कॉल नहीं आएगी. धन्यवाद.",
        "kn": "ಇನ್ನು ಮುಂದೆ {pharmacy} ಇಂದ ನಿಮಗೆ ಕುಟುಂಬ ಕರೆಗಳು ಬರುವುದಿಲ್ಲ. ಧನ್ಯವಾದಗಳು.",
    },
}

# Family screen labels, in the family member's language.
FAMILY_UI = {
    "title": {"en": "{patient}'s family", "te": "{patient} గారి కుటుంబం", "hi": "{patient} जी का परिवार",
              "kn": "{patient} ಅವರ ಕುಟುಂಬ"},
    "shared_note": {"en": "You see only what {patient} agreed to share with family.",
                    "te": "{patient} గారు కుటుంబంతో పంచుకోవడానికి ఒప్పుకున్నది మాత్రమే మీకు కనిపిస్తుంది.",
                    "hi": "आपको सिर्फ़ वही दिखता है जो {patient} जी ने परिवार के साथ साझा करने की अनुमति दी है.",
                    "kn": "{patient} ಅವರು ಕುಟುಂಬದೊಂದಿಗೆ ಹಂಚಿಕೊಳ್ಳಲು ಒಪ್ಪಿದ್ದು ಮಾತ್ರ ನಿಮಗೆ ಕಾಣುತ್ತದೆ."},
    "not_shared": {"en": "{patient} has not agreed to share with family.",
                   "te": "{patient} గారు కుటుంబంతో పంచుకోవడానికి ఒప్పుకోలేదు.",
                   "hi": "{patient} जी ने परिवार के साथ साझा करने की अनुमति नहीं दी है.",
                   "kn": "{patient} ಅವರು ಕುಟುಂಬದೊಂದಿಗೆ ಹಂಚಿಕೊಳ್ಳಲು ಒಪ್ಪಿಲ್ಲ."},
    "week": {"en": "Medicine this week", "te": "ఈ వారం మందులు", "hi": "इस हफ़्ते की दवा", "kn": "ಈ ವಾರದ ಮಾತ್ರೆಗಳು"},
    "refills": {"en": "Refills", "te": "రీఫిల్స్", "hi": "रीफ़िल", "kn": "ರೀಫಿಲ್‌ಗಳು"},
    "alerts": {"en": "Open alerts", "te": "తెరిచి ఉన్న హెచ్చరికలు", "hi": "खुले अलर्ट", "kn": "ತೆರೆದ ಎಚ್ಚರಿಕೆಗಳು"},
    "notices": {"en": "Messages to you", "te": "మీకు వచ్చిన సందేశాలు", "hi": "आपके लिए संदेश", "kn": "ನಿಮಗೆ ಬಂದ ಸಂದೇಶಗಳು"},
    "none": {"en": "Nothing to show.", "te": "చూపించడానికి ఏమీ లేదు.", "hi": "दिखाने के लिए कुछ नहीं.",
             "kn": "ತೋರಿಸಲು ಏನೂ ಇಲ್ಲ."},
    "taken": {"en": "Took it", "te": "వేసుకున్నారు", "hi": "ले ली", "kn": "ತೆಗೆದುಕೊಂಡರು"},
    "missed": {"en": "Missed", "te": "మిస్ అయింది", "hi": "छूट गई", "kn": "ತಪ್ಪಿತು"},
    "problem": {"en": "Problem told to pharmacist", "te": "ఫార్మసిస్ట్‌కు సమస్య చెప్పారు",
                "hi": "फ़ार्मासिस्ट को परेशानी बताई", "kn": "ಫಾರ್ಮಸಿಸ್ಟ್‌ಗೆ ಸಮಸ್ಯೆ ಹೇಳಿದರು"},
    "no_call": {"en": "No call", "te": "కాల్ లేదు", "hi": "कॉल नहीं", "kn": "ಕರೆ ಇಲ್ಲ"},
    "refill_ok": {"en": "Enough medicine till {date}", "te": "{date} వరకు మందు ఉంది",
                  "hi": "{date} तक दवा है", "kn": "{date} ವರೆಗೆ ಮಾತ್ರೆ ಇದೆ"},
    "refill_requested": {"en": "Refill asked for, being prepared", "te": "రీఫిల్ అడిగారు, సిద్ధం చేస్తున్నారు",
                         "hi": "रीफ़िल माँगी गई, तैयार हो रही है", "kn": "ರೀಫಿಲ್ ಕೇಳಿದ್ದಾರೆ, ಸಿದ್ಧಪಡಿಸಲಾಗುತ್ತಿದೆ"},
    "refill_ready": {"en": "Ready to collect at the pharmacy", "te": "ఫార్మసీలో తీసుకోవడానికి సిద్ధంగా ఉంది",
                     "hi": "फ़ार्मेसी पर लेने के लिए तैयार", "kn": "ಫಾರ್ಮಸಿಯಲ್ಲಿ ತೆಗೆದುಕೊಳ್ಳಲು ಸಿದ್ಧ"},
    "refill_due": {"en": "Runs out on {date}", "te": "{date} న అయిపోతుంది", "hi": "{date} को ख़त्म होगी",
                   "kn": "{date} ರಂದು ಮುಗಿಯುತ್ತದೆ"},
    "refill_overdue": {"en": "Ran out on {date}, not collected", "te": "{date} న అయిపోయింది, ఇంకా తీసుకోలేదు",
                       "hi": "{date} को ख़त्म हुई, अभी तक नहीं ली", "kn": "{date} ರಂದು ಮುಗಿದಿದೆ, ಇನ್ನೂ ತೆಗೆದುಕೊಂಡಿಲ್ಲ"},
    "alert_no_answer_twice": {"en": "Did not answer two calls", "te": "రెండు కాల్స్‌కు జవాబు ఇవ్వలేదు",
                              "hi": "दो कॉल नहीं उठाईं", "kn": "ಎರಡು ಕರೆಗಳಿಗೆ ಉತ್ತರಿಸಲಿಲ್ಲ"},
    "alert_missed_doses": {"en": "Missed medicine on 2 or more days", "te": "2 లేదా ఎక్కువ రోజులు మందు మిస్ అయింది",
                           "hi": "2 या ज़्यादा दिन दवा छूटी", "kn": "2 ಅಥವಾ ಹೆಚ್ಚು ದಿನ ಮಾತ್ರೆ ತಪ್ಪಿದೆ"},
    "alert_problem_reported": {"en": "Told the pharmacist about a problem", "te": "ఫార్మసిస్ట్‌కు ఒక సమస్య చెప్పారు",
                               "hi": "फ़ार्मासिस्ट को एक परेशानी बताई", "kn": "ಫಾರ್ಮಸಿಸ್ಟ್‌ಗೆ ಒಂದು ಸಮಸ್ಯೆ ಹೇಳಿದರು"},
    "alert_question_for_pharmacist": {"en": "Asked the pharmacist a question", "te": "ఫార్మసిస్ట్‌ను ఒక ప్రశ్న అడిగారు",
                                      "hi": "फ़ार्मासिस्ट से एक सवाल पूछा", "kn": "ಫಾರ್ಮಸಿಸ್ಟ್‌ಗೆ ಒಂದು ಪ್ರಶ್ನೆ ಕೇಳಿದರು"},
    "alert_refill_requested": {"en": "Asked to talk about a refill", "te": "రీఫిల్ గురించి మాట్లాడాలని అడిగారు",
                               "hi": "रीफ़िल के बारे में बात करनी है", "kn": "ರೀಫಿಲ್ ಬಗ್ಗೆ ಮಾತನಾಡಲು ಕೇಳಿದರು"},
    "alert_call_pharmacist": {"en": "Asked the pharmacist to call", "te": "ఫార్మసిస్ట్ కాల్ చేయాలని అడిగారు",
                              "hi": "फ़ार्मासिस्ट से कॉल करने को कहा", "kn": "ಫಾರ್ಮಸಿಸ್ಟ್ ಕರೆ ಮಾಡಲು ಕೇಳಿದರು"},
    "pharmacist_will_call": {"en": "The pharmacist will call {patient}.", "te": "ఫార్మసిస్ట్ {patient} గారికి కాల్ చేస్తారు.",
                             "hi": "फ़ार्मासिस्ट {patient} जी को कॉल करेंगे.", "kn": "ಫಾರ್ಮಸಿಸ್ಟ್ {patient} ಅವರಿಗೆ ಕರೆ ಮಾಡುತ್ತಾರೆ."},
    # Phase 11: the family voice note
    "vnote_title": {"en": "A voice note for {patient}", "te": "{patient} గారికి ఒక వాయిస్ నోట్",
                    "hi": "{patient} जी के लिए वॉइस नोट", "kn": "{patient} ಅವರಿಗೆ ಒಂದು ವಾಯ್ಸ್ ನೋಟ್"},
    "vnote_hint": {"en": "A short greeting, up to 10 seconds, that plays on {patient}'s medicine calls. The pharmacist "
                         "approves it first. Please don't give medicine instructions.",
                   "te": "{patient} గారి మందుల కాల్స్‌లో వినిపించే చిన్న పలకరింపు, 10 సెకన్ల వరకు. ముందుగా ఫార్మసిస్ట్ "
                         "ఆమోదిస్తారు. దయచేసి మందుల సూచనలు ఇవ్వకండి.",
                   "hi": "{patient} जी की दवा वाली कॉल पर चलने वाला छोटा सा संदेश, 10 सेकंड तक. पहले फ़ार्मासिस्ट इसे "
                         "मंज़ूर करेंगे. कृपया दवा के बारे में निर्देश न दें.",
                   "kn": "{patient} ಅವರ ಔಷಧಿ ಕರೆಗಳಲ್ಲಿ ಕೇಳಿಸುವ ಚಿಕ್ಕ ಶುಭಾಶಯ, 10 ಸೆಕೆಂಡುಗಳವರೆಗೆ. ಮೊದಲು ಫಾರ್ಮಸಿಸ್ಟ್ "
                         "ಒಪ್ಪಿಗೆ ನೀಡುತ್ತಾರೆ. ದಯವಿಟ್ಟು ಔಷಧಿ ಸೂಚನೆಗಳನ್ನು ನೀಡಬೇಡಿ."},
    "vnote_record": {"en": "Record", "te": "రికార్డ్ చేయండి", "hi": "रिकॉर्ड करें", "kn": "ರೆಕಾರ್ಡ್ ಮಾಡಿ"},
    "vnote_stop": {"en": "Stop", "te": "ఆపండి", "hi": "रोकें", "kn": "ನಿಲ್ಲಿಸಿ"},
    "vnote_type": {"en": "The words of your note", "te": "మీ నోట్‌లోని మాటలు", "hi": "आपके नोट के शब्द",
                   "kn": "ನಿಮ್ಮ ನೋಟ್‌ನ ಮಾತುಗಳು"},
    "vnote_send": {"en": "Send for approval", "te": "ఆమోదానికి పంపండి", "hi": "मंज़ूरी के लिए भेजें",
                   "kn": "ಒಪ್ಪಿಗೆಗೆ ಕಳುಹಿಸಿ"},
    "vnote_pending": {"en": "Waiting for the pharmacist to approve", "te": "ఫార్మసిస్ట్ ఆమోదం కోసం వేచి ఉంది",
                      "hi": "फ़ार्मासिस्ट की मंज़ूरी का इंतज़ार", "kn": "ಫಾರ್ಮಸಿಸ್ಟ್ ಒಪ್ಪಿಗೆಗಾಗಿ ಕಾಯುತ್ತಿದೆ"},
    "vnote_approved": {"en": "Approved: plays on {patient}'s medicine calls",
                       "te": "ఆమోదించారు: {patient} గారి మందుల కాల్స్‌లో వినిపిస్తుంది",
                       "hi": "मंज़ूर: {patient} जी की दवा वाली कॉल पर चलेगा",
                       "kn": "ಒಪ್ಪಿಗೆ ಸಿಕ್ಕಿದೆ: {patient} ಅವರ ಔಷಧಿ ಕರೆಗಳಲ್ಲಿ ಕೇಳಿಸುತ್ತದೆ"},
    "vnote_rejected": {"en": "Not approved. You can record a new one.", "te": "ఆమోదించలేదు. కొత్తది రికార్డ్ చేయవచ్చు.",
                       "hi": "मंज़ूर नहीं हुआ. आप नया रिकॉर्ड कर सकते हैं.",
                       "kn": "ಒಪ್ಪಿಗೆ ಸಿಕ್ಕಿಲ್ಲ. ನೀವು ಹೊಸದನ್ನು ರೆಕಾರ್ಡ್ ಮಾಡಬಹುದು."},
    "vnote_delete": {"en": "Delete my voice note", "te": "నా వాయిస్ నోట్ తొలగించండి", "hi": "मेरा वॉइस नोट हटाएँ",
                     "kn": "ನನ್ನ ವಾಯ್ಸ್ ನೋಟ್ ಅಳಿಸಿ"},
}


def fam(key: str, lang: str, **kw) -> str:
    text = _pick(FAMILY_UI, key, lang)
    return text.format(**kw) if kw else text


def v(key: str, lang: str, **kw) -> str:
    """A Vaido phrase in the patient's language (English if a translation is missing)."""
    text = _pick(VAIDO, key, lang)
    return text.format(**kw) if kw else text


EXAMPLES = {
    "en": ["Which tablet at night?", "Capsule before food?", "What is the BP tablet for?"],
    "te": ["రాత్రి ఏ మాత్ర?", "క్యాప్సూల్ భోజనానికి ముందా?", "బీపీ మాత్ర ఎందుకు?"],
    "hi": ["रात को कौन सी गोली?", "कैप्सूल खाने से पहले?", "बीपी की गोली किसलिए है?"],
    "kn": ["ರಾತ್ರಿ ಯಾವ ಮಾತ್ರೆ?", "ಕ್ಯಾಪ್ಸೂಲ್ ಊಟಕ್ಕೆ ಮುಂಚೆನಾ?", "ಬಿಪಿ ಮಾತ್ರೆ ಯಾಕೆ?"],
}


def norm_lang(lang: str | None) -> str:
    lang = (lang or "").split("-")[0].lower()
    return lang if lang in LANGS else DEFAULT_LANG


def _pick(table: dict, key: str, lang: str) -> str:
    entry = table[key]
    return entry.get(lang) or entry["en"]


def t(key: str, lang: str, **kw) -> str:
    """Fill a spoken phrase. English gets sentence-case."""
    text = _pick(PHRASES, key, norm_lang(lang)).format(**kw)
    text = " ".join(text.split())
    if text and text[0].islower():
        text = text[0].upper() + text[1:]
    return text


def ui(key: str, lang: str, **kw) -> str:
    return _pick(UI, key, norm_lang(lang)).format(**kw)


def food(relation: str, lang: str) -> str:
    return _pick(FOOD, relation, norm_lang(lang))


def join(items: list[str], lang: str, conj: str = "and", article: bool = True) -> str:
    """Join with a localised 'and'/'or'. English repeats 'the' for medicine lists."""
    word = CONJ[conj][norm_lang(lang)]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if norm_lang(lang) == "en" and article:  # template supplies the first "the"
        items = [items[0]] + [f"the {x}" for x in items[1:]]
    return ", ".join(items[:-1]) + f" {word} " + items[-1]


def daypart(hour: int) -> str:
    if 4 <= hour < 12:
        return "morning"
    if 12 <= hour < 16:
        return "afternoon"
    if 16 <= hour < 19:
        return "evening"
    return "night"


def time_phrase(hhmm: str, lang: str, form: str = "at") -> str:
    """'20:00' -> 'at 8 PM' / 'రాత్రి 8 గంటలకు' (form='at') or 'రాత్రి 8 గంటలు' (form='is')."""
    lang = norm_lang(lang)
    h, m = (int(x) for x in hhmm.split(":"))
    h12 = h % 12 or 12
    clock = f"{h12}:{m:02d}" if m else f"{h12}"
    part = DAYPART[daypart(h)][lang]
    if lang == "en":
        base = f"{clock} {'AM' if h < 12 else 'PM'}"
        return f"at {base}" if form == "at" else base
    if lang == "te":
        return f"{part} {clock} గంటలకు" if form == "at" else f"{part} {clock} గంటలు"
    if lang == "hi":
        return f"{part} {clock} बजे"
    return f"{part} {clock} ಗಂಟೆಗೆ" if form == "at" else f"{part} {clock} ಗಂಟೆ"


def strings(lang: str) -> dict:
    """Everything the frontend needs for one language."""
    lang = norm_lang(lang)
    return {
        "lang": lang,
        "ui": {k: _pick(UI, k, lang) for k in UI},
        "phrases": {k: _pick(PHRASES, k, lang) for k in PHRASES},
        "examples": EXAMPLES[lang],
        "food": {k: _pick(FOOD, k, lang) for k in FOOD},
        "vaido": {k: _pick(VAIDO, k, lang) for k in VAIDO},
    }
