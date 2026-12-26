"""English and Traditional Chinese on the three demonstration pages.

reading_language.json lists, for each page, [text the page writes, [English shown, Chinese shown]]. The switch changes
those texts only: source excerpts, quotations, prompts, policies and the saved model output stay as they were recorded.
"""
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
WORDING = json.loads((HERE/'reading_language.json').read_text(encoding='utf-8'))
CSS = (HERE/'reading_language.css').read_text(encoding='utf-8')
PICKER = ('<div id="cb-locale" role="group" aria-label="Reading language" hidden>'
          '<button type="button" lang="en" data-cb-choice="en" aria-pressed="true">EN</button>'
          '<button type="button" lang="zh-Hant" data-cb-choice="zh" aria-pressed="false">中文</button></div>')


def script(page):
    texts = json.dumps(WORDING[page], ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    source = (HERE/'reading_language.js').read_text(encoding='utf-8')
    assert source.count('@@TEXTS@@') == 1
    return source.replace('@@TEXTS@@', texts)
