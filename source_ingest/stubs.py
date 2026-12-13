"""Reject common interstitials and reader shells before accepting a conversion.

A stub counts as a failed acquisition attempt. The checks recognize bot checks,
error pages, loading shells, and unusually short PDF and PostScript results.
"""

import re

from . import detect

DOCUMENT_ROUTES = {detect.DOCLING, detect.POSTSCRIPT}
DOCUMENT_WORD_FLOOR = 150

# Jina Reader's own header warnings. These are the most reliable signals: Jina
# reports the HTTP status it actually received from the target.
_JINA_ERROR_WARNING = re.compile(
    r"^Warning:\s+Target URL returned error (\d{3})", re.MULTILINE
)
_JINA_CAPTCHA_WARNING = re.compile(
    r"^Warning:\s+This page maybe requiring CAPTCHA", re.MULTILINE
)

_BOT_CHECK_PHRASES = (
    "just a moment...",
    "performing security verification",
    "checking your browser before accessing",
    "verify you are human",
    "verifies you are not a bot",
    "enable javascript and cookies to continue",
    "attention required! | cloudflare",
    "ddos protection by",
)

_ERROR_TITLE = re.compile(
    r"\b(page not[- ]found|404 not found|403 forbidden|access denied|"
    r"500 internal server error|service unavailable|not found)\b",
    re.IGNORECASE,
)

_LOADING_SHELL_PHRASES = (
    "you need to enable javascript to run this app",
    "please enable javascript to view",
    "this site requires javascript",
    "loading epdf",
    # ACM's ePDF reader shell: the publication is fetched by script after load.
    "reader environment loading",
    "loading publication (",
)

# Leading Jina header lines, removed before counting words so the header alone
# never makes a stub look substantial.
_JINA_HEADER = re.compile(r"^(Title|URL Source|Warning|Published Time):.*$", re.MULTILINE)


def _title(markdown):
    from .slug import extract_title

    return extract_title(markdown) or ""


def word_count(markdown):
    body = _JINA_HEADER.sub("", markdown)
    body = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", body)  # images
    body = re.sub(r"\]\([^)]*\)", "]", body)  # link targets
    return len(re.findall(r"[A-Za-z]{2,}", body))


def classify(markdown, route, remote=True):
    """Return a short reason string if ``markdown`` is a stub, else None.

    ``remote`` is False for a local file. The word floor then does not apply: a
    local file was placed deliberately by the curator, who has already judged it
    to be the source, so only the unmistakable interstitial patterns are checked.
    """
    lowered = markdown.lower()
    title = _title(markdown)

    match = _JINA_ERROR_WARNING.search(markdown)
    if match:
        return f"error page (target returned HTTP {match.group(1)})"
    if _JINA_CAPTCHA_WARNING.search(markdown):
        return "bot check or captcha page"
    if any(phrase in lowered for phrase in _BOT_CHECK_PHRASES):
        return "bot check or captcha page"
    if title and _ERROR_TITLE.search(title):
        return f"error page (titled '{title}')"
    words = word_count(markdown)
    if words < 400 and any(p in lowered for p in _LOADING_SHELL_PHRASES):
        return "JavaScript loading shell, no content"
    if remote and route in DOCUMENT_ROUTES and words < DOCUMENT_WORD_FLOOR:
        return f"implausibly thin for a document ({words} words)"
    return None
