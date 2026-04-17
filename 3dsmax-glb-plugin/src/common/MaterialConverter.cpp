#include "MaterialConverter.h"
#include "GltfUtils.h"

#include <stdmat.h>
#include <iparamb2.h>
#include <IMtlRender_Compatibility.h>

namespace gltfmax {

// Physical Material class id (Max 2017+).  Matches PhysicalMaterial.mi in
// the SDK samples; exposed as `Physical Material` in the Material Editor.
static const Class_ID kPhysicalMaterialClassID(0x3d6b1cecU, 0xdeadc001U);

namespace {

// Extract a base-color factor (RGBA) from a glTF material.
void GetBaseColorFactor(const tinygltf::Material& gm, float rgba[4]) {
    const auto& f = gm.pbrMetallicRoughness.baseColorFactor;
    rgba[0] = f.size() > 0 ? static_cast<float>(f[0]) : 1.0f;
    rgba[1] = f.size() > 1 ? static_cast<float>(f[1]) : 1.0f;
    rgba[2] = f.size() > 2 ? static_cast<float>(f[2]) : 1.0f;
    rgba[3] = f.size() > 3 ? static_cast<float>(f[3]) : 1.0f;
}

} // namespace

// ---------------------------------------------------------------------------
// Export
// ---------------------------------------------------------------------------
int ExportMaterial(Mtl* mtl, tinygltf::Model& model) {
    if (!mtl) return -1;

    tinygltf::Material gm;
    gm.name = MaxStringToUtf8(mtl->GetName().data());

    // Default PBR values.
    std::vector<double> baseColor = { 1.0, 1.0, 1.0, 1.0 };
    double metallic  = 0.0;
    double roughness = 0.9;

    if (mtl->ClassID() == kPhysicalMaterialClassID) {
        // Physical Material ParamBlock2 IDs.  The SDK sample at
        // `maxsdk/samples/materials/Physical` declares these as an enum;
        // the numeric values below mirror that header for Max 2024.
        // Keep this table in sync if Autodesk rev's the material.
        constexpr ParamID phm_base_color = 0;
        constexpr ParamID phm_metalness  = 4;
        constexpr ParamID phm_roughness  = 5;

        IParamBlock2* pb = mtl->GetParamBlock(0);
        if (pb) {
            Color base = pb->GetColor(phm_base_color, 0);
            float   m  = pb->GetFloat(phm_metalness,  0);
            float   r  = pb->GetFloat(phm_roughness,  0);
            baseColor = { base.r, base.g, base.b, 1.0 };
            metallic  = m;
            roughness = r;
        }
    } else {
        // Fallback: treat as StdMat2.
        StdMat2* std = static_cast<StdMat2*>(mtl);
        Color diffuse = std->GetDiffuse(0);
        baseColor = { diffuse.r, diffuse.g, diffuse.b, 1.0 };
        float shin = std->GetShininess(0);          // 0..1
        roughness = 1.0 - static_cast<double>(shin);
        metallic  = 0.0;
    }

    gm.pbrMetallicRoughness.baseColorFactor = baseColor;
    gm.pbrMetallicRoughness.metallicFactor  = metallic;
    gm.pbrMetallicRoughness.roughnessFactor = roughness;
    gm.doubleSided = false;

    model.materials.push_back(gm);
    return static_cast<int>(model.materials.size() - 1);
}

// ---------------------------------------------------------------------------
// Import
// ---------------------------------------------------------------------------
Mtl* ImportMaterial(const tinygltf::Model& /*model*/,
                    const tinygltf::Material& gm,
                    Interface* /*ip*/) {
    // Try to build a Physical Material first.  If the class is not
    // installed (very unlikely on Max 2024), fall back to StdMat2.
    Mtl* mtl = static_cast<Mtl*>(
        CreateInstance(MATERIAL_CLASS_ID, kPhysicalMaterialClassID));

    float rgba[4];
    GetBaseColorFactor(gm, rgba);

    if (mtl && mtl->ClassID() == kPhysicalMaterialClassID) {
        constexpr ParamID phm_base_color = 0;
        constexpr ParamID phm_metalness  = 4;
        constexpr ParamID phm_roughness  = 5;

        IParamBlock2* pb = mtl->GetParamBlock(0);
        if (pb) {
            pb->SetValue(phm_base_color, 0, Color(rgba[0], rgba[1], rgba[2]));
            pb->SetValue(phm_metalness,  0,
                static_cast<float>(gm.pbrMetallicRoughness.metallicFactor));
            pb->SetValue(phm_roughness,  0,
                static_cast<float>(gm.pbrMetallicRoughness.roughnessFactor));
        }
    } else {
        StdMat2* std = NewDefaultStdMat();
        std->SetDiffuse(Color(rgba[0], rgba[1], rgba[2]), 0);
        std->SetShininess(
            1.0f - static_cast<float>(gm.pbrMetallicRoughness.roughnessFactor), 0);
        mtl = std;
    }

    if (mtl) {
        MSTR name = MSTR::FromUTF8(gm.name.c_str());
        mtl->SetName(name);
    }
    return mtl;
}

} // namespace gltfmax
