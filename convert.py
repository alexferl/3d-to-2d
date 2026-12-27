from __future__ import annotations

import argparse
import math
import os
import re
import shutil
import sys
from collections.abc import Sequence
from typing import TYPE_CHECKING, Never

import zerolog
from PIL import Image
from zerolog import log

if TYPE_CHECKING:
    from bpy.types import Action, Armature, Camera, Scene

try:
    import bpy
except ImportError:  # pragma: no cover
    bpy = None

zerolog.GlobalLogger = log.output(zerolog.ConsoleWriter(out=sys.stderr.buffer))


def _log_info(message: str) -> None:
    event = log.info()
    if event is not None:
        event.msg(message)


def _log_error(message: str) -> None:
    event = log.error()
    if event is not None:
        event.msg(message)


def _log_exception(exc: Exception, message: str) -> None:
    event = log.exc(exc)
    if event is not None:
        event.msg(message)


def _log_fatal(message: str) -> Never:
    event = log.fatal()
    if event is not None:
        event.msg(message)
    raise SystemExit(1)


def _parse_vector3(arg: str) -> list[float]:
    try:
        floats = [float(part) for part in arg.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("All values must be floats.") from exc
    if len(floats) != 3:
        raise argparse.ArgumentTypeError("Must provide exactly three floats separated by commas.")
    return floats


def _parse_list(arg: str) -> list[str]:
    return arg.split(",")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Convert 3D characters and animations to 2D sprite sheets using Blender"
    )
    parser.add_argument(
        "--blend-file-path",
        type=str,
        default="files/base.blend",
        help="Blender .blend file path (default %(default)s)",
    )
    parser.add_argument(
        "--camera-location",
        type=_parse_vector3,
        default=[0.0, -4.0, 1.0],
        help="Camera location (default %(default)s)",
    )
    parser.add_argument(
        "--camera-rotation-euler",
        type=_parse_vector3,
        default=[1.5708, 0.0, 0.0],
        help="Camera rotation euler XYZ (default %(default)s)",
    )
    parser.add_argument(
        "--light-angle",
        type=float,
        default=1.5708,
        help="Light angle (default %(default)s)",
    )
    parser.add_argument(
        "--light-energy",
        type=float,
        default=5.0,
        help="Light energy (intensity) (default %(default)s)",
    )
    parser.add_argument(
        "--model-file-path",
        type=str,
        default="",
        help="Model file path (default %(default)s)",
    )
    parser.add_argument(
        "--model-action-name",
        type=str,
        default=None,
        help="Model action name (default %(default)s)",
    )
    parser.add_argument(
        "--model-armature-name",
        type=str,
        default="Armature",
        help="Model armature name (default %(default)s)",
    )
    parser.add_argument(
        "--model-excluded-meshes",
        type=_parse_list,
        default=[],
        help="Model meshes to exclude from render (default %(default)s)",
    )
    parser.add_argument(
        "--model-included-meshes",
        type=_parse_list,
        default=[],
        help="Model meshes to include in render (default %(default)s)",
    )
    parser.add_argument(
        "--animation-file-path",
        type=str,
        default="",
        help="Animation file path (default %(default)s)",
    )
    parser.add_argument(
        "--animation-armature-name",
        type=str,
        default="Armature.001",
        help="Animation armature name (default %(default)s)",
    )
    parser.add_argument(
        "--animation-action-name",
        type=str,
        default="mixamo.com|Layer0",
        help="Animation action name (default %(default)s)",
    )
    parser.add_argument(
        "--renders-output-path",
        type=str,
        default="renders",
        help="Renders output directory path (default %(default)s)",
    )
    parser.add_argument(
        "--output-suffix",
        type=str,
        default=None,
        help=("Add a suffix to the output file name before the direction and frame numbers (default %(default)s)"),
    )
    parser.add_argument(
        "--render-one-frame",
        default=False,
        action="store_true",
        help="Render only one frame per direction for testing (default %(default)s)",
    )
    parser.add_argument(
        "--sprite-sheets-output-path",
        type=str,
        default="sprite_sheets",
        help="Sprite sheets output directory path (default %(default)s)",
    )
    parser.add_argument(
        "--sprite-sheets-sprite-size",
        type=int,
        default=256,
        help="Sprite sheets sprite size (default %(default)s)",
    )
    parser.add_argument(
        "--sprite-sheets-size",
        type=int,
        default=4096,
        help="Sprite sheets size (default %(default)s)",
    )
    parser.add_argument(
        "--sprite-sheets-columns",
        type=int,
        default=16,
        help="Sprite sheets columns (default %(default)s)",
    )
    parser.add_argument(
        "--print-objects",
        default=False,
        action="store_true",
        help="Print scene objects (default %(default)s)",
    )
    parser.add_argument(
        "--print-object",
        type=str,
        default=None,
        help="Print an object by name (default %(default)s)",
    )
    parser.add_argument(
        "--print-actions",
        default=False,
        action="store_true",
        help="Print scene actions (default %(default)s)",
    )
    return parser


def print_blender_object_properties(obj: object, prefix: str = "\t") -> None:
    for attribute in dir(obj):
        if not attribute.startswith("__"):
            try:
                value = getattr(obj, attribute)
                if not callable(value):
                    _log_info(f"{prefix}{attribute}: {value}")
            except AttributeError:
                _log_error(f"{attribute}: <unavailable>")


def print_objects() -> None:
    _log_info("Objects:")
    for obj in bpy.data.objects:
        _log_info(f"\tName: {obj.name}\n\t\tType: {obj.type}")


def print_object_by_name(name: str) -> None:
    try:
        obj = bpy.data.objects[name]
    except KeyError:
        _log_fatal(f"Object '{name}' not found")
    _log_info(f"{name}:")
    print_blender_object_properties(obj)


def print_actions() -> None:
    _log_info("Actions:")
    for action in bpy.data.actions:
        print_blender_object_properties(action)


def load_scene(blend_file_path: str) -> None:
    bpy.ops.wm.open_mainfile(filepath=blend_file_path)


def load_model(
    model_file_path: str,
    model_armature_name: str,
    model_excluded_meshes: list[str],
    model_included_meshes: list[str],
) -> Armature:
    bpy.ops.import_scene.fbx(filepath=model_file_path, use_anim=True)

    if model_excluded_meshes:
        for mesh_name in model_excluded_meshes:
            if mesh_name in bpy.data.objects:
                obj = bpy.data.objects[mesh_name]
                bpy.data.objects.remove(obj, do_unlink=True)

    try:
        model_armature = bpy.data.objects[model_armature_name]
    except KeyError:
        _log_fatal(f"Armature '{model_armature_name}' not found")

    if model_excluded_meshes:
        for child in model_armature.children:
            if child.type == "MESH" and child.name in model_excluded_meshes:
                bpy.data.objects.remove(child, do_unlink=True)

    if model_included_meshes:
        for child in model_armature.children:
            if child.type == "MESH" and child.name not in model_included_meshes:
                bpy.data.objects.remove(child, do_unlink=True)

    return model_armature


def load_animation(
    animation_file_path: str,
    animation_armature_name: str,
    animation_action_name: str,
) -> Action:
    bpy.ops.import_scene.fbx(filepath=animation_file_path, use_anim=True)

    action_name = f"{animation_armature_name}|{animation_action_name}"
    try:
        action = bpy.data.actions[action_name]
    except KeyError:
        _log_fatal(f"Action '{action_name}' not found")

    return action


# Function to rotate the camera around the armature
def _rotate_camera(camera: Camera, angle: float) -> None:
    radius = 5  # Adjust this value to change the distance of the camera from the armature
    camera.location.x = radius * math.cos(angle)
    camera.location.y = radius * math.sin(angle)
    camera.location.z = 1  # Adjust this value to change the height of the camera
    camera.rotation_euler = (math.pi / 2, 0, angle + math.pi / 2)


def _clear_folder(folder_path: str) -> None:
    os.makedirs(folder_path, exist_ok=True)

    for filename in os.listdir(folder_path):
        file_path = os.path.join(folder_path, filename)
        try:
            if os.path.isfile(file_path) or os.path.islink(file_path):
                os.unlink(file_path)
            elif os.path.isdir(file_path):
                shutil.rmtree(file_path)
        except Exception as exc:
            _log_exception(exc, f"failed to delete {file_path}: {exc}")


def _output_stem(model_name: str, animation_name: str, output_suffix: str | None) -> str:
    stem = f"{model_name}_{animation_name}"
    if output_suffix:
        stem += f"_{output_suffix}"
    return stem


def render(
    scene: Scene,
    camera: Camera,
    action: Action,
    model_name: str,
    animation_name: str,
    renders_output_path: str,
    output_suffix: str | None,
    render_one_frame: bool,
) -> None:
    scene.frame_start = int(action.frame_range[0])
    scene.frame_end = int(action.frame_range[1])

    start_frame = bpy.context.scene.frame_start
    end_frame = bpy.context.scene.frame_end

    if render_one_frame:
        scene.frame_end = scene.frame_start
        end_frame = start_frame

    # start at 90 degrees (model facing north)
    initial_angle = 1 * (math.pi / 2)
    stem = _output_stem(model_name, animation_name, output_suffix)

    # iterate through 8 directions (N, NE, E, SE, S, SW, W, NW)
    for direction in range(8):
        angle = initial_angle + direction * (math.pi / 4)  # 45 degrees in radians
        _rotate_camera(camera, angle)

        for frame in range(start_frame, end_frame + 1):
            bpy.context.scene.frame_set(frame)

            file_name = f"{renders_output_path}/{stem}_{direction:02d}_{frame:04d}"

            bpy.context.scene.render.filepath = file_name
            bpy.ops.render.render(write_still=True)


def _sort_key(filename: str) -> tuple[int, int]:
    match = re.match(r".*_(\d{2})_(\d{4})\.png", filename)
    if match:
        direction, frame = match.groups()
        return int(direction), int(frame)
    return -1, -1


def create_sprite_sheets(
    model_name: str,
    animation_name: str,
    renders_output_path: str,
    sprite_sheets_output_path: str,
    sprite_size: int,
    sprite_sheets_size: int,
    columns: int,
    output_suffix: str | None,
) -> None:
    input_dir = renders_output_path
    output_dir = sprite_sheets_output_path
    resized_size = (sprite_size, sprite_size)  # new size for the images
    sheet_size = (sprite_sheets_size, sprite_sheets_size)

    images = [img for img in os.listdir(input_dir) if img.endswith(".png")]
    images.sort(key=_sort_key)

    stem = _output_stem(model_name, animation_name, output_suffix)

    for direction in range(8):
        direction_images = [img for img in images if f"_{direction:02d}_" in img]

        sprite_sheet = Image.new("RGBA", sheet_size)

        for index, image_file in enumerate(direction_images):
            with Image.open(os.path.join(input_dir, image_file)) as img:
                resized = img.resize(resized_size, Image.Resampling.LANCZOS)
                x = (index % columns) * resized_size[0]
                y = (index // columns) * resized_size[1]
                sprite_sheet.paste(resized, (x, y))

        output_file = os.path.join(output_dir, f"{stem}_{direction:02d}.png")
        sprite_sheet.save(output_file)
        _log_info(f"sprite sheet saved as {output_file}")

    _log_info("all sprite sheets created successfully!")


def main(argv: Sequence[str] | None = None) -> None:
    args = build_parser().parse_args(argv)

    if bpy is None:
        _log_fatal("bpy is not installed; Blender's bpy module requires Python 3.11 or 3.13")

    if args.model_excluded_meshes and args.model_included_meshes:
        _log_fatal("Only one of 'model_excluded_meshes' or 'model_included_meshes' should be used")

    load_scene(args.blend_file_path)

    scene = bpy.context.scene
    camera, light = bpy.data.objects.get("Camera"), bpy.data.objects.get("Light")

    camera.location = args.camera_location
    camera.rotation_euler = args.camera_rotation_euler

    light.data.angle = args.light_angle
    light.data.energy = args.light_energy

    model_file_path = args.model_file_path
    model_name, _ = os.path.splitext(os.path.basename(model_file_path))

    model_armature = load_model(
        model_file_path,
        args.model_armature_name,
        args.model_excluded_meshes,
        args.model_included_meshes,
    )

    if model_armature.animation_data is None:
        model_armature.animation_data_create()

    animation_file_path = args.animation_file_path or model_file_path

    if not args.model_action_name:
        animation_name, _ = os.path.splitext(os.path.basename(animation_file_path))
        action = load_animation(
            animation_file_path,
            args.animation_armature_name,
            args.animation_action_name,
        )
    else:
        animation_name = args.model_action_name
        action = bpy.data.actions[f"{args.model_armature_name}|{args.model_action_name}"]

    model_armature.animation_data.action = action

    if args.print_object is not None:
        print_object_by_name(args.print_object)
        return

    if args.print_objects:
        print_objects()
        return

    if args.print_actions:
        print_actions()
        return

    _clear_folder(args.renders_output_path)
    render(
        scene,
        camera,
        action,
        model_name,
        animation_name,
        args.renders_output_path,
        args.output_suffix,
        args.render_one_frame,
    )

    _log_info("rendering done")

    if args.render_one_frame:
        return

    _clear_folder(args.sprite_sheets_output_path)
    create_sprite_sheets(
        model_name,
        animation_name,
        args.renders_output_path,
        args.sprite_sheets_output_path,
        args.sprite_sheets_sprite_size,
        args.sprite_sheets_size,
        args.sprite_sheets_columns,
        args.output_suffix,
    )

    _log_info("done")


if __name__ == "__main__":
    main()
