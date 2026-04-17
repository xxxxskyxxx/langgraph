cmake_minimum_required(VERSION 3.22)

project(max_glb_plugin
    VERSION 0.1.0
    LANGUAGES CXX)

if(NOT WIN32)
    message(FATAL_ERROR "The 3ds Max SDK is Windows-only.")
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Max 2024 is x64 only.
if(NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
    message(FATAL_ERROR "3ds Max 2024 plugins must be built for x64.")
endif()

list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/cmake")

set(MAX_VERSION 2024 CACHE STRING "Target 3ds Max major version")
find_package(MaxSDK REQUIRED)

# ---------------------------------------------------------------------------
# tinygltf (header-only, single translation unit compiles the impl).
# ---------------------------------------------------------------------------
set(_tinygltf_dir "${CMAKE_CURRENT_SOURCE_DIR}/third_party/tinygltf")
if(NOT EXISTS "${_tinygltf_dir}/tiny_gltf.h")
    message(FATAL_ERROR
        "tinygltf not found at ${_tinygltf_dir}. "
        "Run: git submodule update --init --recursive")
endif()

add_library(tinygltf STATIC "${CMAKE_CURRENT_SOURCE_DIR}/src/common/TinyGltfImpl.cpp")
target_include_directories(tinygltf PUBLIC "${_tinygltf_dir}")
target_compile_definitions(tinygltf PUBLIC
    TINYGLTF_USE_CPP14
    TINYGLTF_NO_INCLUDE_STB_IMAGE_WRITE=0)

# ---------------------------------------------------------------------------
# Shared converter code.
# ---------------------------------------------------------------------------
add_library(glb_common STATIC
    src/common/MeshConverter.cpp
    src/common/MaterialConverter.cpp
    src/common/GltfUtils.cpp)
target_include_directories(glb_common PUBLIC src/common)
target_link_libraries(glb_common PUBLIC MaxSDK::MaxSDK tinygltf)

# ---------------------------------------------------------------------------
# Importer (.dli)
# ---------------------------------------------------------------------------
add_library(GlbImporter SHARED
    src/importer/GlbImporter.cpp
    src/importer/ClassDesc.cpp
    src/importer/DllEntry.cpp
    src/importer/GlbImporter.def)
set_target_properties(GlbImporter PROPERTIES
    SUFFIX ".dli"
    PREFIX ""
    OUTPUT_NAME "GlbImporter")
target_link_libraries(GlbImporter PRIVATE glb_common)

# ---------------------------------------------------------------------------
# Exporter (.dle)
# ---------------------------------------------------------------------------
add_library(GlbExporter SHARED
    src/exporter/GlbExporter.cpp
    src/exporter/ClassDesc.cpp
    src/exporter/DllEntry.cpp
    src/exporter/GlbExporter.def)
set_target_properties(GlbExporter PROPERTIES
    SUFFIX ".dle"
    PREFIX ""
    OUTPUT_NAME "GlbExporter")
target_link_libraries(GlbExporter PRIVATE glb_common)

# ---------------------------------------------------------------------------
# Compile flags shared by both modules.
# ---------------------------------------------------------------------------
foreach(_t IN ITEMS glb_common GlbImporter GlbExporter)
    target_compile_options(${_t} PRIVATE
        /W3
        /MP
        /bigobj
        /EHsc)
    target_compile_definitions(${_t} PRIVATE
        NOMINMAX
        WIN32_LEAN_AND_MEAN
        _CRT_SECURE_NO_WARNINGS)
endforeach()
