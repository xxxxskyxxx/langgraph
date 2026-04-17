#pragma once

// Small helpers shared between the importer and exporter modules.

#include <string>
#include <matrix3.h>

namespace gltfmax {

// System unit scale (meters per internal Max unit) for the current scene.
// glTF is specified in meters; callers should multiply positions by this
// value when writing, and divide when reading.
float GetSceneMetersPerUnit();

// Baked Z-up (Max) ↔ Y-up (glTF) conversion matrix.
//   P_gltf = zUpToYUp * P_max
//   P_max  = yUpToZUp * P_gltf
Matrix3 ZUpToYUp();
Matrix3 YUpToZUp();

// UTF-8 ⇄ TCHAR (wide on Windows Unicode builds) helpers.
std::wstring Utf8ToWide(const std::string& s);
std::string  WideToUtf8(const std::wstring& s);
std::string  MaxStringToUtf8(const MCHAR* s);

} // namespace gltfmax
