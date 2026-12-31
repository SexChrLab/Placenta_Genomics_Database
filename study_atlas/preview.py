"""Preview a generated Atlas locally with the same URL layout as GitHub Pages."""

import argparse
from pathlib import Path

from flask import Flask, abort, redirect, send_from_directory
from werkzeug.routing import PathConverter

from atlas_config import BASE_PATH, PROJECT, normalize_base_path


class AssetPath(PathConverter):
    # Keep the file handler out of the API's automatic OPTIONS response.
    regex = r"(?!api/)[^/].*?"


def create_preview(public, review=None, queue=None, *, base_path=BASE_PATH, with_suggestions=False):
    """Serve static files by default. Only opt-in previews can accept suggestions."""
    site = normalize_base_path(base_path)
    if review is not None and site == "/figure-review/":
        raise ValueError("The Atlas and figure review need different URL paths.")
    if queue is not None and not with_suggestions:
        raise ValueError("--queue requires --with-suggestions.")

    app = Flask(__name__, static_folder=None, instance_path=str(PROJECT / "instance"))
    private = Path(queue or Path(app.instance_path) / "suggestions.sqlite").resolve()
    app.url_map.converters["asset"] = AssetPath
    if with_suggestions:
        from suggestions import suggestions

        app.config["SUGGESTIONS_DB"] = private
        app.register_blueprint(suggestions, url_prefix=site.rstrip("/"))

    if site != "/":

        @app.get("/")
        def home():
            return redirect(site)

    def mount(prefix, endpoint, folder):
        root = Path(folder).resolve()
        if root == private or root in private.parents:
            raise ValueError("The suggestion queue must be outside both served folders.")
        if not (root / "index.html").is_file():
            raise ValueError(f"Missing generated index.html in {root}")

        def serve(filename="index.html"):
            # send_from_directory blocks parent traversal. Check symlinks too.
            if root not in (root / filename).resolve().parents:
                abort(404)
            html = filename.lower().endswith(".html")
            response = send_from_directory(root, filename, conditional=not html)
            if html:
                response.headers["Cache-Control"] = "no-store"
            return response

        app.add_url_rule(prefix, endpoint, serve)
        app.add_url_rule(prefix + "<asset:filename>", endpoint, serve)

    mount(site, "atlas", public)
    if review is not None:
        mount("/figure-review/", "review", review)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", type=Path, default=PROJECT / "dist")
    parser.add_argument(
        "--base-path", default=BASE_PATH, help="Same URL path used by the generator"
    )
    parser.add_argument("--review", type=Path, help="Optional separate figure review build")
    parser.add_argument(
        "--with-suggestions",
        action="store_true",
        help="Enable the local suggestion API and private queue",
    )
    parser.add_argument(
        "--queue", type=Path, help="Private SQLite queue outside the served folders"
    )
    parser.add_argument("--port", type=int, default=5287)
    args = parser.parse_args()
    try:
        server = create_preview(
            args.public,
            args.review,
            args.queue,
            base_path=args.base_path,
            with_suggestions=args.with_suggestions,
        )
    except ValueError as exc:
        parser.error(str(exc))
    server.run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
