# Third-party dependencies

## tinygltf

We consume [`tinygltf`](https://github.com/syoyo/tinygltf) as a git
submodule under `third_party/tinygltf`. It is a header-only glTF 2.0 /
GLB reader and writer (MIT licensed).

Add it once, after cloning this repo:

```bat
git submodule add https://github.com/syoyo/tinygltf.git third_party/tinygltf
git submodule update --init --recursive
```

If you prefer not to use a submodule, download a release tarball and
extract it so that `third_party/tinygltf/tiny_gltf.h` exists — the
CMake script only checks for that single header.

`tinygltf` already bundles `json.hpp`, `stb_image.h` and
`stb_image_write.h`, so no other third-party code is required.

The single translation unit that provides the implementation lives at
`src/common/TinyGltfImpl.cpp`; do **not** define
`TINYGLTF_IMPLEMENTATION` anywhere else.
