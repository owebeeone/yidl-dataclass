"""Foreign decorators may share Dataclass machinery without sharing ownership."""

import pytest
from yidl_dataclass import dataclass, DataclassDefinitionError, DataclassFamily

FAMILY = DataclassFamily("example")


class ForeignMarker:
    __yidl_field_family__ = FAMILY


@pytest.mark.parametrize("slots", [True, False])
def test_foreign_marker_is_not_a_literal_default(slots):
    class Consumer:
        value: int = ForeignMarker()

    with pytest.raises(DataclassDefinitionError, match="value.*example"):
        dataclass(Consumer, slots=slots)


@pytest.mark.parametrize("indirect", [True, False])
def test_foreign_model_with_shared_dataclass_metadata(indirect):
    @dataclass
    class Base:
        value: int

    # Simulate a consumer retaining all Dataclass metadata on its output.
    Base.__yidl_model_family__ = FAMILY

    class Intermediate(Base):
        __slots__ = ()

    class Child(Intermediate if indirect else Base):
        pass

    with pytest.raises(DataclassDefinitionError, match="Base.*example"):
        dataclass(Child)


def test_foreign_model_value_is_not_a_marker():
    class Value:
        __yidl_model_family__ = FAMILY

    instance = Value()

    @dataclass
    class Model:
        value: Value = instance

    assert Model().value is instance
    assert "__yidl_model_family__" not in vars(Model)


def test_unrelated_attributes_do_not_opt_in():
    class Value:
        __yidl_field_family__ = "existing"

    @dataclass
    class Model:
        __yidl_model_family__ = "existing"
        value: Value = Value()

    assert isinstance(Model().value, Value)


def test_redecorating_foreign_model_is_rejected():
    class Foreign:
        __yidl_model_family__ = FAMILY

    with pytest.raises(DataclassDefinitionError, match="Foreign.*example"):
        dataclass(Foreign)


@pytest.mark.parametrize("name", ["", "  ", None])
def test_family_requires_a_diagnostic_name(name):
    with pytest.raises(ValueError, match="family name"):
        DataclassFamily(name)


# Two independent extensions with the same diagnostic label.
OTHER = DataclassFamily("example")


class OtherMarker:
    __yidl_field_family__ = OTHER


@pytest.mark.parametrize(
    "consumer, producer, marker",
    [(FAMILY, OTHER, OtherMarker), (OTHER, FAMILY, ForeignMarker)],
)
def test_extensions_reject_each_other_and_native_declarations(
    consumer, producer, marker
):
    from yidl_dataclass import field, const

    @dataclass
    class Native:
        value: int

    class Foreign:
        __yidl_model_family__ = producer

    class Own:
        __yidl_model_family__ = consumer

    class Mixed(Own, Foreign):
        pass

    for base in (Native, Foreign, Mixed):
        with pytest.raises(DataclassDefinitionError, match="foreign model"):
            consumer.validate_model(base)
    for declaration in (field(default=1), const(), marker()):
        with pytest.raises(DataclassDefinitionError, match="foreign field"):
            consumer.validate_field("value", declaration)

    consumer.validate_model(Own)
    producer.validate_field("value", marker())
    consumer.validate_field("value", Foreign())


def test_native_decorator_rejects_second_extension():
    class Other:
        __yidl_model_family__ = OTHER

    class Child(Other):
        pass

    class Mixed:
        value: int = OtherMarker()

    with pytest.raises(DataclassDefinitionError, match="foreign model"):
        dataclass(Child, slots=False)
    with pytest.raises(DataclassDefinitionError, match="foreign field"):
        dataclass(Mixed)


def test_independent_decorators_can_reuse_the_dataclass_builder():
    from yidl_dataclass import _generated_dataclass_base
    from yidl_dataclass.extensions import compose_dataclass

    class Extension:
        runtime = _generated_dataclass_base
        names = ()
        annotations = {}
        namespace = {}

        def __init__(self, cls, family):
            self.family = family

        def plan(self, definition, captures):
            return definition

        def contribute(self, builder, captures):
            pass

    first = compose_dataclass(lambda cls: Extension(cls, FAMILY))
    second = compose_dataclass(lambda cls: Extension(cls, OTHER))

    @first
    class Base:
        x: int

    @first
    class Child(Base):
        y: int

    assert Child(1, 2).x == 1
    for decorator in (dataclass, second):
        with pytest.raises(DataclassDefinitionError, match="foreign model"):
            decorator(type("Derived", (Child,), {}))
