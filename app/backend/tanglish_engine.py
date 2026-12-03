"""
Cutline Studio - Multilingual & Phonetic Engine
Provides:
- Script detection (Telugu, Tamil, Latin, Mixed)
- Native, Roman, and Mixed caption modes
- Indic transliteration (Telugu & Tamil to Latin)
- Multi-lingual hook and viral keyword dictionaries (Telugu-first)
- Subtitle chunking, de-overlapping, and timing optimization
"""

import re
import unicodedata
from typing import List, Dict, Any, Optional

try:
    from indic_transliteration import sanscript
    INDIC_TRANSLIT_AVAILABLE = True
except ImportError:
    INDIC_TRANSLIT_AVAILABLE = False


# Core Tamil Unicode Character Sets
TAMIL_VOWELS = {
    'அ': 'a', 'ஆ': 'aa', 'இ': 'i', 'ஈ': 'ee', 'உ': 'u', 'ஊ': 'oo',
    'எ': 'e', 'ஏ': 'ae', 'ஐ': 'ai', 'ஒ': 'o', 'ஓ': 'o', 'ஔ': 'au',
    'ஃ': 'ak'
}

TAMIL_CONSONANTS = {
    'க': 'k', 'ங': 'ng', 'ச': 'ch', 'ஞ': 'nj', 'ட': 't', 'ண': 'n',
    'த': 'th', 'ந': 'n', 'ப': 'p', 'ம': 'm', 'ய': 'y', 'ர': 'r',
    'ல': 'l', 'வ': 'v', 'ழ': 'zh', 'ள': 'l', 'ற': 'r', 'ன': 'n',
    # Grantha letters
    'ஜ': 'j', 'ஷ': 'sh', 'ஸ': 's', 'ஹ': 'h'
}

TAMIL_VOWEL_SIGNS = {
    'ா': 'aa', 'ி': 'i', 'ீ': 'ee', 'ு': 'u', 'ூ': 'oo',
    'ெ': 'e', 'ே': 'ae', 'ை': 'ai', 'ொ': 'o', 'ோ': 'o', 'ௌ': 'au'
}

VIRAMA = '்'

# Language-keyed Hook Dictionary (Telugu-first)
HOOKS = {
    "te": {
        "did you know": "మీకు తెలుసా?",
        "watch till the end": "చివరి వరకు చూడండి!",
        "this is important": "ఇది చాలా ముఖ్యం",
        "viral_insight": "🔥 99% మందికి తెలియని అసలు నిజం",
        "must_watch": "🤯 చివరి వరకు చూడండి!",
        "high_value": "⚡ హై వాల్యూ",
        "pro_secret": "💡 ప్రో సీక్రెట్",
        "starters": [
            "మీకు తెలుసా", "ఇది చూడండి", "ఈ వీడియోలో", "చాలా ముఖ్యం",
            "ఒక్క క్షణం ఆగండి", "మీరు తెలుసుకోవాల్సింది"
        ],
        "callouts": [
            "పూర్తి వివరాలు ఇక్కడ!",
            "ఈ సీక్రెట్ మిస్ అవ్వకండి!",
            "ఇది ఖచ్చితంగా తెలుసుకోవాలి!"
        ]
    },
    "ta": {
        "did you know": "உங்களுக்கு தெரியுமா?",
        "watch till the end": "கடைசி வரைக்கும் பாருங்க!",
        "this is important": "இது ரொம்ப முக்கியம்",
        "viral_insight": "🔥 99% பேருக்கு தெரியாத உண்மை",
        "must_watch": "🤯 கடைசி வரைக்கும் பாருங்க!",
        "high_value": "⚡ ஹை வேல்யூ",
        "pro_secret": "💡 சீக்ரெட் டிப்ஸ்",
        "starters": [
            "உங்களுக்கு தெரியுமா", "இதை பாருங்க", "இந்த வீடியோல", "முக்கியமான"
        ],
        "callouts": [
            "முழு தகவல் இதோ!",
            "ரகசிய டிப்ஸ்!",
            "கண்டிப்பா பாருங்க!"
        ]
    },
    "en": {
        "did you know": "Did you know?",
        "watch till the end": "Must watch till the end!",
        "this is important": "This is important",
        "viral_insight": "🔥 VIRAL INSIGHT",
        "must_watch": "🤯 MUST WATCH TILL END!",
        "high_value": "⚡ HIGH VALUE",
        "pro_secret": "💡 PRO SECRET",
        "starters": [
            "did you know", "look at this", "watch this", "the truth about", "stop doing"
        ],
        "callouts": [
            "Step-by-step full detail!",
            "Don't miss this tip!",
            "Game changing insight!"
        ]
    }
}


def detect_script(text: str) -> str:
    """
    Detect dominant script in text.
    Returns: 'telugu', 'tamil', 'latin', or 'mixed'.
    """
    if not text:
        return "latin"

    te_count = 0
    ta_count = 0
    latin_count = 0

    for ch in text:
        cp = ord(ch)
        if 0x0C00 <= cp <= 0x0C7F:
            te_count += 1
        elif 0x0B80 <= cp <= 0x0BFF:
            ta_count += 1
        elif (0x0041 <= cp <= 0x005A) or (0x0061 <= cp <= 0x007A):
            latin_count += 1

    total_indic = te_count + ta_count
    if te_count > 0 and ta_count == 0 and latin_count == 0:
        return "telugu"
    if ta_count > 0 and te_count == 0 and latin_count == 0:
        return "tamil"
    if latin_count > 0 and total_indic == 0:
        return "latin"

    # Mixed situations
    if te_count > 0 and ta_count == 0:
        return "telugu" if te_count >= latin_count else "mixed"
    if ta_count > 0 and te_count == 0:
        return "tamil" if ta_count >= latin_count else "mixed"

    return "mixed"


def is_telugu_text(text: str) -> bool:
    return any(0x0C00 <= ord(ch) <= 0x0C7F for ch in text)


def is_tamil_text(text: str) -> bool:
    return any(0x0B80 <= ord(ch) <= 0x0BFF for ch in text)


COMMON_TELUGU_ENGLISH_LOANWORDS = {
    "డిజైర్": "desire",
    "కారు": "car",
    "కార్": "car",
    "ఆటో": "auto",
    "ఆటోలో": "auto lo",
    "టైం": "time",
    "టైమ్": "time",
    "లైఫ్": "life",
    "స్టార్ట్": "start",
    "వెయిట్": "wait",
    "పర్మిషన్": "permission",
    "ఎయిర్పోర్ట్": "airport",
    "సిగ్నల్స్": "signals",
    "సిగ్నల్": "signal",
    "మొబైల్": "mobile",
    "మినిస్టర్": "minister",
    "ఫోన్": "phone",
    "వీడియో": "video",
    "ఛానెల్": "channel",
    "కంటెంట్": "content",
    "క్రియేటర్": "creator",
    "ఫ్రస్ట్రేషన్": "frustration",
    "కమిట్మెంట్": "commitment",
    "రియలైజ్": "realize",
    "రిస్క్": "risk",
    "రెస్పెక్ట్": "respect",
    "డిపెండెంట్": "dependent",
    "సిట్యుయేషన్స్": "situations",
    "కంపెనీ": "company",
    "ఫ్యామిలీ": "family",
    "బిజినెస్": "business",
    "సక్సెస్": "success",
}


def transliterate_telugu_word(word: str) -> str:
    """
    Romanize Telugu script to natural conversational Tenglish spelling
    (preserving long vowels aa/ee/oo and natural n/m anusvara).
    """
    if not is_telugu_text(word):
        return word

    # Check common spoken English loanwords first (preserving trailing punctuation)
    m_punct = re.match(r"^([^\w\u0c00-\u0c7f]*)(.*?)([^\w\u0c00-\u0c7f]*)$", word)
    if m_punct:
        pre, core, post = m_punct.groups()
        if core in COMMON_TELUGU_ENGLISH_LOANWORDS:
            return f"{pre}{COMMON_TELUGU_ENGLISH_LOANWORDS[core]}{post}"

    if not INDIC_TRANSLIT_AVAILABLE:
        return word

    try:
        raw = sanscript.transliterate(word, sanscript.TELUGU, sanscript.ITRANS)
        # Preserve ITRANS long vowels before lowercasing
        s = raw
        s = s.replace("R^i", "ru").replace("L^i", "lu")
        s = s.replace("~N", "n").replace("~n", "n").replace(".n", "n")
        s = s.replace("Sh", "sh").replace("S", "sh").replace("Ch", "chh").replace("GY", "gn")
        s = s.replace(".h", "")

        # Contextual anusvara M: 'm' at word end or before labial p/b/m, 'n' elsewhere
        s = re.sub(r"M(?=[pbmPBM]|$|\s)", "m", s)
        s = s.replace("M", "n")

        # Natural Tenglish long vowels
        s = s.replace("A", "aa").replace("I", "ee").replace("U", "oo")
        s = s.lower()

        # Strip combining marks/diacritics
        s = unicodedata.normalize('NFKD', s)
        s = ''.join(c for c in s if not unicodedata.combining(c))

        # Smooth trailing/awkward clusters
        s = re.sub(r"a{3,}", "aa", s)
        s = re.sub(r"e{3,}", "ee", s)
        s = re.sub(r"o{3,}", "oo", s)
        return s
    except Exception:
        return word


def transliterate_tamil_word(word: str) -> str:
    """
    Romanize Tamil script to natural phonetics in Latin alphabet without leftover Tamil code points.
    Matches 3- and 2-character sequences before single characters, handles ற, maps ஓ to o.
    """
    result = []
    i = 0
    n = len(word)

    while i < n:
        # 1. 3-char sequence check: க்ஷ (k + virama + sh)
        if i + 2 < n and word[i:i+3] == 'க்ஷ':
            next_ch = word[i+3] if i + 3 < n else None
            if next_ch == VIRAMA:
                result.append('ksh')
                i += 4
            elif next_ch in TAMIL_VOWEL_SIGNS:
                result.append('ksh' + TAMIL_VOWEL_SIGNS[next_ch])
                i += 4
            else:
                result.append('ksha')
                i += 3
            continue

        ch = word[i]

        # 2. Vowels
        if ch in TAMIL_VOWELS:
            result.append(TAMIL_VOWELS[ch])
            i += 1
            continue

        # 3. Consonants
        if ch in TAMIL_CONSONANTS:
            cons = TAMIL_CONSONANTS[ch]
            next_ch = word[i+1] if i + 1 < n else None
            if next_ch == VIRAMA:
                result.append(cons)
                i += 2
            elif next_ch in TAMIL_VOWEL_SIGNS:
                result.append(cons + TAMIL_VOWEL_SIGNS[next_ch])
                i += 2
            else:
                result.append(cons + 'a')
                i += 1
            continue

        # 4. Handle any lone Telugu code points if mixed in word (e.g. prompt's றెండు)
        if 0x0C00 <= ord(ch) <= 0x0C7F:
            te_sub = transliterate_telugu_word(ch)
            result.append(te_sub if te_sub != ch else '')
            i += 1
            continue

        result.append(ch)
        i += 1

    tanglish = "".join(result)
    tanglish = re.sub(r'thaa\b', 'tha', tanglish)
    tanglish = re.sub(r'ntu\b', 'ndu', tanglish)
    tanglish = re.sub(r'aa+', 'aa', tanglish)
    tanglish = re.sub(r'ee+', 'ee', tanglish)
    tanglish = re.sub(r'oo+', 'oo', tanglish)
    return tanglish


def telugu_to_tanglish(text: str) -> str:
    """Convert Telugu script to casual, natural Latin romanization."""
    if not text:
        return ""
    tokens = re.split(r'(\s+|[.,!?:;"\'()[\]])', text)
    res = []
    for t in tokens:
        if not t:
            continue
        if is_telugu_text(t):
            res.append(transliterate_telugu_word(t))
        else:
            res.append(t)
    return "".join(res).strip()


def tamil_to_tanglish(text: str) -> str:
    """Convert Tamil script to natural Tanglish phonetics."""
    if not text:
        return ""
    tokens = re.split(r'(\s+|[.,!?:;"\'()[\]])', text)
    res = []
    for t in tokens:
        if not t:
            continue
        if is_tamil_text(t) or any(0x0C00 <= ord(c) <= 0x0C7F for c in t):
            res.append(transliterate_tamil_word(t))
        else:
            res.append(t)
    return "".join(res).strip()


def convert_english_to_tanglish_vibe(text: str, lang: str = "te") -> str:
    """
    Map common English hook phrases to culturally resonant phrases for the selected language.
    Does NOT force Tamil phrases into Telugu transcripts.
    """
    hooks_map = HOOKS.get(lang, HOOKS["te"])
    text_lower = text.lower()
    res = text
    for eng, repl in hooks_map.items():
        if isinstance(repl, str) and eng in text_lower:
            pattern = re.compile(re.escape(eng), re.IGNORECASE)
            res = pattern.sub(repl, res)
    return res


def clean_and_deoverlap_subtitles(
    subtitles: List[Dict[str, Any]],
    min_gap: float = 0.05
) -> List[Dict[str, Any]]:
    """Ensures all subtitle segments are sorted, strictly sequential, and never overlap."""
    if not subtitles:
        return []

    cleaned = []
    for s in subtitles:
        st = round(float(s.get('start', 0.0)), 2)
        en = round(float(s.get('end', st + 1.5)), 2)
        txt = str(s.get('text', '')).strip()
        if not txt:
            continue
        if en <= st:
            en = round(st + 1.0, 2)
        words = s.get('words') or txt.split()
        cleaned.append({
            'start': st,
            'end': en,
            'duration': round(en - st, 2),
            'text': txt,
            'words': words
        })

    cleaned.sort(key=lambda x: x['start'])

    for i in range(len(cleaned) - 1):
        cur_sub = cleaned[i]
        next_sub = cleaned[i + 1]

        if next_sub['start'] <= cur_sub['start']:
            next_sub['start'] = round(cur_sub['start'] + 0.35, 2)

        if cur_sub['end'] > next_sub['start'] - min_gap:
            cur_sub['end'] = round(max(cur_sub['start'] + 0.25, next_sub['start'] - min_gap), 2)
            if cur_sub['end'] + min_gap > next_sub['start']:
                next_sub['start'] = round(cur_sub['end'] + min_gap, 2)
                if next_sub['end'] <= next_sub['start']:
                    next_sub['end'] = round(next_sub['start'] + 0.3, 2)
            cur_sub['duration'] = round(cur_sub['end'] - cur_sub['start'], 2)

    return cleaned


def optimize_subtitle_segments_for_shorts(
    subtitles: List[Dict[str, Any]],
    max_words_per_screen: int = 5,
    caption_mode: str = "native",
    lang: str = "te"
) -> List[Dict[str, Any]]:
    """
    Optimizes subtitle bursts for mobile retention (3-5 words per card).
    Respects caption_mode:
      - 'native': Keep original script (Telugu, Tamil, or English).
      - 'roman': Transliterate Indic script to clean Latin/English alphabet.
      - 'mixed': Keep original script for Indic, leave English as is.
    """
    optimized: List[Dict[str, Any]] = []

    # Pre-sort and clamp raw overlapping YouTube segments BEFORE chunking words
    # so trailing padding doesn't push split chunks late into the next spoken line.
    sorted_raw = sorted(
        [dict(s) for s in subtitles if str(s.get('text', '')).strip()],
        key=lambda x: float(x.get('start', 0.0))
    )
    for idx in range(len(sorted_raw) - 1):
        cur_s = float(sorted_raw[idx].get('start', 0.0))
        cur_e = float(sorted_raw[idx].get('end', cur_s + 2.0))
        nxt_s = float(sorted_raw[idx + 1].get('start', 0.0))
        if nxt_s > cur_s + 0.35 and cur_e > nxt_s - 0.04:
            sorted_raw[idx]['end'] = round(nxt_s - 0.04, 2)

    for sub in sorted_raw:
        start = float(sub.get('start', 0.0))
        end = float(sub.get('end', start + 2.0))
        if end <= start + 0.2:
            end = start + 0.5
        text = str(sub.get('text', '')).strip()
        if not text:
            continue

        # Determine target text based on caption_mode
        processed_text = text

        if caption_mode == "roman":
            if is_telugu_text(text):
                processed_text = telugu_to_tanglish(text)
            elif is_tamil_text(text):
                processed_text = tamil_to_tanglish(text)
        elif caption_mode == "native":
            processed_text = text
        elif caption_mode == "mixed":
            processed_text = text

        words = processed_text.split()
        if not words:
            continue

        if len(words) <= max_words_per_screen:
            optimized.append({
                'start': round(start, 2),
                'end': round(end, 2),
                'duration': round(end - start, 2),
                'text': " ".join(words),
                'words': words
            })
        else:
            # Chunk long lines proportionally by character weight for tighter speech sync
            num_chunks = (len(words) + max_words_per_screen - 1) // max_words_per_screen
            total_dur = max(0.5, end - start)
            chunks = [
                words[c_idx * max_words_per_screen : (c_idx + 1) * max_words_per_screen]
                for c_idx in range(num_chunks)
            ]
            weights = [max(1, sum(len(w) for w in cw)) for cw in chunks]
            total_weight = sum(weights)

            cursor = start
            for cw, wt in zip(chunks, weights):
                c_dur = total_dur * (wt / total_weight)
                c_start = cursor
                c_end = min(end, cursor + c_dur)
                cursor = c_end
                optimized.append({
                    'start': round(c_start, 2),
                    'end': round(max(c_start + 0.25, c_end), 2),
                    'duration': round(max(0.25, c_end - c_start), 2),
                    'text': " ".join(cw),
                    'words': cw
                })

    return clean_and_deoverlap_subtitles(optimized)


TOPIC_HOOKS = {
    "medical": {
        "te": [
            "🔥 డాక్టర్ చెప్పిన అసలు నిజం",
            "🩺 ఆరోగ్యం గురించి ఈ రహస్యం తెలుసా?",
            "⚠️ ఈ ఒక్క తప్పు ప్రాణాలకే ప్రమాదం",
            "💡 డాక్టర్లు ఎవ్వరూ చెప్పని సీక్రెట్",
            "🚨 వెంటనే తెలుసుకోవాల్సిన హెల్త్ టిప్"
        ],
        "ta": [
            "🔥 மருத்துவர் சொன்ன அதிர்ச்சி உண்மை",
            "🩺 உடல்நலம் பற்றி இது உங்களுக்கு தெரியுமா?",
            "⚠️ இந்த தப்பை ஒருபோதும் செய்யாதீங்க!",
            "💡 யாரும் சொல்லாத மருத்துவ ரகசியம்",
            "🚨 உடனடியாக தெரிந்து கொள்ள வேண்டியது"
        ],
        "en": [
            "🔥 WHAT DOCTORS NEVER TOLD YOU",
            "🩺 THE HEALTH TRUTH YOU MUST KNOW",
            "⚠️ THIS MISTAKE CAN COST YOUR LIFE",
            "💡 THE MEDICAL SECRET NO ONE SHARES",
            "🚨 AN ESSENTIAL HEALTH REVELATION"
        ]
    },
    "wealth": {
        "te": [
            "💰 99% మంది చేయని ఆర్థిక సూత్రం",
            "📈 ధనవంతులు పాటించే అసలు రహస్యం",
            "⚡ పేదరికం నుండి బయటపడే సీక్రెట్",
            "💡 ఈ ఒక్క అలవాటు జీవితాన్ని మారుస్తుంది",
            "🔥 నెలకు లక్షలు సంపాదించే అసలు ట్రిక్"
        ],
        "ta": [
            "💰 99% பேருக்கு தெரியாத பண ரகசியம்",
            "📈 பணக்காரர்கள் செய்யும் முக்கிய செயல்",
            "⚡ வாழ்க்கையை மாற்றும் பிசினஸ் ஐடியா",
            "💡 இந்த ஒரு பழக்கம் மாற்றத்தை தரும்",
            "🔥 அதிக வருமானம் ஈட்டும் சூத்திரம்"
        ],
        "en": [
            "💰 99% PEOPLE MISS THIS MONEY RULE",
            "📈 HOW THE WEALTHY ACTUALLY THINK",
            "⚡ THE SECRET TO FINANCIAL FREEDOM",
            "💡 ONE HABIT THAT CHANGES YOUR LIFE",
            "🔥 THE WEALTH BLUEPRINT NO ONE SHARES"
        ]
    },
    "mindset": {
        "te": [
            "🔥 జీవితాన్ని మార్చే విలువైన మాట",
            "💡 ఆలోచనా విధానాన్ని మార్చే క్షణం",
            "⚡ ఎప్పటికీ మర్చిపోకూడని జీవిత పాఠం",
            "🚨 ఈ ఒక్క తప్పు అస్సలు చేయకండి",
            "🤯 జీవితంలో అతిపెద్ద టర్నింగ్ పాయింట్",
            "📌 ప్రతి ఒక్కరూ తెలుసుకోవాల్సిన విషయం"
        ],
        "ta": [
            "🔥 வாழ்க்கையை மாற்றும் தங்க வார்த்தை",
            "💡 சிந்தனையை மாற்றும் தருணம்",
            "⚡ மறக்கவே கூடாத வாழ்க்கை பாடம்",
            "🚨 இந்த தவறை மட்டும் பண்ணாதீங்க",
            "🤯 வாழ்க்கையின் மிகப்பெரிய திருப்புமுனை",
            "📌 அனைவரும் தெரிந்து கொள்ள வேண்டியது"
        ],
        "en": [
            "🔥 THE LESSON THAT CHANGES EVERYTHING",
            "💡 THE MINDSET SHIFT YOU NEED TODAY",
            "⚡ NEVER FORGET THIS LIFE LESSON",
            "🚨 DO NOT MAKE THIS ONE MISTAKE",
            "🤯 THE BIGGEST TURNING POINT",
            "📌 WHAT EVERYONE NEEDS TO HEAR"
        ]
    },
    "general": {
        "te": [
            "🔥 99% మందికి తెలియని అసలు నిజం",
            "⚡ చివరి వరకు చూస్తేనే అర్థమవుతుంది",
            "📌 ప్రతి ఒక్కరూ తెలుసుకోవాల్సిన విషయం",
            "🚨 ఈ ఒక్క తప్పు అస్సలు చేయకండి",
            "💡 ఆలోచనా విధానాన్ని మార్చే క్షణం",
            "🤯 అసలు నిజం తెలిస్తే షాక్ అవుతారు",
            "🎯 ఎవ్వరూ చెప్పని అసలు సీక్రెట్",
            "⚠️ ఈ విషయం తెలిస్తే ఆశ్చర్యపోతారు"
        ],
        "ta": [
            "🔥 99% பேருக்கு தெரியாத உண்மை",
            "⚡ கடைசி வரைக்கும் பார்த்தா புரியும்",
            "📌 அனைவரும் தெரிந்து கொள்ள வேண்டியது",
            "🚨 இந்த தவறை மட்டும் பண்ணாதீங்க",
            "💡 சிந்தனையை மாற்றும் தருணம்",
            "🤯 உண்மை தெரிந்தால் ஆச்சரியப்படுவீர்கள்",
            "🎯 யாரும் சொல்லாத சீக்ரெட்",
            "⚠️ இந்த விஷயம் உங்களை வியக்க வைக்கும்"
        ],
        "en": [
            "🔥 99% OF PEOPLE DON'T KNOW THIS",
            "⚡ WAIT TILL THE VERY END",
            "📌 WHAT EVERYONE NEEDS TO KNOW",
            "🚨 NEVER MAKE THIS ONE MISTAKE",
            "💡 THE ONE INSIGHT YOU NEED",
            "🤯 YOU WON'T BELIEVE WHAT HAPPENS",
            "🎯 THE SECRET NOBODY TALKS ABOUT",
            "⚠️ WATCH THIS BEFORE IT'S TOO LATE"
        ]
    }
}

BADGE_ROTATION = {
    "te": [
        "💡 ప్రో సీక్రెట్",
        "🔥 మోస్ట్ వైరల్",
        "⚡ హై వాల్యూ",
        "📌 తప్పక చూడండి",
        "🤯 మైండ్ బ్లోయింగ్",
        "💎 గోల్డెన్ టిప్",
        "🎯 లైఫ్ లెసన్",
        "🚨 అత్యంత ముఖ్యం"
    ],
    "ta": [
        "💡 சீக்ரெட் டிப்ஸ்",
        "🔥 வைரல் தகவல்",
        "⚡ ஹை வேல்யூ",
        "📌 கண்டிப்பா பாருங்க",
        "🤯 ஆச்சரியம்",
        "💎 கோல்டன் டிப்",
        "🎯 வாழ்க்கை பாடம்",
        "🚨 மிகவும் முக்கியம்"
    ],
    "en": [
        "💡 PRO SECRET",
        "🔥 MOST VIRAL",
        "⚡ HIGH VALUE",
        "📌 MUST WATCH",
        "🤯 MIND BLOWN",
        "💎 GOLDEN ADVICE",
        "🎯 LIFE LESSON",
        "🚨 TOP INSIGHT"
    ]
}


def generate_onscreen_hook_text(
    title: str,
    text_content: str = "",
    lang: Optional[str] = None,
    clip_index: int = 0
) -> Dict[str, str]:
    """
    Generates dynamic on-screen top hook banners and badge chips tailored to the clip's
    specific transcript content. Rotates distinct headlines so no two clips in a session share text.
    """
    combined = (title + " " + text_content).strip()
    if not lang:
        script = detect_script(combined)
        if script == "telugu":
            lang = "te"
        elif script == "tamil":
            lang = "ta"
        elif script == "latin":
            lang = "en"
        else:
            lang = "te"

    lower_comb = combined.lower()

    # Detect semantic domain
    med_keys = ["డాక్టర్", "సర్జరీ", "ఆపరేషన్", "ఆరోగ్యం", "హాస్పిటల్", "వ్యాధి", "గుండె", "నొప్పి", "మందు", "ట్రీట్మెంట్", "క్యాన్సర్", "doctor", "surgery", "operation", "health", "hospital", "heart", "pain", "medical", "treatment", "medicine", "maruthuvar", "உடல்நலம்", "மருத்துவர்"]
    wealth_keys = ["డబ్బు", "పైసలు", "బిజినెస్", "మనీ", "సంపాదన", "ఆదాయం", "ధనం", "ధనవంతు", "రిచ్", "లాభం", "money", "business", "rich", "wealth", "earn", "income", "profit", "investment", "panam", "பணம்", "தொழில்"]
    mindset_keys = ["జీవితం", "పాఠం", "విజయం", "ఓటమి", "ప్రేమ", "సంబంధం", "మనసు", "ఆలోచన", "మోటివేషన్", "కష్టం", "నమ్మకం", "స్నేహం", "లైఫ్", "life", "mindset", "success", "motivation", "lesson", "relationship", "love", "failure", "friend", "advice", "வாழ்க்கை", "வெற்றி"]

    if any(k in lower_comb for k in med_keys):
        topic = "medical"
    elif any(k in lower_comb for k in wealth_keys):
        topic = "wealth"
    elif any(k in lower_comb for k in mindset_keys):
        topic = "mindset"
    else:
        topic = "general"

    topic_pool = TOPIC_HOOKS.get(topic, TOPIC_HOOKS["general"]).get(lang, TOPIC_HOOKS["general"]["te"])
    banner = topic_pool[clip_index % len(topic_pool)]

    badges = BADGE_ROTATION.get(lang, BADGE_ROTATION["te"])
    badge = badges[clip_index % len(badges)]

    callouts = {
        "te": "చివరి వరకు చూడండి!",
        "ta": "கடைசி வரைக்கும் பாருங்க!",
        "en": "Watch till the end!"
    }
    callout = callouts.get(lang, "చివరి వరకు చూడండి!")

    # Preset mapping tailored for inspirewithsai channel
    preset_map = {
        "wealth": "inspire_gold",
        "medical": "emerald_growth",
        "mindset": ["inspire_gold", "royal_purple", "crimson_energy"][clip_index % 3],
        "general": ["inspire_gold", "crimson_energy", "emerald_growth", "royal_purple", "neon_cyan"][clip_index % 5]
    }
    preset = preset_map.get(topic, "inspire_gold")

    return {
        "top_hook": banner,
        "badge_text": badge,
        "callout_text": callout,
        "top_banner": banner,
        "badge": badge,
        "style_preset": preset
    }
