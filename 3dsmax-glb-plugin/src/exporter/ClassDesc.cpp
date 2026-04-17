#include "GlbExporter.h"

#include <iparamb2.h>

namespace gltfmax {

class GlbExporterClassDesc : public ClassDesc2 {
public:
    int           IsPublic() override                 { return TRUE; }
    void*         Create(BOOL /*loading*/) override   { return new GlbExporter(); }
    const MCHAR*  ClassName() override                { return _M("glTF Binary Exporter"); }
    const MCHAR*  NonLocalizedClassName() override    { return _M("glTF Binary Exporter"); }
    SClass_ID     SuperClassID() override             { return SCENE_EXPORT_CLASS_ID; }
    Class_ID      ClassID() override                  { return Class_ID(kGlbExporterClassID_A, kGlbExporterClassID_B); }
    const MCHAR*  Category() override                 { return _M("Scene Export"); }
    const MCHAR*  InternalName() override             { return _M("GlbExporter"); }
    HINSTANCE     HInstance() override;
};

extern HINSTANCE g_hInstance;
HINSTANCE GlbExporterClassDesc::HInstance()           { return g_hInstance; }

ClassDesc2* GetGlbExporterDesc() {
    static GlbExporterClassDesc desc;
    return &desc;
}

} // namespace gltfmax
