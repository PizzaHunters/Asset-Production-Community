"""Offline contract tests for UE instance and imported material-slot planning."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from material_plan import compile_plan, match_slots, unique


def read_json(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8-sig"))


def example(master="M_PBR", channels=("D", "N", "ORM"), *, bind_mesh=True):
    names = {key: f"T_Sample_{key}" for key in channels}
    return {
        "prefab": "/Game/TongWorld/Prefab/Sample",
        "textures": {name: f"Textures/{name}.png" for name in names.values()},
        "instances": {
            "MI_Sample": {
                "master": master,
                "textures": names,
                "scalars": {},
                "vectors": {},
            },
        },
        "meshes": {
            "SM_Sample": {"file": "FBX/SM_Sample.fbx", "slots": {"Body": "MI_Sample"}},
        } if bind_mesh else {},
    }


class MaterialPlanTests(unittest.TestCase):
    def compile(self, job):
        return compile_plan(job, read_json("profiles/TongSIM.json"))

    def test_all_five_parents_and_texture_bindings(self):
        cases = (
            ("M_PBR", ("D", "N", "ORM"), {"Diffuse": "T_Sample_D"}),
            ("M_Leaf", ("D", "Mask", "N"), {}),
            ("M_Translucent", ("D", "Mask", "AO"), {}),
            ("M_Glass", ("Roughness",), {"Roughness": "T_Sample_Roughness"}),
            ("M_Decal", ("D",), {"Albedo": "T_Sample_D"}),
        )
        profile = read_json("profiles/TongSIM.json")
        for master, channels, bindings in cases:
            with self.subTest(master=master):
                job = example(master, channels, bind_mesh=master != "M_Decal")
                plan = self.compile(job)
                instance = plan["instances"]["MI_Sample"]
                self.assertEqual(instance["parent"], profile[master])
                self.assertCountEqual(instance["textures"].values(),
                                      [f"T_Sample_{name}" for name in channels])
                for parameter, name in bindings.items():
                    self.assertEqual(instance["textures"][parameter], name)
                if master == "M_Decal":
                    self.assertFalse(plan["meshes"])

    def test_bottle_example_uses_project_parents(self):
        job = read_json("examples/TongWater.json")
        profile = read_json("profiles/TongSIM.json")
        expected = {name: profile[info["master"]] for name, info in job["instances"].items()}
        actual = self.compile(job)
        self.assertEqual({name: info["parent"] for name, info in actual["instances"].items()},
                         expected)
        self.assertTrue(actual["meshes"])

    def test_leaf_requires_each_channel(self):
        required = ("D", "Mask", "N")
        for missing in required:
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                self.compile(example("M_Leaf", tuple(k for k in required if k != missing)))

    def test_forbidden_texture_channels(self):
        for master, channels in (
            ("M_PBR", ("D", "N", "ORM", "Mask")),
            ("M_Glass", ("Roughness", "D")),
            ("M_Glass", ("Roughness", "Mask")),
        ):
            with self.subTest(master=master, channels=channels), self.assertRaises(ValueError):
                self.compile(example(master, channels))

    def test_decal_cannot_be_assigned_to_a_mesh(self):
        with self.assertRaises(ValueError):
            self.compile(example("M_Decal", ("D",), bind_mesh=True))

    def test_unregistered_parent(self):
        with self.assertRaises(ValueError):
            self.compile(example("M_Unknown"))

    def test_slot_references_missing_instance(self):
        job = example()
        job["meshes"]["SM_Sample"]["slots"]["Body"] = "MI_Missing"
        with self.assertRaises(ValueError):
            self.compile(job)

    def test_missing_texture_registration(self):
        job = example()
        del job["textures"]["T_Sample_N"]
        with self.assertRaises(ValueError):
            self.compile(job)

    def test_invalid_output_and_traversing_input_paths(self):
        for field in ("prefab", "mesh", "texture"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                job = example()
                if field == "prefab":
                    job["prefab"] = "../Sample"
                elif field == "mesh":
                    job["meshes"]["SM_Sample"]["file"] = "../FBX/SM_Sample.fbx"
                else:
                    job["textures"]["T_Sample_D"] = "../Textures/T_Sample_D.png"
                self.compile(job)


    def test_no_alternate_roots(self):
        profile = read_json("profiles/TongSIM.json")
        profile["M_PBR"] = "/Game/Materials/M_PBR"
        with self.assertRaises(ValueError):
            compile_plan(example(), profile)

    def test_material_slot_order_and_ambiguity(self):
        spec = {"Body": "MI_Body", "Top": "MI_Top"}
        self.assertEqual(match_slots(spec, [("Top", "old"), ("old", "Body")]), ["MI_Top", "MI_Body"])
        for invalid in ([("x","y")], [("Body","Top"), ("Top","Top")], [("Body",""), ("body","")]):
            with self.assertRaises(ValueError):
                match_slots(spec, invalid)

    def test_duplicates_and_dedicated_mask(self):
        with self.assertRaises(ValueError):
            unique([("Cap", 1), ("cap", 2)])
        job = example()
        job["textures"]["T_Sample_Mask"] = "Textures/Review.tga"
        out = self.compile(job)
        self.assertEqual(out["unbound_textures"], ["T_Sample_Mask"])
        self.assertFalse(out["textures"]["T_Sample_Mask"]["srgb"])
        self.assertTrue(out["instances"]["MI_Sample"]["switches"]["UseDiffuseTexture?"])

    def test_reuse_is_immutable(self):
        job = example()
        spec = job["instances"]["MI_Sample"]
        spec["reuse"] = "/Game/TongWorld/Materials/Common/MI_Sample"
        with self.assertRaises(ValueError):
            self.compile(job)
        job["instances"]["MI_Sample"] = {k: spec[k] for k in ("master", "reuse")}
        self.assertEqual(self.compile(job)["instances"]["MI_Sample"]["switches"], {})


if __name__ == "__main__":
    unittest.main()
