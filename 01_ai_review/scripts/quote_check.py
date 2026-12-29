"""The quotation rule shared by score_saved_results.py and run_lab.py. Standard library only.

A finding rests on a quotation when the quotation says something a reader can check, its exact
characters are in the agreement, and they are in the Section named beside it. The rule looks at
words, not at length: "two years" and "60" can be checked; a space, a period or "the" cannot.
Whether the quoted words support the finding is a question for the person who reviews it.
"""
import re

# English connecting words. A quotation made of nothing else gives a reader nothing to look up.
CONNECTING = frozenset(("a an and any are as at be been but by do does for from has have if in into is it its of on "
                        "no not or shall so such than that the their then there these this those to under upon was were "
                        "which will with").split())


def has_text(value):
    """Text with at least one letter or digit. Spaces, line breaks and punctuation do not fill a field."""
    return isinstance(value, str) and any(c.isalnum() for c in value)


def checkable(quote):
    """A number, or a word other than a connecting word or a single letter."""
    if not has_text(quote):
        return False
    return any(any(c.isdigit() for c in word) or (word.casefold() not in CONNECTING and not (len(word) == 1 and word.isascii()))
               for word in re.findall(r"[^\W_]+", quote))


def quoted_in(quote, text):
    """The exact characters, not cut inside a word: "sclosure" is not a quotation of "disclosure"."""
    def inside_word(left, right):
        return (left + right).isascii() and left.isalnum() and right.isalnum()
    at = text.find(quote)
    while at != -1:
        end = at + len(quote)
        if not (at and inside_word(text[at - 1], quote[0])) and not (end < len(text) and inside_word(quote[-1], text[end])):
            return True
        at = text.find(quote, at + 1)
    return False


def check_quote(issue, source, sections):
    """(is it in the agreement, is it in the stated Section, what is wrong with it or None)"""
    quote, place = issue["source_quote"], issue["source_locator"]
    if not checkable(quote):
        return False, False, "source_quote has no words or numbers to check"
    if not quoted_in(quote, source):
        return False, False, "source_quote is not in the agreement"
    if place not in sections:
        return True, False, f"source_locator {place} is not a Section of the agreement"
    if not quoted_in(quote, sections[place]):
        return True, False, f"source_quote is in the agreement but not in {place}"
    return True, True, None
