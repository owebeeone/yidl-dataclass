"""Specialize storage protocol rows without any instance-value inspection."""

from copy import deepcopy
from dataclasses import MISSING
import sys
import types
from .copy_support import restore

COPY_METHODS = frozenset(
    ("__getstate__", "__setstate__", "__copy__", "__deepcopy__", "__reduce_ex__")
)


def helper_actions(declaration, definition):
    return (
        definition.policy_class,
        sys.version_info[:2] >= (3, 13) and "__replace__" not in declaration.__dict__,
    )


def add_copy_facts(
    generated, builder, definition, declaration, captures, package_replace
):
    storage_copy, generate_replace = helper_actions(declaration, definition)
    captures.update(
        _y_dc_deepcopy=deepcopy,
        _y_dc_restore=restore,
        _y_dc_replace=package_replace,
        _y_dc_copy_busy_message=f"{declaration.__qualname__}: active lazy copy/pickle is unsupported",
    )
    builder.add(
        generated.CopyClassesCollection,
        generated.DataclassCopyClass(
            cpy_class_id="Model",
            generate_storage_copy=storage_copy,
            generate_replace=generate_replace,
            has_storage_dictionary=not definition.options.slots,
        ),
    )
    if not storage_copy:
        return
    transients = tuple(
        item for item in definition.fields if item.kind.label == "transient"
    )
    transient_names = {item.store_name for item in transients}
    needed = [
        item.store_name
        for item in definition.fields
        if item.kind.stored and item.store_name not in transient_names
    ]
    needed.extend(
        name
        for item in definition.fields
        if item.kind.label == "lazy"
        for name in (item.ready_name, item.busy_name)
    )
    needed.extend(item.provider_name for item in definition.fields if item.retained)
    if definition.options.freezable:
        needed.extend(("_y_dc_frozen", "_y_dc_freezing"))
    inherited = [
        name
        for base in declaration.__mro__[1:]
        for name, value in base.__dict__.items()
        if isinstance(value, types.MemberDescriptorType)
        and name not in ("__weakref__", "__dict__")
    ]
    if definition.options.slots:
        slots = list(
            dict.fromkeys(
                (
                    *needed,
                    *(
                        name
                        for name in inherited
                        if (not name.startswith("_y_dc_") or name in needed)
                        and name not in transient_names
                    ),
                )
            )
        )
    else:
        slots = list(dict.fromkeys(inherited))
    busy = tuple(
        item.busy_name for item in definition.fields if item.kind.label == "lazy"
    )
    if definition.options.freezable:
        busy += ("_y_dc_freezing",)
    # Dictionary-backed flags need guards but no duplicate numeric storage capture.
    rows = list(dict.fromkeys((*slots, *busy)))
    for index, name in enumerate(rows):
        builder.add(
            generated.StateSlotsCollection,
            generated.DataclassStateSlot(
                cpy_slot_id=f"Model.{name}",
                cpy_slot_owner="Model",
                cpy_slot_path=name,
                cpy_slot_index=index,
                cpy_is_busy=name in busy,
                cpy_is_slot=name in slots,
            ),
        )
    # Transient values never enter the state; restoring reinstalls the default.
    for offset, item in enumerate(transients):
        has_factory = item.field.default_factory is not MISSING
        builder.add(
            generated.StateSlotsCollection,
            generated.DataclassStateSlot(
                cpy_slot_id=f"Model.{item.store_name}",
                cpy_slot_owner="Model",
                cpy_slot_path=item.store_name,
                cpy_slot_index=len(rows) + offset,
                cpy_is_slot=False,
                cpy_is_transient=True,
                cpy_reset_factory=has_factory,
                cpy_reset_name=item.factory_name if has_factory else item.default_name,
            ),
        )
