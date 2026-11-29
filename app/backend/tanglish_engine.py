"""
Tanglish Engine
Comprehensive Tamil-to-Tanglish transliteration, colloquial slang enhancement,
and subtitle timing optimizer for high-retention short-form videos.
"""

import re
from typing import List, Dict, Any, Optional

# Core Tamil Unicode Character Sets
TAMIL_VOWELS = {
    'அ': 'a', 'ஆ': 'aa', 'இ': 'i', 'ஈ': 'ee', 'உ': 'u', 'ஊ': 'oo',
    'எ': 'e', 'ஏ': 'ae', 'ஐ': 'ai', 'ஒ': 'o', 'ஓ': 'oa', 'ஔ': 'au',
    'ஃ': 'ak'
}

TAMIL_CONSONANTS = {
    'க': 'k', 'ங': 'ng', 'ச': 'ch', 'ஞ': 'nj', 'ட': 't', 'ண': 'n',
    'த': 'th', 'ந': 'n', 'ப': 'p', 'ம': 'm', 'ய': 'y', 'ர': 'r',
    'ல': 'l', 'வ': 'v', 'ழ': 'zh', 'ள': 'l', 'ற்': 'r', 'ன': 'n',
    # Grantha letters
    'ஜ': 'j', 'ஷ': 'sh', 'ஸ': 's', 'ஹ': 'h', 'க்ஷ': 'ksh'
}

TAMIL_VOWEL_SIGNS = {
    'ா': 'aa', 'ி': 'i', 'ீ': 'ee', 'ு': 'u', 'ூ': 'oo',
    'ெ': 'e', 'ே': 'ae', 'ை': 'ai', 'ொ': 'o', 'ோ': 'oa', 'ௌ': 'au'
}

VIRAMA = '்'

# Colloquial spoken Tanglish dictionary for common Tamil terms & viral slang
COLLOQUIAL_MAP = {
    'வணக்கம்': 'Vanakkam',
    'நண்பர்களே': 'Nanbargalae',
    'இந்த': 'Indha',
    'வீடியோ': 'Video',
    'வீடியோவில்': 'Video-la',
    'வீடியோல': 'Video-la',
    'முக்கியமான': 'Mukkiyamaana',
    'தகவல்': 'Thagaval',
    'பார்க்க': 'Paarkka',
    'பாருங்க': 'Paarunga',
    'போறோம்': 'Porom',
    'தெரியுமா': 'Theriyuma',
    'எப்படி': 'Eppadi',
    'ஏன்': 'Yaen',
    'இதை': 'Idhai',
    'இதைப்பற்றி': 'Idha pathi',
    'செஞ்சா': 'Senja',
    'பண்ணா': 'Panna',
    'சொல்றேன்': 'Solren',
    'கேளுங்க': 'Kaelunga',
    'கடைசி': 'Kadaisi',
    'வரைக்கும்': 'Varaikkum',
    'கட்டாயம்': 'Kattayam',
    'பாக்கலாம்': 'Paakkalaam',
    'சூப்பர்': 'Super',
    'அருமை': 'Arumai',
    'உண்மை': 'Unmai',
    'ரகசியம்': 'Ragasiyam',
    'உங்களுக்கு': 'Ungalukku',
    'நன்றி': 'Nandri',
    'லைக்': 'Like',
    'ஷேர்': 'Share',
    'சப்ஸ்கிரைப்': 'Subscribe',
    'பார்க்கலாம்': 'Paarkkalaam',
    'நினைக்கிறீர்களா': 'Ninaikkireengala',
    'ஆச்சரியம்': 'Aachariyam',
    'விஷயம்': 'Vishayam',
    'முக்கியம்': 'Mukkiyam',
    'செம': 'Sema',
    'மாஸ்': 'Mass',
    'கண்டிப்பா': 'Kandippa',
    'அடுத்தது': 'Aduthadhu',
    'முதல்': 'Mudhal',
    'இரண்டாவது': 'Rendaavadhu'
}

# English phrases to popular spoken Tanglish hook phrases
ENG_TO_TANGLISH_HOOKS = {
    "did you know": "Ungalukku theriyuma?",
    "look at this": "Idha konjam paarunga!",
    "watch till the end": "Kadaisi varaikkum paarunga!",
    "this is crazy": "Idhu sema crazy-ah irukku!",
    "secret tip": "Secret tip solren kettu therinjukonga!",
    "don't miss this": "Idha miss panniradheenga!",
    "the biggest mistake": "Romba periya mistake idhudhan!",
    "how to": "Epdi pannanum-na...",
    "step by step": "Step by step-ah paakalaam",
    "the truth about": "Pathina unmaiyana secret:",
    "every single day": "Every single day daily-ah",
    "unbelievable": "Namba mudiyadha vishayam!"
}


def is_tamil_text(text: str) -> bool:
    """Check if the text contains Tamil Unicode characters (U+0B80 - U+0BFF)."""
    for ch in text:
        if '\u0b80' <= ch <= '\u0bff':
            return True
    return False


def transliterate_tamil_word(word: str) -> str:
    """
    Transliterate a single Tamil word to natural phonetics in Latin alphabet (Tanglish).
    """
    clean_word = word.strip('.,!?:;"\'()[]')
    if clean_word in COLLOQUIAL_MAP:
        rep = COLLOQUIAL_MAP[clean_word]
        return word.replace(clean_word, rep)

    result = []
    i = 0
    n = len(word)

    while i < n:
        ch = word[i]

        if ch in TAMIL_VOWELS:
            result.append(TAMIL_VOWELS[ch])
            i += 1
            continue

        if ch in TAMIL_CONSONANTS:
            cons_sound = TAMIL_CONSONANTS[ch]
            next_ch = word[i + 1] if i + 1 < n else None

            if next_ch == VIRAMA:
                result.append(cons_sound)
                i += 2
            elif next_ch in TAMIL_VOWEL_SIGNS:
                vowel_sound = TAMIL_VOWEL_SIGNS[next_ch]
                result.append(cons_sound + vowel_sound)
                i += 2
            else:
                result.append(cons_sound + 'a')
                i += 1
            continue

        result.append(ch)
        i += 1

    tanglish = "".join(result)
    tanglish = re.sub(r'thaa\b', 'tha', tanglish)
    tanglish = re.sub(r'aa+', 'aa', tanglish)
    tanglish = re.sub(r'ee+', 'ee', tanglish)
    tanglish = re.sub(r'oo+', 'oo', tanglish)
    return tanglish


def tamil_to_tanglish(text: str) -> str:
    """Convert full Tamil or mixed text to punchy, conversational Tanglish."""
    if not text:
        return ""
    tokens = re.split(r'(\s+|[.,!?:;"\'()[\]])', text)
    converted_tokens = []
    for token in tokens:
        if not token:
            continue
        if is_tamil_text(token):
            converted_tokens.append(transliterate_tamil_word(token))
        else:
            converted_tokens.append(token)
    return "".join(converted_tokens).strip()


def convert_english_to_tanglish_vibe(text: str) -> str:
    text_lower = text.lower()
    tanglish_version = text
    for eng, tang in ENG_TO_TANGLISH_HOOKS.items():
        if eng in text_lower:
            pattern = re.compile(re.escape(eng), re.IGNORECASE)
            tanglish_version = pattern.sub(tang, tanglish_version)
    return tanglish_version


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
    max_words_per_screen: int = 5
) -> List[Dict[str, Any]]:
    optimized: List[Dict[str, Any]] = []
    for sub in subtitles:
        start = float(sub.get('start', 0.0))
        end = float(sub.get('end', start + 2.0))
        text = str(sub.get('text', '')).strip()
        if not text:
            continue

        if is_tamil_text(text):
            tanglish_text = tamil_to_tanglish(text)
        else:
            tanglish_text = convert_english_to_tanglish_vibe(text)

        words = tanglish_text.split()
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
            total_duration = max(0.5, end - start)
            chunk_size = max_words_per_screen
            chunks = [words[i:i + chunk_size] for i in range(0, len(words), chunk_size)]
            num_chunks = len(chunks)
            chunk_dur = total_duration / num_chunks

            for idx, chunk in enumerate(chunks):
                c_start = round(start + (idx * chunk_dur), 2)
                c_end = round(start + ((idx + 1) * chunk_dur), 2)
                optimized.append({
                    'start': c_start,
                    'end': c_end,
                    'duration': round(c_end - c_start, 2),
                    'text': " ".join(chunk),
                    'words': chunk
                })

    return clean_and_deoverlap_subtitles(optimized)


def generate_onscreen_hook_text(title: str, topic_summary: str = "") -> Dict[str, str]:
    clean_title = re.sub(r'[\(\)\[\]\|#]', '', title).strip()
    hooks = [
        {"top": "🤯 MUST WATCH TILL END!", "badge": "🔥 VIRAL INSIGHT", "highlight": "Kadaisi varaikkum miss pannadheenga!"},
        {"top": "⚡ 99% PEOPLE DON'T KNOW THIS", "badge": "💡 PRO SECRET", "highlight": "Mukkiyamaana trick idhudhan!"},
        {"top": "🔥 SECRET YOU CANNOT MISS", "badge": "✨ EXCLUSIVE", "highlight": "Romba simple aana secret!"},
        {"top": "💡 INFORMATIVE MASTERCLASS", "badge": "⚡ HIGH VALUE", "highlight": "Step-by-step full detail!"}
    ]
    import random
    selected = random.choice(hooks)
    if len(clean_title) > 0 and len(clean_title) <= 40:
        top_text = f"🔥 {clean_title.upper()}"
    else:
        top_text = selected["top"]

    return {
        "top_hook": top_text,
        "badge_text": selected["badge"],
        "callout_text": selected["highlight"]
    }
