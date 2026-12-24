"""
Lightweight UI internationalization (i18n) helper.

Supports 'auto' (detects Windows/OS language), 'ja' (Japanese) and 'en' (English).
Zero third-party dependencies so non-Qt modules can also import it safely.
"""

import json
import locale
import os

LANGUAGES = ('auto', 'ja', 'en')

_LOCALES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'locales')
_lang = 'en'
_cache = {}


def detect_system_language():
    """Return 'ja' if the OS UI language is Japanese, otherwise 'en'."""
    if os.name == 'nt':
        try:
            import ctypes
            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            # Primary language ID 0x11 = LANG_JAPANESE
            if (lang_id & 0x3FF) == 0x11:
                return 'ja'
            return 'en'
        except Exception:
            pass
    try:
        loc = (locale.getlocale()[0] or '').lower()
        if loc.startswith('ja') or 'japanese' in loc:
            return 'ja'
    except Exception:
        pass
    return 'en'


def _load_catalog(lang):
    if lang == 'en':
        return {}
    if lang not in _cache:
        path = os.path.join(_LOCALES_DIR, f'{lang}.json')
        try:
            with open(path, 'r', encoding='utf-8') as f:
                _cache[lang] = json.load(f)
        except (OSError, ValueError):
            _cache[lang] = {}
    return _cache[lang]


def set_language(lang='auto'):
    """Activate 'auto', 'ja' or 'en'. Returns the resolved language ('ja' or 'en')."""
    global _lang
    if lang not in LANGUAGES:
        lang = 'auto'
    _lang = detect_system_language() if lang == 'auto' else lang
    _load_catalog(_lang)
    return _lang


def current_language():
    """Resolved active UI language ('ja' or 'en')."""
    return _lang


def is_japanese():
    return _lang == 'ja'


def _fmt(template, kwargs):
    if not kwargs:
        return template
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError, ValueError):
        return template


def t(text, **kwargs):
    """Translate an English UI string (falls back to `text` when English or missing)."""
    if _lang != 'en':
        template = _load_catalog(_lang).get(text, text)
    else:
        template = text
    return _fmt(template, kwargs)


def t_key(key, default='', **kwargs):
    """Translate by explicit catalog key (used for schema descriptions and option labels)."""
    if _lang != 'en':
        template = _load_catalog(_lang).get(key, default)
    else:
        template = default
    return _fmt(template, kwargs)


def t_schema(keys, default=''):
    """Translate a config_schema.yaml description by its dotted key path."""
    return t_key('schema.' + '.'.join(keys), default)


def t_option(field, value):
    """Translate a discrete config option value for display (internal config value stays unchanged)."""
    key = f'option.{field}.{value}'
    if _lang != 'en':
        catalog = _load_catalog(_lang)
        if key in catalog:
            return catalog[key]
    return str(value)


# Initialize once on import using OS language; main.py applies the configured value on startup.
set_language('auto')
