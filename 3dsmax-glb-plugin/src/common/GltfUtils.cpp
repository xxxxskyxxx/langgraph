#include "GltfUtils.h"

#include <units.h>
#include <Windows.h>

namespace gltfmax {

float GetSceneMetersPerUnit() {
    // GetMasterScale returns Max system units expressed in the requested unit.
    // Example: 1.0 when the master unit is meters, 0.01 when centimeters.
    return static_cast<float>(GetMasterScale(UNITS_METERS));
}

Matrix3 ZUpToYUp() {
    // Rotate -90° around X so that Z-up becomes Y-up and the forward axis
    // is preserved (Max looks down -Y, glTF looks down -Z).
    Matrix3 m(1);
    m.SetRow(0, Point3(1.0f, 0.0f,  0.0f));
    m.SetRow(1, Point3(0.0f, 0.0f,  1.0f));
    m.SetRow(2, Point3(0.0f, -1.0f, 0.0f));
    m.SetRow(3, Point3(0.0f, 0.0f,  0.0f));
    return m;
}

Matrix3 YUpToZUp() {
    Matrix3 m = ZUpToYUp();
    m.Invert();
    return m;
}

std::wstring Utf8ToWide(const std::string& s) {
    if (s.empty()) return {};
    int len = ::MultiByteToWideChar(CP_UTF8, 0, s.data(),
                                    static_cast<int>(s.size()),
                                    nullptr, 0);
    std::wstring out(static_cast<size_t>(len), L'\0');
    ::MultiByteToWideChar(CP_UTF8, 0, s.data(),
                          static_cast<int>(s.size()),
                          out.data(), len);
    return out;
}

std::string WideToUtf8(const std::wstring& s) {
    if (s.empty()) return {};
    int len = ::WideCharToMultiByte(CP_UTF8, 0, s.data(),
                                    static_cast<int>(s.size()),
                                    nullptr, 0, nullptr, nullptr);
    std::string out(static_cast<size_t>(len), '\0');
    ::WideCharToMultiByte(CP_UTF8, 0, s.data(),
                          static_cast<int>(s.size()),
                          out.data(), len, nullptr, nullptr);
    return out;
}

std::string MaxStringToUtf8(const MCHAR* s) {
    if (!s) return {};
#ifdef _UNICODE
    return WideToUtf8(std::wstring(s));
#else
    return std::string(s);
#endif
}

} // namespace gltfmax
