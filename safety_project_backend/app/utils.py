# app/utils.py
import sys
from pathlib import Path

# The i18n.py file should exist in the root directory as a normal part of our project.
# We just import from it directly. This is simple and robust.
from i18n import TRANSLATIONS

def t(key: str, language: str = 'english') -> str:
    """
    Centralized translation helper function.
    """
    lang = language.lower()
    if lang not in TRANSLATIONS:
        lang = 'english'
    return TRANSLATIONS.get(lang, {}).get(key, key)