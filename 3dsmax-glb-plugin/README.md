# 3ds Max GLB Plugin (C++ SDK)

Native glTF-Binary (`.glb`) importer (`.dli`) and exporter (`.dle`) for
**Autodesk 3ds Max 2024**, built on top of the 3ds Max C++ SDK and
[`tinygltf`](https://github.com/syoyo/tinygltf).

Scope of this first milestone (MVP):

- Import / export of triangle meshes (positions, normals, UV0, vertex colors).
- Import / export of a single basic **Physical Material** per mesh
  mapping to glTF `pbrMetallicRoughness` (base color factor, metallic,
  roughness, baseColor texture, normal texture).
- Scene hierarchy as flat list of `INode` objects under the scene root.

Out of scope for the MVP (planned follow-ups):

- Skeletal animation / skinning.
- Morph targets (blend shapes).
- Multiple UV sets, tangents, Draco compression.
- Cameras, lights, KHR extensions.

---

## Prerequisites

| Tool                         | Version                                           |
| ---------------------------- | ------------------------------------------------- |
| Autodesk 3ds Max             | **2024** (SDK installed)                          |
| 3ds Max 2024 SDK             | Default path `C:\Program Files\Autodesk\3ds Max 2024 SDK\maxsdk` |
| Visual Studio                | 2019 (v142) or 2022 (v143) with C++ desktop workload |
| Windows SDK                  | 10.0.19041 or newer                               |
| CMake                        | 3.22+                                             |
| Git                          | Any recent version                                |

3ds Max 2024 is compiled with the VS2019 (v142) toolset. VS2022 also works
as long as you target the v142 or v143 toolset in `x64` configuration.
32-bit builds are **not** supported — Max 2024 is x64 only.

Set the `ADSK_3DSMAX_SDK_2024` environment variable to the SDK root if you
installed it somewhere non-standard, e.g.:

```bat
setx ADSK_3DSMAX_SDK_2024 "D:\SDKs\3dsMax2024\maxsdk"
```

`cmake/FindMaxSDK.cmake` looks for (in order):

1. `ADSK_3DSMAX_SDK_2024` env var
2. `MAX_SDK_ROOT` CMake cache variable
3. `C:/Program Files/Autodesk/3ds Max 2024 SDK/maxsdk` (default)

---

## Getting the source

```bat
git clone <this-repo-url> 3dsmax-glb-plugin
cd 3dsmax-glb-plugin
git submodule update --init --recursive
```

The `third_party/tinygltf` submodule is pulled from the upstream repo
(MIT licensed, header-only). See `third_party/README.md` if you prefer
to vendor it manually.

---

## Building

```bat
cmake -S . -B build -G "Visual Studio 17 2022" -A x64 ^
      -DCMAKE_BUILD_TYPE=Release ^
      -DMAX_VERSION=2024
cmake --build build --config Release
```

Artifacts are placed under `build/Release/`:

- `GlbImporter.dli` – scene importer module
- `GlbExporter.dle` – scene exporter module

---

## Installing

Copy the produced files into the 3ds Max plugins directory (admin rights
may be required):

```bat
copy /Y build\Release\GlbImporter.dli "C:\Program Files\Autodesk\3ds Max 2024\plugins\"
copy /Y build\Release\GlbExporter.dle "C:\Program Files\Autodesk\3ds Max 2024\plugins\"
```

Alternatively use the provided `install/install.bat` helper (edit the
target path at the top if needed).

Launch 3ds Max 2024 and verify:

- `File → Import…` shows **"glTF Binary (*.glb)"**.
- `File → Export…` shows **"glTF Binary (*.glb)"**.

---

## Repository layout

```
3dsmax-glb-plugin/
├── CMakeLists.txt              # root build script
├── cmake/
│   └── FindMaxSDK.cmake        # locates the 3ds Max SDK
├── install/
│   └── install.bat             # copies artifacts into Max plugins dir
├── src/
│   ├── common/                 # shared mesh/material converters
│   ├── importer/               # .dli module sources
│   └── exporter/               # .dle module sources
└── third_party/
    └── tinygltf/               # git submodule (MIT)
```

---

## Design notes

### Class IDs

Each plugin class in 3ds Max requires a unique 2-part `Class_ID`. The
values hard-coded in `GlbImporter.cpp` and `GlbExporter.cpp` were
generated with `gencid.exe` from the Max SDK; if you fork this plugin,
**generate your own IDs** to avoid collisions with other plugins.

### Coordinate system

glTF is a **right-handed Y-up, meters** system. 3ds Max is **right-handed
Z-up, generic units**. The converter bakes the Z-up → Y-up swap into the
root node transform (`xformYupFromZup`) and converts scene units to
meters using the current system unit scale.

### Materials

- **Import**: `pbrMetallicRoughness` is mapped to a *Physical Material*
  (`PHYSICAL_MATERIAL_CLASS_ID = {0x3d6b1cec, 0xdeadc001}` in Max 2024).
  Base color, metallic, roughness, baseColor texture and normal texture
  are wired up.
- **Export**: *Physical Material* and *Standard Material* are both
  recognised; non-PBR standard slots are approximated with diffuse →
  baseColor and glossiness → roughness.

### Threading

`DoImport` / `DoExport` are called on the main thread. No background
work is performed by the MVP; large scenes will block the UI.
