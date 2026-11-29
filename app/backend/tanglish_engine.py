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
        "viral_insight": "🔥 వైరల్ ఇన్‌సైట్",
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
        "viral_insight": "🔥 வைரல் இன்சைட்",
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


def transliterate_telugu_word(word: str) -> str:
    """
    Romanize Telugu script to casual Latin spelling with no diacritics/macrons.
    """
    if not is_telugu_text(word):
        return word

    if not INDIC_TRANSLIT_AVAILABLE:
        return word

    try:
        raw = sanscript.transliterate(word, sanscript.TELUGU, sanscript.ITRANS)
        # Simplify ITRANS artifacts to casual spelling
        s = raw.replace("M", "m").replace(".h", "h").replace("~N", "n").replace("~n", "n")
        s = s.lower()
        # Strip diacritics
        s = unicodedata.normalize('NFKD', s)
        s = ''.join(c for c in s if not unicodedata.combining(c))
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
            next_sub['start'] = round(cur_sub['start'] + 0.3, 2)

        if cur_sub['end'] > next_sub['start']:
            cur_sub['end'] = round(max(cur_sub['start'] + 0.3, next_sub['start'] - min_gap), 2)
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

    for sub in subtitles:
        start = float(sub.get('start', 0.0))
        end = float(sub.get('end', start + 2.0))
        text = str(sub.get('text', '')).strip()
        if not text:
            continue

        # Determine target text based on caption_mode
        processed_text = text
        detected = detect_script(text)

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
                'start': start,
                'end': end,
                'duration': round(end - start, 2),
                'text': " ".join(words),
                'words': words
            })
        else:
            # Chunk long lines into chunks of at most max_words_per_screen
            num_chunks = (len(words) + max_words_per_screen - 1) // max_words_per_screen
            total_dur = max(0.5, end - start)
            chunk_dur = total_dur / num_chunks

            for c_idx in range(num_chunks):
                c_start = start + (c_idx * chunk_dur)
                c_end = c_start + chunk_dur
                c_words = words[c_idx * max_words_per_screen : (c_idx + 1) * max_words_per_screen]
                optimized.append({
                    'start': round(c_start, 2),
                    'end': round(c_end, 2),
                    'duration': round(c_end - c_start, 2),
                    'text': " ".join(c_words),
                    'words': c_words
                })

    return clean_and_deoverlap_subtitles(optimized)


def generate_onscreen_hook_text(title: str, text_content: str = "", lang: Optional[str] = None) -> Dict[str, str]:
    """Generates on-screen top hook banners and badge chips for viral retention."""
    if not lang:
        script = detect_script(title + " " + text_content)
        if script == "telugu":
            lang = "te"
        elif script == "tamil":
            lang = "ta"
        elif script == "latin":
            lang = "en"
        else:
            lang = "te"

    lang_hooks = HOOKS.get(lang, HOOKS["te"])
    clean_title = title.upper()
    banner = lang_hooks.get("viral_insight", "🔥 VIRAL INSIGHT")
    badge = lang_hooks.get("must_watch", "🤯 MUST WATCH TILL END!")
    callout = lang_hooks.get("watch_till_end", "చివరి వరకు చూడండి!")

    if "DOCTOR" in clean_title or "SURGERY" in clean_title or "సర్జరీ" in title:
        banner = "🔥 NOT MY SUCCESS" if lang == "en" else "🔥 నా విజయం కాదు"
        badge = "💡 I AM ONLY A VEHICLE" if lang == "en" else "💡 నేను కేవలం సాధనాన్ని"
    elif "SECRET" in clean_title or "MISTAKE" in clean_title or "తప్పు" in title:
        banner = "⚡ 99% PEOPLE DON'T KNOW THIS" if lang == "en" else "⚡ 99% మందికి తెలియదు"
        badge = "💡 PRO SECRET" if lang == "en" else "💡 ప్రో సీక్రెట్"

    return {
        "top_hook": banner,
        "badge_text": badge,
        "callout_text": callout,
        "top_banner": banner,
        "badge": badge
    }
