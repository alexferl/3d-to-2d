import argparse
import math
import os
import tempfile
import unittest
from types import SimpleNamespace
from typing import Any
from unittest import mock

from PIL import Image

import convert


class _FakeObjects(dict[str, Any]):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.removed: list[tuple[str, bool]] = []

    def remove(self, obj: Any, do_unlink: bool = False) -> None:
        self.removed.append((obj.name, do_unlink))
        self.pop(obj.name, None)


class _ObjectWithBrokenAttribute:
    visible = True

    def method(self) -> None:
        pass

    @property
    def broken(self) -> str:
        raise AttributeError("broken")


class _PlainObject:
    def __init__(self) -> None:
        self.name = "Cube"


def _make_image(path: str, color: tuple[int, int, int, int], size: tuple[int, int] = (4, 4)) -> None:
    Image.new("RGBA", size, color).save(path)


class TestLogHelpers(unittest.TestCase):
    def test_log_info(self) -> None:
        event = mock.Mock()
        with mock.patch.object(convert.log, "info", return_value=event):
            convert._log_info("hello")
        event.msg.assert_called_once_with("hello")

    def test_log_info_disabled(self) -> None:
        with mock.patch.object(convert.log, "info", return_value=None):
            convert._log_info("hello")

    def test_log_error(self) -> None:
        event = mock.Mock()
        with mock.patch.object(convert.log, "error", return_value=event):
            convert._log_error("problem")
        event.msg.assert_called_once_with("problem")

    def test_log_error_disabled(self) -> None:
        with mock.patch.object(convert.log, "error", return_value=None):
            convert._log_error("problem")

    def test_log_exception(self) -> None:
        exc = ValueError("boom")
        event = mock.Mock()
        with mock.patch.object(convert.log, "exc", return_value=event) as log_exception:
            convert._log_exception(exc, "failed")
        log_exception.assert_called_once_with(exc)
        event.msg.assert_called_once_with("failed")

    def test_log_exception_disabled(self) -> None:
        exc = ValueError("boom")
        with mock.patch.object(convert.log, "exc", return_value=None):
            convert._log_exception(exc, "failed")

    def test_log_fatal(self) -> None:
        event = mock.Mock()
        with (
            mock.patch.object(convert.log, "fatal", return_value=event),
            self.assertRaises(SystemExit) as context,
        ):
            convert._log_fatal("fatal error")
        event.msg.assert_called_once_with("fatal error")
        self.assertEqual(1, context.exception.code)

    def test_log_fatal_disabled(self) -> None:
        with (
            mock.patch.object(convert.log, "fatal", return_value=None),
            self.assertRaises(SystemExit) as context,
        ):
            convert._log_fatal("fatal error")
        self.assertEqual(1, context.exception.code)


class TestParsers(unittest.TestCase):
    def test_parse_vector3(self) -> None:
        self.assertEqual([1.0, 2.5, -3.0], convert._parse_vector3("1,2.5,-3"))

    def test_parse_vector3_invalid_float(self) -> None:
        with self.assertRaises(argparse.ArgumentTypeError) as context:
            convert._parse_vector3("1,two,3")
        self.assertEqual("All values must be floats.", str(context.exception))

    def test_parse_vector3_invalid_length(self) -> None:
        with self.assertRaises(argparse.ArgumentTypeError) as context:
            convert._parse_vector3("1,2")
        self.assertEqual("Must provide exactly three floats separated by commas.", str(context.exception))

    def test_parse_list(self) -> None:
        self.assertEqual(["Axe", "Shield"], convert._parse_list("Axe,Shield"))

    def test_build_parser_defaults(self) -> None:
        args = convert.build_parser().parse_args([])

        self.assertEqual("files/base.blend", args.blend_file_path)
        self.assertEqual([0.0, -4.0, 1.0], args.camera_location)
        self.assertEqual([1.5708, 0.0, 0.0], args.camera_rotation_euler)
        self.assertEqual(1.5708, args.light_angle)
        self.assertEqual(5.0, args.light_energy)
        self.assertEqual("", args.model_file_path)
        self.assertIsNone(args.model_action_name)
        self.assertEqual("Armature", args.model_armature_name)
        self.assertEqual([], args.model_excluded_meshes)
        self.assertEqual([], args.model_included_meshes)
        self.assertEqual("", args.animation_file_path)
        self.assertEqual("Armature.001", args.animation_armature_name)
        self.assertEqual("mixamo.com|Layer0", args.animation_action_name)
        self.assertEqual("renders", args.renders_output_path)
        self.assertIsNone(args.output_suffix)
        self.assertFalse(args.render_one_frame)
        self.assertEqual("sprite_sheets", args.sprite_sheets_output_path)
        self.assertEqual(256, args.sprite_sheets_sprite_size)
        self.assertEqual(4096, args.sprite_sheets_size)
        self.assertEqual(16, args.sprite_sheets_columns)
        self.assertFalse(args.print_objects)
        self.assertIsNone(args.print_object)
        self.assertFalse(args.print_actions)

    def test_build_parser_custom_values(self) -> None:
        args = convert.build_parser().parse_args(
            [
                "--blend-file-path=scene.blend",
                "--camera-location=1,2,3",
                "--camera-rotation-euler=4,5,6",
                "--light-angle=2.5",
                "--light-energy=7",
                "--model-file-path=hero.fbx",
                "--model-action-name=Idle",
                "--model-armature-name=Rig",
                "--model-excluded-meshes=Axe,Cape",
                "--model-included-meshes=Body",
                "--animation-file-path=walk.fbx",
                "--animation-armature-name=AnimRig",
                "--animation-action-name=Walk",
                "--renders-output-path=out/renders",
                "--output-suffix=Body",
                "--render-one-frame",
                "--sprite-sheets-output-path=out/sheets",
                "--sprite-sheets-sprite-size=128",
                "--sprite-sheets-size=1024",
                "--sprite-sheets-columns=8",
                "--print-objects",
                "--print-object=Camera",
                "--print-actions",
            ]
        )

        self.assertEqual("scene.blend", args.blend_file_path)
        self.assertEqual([1.0, 2.0, 3.0], args.camera_location)
        self.assertEqual([4.0, 5.0, 6.0], args.camera_rotation_euler)
        self.assertEqual(2.5, args.light_angle)
        self.assertEqual(7.0, args.light_energy)
        self.assertEqual("hero.fbx", args.model_file_path)
        self.assertEqual("Idle", args.model_action_name)
        self.assertEqual("Rig", args.model_armature_name)
        self.assertEqual(["Axe", "Cape"], args.model_excluded_meshes)
        self.assertEqual(["Body"], args.model_included_meshes)
        self.assertEqual("walk.fbx", args.animation_file_path)
        self.assertEqual("AnimRig", args.animation_armature_name)
        self.assertEqual("Walk", args.animation_action_name)
        self.assertEqual("out/renders", args.renders_output_path)
        self.assertEqual("Body", args.output_suffix)
        self.assertTrue(args.render_one_frame)
        self.assertEqual("out/sheets", args.sprite_sheets_output_path)
        self.assertEqual(128, args.sprite_sheets_sprite_size)
        self.assertEqual(1024, args.sprite_sheets_size)
        self.assertEqual(8, args.sprite_sheets_columns)
        self.assertTrue(args.print_objects)
        self.assertEqual("Camera", args.print_object)
        self.assertTrue(args.print_actions)


class TestPrinting(unittest.TestCase):
    def test_print_blender_object_properties(self) -> None:
        with (
            mock.patch.object(convert, "_log_info") as log_info,
            mock.patch.object(convert, "_log_error") as log_error,
        ):
            convert.print_blender_object_properties(_ObjectWithBrokenAttribute())
            convert.print_blender_object_properties(_PlainObject(), prefix=">")

        messages = [call.args[0] for call in log_info.call_args_list]
        self.assertIn("\tvisible: True", messages)
        self.assertIn(">name: Cube", messages)
        self.assertFalse(any("method" in message for message in messages))
        self.assertFalse(any(message.startswith("\t__") for message in messages))
        log_error.assert_called_once_with("broken: <unavailable>")

    def test_print_objects(self) -> None:
        objects = [
            SimpleNamespace(name="Cube", type="MESH"),
            SimpleNamespace(name="Light", type="LIGHT"),
        ]
        with (
            mock.patch.object(convert, "bpy") as bpy_mock,
            mock.patch.object(convert, "_log_info") as log_info,
        ):
            bpy_mock.data.objects = objects
            convert.print_objects()

        self.assertEqual(
            [
                mock.call("Objects:"),
                mock.call("\tName: Cube\n\t\tType: MESH"),
                mock.call("\tName: Light\n\t\tType: LIGHT"),
            ],
            log_info.call_args_list,
        )

    def test_print_object_by_name(self) -> None:
        obj = SimpleNamespace(name="Cube")
        with (
            mock.patch.object(convert, "bpy") as bpy_mock,
            mock.patch.object(convert, "print_blender_object_properties") as print_properties,
            mock.patch.object(convert, "_log_info") as log_info,
        ):
            bpy_mock.data.objects = {"Cube": obj}
            convert.print_object_by_name("Cube")

        log_info.assert_called_once_with("Cube:")
        print_properties.assert_called_once_with(obj)

    def test_print_object_by_name_missing(self) -> None:
        with (
            mock.patch.object(convert, "bpy") as bpy_mock,
            mock.patch.object(convert.log, "fatal") as fatal,
            self.assertRaises(SystemExit) as context,
        ):
            bpy_mock.data.objects = {}
            convert.print_object_by_name("Missing")

        self.assertEqual(1, context.exception.code)
        fatal.return_value.msg.assert_called_once_with("Object 'Missing' not found")

    def test_print_actions(self) -> None:
        actions = [SimpleNamespace(name="Idle"), SimpleNamespace(name="Walk")]
        with (
            mock.patch.object(convert, "bpy") as bpy_mock,
            mock.patch.object(convert, "print_blender_object_properties") as print_properties,
            mock.patch.object(convert, "_log_info") as log_info,
        ):
            bpy_mock.data.actions = actions
            convert.print_actions()

        log_info.assert_called_once_with("Actions:")
        self.assertEqual([mock.call(actions[0]), mock.call(actions[1])], print_properties.call_args_list)


class TestBlenderLoading(unittest.TestCase):
    def test_load_scene(self) -> None:
        with mock.patch.object(convert, "bpy") as bpy_mock:
            convert.load_scene("files/base.blend")

        bpy_mock.ops.wm.open_mainfile.assert_called_once_with(filepath="files/base.blend")

    def test_load_model_without_mesh_filters(self) -> None:
        objects = _FakeObjects()
        armature = SimpleNamespace(name="Rig", children=[SimpleNamespace(name="Body", type="MESH")])
        objects["Rig"] = armature

        with mock.patch.object(convert, "bpy") as bpy_mock:
            bpy_mock.data.objects = objects
            result = convert.load_model("hero.fbx", "Rig", [], [])

        self.assertIs(armature, result)
        bpy_mock.ops.import_scene.fbx.assert_called_once_with(filepath="hero.fbx", use_anim=True)
        self.assertEqual([], objects.removed)

    def test_load_model_excluded_meshes(self) -> None:
        objects = _FakeObjects()
        armature = SimpleNamespace(
            name="Rig",
            children=[
                SimpleNamespace(name="ExcludedChild", type="MESH"),
                SimpleNamespace(name="KeptChild", type="MESH"),
                SimpleNamespace(name="ExcludedLight", type="LIGHT"),
            ],
        )
        objects["Rig"] = armature
        objects["TopMesh"] = SimpleNamespace(name="TopMesh", type="MESH")

        with mock.patch.object(convert, "bpy") as bpy_mock:
            bpy_mock.data.objects = objects
            result = convert.load_model("hero.fbx", "Rig", ["TopMesh", "ExcludedChild", "Missing"], [])

        self.assertIs(armature, result)
        self.assertEqual([("TopMesh", True), ("ExcludedChild", True)], objects.removed)

    def test_load_model_included_meshes(self) -> None:
        objects = _FakeObjects()
        armature = SimpleNamespace(
            name="Rig",
            children=[
                SimpleNamespace(name="Kept", type="MESH"),
                SimpleNamespace(name="Dropped", type="MESH"),
                SimpleNamespace(name="ChildLight", type="LIGHT"),
            ],
        )
        objects["Rig"] = armature
        objects["Kept"] = SimpleNamespace(name="Kept", type="MESH")
        objects["Dropped"] = SimpleNamespace(name="Dropped", type="MESH")
        objects["ChildLight"] = SimpleNamespace(name="ChildLight", type="LIGHT")

        with mock.patch.object(convert, "bpy") as bpy_mock:
            bpy_mock.data.objects = objects
            result = convert.load_model("hero.fbx", "Rig", [], ["Kept"])

        self.assertIs(armature, result)
        self.assertEqual([("Dropped", True)], objects.removed)

    def test_load_model_missing_armature(self) -> None:
        objects = _FakeObjects()

        with (
            mock.patch.object(convert, "bpy") as bpy_mock,
            mock.patch.object(convert.log, "fatal") as fatal,
            self.assertRaises(SystemExit) as context,
        ):
            bpy_mock.data.objects = objects
            convert.load_model("hero.fbx", "Missing", [], [])

        self.assertEqual(1, context.exception.code)
        fatal.return_value.msg.assert_called_once_with("Armature 'Missing' not found")

    def test_load_animation(self) -> None:
        action = SimpleNamespace(name="Armature.001|mixamo.com|Layer0")

        with mock.patch.object(convert, "bpy") as bpy_mock:
            bpy_mock.data.actions = {"Armature.001|mixamo.com|Layer0": action}
            result = convert.load_animation("walk.fbx", "Armature.001", "mixamo.com|Layer0")

        self.assertIs(action, result)
        bpy_mock.ops.import_scene.fbx.assert_called_once_with(filepath="walk.fbx", use_anim=True)

    def test_load_animation_missing_action(self) -> None:
        with (
            mock.patch.object(convert, "bpy") as bpy_mock,
            mock.patch.object(convert.log, "fatal") as fatal,
            self.assertRaises(SystemExit) as context,
        ):
            bpy_mock.data.actions = {}
            convert.load_animation("walk.fbx", "Armature.001", "Missing")

        self.assertEqual(1, context.exception.code)
        fatal.return_value.msg.assert_called_once_with("Action 'Armature.001|Missing' not found")


class TestHelpers(unittest.TestCase):
    def test_rotate_camera(self) -> None:
        camera = SimpleNamespace(
            location=SimpleNamespace(x=0.0, y=0.0, z=0.0),
            rotation_euler=None,
        )

        convert._rotate_camera(camera, 0.0)
        self.assertAlmostEqual(5.0, camera.location.x)
        self.assertAlmostEqual(0.0, camera.location.y)
        self.assertEqual(1, camera.location.z)
        self.assertAlmostEqual(math.pi / 2, camera.rotation_euler[0])
        self.assertEqual(0, camera.rotation_euler[1])
        self.assertAlmostEqual(math.pi / 2, camera.rotation_euler[2])

        convert._rotate_camera(camera, math.pi / 2)
        self.assertAlmostEqual(0.0, camera.location.x)
        self.assertAlmostEqual(5.0, camera.location.y)
        self.assertAlmostEqual(math.pi, camera.rotation_euler[2])

    def test_clear_folder(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            folder = os.path.join(root, "renders")
            os.makedirs(os.path.join(folder, "nested"))
            open(os.path.join(folder, "file.png"), "w").close()
            open(os.path.join(folder, "nested", "nested.png"), "w").close()
            os.symlink("missing", os.path.join(folder, "link.png"))
            os.mkfifo(os.path.join(folder, "fifo"))

            convert._clear_folder(folder)

            self.assertEqual(["fifo"], os.listdir(folder))

    def test_clear_folder_creates_missing_folder(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            folder = os.path.join(root, "new", "renders")
            convert._clear_folder(folder)
            self.assertTrue(os.path.isdir(folder))

    def test_clear_folder_logs_deletion_errors(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            folder = os.path.join(root, "renders")
            os.makedirs(folder)
            file_path = os.path.join(folder, "file.png")
            open(file_path, "w").close()

            with (
                mock.patch.object(convert.os, "unlink", side_effect=OSError("denied")),
                mock.patch.object(convert, "_log_exception") as log_exception,
            ):
                convert._clear_folder(folder)

            self.assertTrue(os.path.exists(file_path))
            log_exception.assert_called_once()
            self.assertIn(f"failed to delete {file_path}: denied", log_exception.call_args.args[1])

    def test_output_stem(self) -> None:
        self.assertEqual("Hero_Idle", convert._output_stem("Hero", "Idle", None))
        self.assertEqual("Hero_Idle", convert._output_stem("Hero", "Idle", ""))
        self.assertEqual("Hero_Idle_Body", convert._output_stem("Hero", "Idle", "Body"))

    def test_sort_key(self) -> None:
        self.assertEqual((2, 10), convert._sort_key("Hero_Idle_02_0010.png"))
        self.assertEqual((-1, -1), convert._sort_key("other.png"))
        self.assertEqual(
            ["other.png", "Hero_Idle_02_0010.png", "Hero_Idle_10_0001.png"],
            sorted(["other.png", "Hero_Idle_10_0001.png", "Hero_Idle_02_0010.png"], key=convert._sort_key),
        )


class TestRendering(unittest.TestCase):
    def test_render(self) -> None:
        scene = mock.Mock()
        camera = mock.Mock()
        action = mock.Mock(frame_range=(2.0, 4.0))
        frame_paths: list[str] = []

        with (
            mock.patch.object(convert, "bpy") as bpy_mock,
            mock.patch.object(convert, "_rotate_camera") as rotate_camera,
        ):
            bpy_mock.context.scene = scene
            bpy_mock.ops.render.render.side_effect = lambda write_still: frame_paths.append(scene.render.filepath)
            convert.render(scene, camera, action, "Hero", "Idle", "renders", "Body", False)

        self.assertEqual(2, scene.frame_start)
        self.assertEqual(4, scene.frame_end)
        self.assertEqual(8, rotate_camera.call_count)
        for direction in range(8):
            angle = math.pi / 2 + direction * math.pi / 4
            self.assertEqual(camera, rotate_camera.call_args_list[direction].args[0])
            self.assertAlmostEqual(angle, rotate_camera.call_args_list[direction].args[1])
        self.assertEqual([2, 3, 4] * 8, [call.args[0] for call in scene.frame_set.call_args_list])
        self.assertEqual(24, len(frame_paths))
        self.assertEqual("renders/Hero_Idle_Body_00_0002", frame_paths[0])
        self.assertEqual("renders/Hero_Idle_Body_00_0004", frame_paths[2])
        self.assertEqual("renders/Hero_Idle_Body_01_0002", frame_paths[3])
        self.assertEqual("renders/Hero_Idle_Body_07_0004", frame_paths[-1])
        self.assertEqual(24, bpy_mock.ops.render.render.call_count)
        bpy_mock.ops.render.render.assert_called_with(write_still=True)

    def test_render_one_frame_without_suffix(self) -> None:
        scene = mock.Mock()
        camera = mock.Mock()
        action = mock.Mock(frame_range=(2.0, 4.0))
        frame_paths: list[str] = []

        with (
            mock.patch.object(convert, "bpy") as bpy_mock,
            mock.patch.object(convert, "_rotate_camera"),
        ):
            bpy_mock.context.scene = scene
            bpy_mock.ops.render.render.side_effect = lambda write_still: frame_paths.append(scene.render.filepath)
            convert.render(scene, camera, action, "Hero", "Idle", "renders", None, True)

        self.assertEqual(2, scene.frame_start)
        self.assertEqual(2, scene.frame_end)
        self.assertEqual([2] * 8, [call.args[0] for call in scene.frame_set.call_args_list])
        self.assertEqual(
            [f"renders/Hero_Idle_{direction:02d}_0002" for direction in range(8)],
            frame_paths,
        )

    def test_create_sprite_sheets(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            input_dir = os.path.join(root, "renders")
            output_dir = os.path.join(root, "sprite_sheets")
            os.makedirs(input_dir)
            os.makedirs(output_dir)

            _make_image(os.path.join(input_dir, "Hero_Idle_Body_00_0001.png"), (255, 0, 0, 255))
            _make_image(os.path.join(input_dir, "Hero_Idle_Body_00_0002.png"), (0, 255, 0, 255))
            _make_image(os.path.join(input_dir, "Hero_Idle_Body_00_0003.png"), (0, 0, 255, 255))
            _make_image(os.path.join(input_dir, "Hero_Idle_Body_01_0001.png"), (255, 255, 0, 255))
            _make_image(os.path.join(input_dir, "other.png"), (0, 0, 0, 0))
            open(os.path.join(input_dir, "notes.txt"), "w").close()

            with mock.patch.object(convert, "_log_info") as log_info:
                convert.create_sprite_sheets(
                    "Hero",
                    "Idle",
                    input_dir,
                    output_dir,
                    4,
                    16,
                    2,
                    "Body",
                )

            expected_files = [f"Hero_Idle_Body_{direction:02d}.png" for direction in range(8)]
            self.assertEqual(sorted(expected_files), sorted(os.listdir(output_dir)))

            with Image.open(os.path.join(output_dir, "Hero_Idle_Body_00.png")) as sheet:
                self.assertEqual((16, 16), sheet.size)
                self.assertEqual((255, 0, 0, 255), sheet.getpixel((0, 0)))
                self.assertEqual((0, 255, 0, 255), sheet.getpixel((4, 0)))
                self.assertEqual((0, 0, 255, 255), sheet.getpixel((0, 4)))
                self.assertEqual((0, 0, 0, 0), sheet.getpixel((4, 4)))

            with Image.open(os.path.join(output_dir, "Hero_Idle_Body_01.png")) as sheet:
                self.assertEqual((255, 255, 0, 255), sheet.getpixel((0, 0)))

            self.assertEqual(9, log_info.call_count)
            self.assertEqual(mock.call("all sprite sheets created successfully!"), log_info.call_args_list[-1])

    def test_create_sprite_sheets_without_suffix(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            input_dir = os.path.join(root, "renders")
            output_dir = os.path.join(root, "sprite_sheets")
            os.makedirs(input_dir)
            os.makedirs(output_dir)

            with mock.patch.object(convert, "_log_info"):
                convert.create_sprite_sheets("Hero", "Idle", input_dir, output_dir, 4, 16, 2, None)

            self.assertIn("Hero_Idle_00.png", os.listdir(output_dir))


class TestMain(unittest.TestCase):
    def test_main_renders_and_creates_sprite_sheets(self) -> None:
        camera = mock.Mock()
        light = mock.Mock()
        scene = mock.Mock()
        action = mock.Mock()
        model_armature = SimpleNamespace(animation_data=None, animation_data_create=mock.Mock())

        def create_animation_data() -> SimpleNamespace:
            data = SimpleNamespace(action=None)
            model_armature.animation_data = data
            return data

        model_armature.animation_data_create.side_effect = create_animation_data

        with (
            mock.patch.object(convert, "bpy") as bpy_mock,
            mock.patch.object(convert, "load_scene") as load_scene,
            mock.patch.object(convert, "load_model", return_value=model_armature) as load_model,
            mock.patch.object(convert, "load_animation", return_value=action) as load_animation,
            mock.patch.object(convert, "render") as render,
            mock.patch.object(convert, "create_sprite_sheets") as create_sprite_sheets,
            mock.patch.object(convert, "_clear_folder") as clear_folder,
            mock.patch.object(convert, "_log_info") as log_info,
        ):
            bpy_mock.context.scene = scene
            bpy_mock.data.objects.get.side_effect = {"Camera": camera, "Light": light}.get
            convert.main(
                [
                    "--model-file-path=/tmp/Hero.fbx",
                    "--animation-file-path=/tmp/Anim.fbx",
                    "--output-suffix=Body",
                ]
            )

        load_scene.assert_called_once_with("files/base.blend")
        self.assertEqual([0.0, -4.0, 1.0], camera.location)
        self.assertEqual([1.5708, 0.0, 0.0], camera.rotation_euler)
        self.assertEqual(1.5708, light.data.angle)
        self.assertEqual(5.0, light.data.energy)
        load_model.assert_called_once_with("/tmp/Hero.fbx", "Armature", [], [])
        model_armature.animation_data_create.assert_called_once_with()
        self.assertIs(action, model_armature.animation_data.action)
        load_animation.assert_called_once_with("/tmp/Anim.fbx", "Armature.001", "mixamo.com|Layer0")
        self.assertEqual([mock.call("renders"), mock.call("sprite_sheets")], clear_folder.call_args_list)
        render.assert_called_once_with(scene, camera, action, "Hero", "Anim", "renders", "Body", False)
        create_sprite_sheets.assert_called_once_with("Hero", "Anim", "renders", "sprite_sheets", 256, 4096, 16, "Body")
        self.assertEqual([mock.call("rendering done"), mock.call("done")], log_info.call_args_list)

    def test_main_uses_model_action_and_single_frame(self) -> None:
        camera = mock.Mock()
        light = mock.Mock()
        scene = mock.Mock()
        action = mock.Mock()
        animation_data = SimpleNamespace(action=None)
        model_armature = SimpleNamespace(animation_data=animation_data, animation_data_create=mock.Mock())

        with (
            mock.patch.object(convert, "bpy") as bpy_mock,
            mock.patch.object(convert, "load_scene") as load_scene,
            mock.patch.object(convert, "load_model", return_value=model_armature) as load_model,
            mock.patch.object(convert, "load_animation") as load_animation,
            mock.patch.object(convert, "render") as render,
            mock.patch.object(convert, "create_sprite_sheets") as create_sprite_sheets,
            mock.patch.object(convert, "_clear_folder") as clear_folder,
            mock.patch.object(convert, "_log_info") as log_info,
        ):
            bpy_mock.context.scene = scene
            bpy_mock.data.objects.get.side_effect = {"Camera": camera, "Light": light}.get
            bpy_mock.data.actions = {"Rig|Idle": action}
            convert.main(
                [
                    "--model-file-path=Hero.fbx",
                    "--model-armature-name=Rig",
                    "--model-action-name=Idle",
                    "--render-one-frame",
                ]
            )

        load_scene.assert_called_once_with("files/base.blend")
        load_model.assert_called_once_with("Hero.fbx", "Rig", [], [])
        model_armature.animation_data_create.assert_not_called()
        self.assertIs(action, animation_data.action)
        load_animation.assert_not_called()
        clear_folder.assert_called_once_with("renders")
        render.assert_called_once_with(scene, camera, action, "Hero", "Idle", "renders", None, True)
        create_sprite_sheets.assert_not_called()
        self.assertEqual([mock.call("rendering done")], log_info.call_args_list)

    def test_main_print_commands_return_early(self) -> None:
        cases: list[tuple[list[str], str, list[str]]] = [
            (["--print-object=Cube"], "print_object_by_name", ["Cube"]),
            (["--print-objects"], "print_objects", []),
            (["--print-actions"], "print_actions", []),
        ]
        for flag, target, expected_args in cases:
            with self.subTest(flag=flag):
                camera = mock.Mock()
                light = mock.Mock()
                scene = mock.Mock()
                action = mock.Mock()
                model_armature = SimpleNamespace(
                    animation_data=SimpleNamespace(action=None),
                    animation_data_create=mock.Mock(),
                )
                with (
                    mock.patch.object(convert, "bpy") as bpy_mock,
                    mock.patch.object(convert, "load_scene"),
                    mock.patch.object(convert, "load_model", return_value=model_armature),
                    mock.patch.object(convert, "render") as render,
                    mock.patch.object(convert, "create_sprite_sheets") as create_sprite_sheets,
                    mock.patch.object(convert, "_clear_folder") as clear_folder,
                    mock.patch.object(convert, target) as target_mock,
                ):
                    bpy_mock.context.scene = scene
                    bpy_mock.data.objects.get.side_effect = {"Camera": camera, "Light": light}.get
                    bpy_mock.data.actions = {"Rig|Idle": action}
                    convert.main(
                        [
                            "--model-file-path=Hero.fbx",
                            "--model-armature-name=Rig",
                            "--model-action-name=Idle",
                            *flag,
                        ]
                    )

                target_mock.assert_called_once_with(*expected_args)
                render.assert_not_called()
                create_sprite_sheets.assert_not_called()
                clear_folder.assert_not_called()

    def test_main_rejects_excluded_and_included_meshes(self) -> None:
        with (
            mock.patch.object(convert, "bpy", mock.Mock()),
            mock.patch.object(convert, "_log_fatal", side_effect=SystemExit(1)) as log_fatal,
            mock.patch.object(convert, "load_scene") as load_scene,
            self.assertRaises(SystemExit) as context,
        ):
            convert.main(
                [
                    "--model-file-path=Hero.fbx",
                    "--model-excluded-meshes=Axe",
                    "--model-included-meshes=Shield",
                ]
            )

        self.assertEqual(1, context.exception.code)
        log_fatal.assert_called_once_with(
            "Only one of 'model_excluded_meshes' or 'model_included_meshes' should be used"
        )
        load_scene.assert_not_called()

    def test_main_requires_bpy(self) -> None:
        with (
            mock.patch.object(convert, "bpy", None),
            mock.patch.object(convert, "_log_fatal", side_effect=SystemExit(1)) as log_fatal,
            self.assertRaises(SystemExit) as context,
        ):
            convert.main(["--model-file-path=Hero.fbx"])

        self.assertEqual(1, context.exception.code)
        log_fatal.assert_called_once_with("bpy is not installed; Blender's bpy module requires Python 3.11 or 3.13")
