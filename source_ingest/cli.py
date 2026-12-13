"""Console interface for standalone source conversion."""

import argparse
import json
import os
import sys
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import asdict
from io import StringIO
from pathlib import Path

from . import AcquisitionError, ConversionError, DetectionError
from . import canonical_source, convert, localize_images


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="source-ingest", description="Convert a URL or local file to Markdown."
    )
    parser.add_argument("source", help="HTTP(S) URL or local file")
    parser.add_argument(
        "--format", choices=("markdown", "json"), default="markdown",
        help="output format (default: markdown)",
    )
    parser.add_argument("--source-url", metavar="URL", help="original URL of a local copy")
    parser.add_argument(
        "--canonical", action="store_true",
        help="print the source identity without acquiring content",
    )
    parser.add_argument(
        "--assets-dir", type=Path, metavar="DIR",
        help="download eligible Jina images and rewrite their links relative to this working directory",
    )
    args = parser.parse_args(argv)
    as_json = args.format == "json"

    if args.canonical:
        if args.source_url is not None or args.assets_dir is not None:
            parser.error("--canonical cannot be used with --source-url or --assets-dir")
        source = canonical_source(args.source)
        print(json.dumps({"source": source}) if as_json else source)
        return 0

    diagnostics = StringIO() if as_json else sys.stderr
    try:
        with redirect_stdout(diagnostics), redirect_stderr(diagnostics):
            result = convert(args.source, source_url=args.source_url)
            markdown = result.markdown
            images = None
            if args.assets_dir is not None:
                prefix = Path(os.path.relpath(args.assets_dir)).as_posix()
                markdown, report = localize_images(
                    result, assets_dir=args.assets_dir, link_prefix=prefix
                )
                images = report.as_dict()
    except (ConversionError, DetectionError, OSError) as exc:
        if as_json:
            error = {"source": args.source_url or args.source, "error": str(exc)}
            if isinstance(exc, AcquisitionError):
                error["attempts"] = exc.attempts
                error["title"] = exc.title
            print(json.dumps(error), file=sys.stderr)
        else:
            print(str(exc), file=sys.stderr)
        return 1

    if as_json:
        payload = {key: value for key, value in asdict(result).items() if value is not None}
        payload["markdown"] = markdown
        if images is not None:
            payload["images"] = images
        print(json.dumps(payload))
    else:
        if images is not None:
            print(json.dumps({"images": images}), file=sys.stderr)
        sys.stdout.write(markdown)
    return 0


if __name__ == "__main__":
    sys.exit(main())
