#include "MeshConverter.h"
#include "GltfUtils.h"

#include <cstring>
#include <vector>

#include <object.h>
#include <modstack.h>

namespace gltfmax {

namespace {

// Accessor/BufferView helpers ------------------------------------------------

int AppendBuffer(tinygltf::Model& model,
                 const void* data,
                 size_t byteLength,
                 int target) {
    if (model.buffers.empty()) model.buffers.emplace_back();
    tinygltf::Buffer& buf = model.buffers.front();

    tinygltf::BufferView view;
    view.buffer     = 0;
    view.byteOffset = buf.data.size();
    view.byteLength = byteLength;
    view.target     = target;

    buf.data.resize(buf.data.size() + byteLength);
    std::memcpy(buf.data.data() + view.byteOffset, data, byteLength);

    model.bufferViews.push_back(view);
    return static_cast<int>(model.bufferViews.size() - 1);
}

int AddAccessor(tinygltf::Model& model,
                int bufferView,
                int componentType,
                int type,
                size_t count,
                const std::vector<double>& minVals,
                const std::vector<double>& maxVals) {
    tinygltf::Accessor acc;
    acc.bufferView    = bufferView;
    acc.byteOffset    = 0;
    acc.componentType = componentType;
    acc.type          = type;
    acc.count         = count;
    acc.minValues     = minVals;
    acc.maxValues     = maxVals;
    model.accessors.push_back(acc);
    return static_cast<int>(model.accessors.size() - 1);
}

// Safely obtain a TriObject from an INode at time t.  If the evaluated
// object is not a triangle mesh, request conversion; the caller is
// responsible for deleting the returned object if `deleteIt` is true.
TriObject* GetTriObjectFromNode(INode* node, TimeValue t, bool& deleteIt) {
    deleteIt = false;
    Object* obj = node->EvalWorldState(t).obj;
    if (!obj) return nullptr;
    if (obj->CanConvertToType(Class_ID(TRIOBJ_CLASS_ID, 0))) {
        TriObject* tri = static_cast<TriObject*>(
            obj->ConvertToType(t, Class_ID(TRIOBJ_CLASS_ID, 0)));
        deleteIt = (tri != obj);
        return tri;
    }
    return nullptr;
}

} // namespace

// ---------------------------------------------------------------------------
// Export
// ---------------------------------------------------------------------------
int ExportMeshFromNode(INode* node,
                       TimeValue t,
                       tinygltf::Model& model) {
    if (!node) return -1;

    bool deleteIt = false;
    TriObject* triObj = GetTriObjectFromNode(node, t, deleteIt);
    if (!triObj) return -1;

    Mesh& mesh = triObj->GetMesh();
    const int numVerts = mesh.getNumVerts();
    const int numFaces = mesh.getNumFaces();
    if (numVerts == 0 || numFaces == 0) {
        if (deleteIt) triObj->DeleteMe();
        return -1;
    }

    const float scale = GetSceneMetersPerUnit();
    const Matrix3 xform = ZUpToYUp();

    // World-space transform baked into vertex positions so that the
    // importer/exporter can keep a flat scene hierarchy.
    const Matrix3 nodeTM = node->GetObjTMAfterWSM(t);

    std::vector<float> positions;
    positions.reserve(numVerts * 3);
    std::vector<double> minP{ FLT_MAX, FLT_MAX, FLT_MAX };
    std::vector<double> maxP{ -FLT_MAX, -FLT_MAX, -FLT_MAX };

    for (int i = 0; i < numVerts; ++i) {
        Point3 v = xform * (nodeTM * mesh.verts[i]);
        v *= scale;
        positions.push_back(v.x);
        positions.push_back(v.y);
        positions.push_back(v.z);
        minP[0] = std::min(minP[0], static_cast<double>(v.x));
        minP[1] = std::min(minP[1], static_cast<double>(v.y));
        minP[2] = std::min(minP[2], static_cast<double>(v.z));
        maxP[0] = std::max(maxP[0], static_cast<double>(v.x));
        maxP[1] = std::max(maxP[1], static_cast<double>(v.y));
        maxP[2] = std::max(maxP[2], static_cast<double>(v.z));
    }

    // Flat (face-corner) normals.  Max stores per-face smoothing; recompute
    // vertex normals via the standard face-averaged path for the MVP.
    mesh.buildNormals();
    std::vector<float> normals(numVerts * 3, 0.0f);
    std::vector<int>   normalCounts(numVerts, 0);
    for (int f = 0; f < numFaces; ++f) {
        const Face& face = mesh.faces[f];
        Point3 n = xform * mesh.getFaceNormal(f);
        n = n.Normalize();
        for (int c = 0; c < 3; ++c) {
            const int vi = face.v[c];
            normals[vi * 3 + 0] += n.x;
            normals[vi * 3 + 1] += n.y;
            normals[vi * 3 + 2] += n.z;
            normalCounts[vi]++;
        }
    }
    for (int i = 0; i < numVerts; ++i) {
        if (normalCounts[i] > 0) {
            Point3 n(normals[i * 3 + 0], normals[i * 3 + 1], normals[i * 3 + 2]);
            n = n.Normalize();
            normals[i * 3 + 0] = n.x;
            normals[i * 3 + 1] = n.y;
            normals[i * 3 + 2] = n.z;
        }
    }

    // UV0 — Max stores them in a separate tvFace array with its own indices.
    // To keep things simple we rebuild a per-vertex UV array by splitting
    // vertices when tvFace indices disagree with face indices; for the MVP
    // we take the first UV seen for each vertex.
    std::vector<float> uv0(numVerts * 2, 0.0f);
    std::vector<char>  uvWritten(numVerts, 0);
    const bool hasUV = mesh.getNumTVerts() > 0 && mesh.tvFace != nullptr;
    if (hasUV) {
        for (int f = 0; f < numFaces; ++f) {
            const TVFace& tvf = mesh.tvFace[f];
            const Face&   vf  = mesh.faces[f];
            for (int c = 0; c < 3; ++c) {
                const int vi = vf.v[c];
                if (uvWritten[vi]) continue;
                const UVVert& uv = mesh.tVerts[tvf.t[c]];
                uv0[vi * 2 + 0] = uv.x;
                uv0[vi * 2 + 1] = 1.0f - uv.y; // Max V is flipped vs glTF
                uvWritten[vi] = 1;
            }
        }
    }

    std::vector<uint32_t> indices;
    indices.reserve(numFaces * 3);
    for (int f = 0; f < numFaces; ++f) {
        const Face& face = mesh.faces[f];
        // Max winding is CCW when viewed from outside; glTF expects the
        // same (right-handed).  Preserve order.
        indices.push_back(face.v[0]);
        indices.push_back(face.v[1]);
        indices.push_back(face.v[2]);
    }

    // Build buffer views + accessors.
    const int bvPos = AppendBuffer(model, positions.data(),
                                   positions.size() * sizeof(float),
                                   TINYGLTF_TARGET_ARRAY_BUFFER);
    const int accPos = AddAccessor(model, bvPos,
                                   TINYGLTF_COMPONENT_TYPE_FLOAT,
                                   TINYGLTF_TYPE_VEC3,
                                   numVerts, minP, maxP);

    const int bvNrm = AppendBuffer(model, normals.data(),
                                   normals.size() * sizeof(float),
                                   TINYGLTF_TARGET_ARRAY_BUFFER);
    const int accNrm = AddAccessor(model, bvNrm,
                                   TINYGLTF_COMPONENT_TYPE_FLOAT,
                                   TINYGLTF_TYPE_VEC3,
                                   numVerts, {}, {});

    int accUv = -1;
    if (hasUV) {
        const int bvUv = AppendBuffer(model, uv0.data(),
                                      uv0.size() * sizeof(float),
                                      TINYGLTF_TARGET_ARRAY_BUFFER);
        accUv = AddAccessor(model, bvUv,
                            TINYGLTF_COMPONENT_TYPE_FLOAT,
                            TINYGLTF_TYPE_VEC2,
                            numVerts, {}, {});
    }

    const int bvIdx = AppendBuffer(model, indices.data(),
                                   indices.size() * sizeof(uint32_t),
                                   TINYGLTF_TARGET_ELEMENT_ARRAY_BUFFER);
    const int accIdx = AddAccessor(model, bvIdx,
                                   TINYGLTF_COMPONENT_TYPE_UNSIGNED_INT,
                                   TINYGLTF_TYPE_SCALAR,
                                   indices.size(), {}, {});

    tinygltf::Primitive prim;
    prim.mode = TINYGLTF_MODE_TRIANGLES;
    prim.indices = accIdx;
    prim.attributes["POSITION"] = accPos;
    prim.attributes["NORMAL"]   = accNrm;
    if (accUv >= 0) prim.attributes["TEXCOORD_0"] = accUv;

    tinygltf::Mesh gm;
    gm.name = MaxStringToUtf8(node->GetName());
    gm.primitives.push_back(prim);
    model.meshes.push_back(gm);

    if (deleteIt) triObj->DeleteMe();
    return static_cast<int>(model.meshes.size() - 1);
}

// ---------------------------------------------------------------------------
// Import
// ---------------------------------------------------------------------------
INode* ImportMeshAsNode(const tinygltf::Model& model,
                        const tinygltf::Mesh& gltfMesh,
                        const std::wstring& nodeName,
                        Interface* ip) {
    if (gltfMesh.primitives.empty() || !ip) return nullptr;

    // The MVP merges all primitives into one TriObject.  Multi-material
    // primitives are a follow-up; here we just use the first one.
    const tinygltf::Primitive& prim = gltfMesh.primitives.front();
    if (prim.mode != TINYGLTF_MODE_TRIANGLES && prim.mode != -1) return nullptr;

    auto posIt = prim.attributes.find("POSITION");
    if (posIt == prim.attributes.end()) return nullptr;

    const tinygltf::Accessor& posAcc = model.accessors[posIt->second];
    const tinygltf::BufferView& posBv = model.bufferViews[posAcc.bufferView];
    const tinygltf::Buffer& posBuf = model.buffers[posBv.buffer];
    const float* positions = reinterpret_cast<const float*>(
        posBuf.data.data() + posBv.byteOffset + posAcc.byteOffset);
    const size_t numVerts = posAcc.count;

    TriObject* tri = CreateNewTriObject();
    if (!tri) return nullptr;
    Mesh& mesh = tri->GetMesh();
    mesh.setNumVerts(static_cast<int>(numVerts));

    const float invScale = 1.0f / GetSceneMetersPerUnit();
    const Matrix3 xform = YUpToZUp();

    for (size_t i = 0; i < numVerts; ++i) {
        Point3 p(positions[i * 3 + 0],
                 positions[i * 3 + 1],
                 positions[i * 3 + 2]);
        p *= invScale;
        mesh.setVert(static_cast<int>(i), xform * p);
    }

    // Indices.  Support UNSIGNED_BYTE / UNSIGNED_SHORT / UNSIGNED_INT.
    std::vector<uint32_t> indices;
    if (prim.indices >= 0) {
        const tinygltf::Accessor& ia = model.accessors[prim.indices];
        const tinygltf::BufferView& iv = model.bufferViews[ia.bufferView];
        const tinygltf::Buffer& ib = model.buffers[iv.buffer];
        const uint8_t* src = ib.data.data() + iv.byteOffset + ia.byteOffset;
        indices.resize(ia.count);
        switch (ia.componentType) {
        case TINYGLTF_COMPONENT_TYPE_UNSIGNED_BYTE:
            for (size_t i = 0; i < ia.count; ++i) indices[i] = src[i];
            break;
        case TINYGLTF_COMPONENT_TYPE_UNSIGNED_SHORT:
            for (size_t i = 0; i < ia.count; ++i)
                indices[i] = reinterpret_cast<const uint16_t*>(src)[i];
            break;
        case TINYGLTF_COMPONENT_TYPE_UNSIGNED_INT:
            for (size_t i = 0; i < ia.count; ++i)
                indices[i] = reinterpret_cast<const uint32_t*>(src)[i];
            break;
        default:
            tri->DeleteMe();
            return nullptr;
        }
    } else {
        indices.resize(numVerts);
        for (size_t i = 0; i < numVerts; ++i)
            indices[i] = static_cast<uint32_t>(i);
    }

    const size_t numFaces = indices.size() / 3;
    mesh.setNumFaces(static_cast<int>(numFaces));
    for (size_t f = 0; f < numFaces; ++f) {
        Face& face = mesh.faces[f];
        face.v[0] = indices[f * 3 + 0];
        face.v[1] = indices[f * 3 + 1];
        face.v[2] = indices[f * 3 + 2];
        face.smGroup = 1;
        face.flags = EDGE_ALL | HAS_TVERTS;
    }

    // UV0
    auto uvIt = prim.attributes.find("TEXCOORD_0");
    if (uvIt != prim.attributes.end()) {
        const tinygltf::Accessor& ua = model.accessors[uvIt->second];
        const tinygltf::BufferView& uv = model.bufferViews[ua.bufferView];
        const tinygltf::Buffer& ub = model.buffers[uv.buffer];
        const float* uvs = reinterpret_cast<const float*>(
            ub.data.data() + uv.byteOffset + ua.byteOffset);

        mesh.setNumTVerts(static_cast<int>(ua.count));
        for (size_t i = 0; i < ua.count; ++i) {
            UVVert v(uvs[i * 2 + 0], 1.0f - uvs[i * 2 + 1], 0.0f);
            mesh.setTVert(static_cast<int>(i), v);
        }
        mesh.setNumTVFaces(static_cast<int>(numFaces));
        for (size_t f = 0; f < numFaces; ++f) {
            TVFace& tvf = mesh.tvFace[f];
            tvf.t[0] = indices[f * 3 + 0];
            tvf.t[1] = indices[f * 3 + 1];
            tvf.t[2] = indices[f * 3 + 2];
        }
    }

    mesh.InvalidateGeomCache();
    mesh.buildNormals();

    INode* node = ip->CreateObjectNode(tri);
    if (!node) {
        tri->DeleteMe();
        return nullptr;
    }
    node->SetName(const_cast<MCHAR*>(nodeName.c_str()));
    return node;
}

} // namespace gltfmax
