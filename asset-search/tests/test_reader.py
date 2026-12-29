"""Synthetic package metadata tests. No engine install or game project required."""
import sys
import tempfile
import unittest
from pathlib import Path
from struct import pack

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
try:
    from ue_package import read_package
finally:
    sys.path.pop(0)


def _ints(*values):
    return pack(f"<{len(values)}i", *values)


def _string(text):
    if text.isascii():
        return _ints(len(text) + 1) + text.encode("ascii") + b"\0"
    raw = text.encode("utf-16-le") + b"\0\0"
    return _ints(-len(raw) // 2) + raw


def _package(version=1018, cls="Blueprint", *, empty=False, bad_index=False,
             bad_class=False, filtered=False):
    """Serialize only the uncooked header tables needed for a metadata scan.

    These fixtures have no executable object payload. The row widths below
    are fixed per version, independent of the reader's layout calculations.
    """
    magic = pack("<I", 0x9E2A83C1)
    prefix, import_width, export_width = {
        516: (_ints(-7, 864, 516, 0), 28, 104),
        1012: (_ints(-8, 864, 522, 1012, 0), 40, 112),
        1018: (_ints(-9, 864, 522, 1018, 0) + bytes(20), 40, 112),
    }[version]
    names = [
        "None", "Class", cls, "GrpcSwitchMeshComponent", "BP_Flow_C",
        "GrpcContainerComponent", "BP_Test", "Switch", "Flow_GEN_VARIABLE",
        "StaticMesh", "SM_Door", "BlueprintGeneratedClass", "BP_Test_C",
        "Default__BP_Test_C",
    ]
    name_data = b"".join(_string(s) + bytes(4) for s in names)
    # An imported but unused class must not produce a component.
    imports = [(1, 2, 0), (1, 3, 0), (11, 4, 0), (1, 5, 0),
               (9, 10, 2), (1, 11, 0)]
    exports = [(-1, 6), (-2, 7), (-3, 8), (-6, 12), (4, 13)]
    if cls != "Blueprint":
        imports, exports = imports[:1], exports[:1]
    if bad_index:
        imports[0] = (1, len(names), 0)
    if bad_class:
        exports[0] = (-99, 6)
    imp = b"".join(_ints(0, 0, kind, 0, 0, name, num).ljust(import_width, b"\0")
                   for kind, name, num in imports)
    exp = b"".join(_ints(ref, 0, 0, 0, name, 0).ljust(export_width, b"\0")
                   for ref, name in exports)

    # Include a secondary object before the primary asset.
    tags = {"Description": "\u95e8\U0001f6aa"}
    if cls == "Blueprint":
        tags.update(ParentClass="BlueprintGeneratedClass'/Game/Base.Base_C'",
                    NativeParentClass="/Script/CoreUObject.Class'/Script/Engine.Actor'")
    registry = bytes(8) if version != 516 else b""
    if empty:
        registry += _ints(0)
    else:
        registry += _ints(2) + _string("Secondary") + _string("Texture2D") + _ints(0)
        registry += _string("BP_Test") + _string("/Script/Engine." + cls)
        registry += _ints(len(tags)) + b"".join(
            _string(k) + _string(v) for k, v in tags.items())

    name_offset = 512
    import_offset = name_offset + len(name_data)
    export_offset = import_offset + len(imp)
    registry_offset = export_offset + len(exp)
    total = registry_offset + len(registry)
    header = magic + prefix
    header += _ints(total, 0) if version == 1018 else _ints(0, total)
    header += _string("/Game/BP_Test") + pack("<I", 0x80000000 if filtered else 0)
    header += _ints(len(names), name_offset)
    if version != 516:
        header += bytes(8)  # soft object paths
    header += bytes(12)  # empty localization ID and gatherable text
    header += _ints(len(exports), export_offset, len(imports), import_offset)
    # Dependency information, GUIDs, and optional version-specific fields.
    header += bytes({516: 36, 1012: 52, 1018: 64}[version])
    header += bytes(4 + 28 + 16) + _ints(registry_offset)
    return header.ljust(name_offset, b"\0") + name_data + imp + exp + registry


class PackageReaderTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / "BP_Test.uasset"

    def parse(self, payload):
        self.path.write_bytes(payload)
        return read_package(self.path)

    def test_blueprint_metadata_across_versions(self):
        for version in (516, 1012, 1018):
            with self.subTest(version=version):
                info = self.parse(_package(version))
                self.assertEqual(info["version"], version)
                self.assertEqual(info["package"], "/Game/BP_Test")
                self.assertEqual(info["name"], "BP_Test")
                self.assertEqual(info["cls"], "Blueprint")
                self.assertEqual(info["parent"], "/Game/Base.Base_C")
                self.assertEqual(info["native_parent"], "/Script/Engine.Actor")
                self.assertEqual(info["tags"]["Description"], "\u95e8\U0001f6aa")
                self.assertEqual(info["imports"][4], "SM_Door_1")
                self.assertEqual(info["import_classes"][4], "StaticMesh")
                self.assertEqual(info["exports"][-1], "Default__BP_Test_C")
                self.assertEqual(info["export_classes"][-1], "BP_Test_C")
                self.assertEqual(info["component_templates"], {
                    "Switch": "GrpcSwitchMeshComponent", "Flow_GEN_VARIABLE": "BP_Flow_C"})
                self.assertEqual(info["components"], ["BP_Flow_C", "GrpcSwitchMeshComponent"])

    def test_asset_class_overrides_filename(self):
        info = self.parse(_package(cls="StaticMesh"))
        self.assertEqual(info["cls"], "StaticMesh")
        self.assertEqual(info["parent"], "")
        self.assertEqual(info["components"], [])
        self.assertEqual(info["imports"], [])

    def test_unsupported_or_malformed_packages(self):
        valid = _package()
        for reason, data in [
            ("short read", valid[:10]),
            ("truncated registry", valid[:-1]),
            ("magic", bytes(4) + valid[4:]),
            ("unknown version", valid[:16] + _ints(2222) + valid[20:]),
            ("oversized string", valid[:52] + _ints(2**30) + valid[56:]),
            ("empty registry", _package(empty=True)),
            ("import name", _package(bad_index=True)),
            ("export class", _package(bad_class=True)),
            ("cooked package", _package(filtered=True)),
        ]:
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                self.parse(data)


if __name__ == "__main__":
    unittest.main()
