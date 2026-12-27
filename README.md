# 3d-to-2d [![test](https://github.com/alexferl/3d-to-2d/actions/workflows/test.yaml/badge.svg)](https://github.com/alexferl/3d-to-2d/actions/workflows/test.yaml) [![Coverage Status](https://coveralls.io/repos/github/alexferl/3d-to-2d/badge.svg?branch=master)](https://coveralls.io/github/alexferl/3d-to-2d?branch=master)

A Python script to convert [Mixamo](https://www.mixamo.com) (and others) 3D characters/animations to 2D sprite sheets using [Blender](https://docs.blender.org/api/current/info_quickstart.html) (tested with 5.x) and [Pillow](https://python-pillow.org/).
It contains a basic .blend file with a camera (name: `Camera`) and a light (name: `Light`).

> NOTE: This is more an example that should be customized for one's needs versus a ready-to-use tool that just works for many different use cases.
> It works for my needs, but may not work for yours.

## Requirements

Requires [uv](https://docs.astral.sh/uv/).

The project supports Python 3.11 through 3.15. Blender's `bpy` module is only published for Python 3.11 and 3.13, so rendering requires one of those versions. On the other versions `bpy` is not installed and the script reports a clear error, but `--help`, linting, typing, and the test suite still work.

## Using
```shell
git clone https://github.com/alexferl/3d-to-2d.git
cd 3d-to-2d
make dev
uv run python convert.py --model-file-path=/path/to/model.fbx --animation-file-path=/path/to/anim.fbx
```

It's possible the default armature and action names won't work for you or if you want to use the script for non-Mixamo models/animations. You can modify them with:
```shell
uv run python convert.py \
    --model-file-path=/path/to/model.fbx \
    --model-armature-name=SomeArmature \
    --animation-file-path=/path/to/anim.fbx \
    --animation-armature-name=AnotherArmature \
    --animation-action-name=SomeAction
```

You can see what objects are present in the scene with:
```shell
uv run python convert.py \
    --model-file-path=/path/to/model.fbx \
    --animation-file-path=/path/to/anim.fbx \
    --print-objects
```

Or actions:
```shell
uv run python convert.py \
    --model-file-path=/path/to/model.fbx \
    --animation-file-path=/path/to/anim.fbx \
    --print-actions
```

### Using with animation(s) included with model
```shell
uv run python convert.py \
    --model-file-path=/path/to/model.fbx \
    --model-armature-name=Rig \
    --model-action-name=Idle
```

### Excluding meshes
```shell
uv run python convert.py \
    --model-excluded-meshes=1H_Axe,2H_Axe
```

### Including meshes
```shell
uv run python convert.py \
    --model-included-meshes=1H_Axe,2H_Axe
```

### Output suffix
```shell
uv run python convert.py \
    --model-file-path=files/Barbarian.fbx \
    --model-armature-name=Rig \
    --model-action-name=1H_Melee_Attack_Chop \
    --model-excluded-meshes=1H_Axe_Offhand,2H_Axe,Barbarian_Cape,Mug \
    --output-suffix=Body

uv run python convert.py \
    --model-file-path=files/Barbarian.fbx \
    --model-armature-name=Rig \
    --model-action-name=Idle \
    --model-included-meshes=Barbarian_ArmLeft \
    --output-suffix=ArmLeft

uv run python convert.py \
    --model-file-path=files/Barbarian.fbx \
    --model-armature-name=Rig \
    --model-action-name=Idle \
    --model-included-meshes=1H_Axe,Barbarian_ArmRight \
    --output-suffix=ArmRight

uv run python convert.py \
    --model-file-path=files/Barbarian.fbx \
    --model-armature-name=Rig \
    --model-action-name=1H_Melee_Attack_Chop \
    --model-included-meshes=1H_Axe \
    --output-suffix=1H_Axe

uv run python convert.py \
    --model-file-path=files/Barbarian.fbx \
    --model-armature-name=Rig \
    --model-action-name=1H_Melee_Attack_Chop \
    --model-included-meshes=Barbarian_Round_Shield \
    --output-suffix=Shield
```

See which other settings are available with:
```shell
uv run python convert.py --help
```

## Development

```shell
git clone https://github.com/alexferl/3d-to-2d.git
cd 3d-to-2d
make dev
```

The default `.python-version` is 3.13, matching the latest `bpy` wheels. Run the
test suite with `make test`, coverage with `make cover`, linting with `make lint`,
type checks with `make type`, and dependency auditing with `make audit`.

## Changelog

See [CHANGELOG.md](CHANGELOG.md).
