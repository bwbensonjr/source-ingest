"""Exercise the supported library API rather than the converter internals."""

from urllib.parse import quote

import pytest
import requests

from source_ingest import (
    AcquisitionError,
    ConversionError,
    DetectionError,
    canonical_source,
    convert,
    localize_images,
)

from .conftest import FakeResponse, FakeSession

SOURCE = "https://example.org/article"
STUB = "Title: Just a moment...\n\nMarkdown Content:\n"


def _mock_http(monkeypatch, session):
    monkeypatch.setattr(requests, "head", session.head)
    monkeypatch.setattr(requests, "get", session.get)


def test_public_local_conversion_returns_markdown_and_manual_provenance(tmp_path, monkeypatch):
    file = tmp_path / "local.html"
    file.write_text("<h1>Example Article</h1><p>Converted body.</p>", encoding="utf-8")

    def forbidden(*args, **kwargs):
        pytest.fail("local HTML attempted a network request")

    monkeypatch.setattr(requests, "get", forbidden)
    result = convert(file, source_url=SOURCE)

    assert "Converted body." in result.markdown
    assert result.title == "Example Article"
    assert result.source == SOURCE
    assert result.local_copy == str(file)
    assert result.fetched_from is None
    assert result.acquired_via == "manual"
    assert result.converter == "markitdown"
    assert list(tmp_path.iterdir()) == [file]


def test_public_offline_identity_accepts_video_urls_and_paths(monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        pytest.fail("identity lookup made a network request")

    monkeypatch.setattr(requests, "head", forbidden)
    monkeypatch.setattr(requests, "get", forbidden)
    assert canonical_source("https://youtu.be/dQw4w9WgXcQ?si=abc") == (
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    )
    assert canonical_source(tmp_path / "article.pdf") == str(tmp_path / "article.pdf")
    assert list(tmp_path.iterdir()) == []


def test_public_remote_fallback_retains_original_identity(monkeypatch):
    source = "https://arxiv.org/abs/2601.01234"
    alternate = "https://arxiv.org/pdf/2601.01234"
    session = FakeSession(jina_markdown=STUB)

    def get(url, **kwargs):
        if url == f"https://r.jina.ai/{alternate}":
            return FakeResponse(text="# Open Copy\n\nArticle text.\n")
        return session.get(url, **kwargs)

    _mock_http(monkeypatch, session)
    monkeypatch.setattr(requests, "get", get)
    result = convert(source)

    assert result.source == source
    assert result.fetched_from == alternate
    assert result.acquired_via == "url-rewrite"


@pytest.mark.parametrize(
    ("source", "source_url"),
    [(SOURCE, SOURCE), ("article.pdf", "ftp://example.org/article")],
)
def test_public_api_validates_manual_provenance_before_acquisition(
    monkeypatch, source, source_url
):
    def forbidden(*args, **kwargs):
        pytest.fail("invalid input attempted acquisition")

    monkeypatch.setattr(requests, "head", forbidden)
    monkeypatch.setattr(requests, "get", forbidden)
    with pytest.raises(ConversionError, match="source-url"):
        convert(source, source_url=source_url)


def test_missing_file_exposes_public_detection_error(tmp_path):
    with pytest.raises(DetectionError, match="local path does not exist"):
        convert(tmp_path / "missing.pdf")


def test_failed_acquisition_reports_attempts_without_contact_email(
    monkeypatch, tmp_path
):
    email = "curator@example.org"
    monkeypatch.setenv("UNPAYWALL_EMAIL", email)
    monkeypatch.chdir(tmp_path)
    source = "https://example.org/article/10.5555/example"
    lookup = f"https://api.unpaywall.org/v2/10.5555/example?email={quote(email)}"
    session = FakeSession(
        jina_markdown="Title: Learned Title\n\nMarkdown Content:\nReader environment loading\n",
        fail_urls={lookup},
    )
    _mock_http(monkeypatch, session)

    with pytest.raises(AcquisitionError) as caught:
        convert(source)

    error = caught.value
    assert error.title == "Learned Title"
    assert error.attempts[0]["step"] == "primary"
    attempt = next(attempt for attempt in error.attempts if attempt["step"] == "unpaywall")
    assert "lookup failed" in attempt["outcome"]
    assert "?" not in attempt["url"]
    for form in (email, quote(email)):
        assert form not in str(error)
        assert form not in str(error.attempts)
    assert list(tmp_path.iterdir()) == []


def test_localization_is_explicit_and_reports_each_image(tmp_path, monkeypatch, png_bytes):
    diagram = "https://example.org/diagram.png"
    missing = "https://example.org/missing.png"
    markdown = f"# Illustrated\n\n![Diagram]({diagram})\n![Missing]({missing})\n"
    session = FakeSession(jina_markdown=markdown, images={diagram: png_bytes})
    _mock_http(monkeypatch, session)
    monkeypatch.chdir(tmp_path)

    result = convert(SOURCE)

    assert result.markdown == markdown
    assert list(tmp_path.iterdir()) == []
    output, report = localize_images(
        result, assets_dir=tmp_path / "figures", link_prefix="figures"
    )
    assert output == markdown.replace(diagram, "figures/img-1.png")
    assert (tmp_path / "figures" / "img-1.png").read_bytes() == png_bytes
    assert report.kept == [{"src": diagram, "path": "figures/img-1.png"}]
    assert [image["src"] for image in report.skipped] == [missing]
