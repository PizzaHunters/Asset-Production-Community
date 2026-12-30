"""Bounded metadata reader for uncooked, versioned UE4/UE5 editor packages.

Reads registry tags, optional thumbnails, and Blueprint name/import/export
tables. No object deserialization, Blueprint execution or resolution of
inherited components. Names and references are evidence, not runtime tests.
"""
from __future__ import annotations

from pathlib import Path
from struct import Struct, unpack


class _Reader:
    def __init__(self, file):
        self.file = file
        self.limit = min(file.seek(0, 2), 128 << 20)
        file.seek(0)
        self.budget = 16 << 20
        self.offset = 0

    def read(self, size):
        if not 0 <= size <= self.budget or self.offset + size > self.limit:
            raise ValueError("package metadata exceeds bounds")
        self.budget -= size
        self.offset += size
        data = self.file.read(size)
        if len(data) != size:
            raise ValueError("truncated package")
        return data

    def seek(self, offset):
        if not 0 <= offset <= self.limit:
            raise ValueError("invalid package offset")
        self.file.seek(offset)
        self.offset = offset

    def skip(self, size):
        self.seek(self.offset + size)

    def integer(self):
        return unpack("<i", self.read(4))[0]

    def count(self, maximum=100_000):
        count = self.integer()
        if not 0 <= count <= maximum:
            raise ValueError("invalid table count")
        return count

    def string(self, maximum=12 << 20):
        length = self.integer()
        if not length:
            return ""
        size = -length * 2 if length < 0 else length
        if size > maximum:
            raise ValueError("oversized FString")
        raw = self.read(size)
        term = b"\0\0" if length < 0 else b"\0"
        if not raw.endswith(term):
            raise ValueError("unterminated FString")
        return raw[:-len(term)].decode("utf-16-le" if length < 0 else "latin-1")


def _summary(r):
    # FPackageFileSummary, use UE4 version numbers for legacy editor files.
    magic, legacy, _, ue4 = unpack("<Iiii", r.read(16))
    version = r.integer() if legacy <= -8 else ue4
    r.skip(4)  # licensee version
    modern = legacy in (-8, -9) and ue4 == 522 and 1000 <= version <= 1018
    old = legacy in (-6, -7) and 485 <= ue4 <= 522
    if magic != 0x9E2A83C1 or not (modern or old):
        raise ValueError("unsupported package version")
    if version >= 1016:  # PackageSavedHash precedes TotalHeaderSize
        r.skip(20)
        size = r.integer()
    r.skip(r.count(4096) * 20)  # custom version GUIDs and revision numbers
    if version < 1016:
        size = r.integer()
    if not r.offset < size <= r.limit:
        raise ValueError("invalid package header size")
    r.limit = size
    package = r.string(8192)
    if r.integer() & 0x80000000:
        raise ValueError("cooked or filtered package")
    names = r.count(), r.integer()
    if version >= 1008:
        r.skip(8)  # soft object paths
    if version >= 516:
        r.string()  # localization ID
    r.skip(8)  # gatherable text data
    exports = r.count(), r.integer()
    imports = r.count(), r.integer()
    if version >= 1015:
        r.skip(16)  # Verse cells
    if version >= 1014:
        r.skip(4)  # metadata offset
    # Depends, soft package references, searchable names, thumbnails.
    r.skip(16 if version >= 510 else 12)
    thumbnail_table = r.integer()
    if version >= 1018:
        r.skip(8)  # import type hierarchies
    if version < 1016:
        r.skip(16)
    if version >= 518:
        r.skip(16 if version >= 520 else 32)  # persistent GUID and legacy owner
    r.skip(r.count(4096) * 8)  # generation records
    for _ in range(2):
        r.skip(10)
        r.string()
    r.skip(4)
    if r.integer():
        raise ValueError("compressed package")
    r.skip(4)
    for _ in range(r.count(4096)):
        r.string()
    if legacy > -7 and r.integer():
        raise ValueError("unsupported texture allocation table")
    registry = r.integer()
    if not r.offset <= registry < size:
        raise ValueError("missing asset registry")
    return package, version, names, imports, exports, registry, thumbnail_table


def _registry(r, offset, stem, version):
    r.seek(offset)
    if version >= 521:
        r.skip(8)  # dependency data offset in uncooked packages
    choice = None
    for _ in range(r.count(4096)):
        name, cls = r.string(8192), r.string(8192).rsplit(".", 1)[-1]
        tags = {r.string(): r.string() for _ in range(r.count(8192))}
        if not choice or name.casefold() == stem.casefold():
            choice = name, cls, tags
    if not choice or not choice[0] or not choice[1]:
        raise ValueError("empty asset registry")
    return choice


def _tables(r, v, names, imports, exports):
    r.seek(names[1])
    strings = []
    for _ in range(names[0]):
        strings.append(r.string(2048))
        if v >= 504:
            r.read(4)  # serialized name hashes

    def fname(index, number):
        if not 0 <= index < len(strings) or number < 0:
            raise ValueError("invalid name index")
        if not number:
            return strings[index]
        r.budget -= len(strings[index]) + 12  # cap repeated expanded names
        if r.budget < 0:
            raise ValueError("expanded names exceed bounds")
        return f"{strings[index]}_{number - 1}"

    # FObjectImport / FObjectExport, omitting fields after the object name.
    imp_size = 28 + 8 * (v >= 520) + 4 * (v >= 1003)
    exp_size = (88 + 16 * (v < 1005) + 4 * (v >= 1006)
                + 4 * (v >= 1003) + 16 * (v >= 1010))
    exp_size -= 4 * (v < 508) + 8 * (v < 511) + 20 * (v < 507)
    imp_names, imp_classes = [], []
    r.seek(imports[1])
    row = Struct(f"<8xii4xii{imp_size - 28}x")
    for ci, cn, ni, nn in row.iter_unpack(r.read(imports[0] * row.size)):
        imp_names.append(fname(ni, nn))
        imp_classes.append(fname(ci, cn))

    exp_names, references = [], []
    r.seek(exports[1])
    prefix = 12 if v >= 508 else 8
    row = Struct(f"<i{prefix}xii{exp_size - prefix - 12}x")
    for ref, ni, nn in row.iter_unpack(r.read(exports[0] * row.size)):
        if not -len(imp_names) <= ref <= exports[0]:
            raise ValueError("invalid class index")
        references.append(ref)
        exp_names.append(fname(ni, nn))

    exp_classes = [imp_names[-ref - 1] if ref < 0 else
                   exp_names[ref - 1] if ref else "Class" for ref in references]
    return imp_names, imp_classes, exp_names, exp_classes


def _object_path(value):
    """Remove a class wrapper such as /Script/CoreUObject.Class'...'."""
    return value.partition("'")[2].rstrip("'") if "'" in value else value


def read_package(path: Path) -> dict:
    """Read one primary asset, raising ValueError on unsupported metadata.

    Imports/exports are object names, paired by position with their classes.
    Only Blueprints have those tables read. Component evidence consists of
    generated variable templates and exported classes ending in Component.
    I/O errors propagate as OSError. No game project is required at import.
    """
    path = Path(path)
    with path.open("rb", buffering=16384) as file:
        r = _Reader(file)
        package, version, names, imports, exports, registry, _ = _summary(r)
        name, cls, tags = _registry(r, registry, path.stem, version)
        im, ic, ex, ec = [], [], [], []
        if cls.endswith("Blueprint"):
            im, ic, ex, ec = _tables(r, version, names, imports, exports)
    templates = {n: c for n, c in zip(ex, ec)
                 if n.endswith("_GEN_VARIABLE") or c.endswith("Component")}
    return {
        "cls": cls, "name": name, "package": package, "version": version,
        "parent": _object_path(tags.get("ParentClass", "")),
        "native_parent": _object_path(tags.get("NativeParentClass", "")),
        "components": sorted(set(templates.values())),
        "component_templates": templates,
        "imports": im, "import_classes": ic,
        "exports": ex, "export_classes": ec,
        "tags": tags,
    }


def read_thumbnail(path: Path) -> bytes | None:
    """Return the primary asset's embedded PNG/JPEG, without decoding it.

    Skip absent, unsupported or malformed thumbnail metadata. As with
    read_package, file access errors are left to the caller.
    """
    path = Path(path)
    with path.open("rb", buffering=16384) as file:
        try:
            r = _Reader(file)
            _, version, _, _, _, registry, table = _summary(r)
            if not r.offset <= table < registry:
                return None
            name, cls, _ = _registry(r, registry, path.stem, version)
            # UAsset layout: compressed images, thumbnail table, asset registry.
            r.limit = registry
            r.seek(table)
            for _ in range(r.count(4096)):
                kind = r.string(8192).rsplit(".", 1)[-1]
                obj, offset = r.string(8192), r.integer()
                if obj != name or kind != cls:
                    continue
                r.limit = table
                r.seek(offset)
                width, height, size = unpack("<iii", r.read(12))
                # UE uses negative height for JPEG thumbnails.
                if not (0 < width <= 4096 and 0 < abs(height) <= 4096
                        and 0 < size <= 4 << 20):
                    return None
                data = r.read(size)
                if data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"):
                    return data
                if data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"IEND\xaeB\x60\x82"):
                    return data
                return None
        except ValueError:
            return None
    return None
