"""Test the UE import name gate without starting an editor or opening a project."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
DEST = "/Game/TongWorld/Prefab/New"


def item(package, name=None):
    return SimpleNamespace(package_name=package, asset_name=name or package.rsplit("/", 1)[1])


class ProjectNameTests(unittest.TestCase):
    def setUp(self):
        self.ue = u = Mock()
        spec = spec_from_file_location("ue_import_test", ROOT / "scripts/tongsim_import.py")
        self.entry = module_from_spec(spec)
        with patch.dict(sys.modules, {"unreal": u}):
            spec.loader.exec_module(self.entry)
        self.registry = u.AssetRegistryHelpers.get_asset_registry.return_value
        self.registry.is_loading_assets.return_value = False
        self.registry.get_assets_by_paths.return_value = []
        u.Paths.convert_relative_path_to_full.side_effect = str
        u.Paths.project_plugins_dir.return_value = str(ROOT / "Plugins")
        u.Paths.project_content_dir.return_value = str(ROOT / "Content")
        u.EditorAssetLibrary.does_asset_exist.return_value = False
        plugins = u.PluginBlueprintLibrary
        plugins.get_additional_project_plugin_search_paths.return_value = [str(ROOT / "Extra")]
        plugins.get_enabled_plugin_names.return_value = ["Main", "Shared", "EnginePlugin", "Unloaded"]
        plugins.is_plugin_mounted.side_effect = lambda p: p != "Unloaded"
        plugins.get_plugin_base_dir.side_effect = {
            "Main": ROOT / "Plugins/Nested/Main", "Shared": ROOT / "Extra/Shared",
            "EnginePlugin": ROOT / "Engine/Plugins/EnginePlugin"}.__getitem__
        plugins.get_plugin_mounted_asset_path.side_effect = {"Main": "/Mount/", "Shared": "/Shared/"}.__getitem__

    def test_cross_folder_casefold_and_plugins_are_checked_before_any_write(self):
        self.registry.get_assets_by_paths.return_value = [
            item("/Game/Old/SM_Chair"), item("/Mount/Art/T_CHAIR_N"), item("/Shared/Base/MI_Chair")]
        plan = dict(prefab=DEST, meshes={"SM_Chair": {}}, textures={"T_Chair_N": {}}, instances={"MI_Chair": {}})
        for apply in (False, True):
            with self.assertRaises(ValueError) as caught:
                self.entry.execute(plan, ROOT, apply=apply)
            for path in ("/Game/Old/SM_Chair", "/Mount/Art/T_CHAIR_N", "/Shared/Base/MI_Chair"):
                self.assertIn(path, str(caught.exception))
        self.assertEqual(self.registry.scan_paths_synchronous.call_count, 2)
        self.registry.get_assets_by_paths.assert_called_with(["/Game", "/Mount", "/Shared"], True, False)
        self.entry.TOOLS.import_asset_tasks.assert_not_called()
        self.entry.TOOLS.create_asset.assert_not_called()

    def test_only_new_names_are_compared_with_legacy(self):
        self.registry.get_assets_by_paths.return_value = [
            item("/Game/Old1/BP_Cabinet"), item("/Game/Old2/BP_Cabinet")]
        self.entry.require_available_names(["SM_Cabinet", "BP_Cabinet_02"])
        with self.assertRaisesRegex(ValueError, "BP_Cabinet"):
            self.entry.require_available_names(["BP_CABINET"])

    def test_same_path_and_legacy_package_stem(self):
        self.registry.get_assets_by_paths.return_value = [item(DEST + "/SM_A", "OtherObject")]
        for name in ("SM_A", "OtherObject"):
            with self.assertRaisesRegex(ValueError, DEST + "/SM_A"):
                self.entry.require_available_names([name])

    def test_intra_batch_collisions(self):
        with self.assertRaisesRegex(ValueError, "本批"):
            self.entry.require_available_names(["MI_Water", "MI_water"])

    def test_cannot_continue_with_unavailable_registry(self):
        self.registry.get_assets_by_paths.return_value = None
        with self.assertRaisesRegex(ValueError, "未完成"):
            self.entry.require_available_names(["SM_New"])
        self.registry.is_loading_assets.return_value = True
        with self.assertRaisesRegex(ValueError, "未完成"):
            self.entry.require_available_names(["SM_New"])

    def test_explicit_reuse_is_still_loaded_and_checked(self):
        spec = dict(master="M_PBR", parent="/Game/TongWorld/Materials/M_PBR",
                    reuse="/Game/TongWorld/Prefab/Old/MI_Chair", textures={}, switches={}, scalars={}, vectors={})
        plan = dict(prefab=DEST, textures={}, meshes={}, instances={"MI_Chair": spec})
        obj, parent = Mock(), Mock()
        parent.get_editor_property.return_value = self.ue.MaterialDomain.MD_SURFACE
        for kind in self.entry.TYPES.values():
            getattr(self.entry.L, "get_" + kind + "_parameter_names").return_value = []
        with patch.object(self.entry, "load", side_effect=[parent, obj]), patch.object(
                self.entry, "validate_instance") as check:
            _, _, reused = self.entry.prepare(plan, ROOT)
        self.assertIs(reused["MI_Chair"], obj)
        check.assert_called_once_with(obj, parent, spec, {})
        self.registry.scan_paths_synchronous.assert_not_called()

    def test_verify_does_not_treat_existing_assets_as_creations(self):
        with patch.dict(self.entry.os.environ, {"TONGSIM_IMPORT_MODE": "verify", "TONGSIM_MANIFEST": "x"}), \
                patch.object(self.entry, "read"), patch.object(self.entry, "compile_plan", return_value={}), \
                patch.object(self.entry, "verify", return_value={}) as verify:
            self.ue.Paths.get_project_file_path.return_value = "TongTestUE5.uproject"
            self.entry.main()
        verify.assert_called_once_with({})
        self.registry.scan_paths_synchronous.assert_not_called()
