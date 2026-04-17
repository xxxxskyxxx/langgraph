#include "GlbImporter.h"

#include <iparamb2.h>

namespace gltfmax {

class GlbImporterClassDesc : public ClassDesc2 {
public:
    int           IsPublic() override                 { return TRUE; }
    void*         Create(BOOL /*loading*/) override   { return new GlbImporter(); }
    const MCHAR*  ClassName() override                { return _M("glTF Binary Importer"); }
    const MCHAR*  NonLocalizedClassName() override    { return _M("glTF Binary Importer"); }
    SClass_ID     SuperClassID() override             { return SCENE_IMPORT_CLASS_ID; }
    Class_ID      ClassID() override                  { return Class_ID(kGlbImporterClassID_A, kGlbImporterClassID_B); }
    const MCHAR*  Category() override                 { return _M("Scene Import"); }
    const MCHAR*  InternalName() override             { return _M("GlbImporter"); }
    HINSTANCE     HInstance() override;
};

extern HINSTANCE g_hInstance;
HINSTANCE GlbImporterClassDesc::HInstance()           { return g_hInstance; }

ClassDesc2* GetGlbImporterDesc() {
    static GlbImporterClassDesc desc;
    return &desc;
}

} // namespace gltfmax
