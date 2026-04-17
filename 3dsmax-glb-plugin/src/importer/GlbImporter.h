#pragma once

#include <impexp.h>
#include <max.h>

namespace gltfmax {

// Unique Class_IDs for the importer.  Regenerate these with `gencid.exe`
// when forking this plugin.
constexpr ULONG kGlbImporterClassID_A = 0x6c0b2f11U;
constexpr ULONG kGlbImporterClassID_B = 0x4a8d1e22U;

class GlbImporter : public SceneImport {
public:
    GlbImporter() = default;
    ~GlbImporter() override = default;

    int      ExtCount() override;
    const MCHAR* Ext(int n) override;
    const MCHAR* LongDesc() override;
    const MCHAR* ShortDesc() override;
    const MCHAR* AuthorName() override;
    const MCHAR* CopyrightMessage() override;
    const MCHAR* OtherMessage1() override;
    const MCHAR* OtherMessage2() override;
    unsigned int Version() override;
    void     ShowAbout(HWND hWnd) override;

    int      DoImport(const MCHAR* name, ImpInterface* ii,
                      Interface* i, BOOL suppressPrompts) override;
};

ClassDesc2* GetGlbImporterDesc();

} // namespace gltfmax
