"""Offline delivery checks using synthetic PNGs and UE probe fixtures only."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from bp_delivery import VALUES, main, metadata_for, verify_delivery

try:
    from PIL import Image
except ImportError:
    Image = None

BP = "/Game/Prefab/Seating/BP_Chair_01"
NAME = "BP_Chair_01"
PROBE = {"blueprint": BP, "derives_base_object": True}


def record():
    return metadata_for(BP, "seat", "chair")


class MetadataTests(unittest.TestCase):
    def test_record_defaults_and_overrides(self):
        row = record()[NAME]
        self.assertEqual(row, {
            "Path": BP + "." + NAME, "Type": "seat", "Owl": "chair",
            "Color": "Unknow", "Shape": "Unknow", "FoodCategory": "None",
            "HungryValue": "0.0", "ThirstyValue": "0.0", "SleepyValue": "0.0",
            "BoredomValue": "0.0", "AssetValue": "0.0"})
        changes = {"Color": "blue", "AssetValue": "25.75", "Note": "座椅"}
        self.assertEqual(metadata_for(BP, "seat", "chair", changes)[NAME], {**row, **changes})

    def test_invalid_package_or_inheritance(self):
        for bad in (None, BP + "." + NAME, BP + "_C", "/Game/../BP_X", "BP_Test"):
            with self.subTest(package=bad), self.assertRaises(ValueError):
                metadata_for(bad, "seat", "chair")
        probes = [None, {}, {**PROBE, "blueprint": BP + "_02"}, {"blueprint": BP}]
        probes += [{**PROBE, "derives_base_object": v} for v in (False, 1, None, "true")]
        for probe in probes:
            with self.subTest(probe=probe), self.assertRaisesRegex(ValueError, "回读"):
                verify_delivery(BP, probe, b"", record())

    def test_missing_fields_and_invalid_values(self):
        for key in record()[NAME]:
            data = record()
            del data[NAME][key]
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                verify_delivery(BP, PROBE, b"", data)
        for key, value in [("Path", BP), ("Path", BP + "." + NAME + "_C"),
                           ("Type", "  "), ("Owl", "NA"), ("Color", None),
                           ("HungryValue", "NaN"), ("AssetValue", "1e999"),
                           ("SleepyValue", "three"), *[(k, 0.0) for k in VALUES]]:
            with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, key):
                metadata_for(BP, "seat", "chair", {key: value})
        with self.assertRaisesRegex(ValueError, NAME):
            verify_delivery(BP, PROBE, b"", {"BP_Other": record()[NAME]})

    def test_missing_dependency_is_actionable(self):
        with patch.dict(sys.modules, {"PIL": None}), self.assertRaisesRegex(ValueError, "pip install Pillow"):
            verify_delivery(BP, PROBE, b"", record())


@unittest.skipUnless(Image, "透明图检查需安装 Pillow")
class DeliveryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.png = self.root / (NAME + ".png")
        image = Image.new("RGBA", (512, 512))
        image.putpixel((256, 256), (22, 34, 88, 255))
        image.save(self.png)
        self.probe = self.root / "components.json"
        self.probe.write_text(json.dumps(PROBE), encoding="utf-8")
        self.out = self.root / "交付"
        self.meta = self.root / "清单.json"
        self.args = ["--probe", str(self.probe), "--png", str(self.png)]
        self.pack = ["--out", str(self.out), "--type", "seat", "--owl", "chair"]

    def cli(self, args, error=None):
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            if error:
                with self.assertRaises(SystemExit):
                    main(self.args + args)
                self.assertIn(error, err.getvalue())
            else:
                main(self.args + args)
                return json.loads(out.getvalue())

    def test_visible_subject_and_real_transparency(self):
        report = verify_delivery(BP, PROBE, self.png, record())
        self.assertEqual((report["width"], report["height"]), (512, 512))
        for mode, color in [("RGB", "white"), ("RGBA", (0, 0, 0, 255)),
                            ("RGBA", (0, 0, 0, 0)), ("RGBA", (0, 0, 0, 128))]:
            Image.new(mode, (512, 512), color).save(self.png)
            with self.subTest(mode=mode, color=color), self.assertRaisesRegex(ValueError, "透明"):
                verify_delivery(BP, PROBE, self.png, record())

    def test_exact_thumbnail_filename(self):
        self.meta.write_text(json.dumps(record()), "utf8")
        for bad in ("Chair_01.png", NAME + "_Thumb.png", "BP_Chair_02.png", NAME.lower() + ".png"):
            file = self.root / bad
            if not file.exists():
                file.write_bytes(self.png.read_bytes())
            self.args[-1] = str(file)
            with self.subTest(bad=bad):
                self.cli(["--check", "--metadata", str(self.meta)], "BP_Chair_01.png")

    def test_exact_thumbnail_dimensions(self):
        for size in [(512, 511), (513, 512), (1024, 1024)]:
            thumb = Image.new("RGBA", size)
            thumb.putpixel((256, 256), (0, 0, 0, 255))
            thumb.save(self.png)
            with self.subTest(size=size), self.assertRaisesRegex(ValueError, "512 × 512"):
                verify_delivery(BP, PROBE, self.png, record())

    def test_corrupt_file_and_no_partial_output(self):
        source = self.png.read_bytes()
        for raw in (source[:-1], source[:40] + source[-12:], b"not a png"):
            self.png.write_bytes(raw)
            self.cli(self.pack, "PNG")
            self.assertFalse(self.out.exists())

    def test_pack_rerun_and_conflict(self):
        self.cli(self.pack)
        self.cli(self.pack)
        png, meta = self.out / (NAME + ".png"), self.out / (NAME + ".json")
        self.assertEqual(png.read_bytes(), self.png.read_bytes())
        self.assertEqual(json.loads(meta.read_text("utf-8")), record())
        self.cli(self.pack[:-1] + ["stool"], "不同版本")
        self.assertEqual(json.loads(meta.read_text("utf-8")), record())
        image = Image.open(self.png)
        image.putpixel((3, 2), (31, 72, 91, 255))
        image.save(self.png)
        self.cli(self.pack, "不同版本")
        self.assertNotEqual(png.read_bytes(), self.png.read_bytes())

    def test_render_paths_are_not_exported(self):
        from PIL.PngImagePlugin import PngInfo
        details = PngInfo()
        details.add_text("File", "private/model.blend")
        with Image.open(self.png) as src:
            image = src.copy()
        image.save(self.png, pnginfo=details)
        self.cli(self.pack)
        with Image.open(self.out / self.png.name) as exported:
            self.assertNotIn("File", exported.info)
            self.assertEqual(exported.tobytes(), image.tobytes())

    def test_studio_proof_is_not_a_deliverable(self):
        def render(args, name, folder):
            self.assertEqual(name, NAME)
            (folder / ("Studio-" + name + ".png")).write_bytes(self.png.read_bytes())
            return self.png
        self.args = ["--probe", str(self.probe), "--blend", "model.blend", "--proof"]
        with patch("bp_delivery._studio", side_effect=render):
            result = self.cli(self.pack)
        self.assertEqual(result["outputs"], [NAME + ".png", NAME + ".json"])
        self.assertEqual(Path(result["proof"]).read_bytes(), self.png.read_bytes())

    def test_task_output_paths_and_target_binding(self):
        task = self.root / "Item_01/task.json"
        task.parent.mkdir()
        data = {"task_id": "Item_01", "state": {"stage": "interaction", "revision": 8, "status": "ready"},
                "target": {"ue": {"project": "TongSIM", "blueprint": BP}}}
        task.write_text(json.dumps(data), "utf8")
        option = ["--type", "seat", "--owl", "chair", "--task", str(task)]
        result = self.cli(option)
        paths = [f"preview/r8/{NAME}.png", f"output/r8/{NAME}.json", "validation/r8/components.json"]
        self.assertEqual(result["outputs"], paths)
        self.assertTrue(all((task.parent / p).is_file() for p in paths))
        self.assertEqual(json.loads(task.read_text("utf8")), data)
        self.probe.write_text(json.dumps({**PROBE, "blueprint": BP + "_02"}), "utf8")
        self.cli(option, "目标蓝图不一致")
        data["state"]["stage"] = "ue_check"
        task.write_text(json.dumps(data), "utf8")
        self.cli(option, "交互阶段")

    def test_check_and_target_only_export(self):
        data = record()
        data[NAME]["Note"] = "单人椅"
        self.meta.write_text(json.dumps({**data, "BP_Other": {}}), encoding="utf-8-sig")
        option = ["--metadata", str(self.meta)]
        before = set(self.root.iterdir())
        self.assertEqual(self.cli(["--check", *option])["blueprint"], BP)
        self.assertEqual(set(self.root.iterdir()), before)
        self.cli(["--out", str(self.out), *option])
        self.assertEqual(json.loads((self.out / (NAME + ".json")).read_text("utf-8")), data)

    def test_reject_duplicate_keys_and_bad_options(self):
        self.meta.write_text('{"BP_Chair_01":{"Owl":"chair","Owl":"seat"}}', encoding="utf-8")
        option = ["--metadata", str(self.meta)]
        self.cli(["--check", *option], "重复字段")
        self.cli(["--check"], "--metadata")
        self.cli(self.pack + option, "混用")
        self.probe.write_text('{"blueprint":0,"blueprint":1}', encoding="utf-8")
        self.cli(self.pack, "重复字段")
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
