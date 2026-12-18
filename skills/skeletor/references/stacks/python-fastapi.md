# Python with FastAPI

One package, named after the pattern with underscores (`modular_monolith`), beside `tests/`. Create the
project with `uv init --app --vcs none`, delete the `main.py` it writes, and replace the
placeholder `description` in `pyproject.toml`.

**Dependencies:** `fastapi` and `uvicorn`, then `uv add --dev pytest httpx`. Add them with
`uv add`, so that the versions are today's.

**Routes** are one `APIRouter` per subject. Give every route a `response_model` or a return
type, so that `/docs` shows the shape.

**A port** that needs an interface is a `typing.Protocol`. The adapter doesn't inherit
from it. A pattern with no interfaces uses plain module functions or one class.

**Wiring:** a `create_app()` in `main.py` that builds the parts and passes them in,
for example `http.router(lending)` returning an `APIRouter`. Skip `Depends` for this. It
hides the wiring, and the wiring is what the example is for.

**Types:** `dataclass(frozen=True)` for a core that must stay free of the framework, and
Pydantic models at the edge. Where the pattern has one set of types, use Pydantic
for all of them.

**Front doors** are `__init__.py` with an `__all__`. Put the module's own functions in
`service.py`, its types in `models.py`, and let `__init__.py` only re-export them and the router. The module's `web.py`
imports from `service`, because importing its own front door is a circular import.
Python doesn't enforce front doors, so the shape test does.

**A second process** is a package with `__main__.py`, started with
`uv run python -m <package>.worker`.

**Logging:** call `logging.basicConfig(level="INFO")` in `create_app()` and in a worker's
`__main__.py`. Uvicorn only sets up its own loggers, so without this the fake mailer's line never shows.

**Run:** `uv run uvicorn <package>.main:app --host 127.0.0.1 --port 8000`.
**Check:** `uv run pytest`. Set `pythonpath = ["."]` under `[tool.pytest.ini_options]`.

**Shape test** (`tests/test_shape.py`): parse each file with `ast`, collect `Import` and
`ImportFrom` names that start with the package name, and compare them with the
table. Use absolute imports everywhere, and have the test fail on a relative one.
`from pkg.modules import catalog` and `from pkg.modules.catalog import store` hide the part in
the imported name, so look at `module.name` as well. Count that name as a part only if
a file or folder of that name exists: `from pkg.modules.catalog import find` is the front door
being used the right way.

Ways to write an import, for breaking it on purpose: `import a.b`, `from a.b import c`,
`from a import b`.
