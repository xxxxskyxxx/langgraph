#include "GlbExporter.h"
#include "GltfUtils.h"
#include "MeshConverter.h"
#include "MaterialConverter.h"

#include <unordered_map>
#include <vector>

#include <impexp.h>
#include <tiny_gltf.h>

namespace gltfmax {

int GlbExporter::ExtCount()                     { return 1; }
const MCHAR* GlbExporter::Ext(int n)            { return n == 0 ? _M("glb") : _M(""); }
const MCHAR* GlbExporter::LongDesc()            { return _M("glTF Binary (*.glb)"); }
const MCHAR* GlbExporter::ShortDesc()           { return _M("glTF Binary"); }
const MCHAR* GlbExporter::AuthorName()          { return _M("max-glb-plugin"); }
const MCHAR* GlbExporter::CopyrightMessage()    { return _M("MIT Licensed"); }
const MCHAR* GlbExporter::OtherMessage1()       { return _M(""); }
const MCHAR* GlbExporter::OtherMessage2()       { return _M(""); }
unsigned int GlbExporter::Version()             { return 100; }
void GlbExporter::ShowAbout(HWND hWnd) {
    ::MessageBoxW(hWnd,
                  L"glTF Binary exporter (.glb) — MVP build\n"
                  L"Meshes + basic materials only.",
                  L"About GlbExporter",
                  MB_OK | MB_ICONINFORMATION);
}

namespace {

// Depth-first walk of the scene, collecting every geometry-carrying node.
void CollectGeometryNodes(INode* node, std::vector<INode*>& out) {
    if (!node) return;
    if (!node->IsRootNode()) {
        Object* obj = node->EvalWorldState(0).obj;
        if (obj && obj->CanConvertToType(Class_ID(TRIOBJ_CLASS_ID, 0))) {
            out.push_back(node);
        }
    }
    for (int i = 0; i < node->NumberOfChildren(); ++i) {
        CollectGeometryNodes(node->GetChildNode(i), out);
    }
}

} // namespace

int GlbExporter::DoExport(const MCHAR* name,
                          ExpInterface* /*ei*/,
                          Interface* ip,
                          BOOL suppressPrompts,
                          DWORD /*options*/) {
    if (!name || !ip) return IMPEXP_FAIL;

    std::vector<INode*> nodes;
    CollectGeometryNodes(ip->GetRootNode(), nodes);
    if (nodes.empty()) {
        if (!suppressPrompts) {
            ::MessageBoxW(ip->GetMAXHWnd(),
                          L"No exportable geometry found.",
                          L"glTF export", MB_OK | MB_ICONWARNING);
        }
        return IMPEXP_FAIL;
    }

    tinygltf::Model model;
    model.asset.version   = "2.0";
    model.asset.generator = "max-glb-plugin";
    model.buffers.emplace_back(); // single shared buffer (index 0)

    tinygltf::Scene scene;
    scene.name = "Scene";

    std::unordered_map<Mtl*, int> matIndex;

    const TimeValue t = ip->GetTime();

    for (INode* node : nodes) {
        const int meshIdx = ExportMeshFromNode(node, t, model);
        if (meshIdx < 0) continue;

        // Material.
        Mtl* mtl = node->GetMtl();
        int  matIdx = -1;
        if (mtl) {
            auto it = matIndex.find(mtl);
            if (it != matIndex.end()) {
                matIdx = it->second;
            } else {
                matIdx = ExportMaterial(mtl, model);
                matIndex.emplace(mtl, matIdx);
            }
        }
        if (matIdx >= 0 && !model.meshes[meshIdx].primitives.empty()) {
            model.meshes[meshIdx].primitives.front().material = matIdx;
        }

        tinygltf::Node gnode;
        gnode.name = MaxStringToUtf8(node->GetName());
        gnode.mesh = meshIdx;
        // Transform is already baked into vertex positions by
        // ExportMeshFromNode, so leave gnode.matrix as identity.
        model.nodes.push_back(gnode);
        scene.nodes.push_back(static_cast<int>(model.nodes.size() - 1));
    }

    model.scenes.push_back(scene);
    model.defaultScene = 0;

    const std::string path = WideToUtf8(std::wstring(name));
    tinygltf::TinyGLTF writer;
    const bool ok = writer.WriteGltfSceneToFile(&model, path,
                                                /*embedImages=*/true,
                                                /*embedBuffers=*/true,
                                                /*prettyPrint=*/false,
                                                /*writeBinary=*/true);
    if (!ok) {
        if (!suppressPrompts) {
            ::MessageBoxW(ip->GetMAXHWnd(),
                          L"Failed to write GLB file.",
                          L"glTF export", MB_OK | MB_ICONERROR);
        }
        return IMPEXP_FAIL;
    }
    return IMPEXP_SUCCESS;
}

} // namespace gltfmax
