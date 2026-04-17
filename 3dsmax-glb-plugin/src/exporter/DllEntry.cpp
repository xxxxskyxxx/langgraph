// DLL entry point + Max plugin registration for GlbExporter.dle.

#define WIN32_LEAN_AND_MEAN
#include <Windows.h>

#include <max.h>
#include <iparamb2.h>

#include "GlbExporter.h"

namespace gltfmax {
HINSTANCE g_hInstance = nullptr;
}

BOOL WINAPI DllMain(HINSTANCE hInstance, DWORD reason, LPVOID /*reserved*/) {
    if (reason == DLL_PROCESS_ATTACH) {
        gltfmax::g_hInstance = hInstance;
        DisableThreadLibraryCalls(hInstance);
    }
    return TRUE;
}

extern "C" __declspec(dllexport) const TCHAR* LibDescription() {
    return _T("glTF Binary exporter (.glb)");
}

extern "C" __declspec(dllexport) int LibNumberClasses() { return 1; }

extern "C" __declspec(dllexport) ClassDesc* LibClassDesc(int i) {
    switch (i) {
    case 0:  return gltfmax::GetGlbExporterDesc();
    default: return nullptr;
    }
}

extern "C" __declspec(dllexport) ULONG LibVersion() { return VERSION_3DSMAX; }

extern "C" __declspec(dllexport) int LibInitialize()   { return TRUE; }
extern "C" __declspec(dllexport) int LibShutdown()     { return TRUE; }
