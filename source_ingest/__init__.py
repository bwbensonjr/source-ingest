"""Acquire sources and convert them to Markdown."""

from os import PathLike, fspath

from .acquire import extract_doi
from .conversion import AcquisitionError, ConversionError, ConversionResult, convert_source
from .detect import DetectionError
from .images import LocalizeReport, localize_result
from .slug import fallback_name, slugify
from .youtube import canonical_source as _canonical_source

__all__ = [
    "AcquisitionError",
    "ConversionError",
    "ConversionResult",
    "DetectionError",
    "LocalizeReport",
    "canonical_source",
    "convert",
    "extract_doi",
    "fallback_name",
    "localize_images",
    "slugify",
]


def convert(
    source: str | PathLike[str], *, source_url: str | None = None
) -> ConversionResult:
    """Convert a URL or local file and return Markdown and provenance in memory."""
    return convert_source(source, source_url=source_url)


def canonical_source(source: str | PathLike[str]) -> str:
    """Return the source identity without acquiring the document."""
    return _canonical_source(fspath(source))


def localize_images(
    result: ConversionResult, *, assets_dir: str | PathLike[str], link_prefix: str
) -> tuple[str, LocalizeReport]:
    """Return rewritten Markdown and a report after downloading eligible images.

    The prefix is used in Markdown links. For results from other converters,
    return the original Markdown and an empty report.
    """
    return localize_result(result, assets_dir=assets_dir, link_prefix=link_prefix)
