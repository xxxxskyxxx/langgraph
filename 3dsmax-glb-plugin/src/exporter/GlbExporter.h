#pragma once

#include <impexp.h>
#include <max.h>

namespace gltfmax {

// Unique Class_IDs for the exporter.  Regenerate with `gencid.exe` when
// forking this plugin.
constexpr ULONG kGlbExporterClassID_A = 0x2b31e4d0U;
constexpr ULONG kGlbExporterClassID_B = 0x79f0a8c3U;

class GlbExporter : public SceneExport {
public:
    GlbExporter() = default;
    ~GlbExporter() override = default;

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

    int      DoExport(const MCHAR* name, ExpInterface* ei, Interface* i,
                      BOOL suppressPrompts, DWORD options) override;
};

ClassDesc2* GetGlbExporterDesc();

} // namespace gltfmax
