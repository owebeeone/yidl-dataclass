"""Transient fields: runtime state outside the model value, reset by copies."""

import copy
import pickle
from dataclasses import FrozenInstanceError, fields
import pytest
from yidl_dataclass import (
    asdict,
    astuple,
    dataclass,
    field,
    replace,
    transient,
    DataclassDefinitionError,
)


class Session:
    """Stands in for a connection or other per-process handle."""

    def __init__(self, label="fresh"):
        self.label = label


@dataclass(freezable=True)
class Record:
    name: str
    session: Session = transient(default_factory=Session, init=True, kw_only=True)
    hits: int = transient(default=0)


def test_transient_is_outside_value_operations():
    first = Record("a", session=Session("one"))
    second = Record("a", session=Session("two"))
    second.hits = 5
    assert first == second
    assert "session" not in repr(first) and "hits" not in repr(first)
    assert str(first) == "Record(name='a')"
    assert [item.name for item in fields(first)] == ["name"]
    assert asdict(first) == {"name": "a"}
    assert astuple(first) == ("a",)
    assert first.session.label == "one"
    assert second.hits == 5


def test_transient_init_is_opt_in_and_defaults_apply():
    value = Record("a")
    assert value.session.label == "fresh"
    assert value.hits == 0
    with pytest.raises(TypeError):
        Record("a", hits=3)


def test_freeze_leaves_transient_writable_and_unvisited():
    @dataclass(freezable=True)
    class Child:
        label: str

    @dataclass(freezable=True)
    class Parent:
        name: str
        child: Child = transient(default_factory=lambda: Child("c"))
        log: list = transient(default_factory=list)

    value = Parent("p")
    value.freeze()
    with pytest.raises(FrozenInstanceError):
        value.name = "q"
    value.log.append("still mutable")
    value.log = ["replaced"]
    del value.log
    value.log = []
    value.child.label = "child was not frozen"
    assert value.child.label == "child was not frozen"


def test_transient_is_writable_in_frozen_models():
    @dataclass(frozen=True)
    class Point:
        x: int
        cache: object = transient(default=None)

    point = Point(1)
    with pytest.raises(FrozenInstanceError):
        point.x = 2
    point.cache = "computed"
    assert point.cache == "computed"
    assert point == Point(1)


@pytest.mark.parametrize(
    "duplicate",
    [copy.copy, copy.deepcopy, lambda value: pickle.loads(pickle.dumps(value))],
    ids=["copy", "deepcopy", "pickle"],
)
def test_copies_reset_transient_to_its_default(duplicate):
    value = Record("a", session=Session("live"))
    value.hits = 9
    clone = duplicate(value)
    assert clone == value
    assert clone.name == "a"
    assert clone.session.label == "fresh"
    assert clone.session is not value.session
    assert clone.hits == 0
    assert value.session.label == "live" and value.hits == 9


def test_copy_reset_preserves_freeze_state():
    value = Record("a", session=Session("live"))
    value.freeze()
    clone = copy.deepcopy(value)
    with pytest.raises(FrozenInstanceError):
        clone.name = "b"
    clone.session = Session("rebound")
    assert clone.session.label == "rebound"


def test_replace_resets_unless_supplied():
    value = Record("a", session=Session("live"))
    value.hits = 4
    reset = replace(value, name="b")
    assert reset.session.label == "fresh" and reset.hits == 0
    carried = replace(value, session=value.session)
    assert carried.session is value.session


def test_transient_inherits_and_resets_in_subclasses():
    @dataclass(freezable=True)
    class Derived(Record):
        extra: int = 0

    value = Derived("a", extra=1, session=Session("live"))
    value.freeze()
    value.hits = 2
    clone = copy.deepcopy(value)
    assert clone == value
    assert (clone.session.label, clone.hits, clone.extra) == ("fresh", 0, 1)


def test_transient_requires_a_reset_value():
    with pytest.raises(DataclassDefinitionError, match="default or default_factory"):
        transient()
    with pytest.raises(DataclassDefinitionError, match="default or default_factory"):
        transient(init=True)


def test_transient_factory_cannot_take_providers():
    def from_name(name):
        return name

    with pytest.raises(DataclassDefinitionError, match="transient factory"):

        @dataclass
        class Bad:
            name: str
            echo: str = transient(default_factory=from_name)


def test_transient_rejects_value_options():
    for option in ("repr", "compare", "hash", "freeze", "mutable", "converter"):
        with pytest.raises(TypeError):
            transient(default=None, **{option: None})


def test_transient_annotation_kind_conflicts():
    from typing import ClassVar

    with pytest.raises(DataclassDefinitionError, match="annotation kind conflict"):

        @dataclass
        class Bad:
            value: ClassVar[int] = transient(default=0)


def test_transient_can_feed_a_named_factory():
    def doubled(seed):
        return seed * 2

    @dataclass
    class Model:
        seed: int = transient(default=3, init=True)
        value: int = field(default_factory=doubled)

    model = Model(seed=5)
    assert (model.seed, model.value) == (5, 10)
    assert Model(seed=5) != Model(seed=6)
    assert copy.deepcopy(model).value == 10
    assert copy.deepcopy(model).seed == 3
