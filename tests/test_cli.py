"""Check console output and errors as a shell caller would consume them."""

import json
import sys

import pytest
import requests

from source_ingest import AcquisitionError, cli, convert

from .conftest import FakeSession


def test_default_markdown_matches_the_api(tmp_path, capsys):
    source = tmp_path / "article.html"
    source.write_text("<h1>Example</h1><p>Keep this text.</p>", encoding="utf-8")

    assert cli.main([str(source)]) == 0
    output = capsys.readouterr()

    assert output.out == convert(source).markdown
    assert output.err == ""


def test_json_reports_a_manually_supplied_source(tmp_path, capsys):
    source = tmp_path / "article.html"
    source.write_text("<h1>Example</h1><p>Keep this text.</p>", encoding="utf-8")
    url = "https://example.org/article"

    assert cli.main([str(source), "--source-url", url, "--format", "json"]) == 0
    output = capsys.readouterr()

    assert json.loads(output.out) == {
        "markdown": convert(source).markdown,
        "title": "Example",
        "source": url,
        "local_copy": str(source),
        "converter": "markitdown",
        "detected_type": "file",
        "acquired_via": "manual",
    }
    assert output.err == ""


@pytest.mark.parametrize("output_format", ["markdown", "json"])
def test_offline_canonical_command(tmp_path, monkeypatch, capsys, output_format):
    monkeypatch.chdir(tmp_path)

    def forbidden(*args, **kwargs):
        pytest.fail("canonical mode attempted acquisition")

    monkeypatch.setattr(cli, "convert", forbidden)
    assert cli.main([
        "https://youtu.be/dQw4w9WgXcQ?si=x",
        "--canonical",
        "--format",
        output_format,
    ]) == 0
    output = capsys.readouterr()
    identity = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    if output_format == "json":
        assert json.loads(output.out) == {"source": identity}
    else:
        assert output.out == f"{identity}\n"
    assert output.err == ""
    assert list(tmp_path.iterdir()) == []


def test_requested_assets_are_written_with_relative_markdown_links(
    tmp_path, monkeypatch, capsys, png_bytes
):
    url = "https://example.org/article"
    diagram = "https://example.org/diagram.png"
    session = FakeSession(
        jina_markdown=f"# Example\n\n![Diagram]({diagram})\n",
        images={diagram: png_bytes},
    )
    monkeypatch.setattr(requests, "head", session.head)
    monkeypatch.setattr(requests, "get", session.get)
    monkeypatch.chdir(tmp_path)

    assert cli.main([url, "--assets-dir", "article assets", "--format", "json"]) == 0
    output = capsys.readouterr()
    payload = json.loads(output.out)

    assert output.err == ""
    assert "[Diagram](article%20assets/img-1.png)" in payload["markdown"]
    relative_path = payload["images"]["kept"][0]["path"]
    assert relative_path == "article assets/img-1.png"
    assert (tmp_path / relative_path).read_bytes() == png_bytes


@pytest.mark.parametrize("output_format", ["markdown", "json"])
def test_failure_keeps_stdout_empty_and_preserves_diagnostics(
    tmp_path, monkeypatch, capsys, output_format
):
    url = "https://example.org/article"
    attempts = [{"step": "primary", "url": url, "outcome": "stub"}]

    def fail(*args, **kwargs):
        print("backend progress")
        print("backend warning", file=sys.stderr)
        raise AcquisitionError("No readable content", attempts, "Example")

    monkeypatch.setattr(cli, "convert", fail)
    assets = tmp_path / "assets"
    assert cli.main([url, "--format", output_format, "--assets-dir", str(assets)]) == 1
    output = capsys.readouterr()

    assert output.out == ""
    assert not assets.exists()
    if output_format == "json":
        assert json.loads(output.err) == {
            "source": url,
            "error": "No readable content",
            "title": "Example",
            "attempts": attempts,
        }
    else:
        assert "No readable content" in output.err
        assert "backend progress" in output.err
