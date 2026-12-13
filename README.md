# Source Ingest

Convert web pages, PDFs, PostScript, YouTube transcripts, and supported local files into Markdown. The Python API and command-line tool use the same routing and acquisition pipeline.

## Install

Install the tagged release into a Python project with:

```bash
uv add git+https://github.com/bwbensonjr/source-ingest --tag v0.1.0
```

Install the standalone command with:

```bash
uv tool install git+https://github.com/bwbensonjr/source-ingest@v0.1.0
```

Prebuilt wheels are available from the [GitHub releases](https://github.com/bwbensonjr/source-ingest/releases).

For development from this checkout, run `uv sync --locked`, then `uv run pytest`. Build a wheel with `uv build --wheel`.

## Command line

```bash
source-ingest article.html > article.md
source-ingest https://example.org/article --format json
source-ingest copy.pdf --source-url https://example.org/paper
source-ingest --canonical 'https://youtu.be/dQw4w9WgXcQ?si=example'
source-ingest https://example.org/article --assets-dir figures > article.md
```

By default, stdout contains only the Markdown body. `--format json` produces one object with the Markdown, title, source, converter, detected type, and acquisition method. It includes `fetched_from` or `local_copy` when applicable. Failed conversions return a nonzero exit status, leave stdout empty, and print the reason to stderr. JSON mode returns a structured error with the attempted steps and best known title when available.

`--canonical` prints the source identity without fetching content. In JSON mode it prints a `source` field. It normalizes YouTube video URLs and returns other inputs as given.

Images are downloaded only on request and only for eligible web content converted by Jina Reader. `--assets-dir` writes to the supplied directory and makes links relative to the working directory. Redirect Markdown to a file in the working directory so those links resolve. JSON output includes the image report. Markdown mode writes the report to stderr.

## Python

```python
from pathlib import Path

from source_ingest import ConversionError, DetectionError, convert, localize_images

try:
    result = convert(Path("article.html"))
except (ConversionError, DetectionError) as error:
    print(error)
else:
    print(result.title, result.converter)
    Path("article.md").write_text(result.markdown, encoding="utf-8")

result = convert("https://example.org/article")
markdown, report = localize_images(result, assets_dir="figures", link_prefix="figures")
Path("article-with-images.md").write_text(markdown, encoding="utf-8")
```

`convert(source, source_url=...)` associates a local copy with its original HTTP(S) URL. It returns a `ConversionResult` in memory. `AcquisitionError`, a subclass of `ConversionError`, exposes `attempts` and `title` for an exhausted fallback chain. `canonical_source` is the offline identity helper. `extract_doi`, `fallback_name`, and `slugify` are available for callers that need the same source naming rules.

`localize_images` takes a filesystem destination and an unescaped Markdown link prefix relative to the caller's output document. Its report contains `kept` and `skipped` lists. Individual download failures leave the original URL in the Markdown. A non-Jina result returns its original Markdown and an empty report.

## Backends and configuration

- Web URLs use Jina Reader. Configure `JINA_API_KEY` in the environment for authenticated requests. The pipeline also tries eligible publisher rewrites, open-access copies, direct HTML conversion, or archived pages. `UNPAYWALL_EMAIL` enables the optional Unpaywall lookup.
- PDF and PostScript conversion use Docling, which may download models on first use and needs a writable model cache. PostScript also requires the Ghostscript executable `gs` on `PATH`.
- YouTube conversion fetches metadata and an available transcript without downloading media. It reports when captions are unavailable or when YouTube refuses the request.
- Other supported local documents, including HTML, use MarkItDown.
