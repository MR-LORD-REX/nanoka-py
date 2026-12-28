# Development

## Set up a checkout

Use Python 3.11 or newer. Run the following from the project root.

```sh
python -m pip install -e ".[dev,docs]"
python -m pytest -q
python -m ruff check src tests examples
python -m ruff format --check src tests examples
python -m mypy
python -m build
```

The default tests serve synthetic manifests and JSON over loopback. They exercise
the HTTP transport, bounded updates, offline cache reads, all five detail methods,
and all five endgame calendars. No live CDN account or keys are required.

## Run live examples

```sh
python examples/lookup.py
python examples/compare.py
python examples/endgame.py
```

The comparison example accepts two positional builds, such as
`python examples/compare.py 4.7.54 4.8`, when those builds remain available.
Examples write JSON to the current directory's `.nanoka_cache/`.

## Build and serve the documentation

```sh
python -m mkdocs build --strict
python -m mkdocs serve
```

Open [the local site](http://127.0.0.1:8000/). MkDocs reads the API reference
from the Python package. Edit public docstrings in Google style and examples in
the relevant guide.

The workflow in `.github/workflows/docs.yml` checks pull requests and manual builds.
Pushes and manual runs on the repository's default branch deploy the site. Set the
repository's **Settings → Pages → Source** to **GitHub Actions** for deployment.
The deploy job alone receives Pages write and identity token permissions.
