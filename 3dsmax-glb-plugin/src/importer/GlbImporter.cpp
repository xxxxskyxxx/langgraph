#include "GlbImporter.h"
#include "GltfUtils.h"
#include "MeshConverter.h"
#include "MaterialConverter.h"

#include <vector>

#include <impexp.h>
#include <tiny_gltf.h>

namespace gltfmax {

int GlbImporter::ExtCount()                     { return 1; }
const MCHAR* GlbImporter::Ext(int n)            { return n == 0 ? _M("glb") : _M(""); }
const MCHAR* GlbImporter::LongDesc()            { return _M("glTF Binary (*.glb)"); }
const MCHAR* GlbImporter::ShortDesc()           { return _M("glTF Binary"); }
const MCHAR* GlbImporter::AuthorName()          { return _M("max-glb-plugin"); }
const MCHAR* GlbImporter::CopyrightMessage()    { return _M("MIT Licensed"); }
const MCHAR* GlbImporter::OtherMessage1()       { return _M(""); }
const MCHAR* GlbImporter::OtherMessage2()       { return _M(""); }
unsigned int GlbImporter::Version()             { return 100; }
void GlbImporter::ShowAbout(HWND hWnd) {
    ::MessageBoxW(hWnd,
                  L"glTF Binary importer (.glb) — MVP build\n"
                  L"Meshes + basic materials only.",
                  L"About GlbImporter",
                  MB_OK | MB_ICONINFORMATION);
}

int GlbImporter::DoImport(const MCHAR* name,
                          ImpInterface* /*ii*/,
                          Interface* ip,
                          BOOL suppressPrompts) {
    if (!name || !ip) return IMPEXP_FAIL;

    // tinygltf wants UTF-8 paths.
    const std::string path = WideToUtf8(std::wstring(name));

    tinygltf::Model    model;
    tinygltf::TinyGLTF loader;
    std::string err, warn;
    const bool ok = loader.LoadBinaryFromFile(&model, &err, &warn, path);

    if (!warn.empty() && !suppressPrompts) {
        const std::wstring wmsg = Utf8ToWide(warn);
        ::MessageBoxW(ip->GetMAXHWnd(), wmsg.c_str(),
                      L"glTF import warning", MB_OK | MB_ICONWARNING);
    }
    if (!ok) {
        if (!suppressPrompts) {
            const std::wstring wmsg = Utf8ToWide(err.empty() ? "Unknown error" : err);
            ::MessageBoxW(ip->GetMAXHWnd(), wmsg.c_str(),
                          L"glTF import failed", MB_OK | MB_ICONERROR);
        }
        return IMPEXP_FAIL;
    }

    // Materials first — so we can reference them from the mesh nodes.
    std::vector<Mtl*> importedMaterials;
    importedMaterials.reserve(model.materials.size());
    for (const auto& gm : model.materials) {
        importedMaterials.push_back(ImportMaterial(model, gm, ip));
    }

    // Meshes: one INode per glTF mesh (flat hierarchy for the MVP).
    for (size_t mi = 0; mi < model.meshes.size(); ++mi) {
        const tinygltf::Mesh& gmesh = model.meshes[mi];
        const std::wstring nodeName = Utf8ToWide(
            gmesh.name.empty() ? ("GlbMesh_" + std::to_string(mi)) : gmesh.name);

        INode* node = ImportMeshAsNode(model, gmesh, nodeName, ip);
        if (!node) continue;

        if (!gmesh.primitives.empty()) {
            const int matIdx = gmesh.primitives.front().material;
            if (matIdx >= 0 && matIdx < static_cast<int>(importedMaterials.size())) {
                Mtl* mtl = importedMaterials[matIdx];
                if (mtl) node->SetMtl(mtl);
            }
        }
    }

    ip->RedrawViews(ip->GetTime());
    return IMPEXP_SUCCESS;
}

} // namespace gltfmax
