#pragma once

#include <tiny_gltf.h>

#include <max.h>
#include <inode.h>
#include <mesh.h>
#include <triobj.h>

namespace gltfmax {

// -----------------------------------------------------------------------------
// Export: 3ds Max INode (TriObject) → glTF primitive buffers.
// Returns the index of the created tinygltf::Mesh, or -1 on failure.
//
// Positions are converted from Max internal units to meters and from Z-up
// to Y-up.  Normals and UV0 are emitted when present.  A single primitive
// per mesh is produced; material assignment is handled by the caller.
// -----------------------------------------------------------------------------
int ExportMeshFromNode(INode* node,
                       TimeValue t,
                       tinygltf::Model& model);

// -----------------------------------------------------------------------------
// Import: glTF primitive → a new TriObject attached to an INode created
// under the scene root.  Returns the created node (owned by Max).
// -----------------------------------------------------------------------------
INode* ImportMeshAsNode(const tinygltf::Model& model,
                        const tinygltf::Mesh& gltfMesh,
                        const std::wstring& nodeName,
                        Interface* ip);

} // namespace gltfmax
