# Generation, source inspection and distributions

YIDL Dataclass generates Python methods specialized for a declaration. Inspect
those methods when you need to understand a model's constructor, field access or
comparison behavior. Most application code only needs the public declarations
and helpers from `yidl_dataclass`.

## Inspect generated source

```python
from yidl_dataclass import dataclass, generated_source

@dataclass
class Point:
    x: int
    y: int

source = generated_source(Point)
assert isinstance(source, str)
assert "__init__" in source
```

`generated_source(Model)` returns readable inspection source for the actual
composition. It refers to a consumer-installed capture namespace and is not a
standalone model module. Defaults, factories, converters, validators and callable
argument defaults remain captured application objects. They are not serialized or
represented as source literals. Fresh decoration owns fresh captures; shared
resource compilation does not share final classes or live user values.

## Field-specific behavior

Ordinary writable fields use public slots and direct operations. Fields requiring
read-only access, pipelines, lazy evaluation or runtime freezing use specialized
storage and generated accessors. Public properties are assembled from their
field-specific getter/setter/deleter functions. There is no general field access
dispatcher on the ordinary path. Builtin captures protect application field names
such as `property`, `type` and `Exception` from accidental shadowing.

Authored YIDL resources cover core layout and initialization, comparison,
factories/providers, pipelines, policies, lazy state/retention, copying and runtime
freezing. The generated user class is plain Python; stdlib dataclass method
generators do not produce its behavior. Source shape does not establish a speed
or memory advantage.

## Dependencies and backend selection

The consumer depends on published Astichi 1.1.5 and YIDL 0.1.4. On qualified
platform/version combinations with the required published wheels, no SDK source
checkout or rebuild is needed. See the
[platform/backend boundary](GettingStarted.md#platform-and-backend-boundary).
These backend selections are available within their
qualified platform/version combinations:

```sh
ASTICHI_LOWER_ENGINE=python python examples/first_use.py
ASTICHI_LOWER_ENGINE=native-rust python examples/first_use.py
```

YIDL/Astichi composition does not imply wholly Rust execution or parser-free
decoration. Source templates may compile/cache during generation. No handwritten
dynamic method-source generator or consumer AST repair is used.

## Check packaged resources

From an installed wheel, run:

```sh
python -m yidl_dataclass.regenerate_dataclass_base
```

The default operation checks the generated base against the authored resources.
`--write` is for intentional source maintenance, described in
[contributing](../CONTRIBUTING.md). Stable logical source names keep this check
independent of checkout/install paths.

The wheel and sdist include authored resources, the compiled Python base,
regeneration code and `py.typed`, plus the README, API/generation guides and
packaged introductory/runtime-freeze examples. The complete progressive guide
set is available on this site and in the repository; the package inclusion list
is controlled separately. Where the required published SDK wheels are available,
rebuilding from an sdist uses those fixed wheels and the build tool, without
rebuilding SDKs. This does not qualify SDK source builds; see the
platform/backend boundary above.

## Shared resources and release checks

`yidl/shared/comparison.yidl` is a neutral reusable resource owned by this
package. Independent consumers can inherit its equality/order/hash productions
and adapt their field reads. Undoable consumes a pinned authoritative wheel
resource at regeneration time and has no Dataclass runtime dependency. Its
transaction/view behavior is a separate API.

Release preparation belongs to Gearu; see [RELEASE.md](../RELEASE.md).
The package workflow tests supported CPython 3.12–3.15 and both backends, checks
wheel/sdist metadata, and runs installed-wheel examples and regeneration outside
the checkout. Registry publication is limited to the release workflow. The
[documentation workflow](../.github/workflows/docs.yml) independently verifies
examples, builds this site and checks its local links, search and exclusions.

## Experimental decorator composition

The experimental `yidl_dataclass.extensions.compose_dataclass(factory, **options)`
returns a decorator that shares ordinary Dataclass generation. The factory
receives the original declaration and returns a fresh extension object
for that declaration.

- `family` is a [DataclassFamily](API.md#independent-decorator-families)
  token. `runtime` implements the Dataclass builder and assembly interface,
  typically by deriving a YIDL concept from `DataclassBase`.
- `names` identifies declarations the extension handles outside ordinary
  construction. Validate those names and markers before excluding them.
  Use `annotations` and `namespace` mappings to install their public surface.
- `plan(definition, captures)` returns the ordinary model definition to
  generate, including any extra slots. `contribute(builder, captures)`
  supplies additional facts before assembly. The extension owns its facts
  and captures for this decoration only.

The extension interface exposes generation internals. Test downstream
concepts against the exact Dataclass build they consume. Ordinary callers
continue to use `@dataclass` without these hooks.

## Generated code cache

YIDL Cache ships as a dependency and runs by default. Set
`YIDL_DATACLASS_CACHE=off` before importing the package to skip cache
reads and writes for this process. The enabled values are `on`, `true`,
`yes` and `1` (case insensitive). Other values disable it.

Entries live under `~/.yidl/cache`. Set `YIDL_DATACLASS_CACHE_DIR` to an
absolute, private directory to isolate them. Use a physical path without
symlinks. If storage is unavailable or unsafe, generation proceeds normally.

Each decoration still validates the class and plans its fields. Compiled
code and inspection source can be reused when the ordered builder facts,
generator dependencies, backend and compilation context match. Execution
always binds the current declaration's defaults, callbacks and bases.
The dependency inventory uses modification times and sizes. Restart after
generator edits. If edits preserve both, use a fresh directory or disable
caching.

Derived decorators opt in by exposing a shared
`yidl_dataclass.code_cache.GenerationCache(package_name)` as `code_cache`
on their extension. Use a distinct generator package for each runtime.
Only opt in when that package plus the shared dependencies cover all
generator inputs and the frozen builder rows capture every code decision.
Unsupported fact values fall back to generation.
