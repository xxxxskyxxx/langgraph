// Single translation unit that provides the tinygltf implementation.
// Keep this file short — it exists only to expand the TINYGLTF_IMPLEMENTATION
// and stb_image macros exactly once per build.

#define TINYGLTF_IMPLEMENTATION
#define STB_IMAGE_IMPLEMENTATION
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include "tiny_gltf.h"
