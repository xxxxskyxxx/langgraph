# FindMaxSDK.cmake
#
# Locates the Autodesk 3ds Max C++ SDK headers and import libraries.
#
# Inputs
#   MAX_VERSION              – e.g. 2024
#   MAX_SDK_ROOT             – optional explicit path (cache var)
#   env: ADSK_3DSMAX_SDK_${MAX_VERSION} – fallback path
#
# Outputs (target)
#   MaxSDK::MaxSDK           – imported interface target carrying include
#                              dirs, preprocessor defs and the core link
#                              libraries (core, geom, mesh, maxutil,
#                              paramblk2, maxscrpt, bmm).

if(NOT MAX_VERSION)
    set(MAX_VERSION 2024 CACHE STRING "3ds Max major version to target")
endif()

set(_default_root
    "C:/Program Files/Autodesk/3ds Max ${MAX_VERSION} SDK/maxsdk")

set(_env_var "ADSK_3DSMAX_SDK_${MAX_VERSION}")

if(NOT MAX_SDK_ROOT)
    if(DEFINED ENV{${_env_var}})
        set(MAX_SDK_ROOT "$ENV{${_env_var}}" CACHE PATH
            "Root of the 3ds Max ${MAX_VERSION} SDK (maxsdk)")
    else()
        set(MAX_SDK_ROOT "${_default_root}" CACHE PATH
            "Root of the 3ds Max ${MAX_VERSION} SDK (maxsdk)")
    endif()
endif()

find_path(MAX_SDK_INCLUDE_DIR
    NAMES max.h
    HINTS "${MAX_SDK_ROOT}/include"
    DOC   "Path containing max.h")

find_path(MAX_SDK_LIB_DIR
    NAMES core.lib
    HINTS "${MAX_SDK_ROOT}/lib/x64/Release"
          "${MAX_SDK_ROOT}/x64/lib"
    DOC   "Path containing core.lib (x64 Release)")

include(FindPackageHandleStandardArgs)
find_package_handle_standard_args(MaxSDK
    REQUIRED_VARS MAX_SDK_INCLUDE_DIR MAX_SDK_LIB_DIR
    VERSION_VAR   MAX_VERSION)

if(NOT MaxSDK_FOUND)
    return()
endif()

set(_max_libs
    core
    geom
    mesh
    maxutil
    paramblk2
    maxscrpt
    bmm
    gfx
    gup
    manipsys
    MNMath)

add_library(MaxSDK::MaxSDK INTERFACE IMPORTED)
target_include_directories(MaxSDK::MaxSDK INTERFACE "${MAX_SDK_INCLUDE_DIR}")
target_compile_definitions(MaxSDK::MaxSDK INTERFACE
    _UNICODE
    UNICODE
    WIN32
    _WINDOWS
    NT_PLUGIN
    ISOLATION_AWARE_ENABLED=1)

foreach(_lib IN LISTS _max_libs)
    find_library(MAX_${_lib}_LIB
        NAMES ${_lib}
        HINTS "${MAX_SDK_LIB_DIR}"
        NO_DEFAULT_PATH)
    if(MAX_${_lib}_LIB)
        target_link_libraries(MaxSDK::MaxSDK INTERFACE "${MAX_${_lib}_LIB}")
    endif()
endforeach()

mark_as_advanced(MAX_SDK_INCLUDE_DIR MAX_SDK_LIB_DIR)
