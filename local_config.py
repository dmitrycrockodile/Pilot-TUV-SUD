"""Read local credentials without executing shell code or overriding the environment."""
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ALLOWED = {'GOOGLE_MAPS_API_KEY', 'OPENROUTER_API_KEY', 'OPENROUTER_MODEL', 'ANTHROPIC_BASE_URL', 'ANTHROPIC_AUTH_TOKEN', 'EXTRACTION_MODEL', 'GEMINI_API_KEY', 'GEMINI_MAPS_MODEL'}


def load_env(path=None):
    target = Path(path) if path is not None else ROOT / '.env'
    if not target.exists():
        return
    for number, line in enumerate(target.read_text(encoding='utf-8').splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        match = re.fullmatch(r'([A-Z_][A-Z0-9_]*)\s*=\s*(.*)', line)
        if not match:
            raise ValueError(f'Invalid .env line {number}. Use KEY=value.')
        key, value = match.groups()
        if key not in ALLOWED:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] in ('"', "'") and value[-1] == value[0]:
            value = value[1:-1]
        if '\x00' in value:
            raise ValueError(f'Invalid .env line {number}.')
        os.environ.setdefault(key, value)
