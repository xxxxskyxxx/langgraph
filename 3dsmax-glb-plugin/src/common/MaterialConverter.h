#pragma once

#include <tiny_gltf.h>

#include <max.h>
#include <Materials/Mtl.h>

namespace gltfmax {

// Export: serialize `mtl` as a glTF material (metallic-roughness).
// Returns the index into model.materials, or -1 if no material can be
// produced (null pointer, unsupported class, etc).
int ExportMaterial(Mtl* mtl, tinygltf::Model& model);

// Import: build a Max material from a glTF material.
// Uses the *Physical Material* class when available (Max 2017+), falling
// back to the legacy Standard Material otherwise.
Mtl* ImportMaterial(const tinygltf::Model& model,
                    const tinygltf::Material& gm,
                    Interface* ip);

} // namespace gltfmax
