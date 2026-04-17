bl_info = {
    "name": "Normalize Spline",
    "author": "Converted from 3ds Max script",
    "version": (1, 0, 0),
    "blender": (3, 0, 0),
    "location": "View3D > Sidebar (N) > Normalize Spline",
    "description": "Resample curves into uniform-length segments",
    "category": "Object",
}

import json
import math

import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    PointerProperty,
)
from bpy.types import Operator, Panel, PropertyGroup
from mathutils import Vector
from mathutils.geometry import interpolate_bezier


REF_KEY = "normspl_reference"


def is_curve(obj):
    return obj is not None and obj.type == 'CURVE'


def _polyline_from_raw(raw):
    if not raw:
        return []
    out = [(Vector(raw[0]), 0.0)]
    total = 0.0
    prev = raw[0]
    for p in raw[1:]:
        total += (Vector(p) - Vector(prev)).length
        out.append((Vector(p), total))
        prev = p
    return out


def sample_spline_polyline(spline, samples_per_segment=64):
    """Return [(Vector, cumulative_length), ...] approximating the spline."""
    raw = []
    if spline.type == 'BEZIER':
        bez = spline.bezier_points
        n = len(bez)
        if n == 0:
            return []
        if n == 1:
            return [(bez[0].co.copy(), 0.0)]
        pairs = [(i, i + 1) for i in range(n - 1)]
        if spline.use_cyclic_u:
            pairs.append((n - 1, 0))
        first = True
        for i, j in pairs:
            k1 = bez[i].co
            h1 = bez[i].handle_right
            h2 = bez[j].handle_left
            k2 = bez[j].co
            seg = interpolate_bezier(k1, h1, h2, k2, samples_per_segment)
            if first:
                raw.extend(seg)
                first = False
            else:
                raw.extend(seg[1:])
    else:
        pts = [Vector(p.co[:3]) for p in spline.points]
        if not pts:
            return []
        if spline.use_cyclic_u and len(pts) > 1:
            pts.append(pts[0])
        raw = pts

    return _polyline_from_raw(raw)


def polyline_from_data(spline_data, samples_per_segment=64):
    """Build a polyline approximation directly from serialized spline data."""
    raw = []
    pts = spline_data["points"]
    if not pts:
        return []
    if spline_data["type"] == 'BEZIER':
        n = len(pts)
        if n == 1:
            return [(Vector(pts[0]["co"][:3]), 0.0)]
        pairs = [(i, i + 1) for i in range(n - 1)]
        if spline_data["use_cyclic_u"]:
            pairs.append((n - 1, 0))
        first = True
        for i, j in pairs:
            k1 = Vector(pts[i]["co"][:3])
            h1 = Vector(pts[i]["handle_right"][:3])
            h2 = Vector(pts[j]["handle_left"][:3])
            k2 = Vector(pts[j]["co"][:3])
            seg = interpolate_bezier(k1, h1, h2, k2, samples_per_segment)
            if first:
                raw.extend(seg)
                first = False
            else:
                raw.extend(seg[1:])
    else:
        coords = [Vector(p["co"][:3]) for p in pts]
        if spline_data["use_cyclic_u"] and len(coords) > 1:
            coords.append(coords[0])
        raw = coords
    return _polyline_from_raw(raw)


def point_at_length(polyline, target):
    if not polyline:
        return Vector((0, 0, 0))
    if target <= 0:
        return polyline[0][0].copy()
    total = polyline[-1][1]
    if target >= total:
        return polyline[-1][0].copy()
    lo, hi = 0, len(polyline) - 1
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if polyline[mid][1] <= target:
            lo = mid
        else:
            hi = mid
    a_pt, a_len = polyline[lo]
    b_pt, b_len = polyline[hi]
    span = b_len - a_len
    if span <= 0:
        return b_pt.copy()
    t = (target - a_len) / span
    return a_pt.lerp(b_pt, t)


def serialize_curve(curve):
    data = {"dimensions": curve.dimensions, "splines": []}
    for sp in curve.splines:
        s = {
            "type": sp.type,
            "use_cyclic_u": sp.use_cyclic_u,
            "resolution_u": sp.resolution_u,
            "order_u": sp.order_u,
        }
        if sp.type == 'BEZIER':
            s["points"] = [
                {
                    "co": list(p.co),
                    "handle_left": list(p.handle_left),
                    "handle_right": list(p.handle_right),
                    "handle_left_type": p.handle_left_type,
                    "handle_right_type": p.handle_right_type,
                    "tilt": p.tilt,
                    "radius": p.radius,
                }
                for p in sp.bezier_points
            ]
        else:
            s["points"] = [
                {
                    "co": list(p.co),
                    "tilt": p.tilt,
                    "radius": p.radius,
                    "weight_softbody": p.weight_softbody,
                }
                for p in sp.points
            ]
        data["splines"].append(s)
    return json.dumps(data)


def restore_curve(curve, data_str):
    data = json.loads(data_str)
    curve.splines.clear()
    curve.dimensions = data.get("dimensions", '3D')
    for s in data["splines"]:
        sp = curve.splines.new(s["type"])
        sp.use_cyclic_u = s["use_cyclic_u"]
        sp.resolution_u = s["resolution_u"]
        sp.order_u = s["order_u"]
        pts = s["points"]
        if s["type"] == 'BEZIER':
            if len(pts) > 1:
                sp.bezier_points.add(len(pts) - 1)
            for i, p in enumerate(pts):
                bp = sp.bezier_points[i]
                bp.handle_left_type = 'FREE'
                bp.handle_right_type = 'FREE'
                bp.co = p["co"]
                bp.handle_left = p["handle_left"]
                bp.handle_right = p["handle_right"]
                bp.handle_left_type = p["handle_left_type"]
                bp.handle_right_type = p["handle_right_type"]
                bp.tilt = p["tilt"]
                bp.radius = p["radius"]
        else:
            if len(pts) > 1:
                sp.points.add(len(pts) - 1)
            for i, p in enumerate(pts):
                pt = sp.points[i]
                pt.co = p["co"]
                pt.tilt = p["tilt"]
                pt.radius = p["radius"]
                pt.weight_softbody = p["weight_softbody"]


def ensure_reference(obj):
    if REF_KEY not in obj:
        obj[REF_KEY] = serialize_curve(obj.data)
    return obj[REF_KEY]


def optimize_vertices(coords, threshold_deg, keep_mode, is_closed):
    n = len(coords)
    if n < 3:
        return coords
    threshold = math.radians(threshold_deg)
    keep = [True] * n
    last = n if is_closed else n - 1
    start = 0 if is_closed else 1
    for i in range(start, last):
        a = coords[(i - 1) % n]
        b = coords[i]
        c = coords[(i + 1) % n]
        v1 = (a - b)
        v2 = (c - b)
        if v1.length == 0 or v2.length == 0:
            continue
        v1.normalize()
        v2.normalize()
        dot = max(-1.0, min(1.0, v1.dot(v2)))
        angle = math.acos(dot)
        if keep_mode == 'KEEP_GREATER':
            if angle < threshold:
                keep[i] = False
        else:
            if angle > threshold:
                keep[i] = False
    return [c for c, k in zip(coords, keep) if k]


def apply_normalize(obj, props):
    ref_str = ensure_reference(obj)
    target_curve = obj.data
    ref_data = json.loads(ref_str)

    polylines = [
        (sp["use_cyclic_u"], polyline_from_data(sp))
        for sp in ref_data["splines"]
    ]

    total_length = sum(pl[-1][1] for _, pl in polylines if pl)

    target_curve.splines.clear()
    target_curve.dimensions = ref_data.get("dimensions", target_curve.dimensions)

    n_total = max(2, props.num_segments)

    for ref_cyclic, polyline in polylines:
        if not polyline or polyline[-1][1] <= 0:
            continue
        seg_length = polyline[-1][1]

        if props.use_relative and total_length > 0:
            num_seg = max(1, int(round((seg_length / total_length) * n_total)))
        else:
            num_seg = n_total

        is_closed = ref_cyclic or props.close_spline
        sample_count = num_seg if is_closed else num_seg + 1

        coords = [
            point_at_length(polyline, (i / num_seg) * seg_length)
            for i in range(sample_count)
        ]

        if props.use_threshold:
            coords = optimize_vertices(
                coords, props.angle_threshold, props.keep_mode, is_closed
            )

        if len(coords) < 2:
            continue

        new_sp = target_curve.splines.new('POLY')
        new_sp.points.add(len(coords) - 1)
        for i, c in enumerate(coords):
            new_sp.points[i].co = (c.x, c.y, c.z, 1.0)
        new_sp.use_cyclic_u = is_closed

    target_curve.show_handles = props.show_vertex_ticks
    target_curve.show_normal_face = props.show_vertex_ticks
    obj.show_wire = props.show_vertex_ticks
    obj.show_all_edges = props.show_vertex_ticks


class NORMSPL_PG_props(PropertyGroup):
    def _update(self, context):
        obj = context.active_object
        if is_curve(obj):
            apply_normalize(obj, self)

    num_segments: IntProperty(
        name="Number of Seg",
        default=10,
        min=2,
        max=1000,
        update=_update,
    )
    show_vertex_ticks: BoolProperty(
        name="Show Vertex Ticks",
        default=True,
        update=_update,
    )
    use_relative: BoolProperty(
        name="Relat. to total spl. length",
        default=False,
        update=_update,
    )
    close_spline: BoolProperty(
        name="Close spline",
        default=False,
        update=_update,
    )
    use_threshold: BoolProperty(
        name="Use by thresh. in degrees",
        default=False,
        update=_update,
    )
    angle_threshold: FloatProperty(
        name="Angle Threshold",
        default=180.0,
        min=0.0,
        max=180.0,
        subtype='ANGLE' if False else 'NONE',
        update=_update,
    )
    keep_mode: EnumProperty(
        name="Keep",
        items=[
            ('KEEP_GREATER', "Keep >", "Keep vertices with angle greater than threshold"),
            ('KEEP_LESS', "Keep <", "Keep vertices with angle less than threshold"),
        ],
        default='KEEP_LESS',
        update=_update,
    )


class NORMSPL_OT_bake(Operator):
    bl_idname = "normspl.bake"
    bl_label = "Bake spl. state"
    bl_description = "Store the current curve state as the reference"

    @classmethod
    def poll(cls, context):
        return is_curve(context.active_object)

    def execute(self, context):
        obj = context.active_object
        obj[REF_KEY] = serialize_curve(obj.data)
        self.report({'INFO'}, "Curve state baked")
        return {'FINISHED'}


class NORMSPL_OT_reset(Operator):
    bl_idname = "normspl.reset"
    bl_label = "Reset spl. state"
    bl_description = "Restore the curve from the saved reference"

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return is_curve(obj) and REF_KEY in obj

    def execute(self, context):
        obj = context.active_object
        restore_curve(obj.data, obj[REF_KEY])
        self.report({'INFO'}, "Curve state restored")
        return {'FINISHED'}


class NORMSPL_OT_apply(Operator):
    bl_idname = "normspl.apply"
    bl_label = "Apply Normalize"
    bl_description = (
        "Commit the current preview as the final shape "
        "(bakes the normalized result as the new baseline)"
    )

    @classmethod
    def poll(cls, context):
        return is_curve(context.active_object)

    def execute(self, context):
        obj = context.active_object
        apply_normalize(obj, context.scene.normspl_props)
        obj[REF_KEY] = serialize_curve(obj.data)
        self.report({'INFO'}, "Normalize applied")
        return {'FINISHED'}


class NORMSPL_PT_panel(Panel):
    bl_label = "Normalize Spline"
    bl_idname = "NORMSPL_PT_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Normalize Spl"

    @classmethod
    def poll(cls, context):
        return is_curve(context.active_object)

    def draw(self, context):
        layout = self.layout
        props = context.scene.normspl_props

        box = layout.box()
        box.label(text="Main Parameters")
        box.prop(props, "num_segments")
        box.prop(props, "show_vertex_ticks")
        box.prop(props, "use_relative")
        box.prop(props, "close_spline")

        box = layout.box()
        box.label(text="Optimization")
        box.prop(props, "use_threshold")
        col = box.column()
        col.enabled = props.use_threshold
        col.prop(props, "keep_mode", expand=True)
        col.prop(props, "angle_threshold")

        layout.operator("normspl.apply", icon='FILE_REFRESH')
        layout.operator("normspl.reset", icon='LOOP_BACK')
        layout.operator("normspl.bake", icon='REC')


classes = (
    NORMSPL_PG_props,
    NORMSPL_OT_bake,
    NORMSPL_OT_reset,
    NORMSPL_OT_apply,
    NORMSPL_PT_panel,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.normspl_props = PointerProperty(type=NORMSPL_PG_props)


def unregister():
    del bpy.types.Scene.normspl_props
    for c in reversed(classes):
        bpy.utils.unregister_class(c)


if __name__ == "__main__":
    register()
