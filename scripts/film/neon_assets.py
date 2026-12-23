"""Procedural miniature stop-motion assets for the Zagros Peshmerga squirrels film.

Built for Blender 5.3 using plain bpy, bmesh, and mathutils.
Importing this module performs no scene mutations.
All builders are deterministic, parent children to their returned root object,
and prefix every created datablock name with the given `name`.
"""

import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


# ---------------------------------------------------------------------------
# Core helpers (scene-safe, Blender 5.3 compatible)
# ---------------------------------------------------------------------------

def _get_collection(col=None):
    if col is not None:
        return col
    return bpy.context.scene.collection


def _new_material(mat_name):
    mat = bpy.data.materials.new(name=mat_name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (250, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf, out


def _set_input(node, name, value):
    sock = node.inputs.get(name)
    if sock is not None:
        sock.default_value = value


def _make_root(name, col=None):
    col = _get_collection(col)
    root = bpy.data.objects.new(name, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.12
    col.objects.link(root)
    return root


def _bevel_sharp_edges(bm, width, segments=2, angle_deg=26.0):
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    thresh = math.radians(angle_deg)
    sharp = []
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            if ang >= thresh:
                sharp.append(e)
    if sharp and width > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=sharp,
            offset=width,
            offset_type="OFFSET",
            segments=segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )


def _finalize_mesh_obj(
    name,
    bm,
    parent=None,
    mat=None,
    smooth=True,
    location=(0.0, 0.0, 0.0),
    rotation=(0.0, 0.0, 0.0),
    col=None,
    recalc_normals=True,
):
    col = _get_collection(col)
    if recalc_normals and len(bm.faces) > 0:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm.to_mesh(mesh)
    bm.free()

    if smooth and len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    if mat is not None:
        obj.data.materials.append(mat)
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def _add_box(bm, center, size, rot=None):
    """Add an axis-aligned box (optionally rotated) to bmesh and return its verts."""
    mat = Matrix.Translation(Vector(center))
    if rot is not None:
        mat = mat @ Euler(rot, "XYZ").to_matrix().to_4x4()
    scale_m = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat @ scale_m)
    return ret["verts"]


def _add_cylinder(bm, p0, p1, r0, r1=None, segments=16, cap_ends=True):
    """Add a cylinder or cone frustum from p0 to p1."""
    if r1 is None:
        r1 = r0
    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = v1 - v0
    length = axis.length
    if length < 1e-6:
        return []
    mid = (v0 + v1) * 0.5
    quat = Vector((0.0, 0.0, 1.0)).rotation_difference(axis.normalized())
    mat = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(
        bm,
        cap_ends=cap_ends,
        cap_tris=False,
        segments=segments,
        radius1=r0,
        radius2=r1,
        depth=length,
        matrix=mat,
    )
    return ret["verts"]


def _add_loft(bm, rings, closed_caps=True):
    """Loft a sequence of equal-length 3D vertex rings into a closed tube/solid."""
    n_rings = len(rings)
    if n_rings < 2:
        return []
    n_pts = len(rings[0])
    bm_rings = []
    for ring in rings:
        bm_rings.append([bm.verts.new(Vector(p)) for p in ring])

    for i in range(n_rings - 1):
        r0 = bm_rings[i]
        r1 = bm_rings[i + 1]
        for j in range(n_pts):
            jn = (j + 1) % n_pts
            try:
                bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            except ValueError:
                pass

    if closed_caps:
        try:
            bm.faces.new(list(reversed(bm_rings[0])))
        except ValueError:
            pass
        try:
            bm.faces.new(bm_rings[-1])
        except ValueError:
            pass
    return [v for r in bm_rings for v in r]


# ---------------------------------------------------------------------------
# Handmade miniature sculpting helpers (pure Python deterministic 3D noise)
# ---------------------------------------------------------------------------

def _hash3(ix, iy, iz, seed):
    n = (ix * 374761393 + iy * 668265263 + iz * 2147483647 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = n ^ (n >> 16)
    return (n & 0xFFFFFF) / 16777216.0


def _vnoise3(x, y, z, seed=1):
    ix = math.floor(x)
    iy = math.floor(y)
    iz = math.floor(z)
    fx = x - ix
    fy = y - iy
    fz = z - iz
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    uz = fz * fz * (3.0 - 2.0 * fz)
    c000 = _hash3(ix, iy, iz, seed)
    c100 = _hash3(ix + 1, iy, iz, seed)
    c010 = _hash3(ix, iy + 1, iz, seed)
    c110 = _hash3(ix + 1, iy + 1, iz, seed)
    c001 = _hash3(ix, iy, iz + 1, seed)
    c101 = _hash3(ix + 1, iy, iz + 1, seed)
    c011 = _hash3(ix, iy + 1, iz + 1, seed)
    c111 = _hash3(ix + 1, iy + 1, iz + 1, seed)
    c00 = c000 * (1.0 - ux) + c100 * ux
    c10 = c010 * (1.0 - ux) + c110 * ux
    c01 = c001 * (1.0 - ux) + c101 * ux
    c11 = c011 * (1.0 - ux) + c111 * ux
    c0 = c00 * (1.0 - uy) + c10 * uy
    c1 = c01 * (1.0 - uy) + c11 * uy
    return c0 * (1.0 - uz) + c1 * uz


def _fbm3(x, y, z, seed=1, octaves=3):
    val = 0.0
    amp = 0.5
    freq = 1.0
    norm = 0.0
    for i in range(octaves):
        val += amp * (_vnoise3(x * freq, y * freq, z * freq, seed + i * 37) * 2.0 - 1.0)
        norm += amp
        amp *= 0.5
        freq *= 2.09
    return val / norm


def _add_segmented_cylinder(bm, p0, p1, r0, r1=None, segments=16, rings_along=8, cap_ends=True):
    """Loft a cylinder/frustum with intermediate lengthwise rings so hand-wobble reads cleanly."""
    if r1 is None:
        r1 = r0
    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = v1 - v0
    if axis.length < 1e-6:
        return []
    z_dir = axis.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_dir.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    x_dir = ref.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()
    rings = []
    for i in range(rings_along + 1):
        t = i / rings_along
        c = v0.lerp(v1, t)
        r = r0 + (r1 - r0) * t
        ring = []
        for k in range(segments):
            ang = math.tau * k / segments
            ring.append(c + (x_dir * math.cos(ang) + y_dir * math.sin(ang)) * r)
        rings.append(ring)
    return _add_loft(bm, rings, closed_caps=cap_ends)


def _subdivide_long_edges(bm, max_len=0.045, max_passes=2):
    """Subdivide long edges so hand-carved wobble and Pointiness dry-brushing are organic."""
    for _ in range(max_passes):
        bm.edges.ensure_lookup_table()
        long_edges = [e for e in bm.edges if e.calc_length() > max_len]
        if not long_edges:
            break
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1, use_grid_fill=True)


def _hand_sculpt_bmesh(
    bm,
    amp=0.0042,
    freq=14.0,
    seed=1,
    carve_facets=0.0,
    nicks=0,
    nick_depth=0.0045,
    nick_radius=0.016,
    clamp_x=None,
    normal_bias=0.65,
):
    """Apply subtle low-frequency handmade wobble, optional carved knife facets & tiny nicks."""
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    rng = random.Random(seed + 911)

    # Pre-generate tiny carved nicks near existing vertices if requested
    nick_list = []
    if nicks > 0 and len(bm.verts) > 0:
        cand = list(bm.verts)
        for _ in range(nicks):
            v_pick = rng.choice(cand)
            n_dir = v_pick.normal.copy()
            if n_dir.length < 1e-4:
                n_dir = Vector((0.0, 1.0, 0.0))
            nick_list.append((
                v_pick.co.copy(),
                n_dir.normalized(),
                nick_radius * rng.uniform(0.65, 1.35),
                nick_depth * rng.uniform(0.65, 1.35),
            ))

    for v in bm.verts:
        p = v.co.copy()
        nrm = v.normal.copy()
        if nrm.length < 1e-5:
            nrm = Vector((0.0, 0.0, 1.0))
        else:
            nrm.normalize()

        # Low-frequency handmade wobble (3D vector + normal displacement)
        nx = _fbm3(p.x * freq, p.y * freq, p.z * freq, seed=seed, octaves=3)
        ny = _fbm3(p.x * freq + 13.7, p.y * freq, p.z * freq, seed=seed + 19, octaves=3)
        nz = _fbm3(p.x * freq, p.y * freq + 29.3, p.z * freq, seed=seed + 41, octaves=3)
        n_scalar = _fbm3(p.x * freq * 1.15, p.y * freq * 1.15, p.z * freq * 1.15, seed=seed + 73, octaves=3)

        vec_off = Vector((nx, ny, nz)) * (amp * (1.0 - normal_bias))
        nrm_off = nrm * (n_scalar * amp * normal_bias)
        disp = vec_off + nrm_off

        # Hand-whittled knife facets: stepped/planar micro-chisel waves along wood
        if carve_facets > 0.0:
            c_val = _vnoise3(p.x * 16.0, p.y * 28.0, p.z * 28.0, seed=seed + 131)
            # Quantize slightly so neighboring verts form subtle flat knife strokes
            stepped = (round(c_val * 5.0) / 5.0 - 0.5) * 2.0
            disp += nrm * (stepped * carve_facets)

        # Tiny localized knife nicks/dings
        for nc, nd, nr, ndep in nick_list:
            d = (p - nc).length
            if d < nr:
                t = 1.0 - (d / nr)
                # Sharp V-groove / gouge indentation
                disp -= nd * (ndep * (t * t))

        new_co = p + disp
        if clamp_x is not None:
            new_co.x = max(clamp_x[0], min(clamp_x[1], new_co.x))
        v.co = new_co


def _add_paint_blob(bm, center, radii=(0.006, 0.0035, 0.005), seed=1):
    """Add a tiny irregular hand-painted/glued paint blob or clay bead."""
    rng = random.Random(seed)
    ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    c = Vector(center)
    rx, ry, rz = radii
    rot = Euler((rng.uniform(0, 3.14), rng.uniform(0, 3.14), rng.uniform(0, 3.14)), "XYZ").to_matrix()
    for v in ret["verts"]:
        p = v.co.copy()
        wob = 1.0 + 0.30 * _fbm3(p.x * 2.6, p.y * 2.6, p.z * 2.6, seed=seed, octaves=2)
        p = Vector((p.x * rx * wob, p.y * ry * wob, p.z * rz * wob))
        v.co = c + (rot @ p)
    return ret["verts"]


def _apply_dents(bm, dents):
    """Apply localized physical dents: list of (center, inward_dir, radius, depth)."""
    bm.verts.ensure_lookup_table()
    for center, inward, radius, depth in dents:
        c = Vector(center)
        d_dir = Vector(inward).normalized()
        for v in bm.verts:
            dist = (v.co - c).length
            if dist < radius:
                t = 1.0 - dist / radius
                w = t * t * (3.0 - 2.0 * t)
                v.co += d_dir * (depth * w)


# ---------------------------------------------------------------------------
# Procedural handmade miniature materials
# ---------------------------------------------------------------------------

def _mat_worn_steel(prefix, seed=1):
    """Hand-painted pewter/gunmetal over carved wood/clay, silver dry-brushed on edges, brown wash in crevices."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_steel")
    mat["aged"] = 1
    rng = random.Random(seed)
    off = rng.uniform(0.0, 50.0)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # Fine directional paintbrush bristles stretched lengthwise along the prop (X)
    map_brush = nt.nodes.new("ShaderNodeMapping")
    map_brush.inputs["Scale"].default_value = (5.5, 92.0, 92.0)
    map_brush.inputs["Location"].default_value = (off, off * 0.7, off * 0.3)
    nt.links.new(tc.outputs["Object"], map_brush.inputs["Vector"])

    n_brush = nt.nodes.new("ShaderNodeTexNoise")
    n_brush.inputs["Scale"].default_value = 3.8
    n_brush.inputs["Detail"].default_value = 10.0
    n_brush.inputs["Roughness"].default_value = 0.74
    n_brush.inputs["Distortion"].default_value = 0.18
    nt.links.new(map_brush.outputs["Vector"], n_brush.inputs["Vector"])

    # Secondary dabbed/mottled acrylic hobby-paint texture (breaks up horizontal stripes so metal never reads as wood!)
    n_mottle = nt.nodes.new("ShaderNodeTexNoise")
    n_mottle.inputs["Scale"].default_value = 24.0
    n_mottle.inputs["Detail"].default_value = 9.0
    n_mottle.inputs["Roughness"].default_value = 0.75
    nt.links.new(tc.outputs["Object"], n_mottle.inputs["Vector"])

    # Underlying clay / carved wood hand-textured lumpiness + thick paint stipple
    n_clay = nt.nodes.new("ShaderNodeTexNoise")
    n_clay.inputs["Scale"].default_value = 16.0
    n_clay.inputs["Detail"].default_value = 6.0
    n_clay.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], n_clay.inputs["Vector"])

    n_stipple = nt.nodes.new("ShaderNodeTexNoise")
    n_stipple.inputs["Scale"].default_value = 145.0 + off * 0.2
    n_stipple.inputs["Detail"].default_value = 9.0
    n_stipple.inputs["Roughness"].default_value = 0.80
    nt.links.new(tc.outputs["Object"], n_stipple.inputs["Vector"])

    # Ambient Occlusion for warm brown wash & dust pooling in crevices
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.10

    # Combine fine brush strokes + dabbed acrylic mottle (mottle dominant so metal feels painted, not wood-grained)
    paint_pat = nt.nodes.new("ShaderNodeMix")
    paint_pat.data_type = "FLOAT"
    paint_pat.inputs["Factor"].default_value = 0.62
    nt.links.new(n_brush.outputs["Fac"], paint_pat.inputs["A"])
    nt.links.new(n_mottle.outputs["Fac"], paint_pat.inputs["B"])

    # True dull dark gunmetal/pewter acrylic base (matches dark barrel/flintlock body in ref/musket_style.png)
    base_ramp = nt.nodes.new("ShaderNodeValToRGB")
    base_ramp.color_ramp.elements[0].position = 0.22
    base_ramp.color_ramp.elements[0].color = (0.018, 0.019, 0.021, 1.0)  # deep dull pewter charcoal
    e_mid = base_ramp.color_ramp.elements.new(0.56)
    e_mid.color = (0.040, 0.042, 0.045, 1.0)  # matte dark gunmetal grey
    base_ramp.color_ramp.elements[2].position = 0.88
    base_ramp.color_ramp.elements[2].color = (0.072, 0.074, 0.078, 1.0)  # lighter brushed gunmetal streak
    nt.links.new(paint_pat.outputs["Result"], base_ramp.inputs["Fac"])

    # Silver DRY-BRUSHING strictly on raised edges, ribs, rivets, and narrow top barrel crown
    pt_ramp = nt.nodes.new("ShaderNodeValToRGB")
    pt_ramp.color_ramp.elements[0].position = 0.515
    pt_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    pt_ramp.color_ramp.elements[1].position = 0.558
    pt_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(geom.outputs["Pointiness"], pt_ramp.inputs["Fac"])

    # Subtle streaky dry-brush catch on top ridge crowns (barrel top, dust cover ridge, front sight top)
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
    top_map = nt.nodes.new("ShaderNodeMapRange")
    top_map.inputs["From Min"].default_value = 0.78
    top_map.inputs["From Max"].default_value = 0.98
    top_map.inputs["To Min"].default_value = 0.0
    top_map.inputs["To Max"].default_value = 0.34
    nt.links.new(sep_n.outputs["Z"], top_map.inputs["Value"])

    # Combine edge pointiness + narrow top crown catch
    ridge_add = nt.nodes.new("ShaderNodeMath")
    ridge_add.operation = "MAXIMUM"
    ridge_add.use_clamp = True
    nt.links.new(pt_ramp.outputs["Color"], ridge_add.inputs[0])
    nt.links.new(top_map.outputs["Result"], ridge_add.inputs[1])

    # Break dry-brushing up with fine bristle + mottle noise so paint skips organically across edges
    bristle_mask = nt.nodes.new("ShaderNodeMapRange")
    bristle_mask.inputs["From Min"].default_value = 0.36
    bristle_mask.inputs["From Max"].default_value = 0.72
    bristle_mask.inputs["To Min"].default_value = 0.14
    bristle_mask.inputs["To Max"].default_value = 1.0
    nt.links.new(paint_pat.outputs["Result"], bristle_mask.inputs["Value"])

    dry_fac = nt.nodes.new("ShaderNodeMath")
    dry_fac.operation = "MULTIPLY"
    dry_fac.use_clamp = True
    nt.links.new(ridge_add.outputs["Value"], dry_fac.inputs[0])
    nt.links.new(bristle_mask.outputs["Result"], dry_fac.inputs[1])

    # Chalky hand-painted silver-pewter dry-brush pigment (slightly brighter glint on sharpest ribs/edges)
    silver_ramp = nt.nodes.new("ShaderNodeValToRGB")
    silver_ramp.color_ramp.elements[0].position = 0.25
    silver_ramp.color_ramp.elements[0].color = (0.24, 0.25, 0.26, 1.0)
    silver_ramp.color_ramp.elements[1].position = 0.80
    silver_ramp.color_ramp.elements[1].color = (0.52, 0.53, 0.55, 1.0)
    nt.links.new(n_mottle.outputs["Fac"], silver_ramp.inputs["Fac"])

    mix_dry = nt.nodes.new("ShaderNodeMix")
    mix_dry.data_type = "RGBA"
    nt.links.new(dry_fac.outputs["Value"], mix_dry.inputs["Factor"])
    nt.links.new(base_ramp.outputs["Color"], mix_dry.inputs["A"])
    nt.links.new(silver_ramp.outputs["Color"], mix_dry.inputs["B"])

    # Warm brown acrylic wash & earthy dust pooled in crevices (low AO + concave pointiness)
    crevice_ao = nt.nodes.new("ShaderNodeMapRange")
    crevice_ao.inputs["From Min"].default_value = 0.26
    crevice_ao.inputs["From Max"].default_value = 0.92
    crevice_ao.inputs["To Min"].default_value = 0.92
    crevice_ao.inputs["To Max"].default_value = 0.0
    nt.links.new(ao.outputs["AO"], crevice_ao.inputs["Value"])

    crevice_pt = nt.nodes.new("ShaderNodeMapRange")
    crevice_pt.inputs["From Min"].default_value = 0.452
    crevice_pt.inputs["From Max"].default_value = 0.494
    crevice_pt.inputs["To Min"].default_value = 0.82
    crevice_pt.inputs["To Max"].default_value = 0.0
    nt.links.new(geom.outputs["Pointiness"], crevice_pt.inputs["Value"])

    crevice_fac = nt.nodes.new("ShaderNodeMath")
    crevice_fac.operation = "MAXIMUM"
    crevice_fac.use_clamp = True
    nt.links.new(crevice_ao.outputs["Result"], crevice_fac.inputs[0])
    nt.links.new(crevice_pt.outputs["Result"], crevice_fac.inputs[1])

    # Visible warm burnt-umber wash & dusty ochre-brown grime settled around rivets, ribs & seams
    wash_ramp = nt.nodes.new("ShaderNodeValToRGB")
    wash_ramp.color_ramp.elements[0].position = 0.22
    wash_ramp.color_ramp.elements[0].color = (0.048, 0.028, 0.013, 1.0)  # warm umber acrylic wash
    wash_ramp.color_ramp.elements[1].position = 0.78
    wash_ramp.color_ramp.elements[1].color = (0.125, 0.088, 0.052, 1.0)  # warm earthy dust
    nt.links.new(n_mottle.outputs["Fac"], wash_ramp.inputs["Fac"])

    mix_wash = nt.nodes.new("ShaderNodeMix")
    mix_wash.data_type = "RGBA"
    nt.links.new(crevice_fac.outputs["Value"], mix_wash.inputs["Factor"])
    nt.links.new(mix_dry.outputs["Result"], mix_wash.inputs["A"])
    nt.links.new(wash_ramp.outputs["Color"], mix_wash.inputs["B"])

    # Gentle AO shadow grounding (low factor so warm brown wash stays legible instead of crushing to black!)
    mix_ao_dark = nt.nodes.new("ShaderNodeMix")
    mix_ao_dark.data_type = "RGBA"
    mix_ao_dark.blend_type = "MULTIPLY"
    mix_ao_dark.inputs["Factor"].default_value = 0.28
    nt.links.new(mix_wash.outputs["Result"], mix_ao_dark.inputs["A"])
    nt.links.new(ao.outputs["Color"], mix_ao_dark.inputs["B"])
    nt.links.new(mix_ao_dark.outputs["Result"], bsdf.inputs["Base Color"])

    # Metallic: hand-painted metallic acrylic pigment (~0.34 dark pewter -> ~0.65 dry-brushed silver -> ~0.04 dusty wash)
    met_dry = nt.nodes.new("ShaderNodeMix")
    met_dry.data_type = "FLOAT"
    met_dry.inputs["A"].default_value = 0.34
    met_dry.inputs["B"].default_value = 0.65
    nt.links.new(dry_fac.outputs["Value"], met_dry.inputs["Factor"])

    met_final = nt.nodes.new("ShaderNodeMix")
    met_final.data_type = "FLOAT"
    met_final.inputs["B"].default_value = 0.04
    nt.links.new(crevice_fac.outputs["Value"], met_final.inputs["Factor"])
    nt.links.new(met_dry.outputs["Result"], met_final.inputs["A"])
    nt.links.new(met_final.outputs["Result"], bsdf.inputs["Metallic"])

    # Roughness: 0.55 to 0.82 -> small soft highlights only, zero mirror reflections
    rough_base = nt.nodes.new("ShaderNodeMapRange")
    rough_base.inputs["From Min"].default_value = 0.20
    rough_base.inputs["From Max"].default_value = 0.80
    rough_base.inputs["To Min"].default_value = 0.62
    rough_base.inputs["To Max"].default_value = 0.78
    nt.links.new(paint_pat.outputs["Result"], rough_base.inputs["Value"])

    rough_dry = nt.nodes.new("ShaderNodeMix")
    rough_dry.data_type = "FLOAT"
    rough_dry.inputs["B"].default_value = 0.53
    nt.links.new(dry_fac.outputs["Value"], rough_dry.inputs["Factor"])
    nt.links.new(rough_base.outputs["Result"], rough_dry.inputs["A"])

    rough_final = nt.nodes.new("ShaderNodeMix")
    rough_final.data_type = "FLOAT"
    rough_final.inputs["B"].default_value = 0.84
    nt.links.new(crevice_fac.outputs["Value"], rough_final.inputs["Factor"])
    nt.links.new(rough_dry.outputs["Result"], rough_final.inputs["A"])
    nt.links.new(rough_final.outputs["Result"], bsdf.inputs["Roughness"])

    _set_input(bsdf, "Specular IOR Level", 0.36)
    _set_input(bsdf, "Coat Weight", 0.0)

    # Layered handmade bump: sculpted clay/wood base + subtle fine brush strokes + acrylic paint stipple
    b_mix1 = nt.nodes.new("ShaderNodeMix")
    b_mix1.data_type = "FLOAT"
    b_mix1.inputs["Factor"].default_value = 0.38
    nt.links.new(n_clay.outputs["Fac"], b_mix1.inputs["A"])
    nt.links.new(n_brush.outputs["Fac"], b_mix1.inputs["B"])

    b_mix2 = nt.nodes.new("ShaderNodeMix")
    b_mix2.data_type = "FLOAT"
    b_mix2.inputs["Factor"].default_value = 0.36
    nt.links.new(b_mix1.outputs["Result"], b_mix2.inputs["A"])
    nt.links.new(n_stipple.outputs["Fac"], b_mix2.inputs["B"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.24
    bump.inputs["Distance"].default_value = 0.006
    nt.links.new(b_mix2.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _mat_oiled_wood(prefix, seed=2, tint="walnut"):
    """Hand-carved, hand-stained matte dark walnut wood with coarse grain, knife facets, pooled stain, worn edges."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_wood")
    mat["aged"] = 1
    rng = random.Random(seed)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # Stretch along X so coarse wood fibers run lengthwise along stock & handguards
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.1, 18.0, 18.0)
    mapping.inputs["Location"].default_value = (
        rng.uniform(0, 10),
        rng.uniform(0, 10),
        rng.uniform(0, 10),
    )
    nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])

    # Organic coarse wood grain (heavier rough fibrous noise, subtle distorted wave)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = 1.6
    wave.inputs["Distortion"].default_value = 14.5
    wave.inputs["Detail"].default_value = 9.0
    wave.inputs["Detail Scale"].default_value = 2.8
    nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])

    n_fibers = nt.nodes.new("ShaderNodeTexNoise")
    n_fibers.inputs["Scale"].default_value = 22.0
    n_fibers.inputs["Detail"].default_value = 12.0
    n_fibers.inputs["Roughness"].default_value = 0.82
    nt.links.new(mapping.outputs["Vector"], n_fibers.inputs["Vector"])

    # Knife-carved whittling facets (3D Voronoi cellular flat patches)
    vor_facet = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_facet.feature = "F1"
    vor_facet.inputs["Scale"].default_value = 20.0
    nt.links.new(tc.outputs["Object"], vor_facet.inputs["Vector"])

    # Tiny carved nicks & dings scattered across wood
    n_nick = nt.nodes.new("ShaderNodeTexNoise")
    n_nick.inputs["Scale"].default_value = 46.0
    n_nick.inputs["Detail"].default_value = 5.0
    n_nick.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n_nick.inputs["Vector"])

    nick_mask = nt.nodes.new("ShaderNodeMapRange")
    nick_mask.inputs["From Min"].default_value = 0.71
    nick_mask.inputs["From Max"].default_value = 0.83
    nick_mask.inputs["To Min"].default_value = 0.0
    nick_mask.inputs["To Max"].default_value = 1.0
    nt.links.new(n_nick.outputs["Fac"], nick_mask.inputs["Value"])

    # Patchy hand-applied dark walnut stain mottling (medium-fine scale so no single big blotch)
    n_stain = nt.nodes.new("ShaderNodeTexNoise")
    n_stain.inputs["Scale"].default_value = 13.5
    n_stain.inputs["Detail"].default_value = 8.0
    n_stain.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n_stain.inputs["Vector"])

    # Blend coarse fibers (dominant) + distorted wave grain so it looks whittled, not striped
    mix_g = nt.nodes.new("ShaderNodeMix")
    mix_g.data_type = "FLOAT"
    mix_g.inputs["Factor"].default_value = 0.74
    nt.links.new(wave.outputs["Fac"], mix_g.inputs["A"])
    nt.links.new(n_fibers.outputs["Fac"], mix_g.inputs["B"])

    # Blotchy hand-stain modulation
    mix_st = nt.nodes.new("ShaderNodeMix")
    mix_st.data_type = "FLOAT"
    mix_st.inputs["Factor"].default_value = 0.28
    nt.links.new(mix_g.outputs["Result"], mix_st.inputs["A"])
    nt.links.new(n_stain.outputs["Fac"], mix_st.inputs["B"])

    # Deep dark walnut brown palette matching ref/musket_style.png & ref/full_1.png (espresso walnut, NOT orange!)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    if tint in ("walnut", "reddish"):
        ramp.color_ramp.elements[0].position = 0.18
        ramp.color_ramp.elements[0].color = (0.008, 0.0045, 0.0024, 1.0)  # deep walnut stain in pores
        e_mid = ramp.color_ramp.elements.new(0.55)
        e_mid.color = (0.023, 0.0125, 0.0068, 1.0)  # rich dark walnut body
        ramp.color_ramp.elements[2].position = 0.90
        ramp.color_ramp.elements[2].color = (0.056, 0.033, 0.0175, 1.0)  # lighter coarse wood grain
    else:
        ramp.color_ramp.elements[0].position = 0.18
        ramp.color_ramp.elements[0].color = (0.024, 0.014, 0.008, 1.0)
        ramp.color_ramp.elements[1].position = 0.85
        ramp.color_ramp.elements[1].color = (0.105, 0.064, 0.032, 1.0)
    nt.links.new(mix_st.outputs["Result"], ramp.inputs["Fac"])

    # Paler worn edges & knife-facet ridges where hand-stain rubbed off (higher Pointiness threshold so edges pop!)
    pt_ramp = nt.nodes.new("ShaderNodeValToRGB")
    pt_ramp.color_ramp.elements[0].position = 0.512
    pt_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    pt_ramp.color_ramp.elements[1].position = 0.560
    pt_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(geom.outputs["Pointiness"], pt_ramp.inputs["Fac"])

    wear_mod = nt.nodes.new("ShaderNodeMath")
    wear_mod.operation = "MULTIPLY"
    wear_mod.use_clamp = True
    nt.links.new(pt_ramp.outputs["Color"], wear_mod.inputs[0])
    nt.links.new(n_stain.outputs["Fac"], wear_mod.inputs[1])

    wear_boost = nt.nodes.new("ShaderNodeMath")
    wear_boost.operation = "MULTIPLY"
    wear_boost.use_clamp = True
    wear_boost.inputs[1].default_value = 1.75
    nt.links.new(wear_mod.outputs["Value"], wear_boost.inputs[0])

    mix_edge = nt.nodes.new("ShaderNodeMix")
    mix_edge.data_type = "RGBA"
    mix_edge.inputs["B"].default_value = (0.115, 0.072, 0.038, 1.0)  # paler dry rubbed walnut edge
    nt.links.new(wear_boost.outputs["Value"], mix_edge.inputs["Factor"])
    nt.links.new(ramp.outputs["Color"], mix_edge.inputs["A"])

    # Dark walnut stain pooled in recesses (AO + concave pointiness + tiny nicks)
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.12

    pool_ao = nt.nodes.new("ShaderNodeMapRange")
    pool_ao.inputs["From Min"].default_value = 0.25
    pool_ao.inputs["From Max"].default_value = 0.88
    pool_ao.inputs["To Min"].default_value = 0.88
    pool_ao.inputs["To Max"].default_value = 0.0
    nt.links.new(ao.outputs["AO"], pool_ao.inputs["Value"])

    pool_comb = nt.nodes.new("ShaderNodeMath")
    pool_comb.operation = "MAXIMUM"
    pool_comb.use_clamp = True
    nt.links.new(pool_ao.outputs["Result"], pool_comb.inputs[0])
    nt.links.new(nick_mask.outputs["Result"], pool_comb.inputs[1])

    mix_pool = nt.nodes.new("ShaderNodeMix")
    mix_pool.data_type = "RGBA"
    mix_pool.inputs["B"].default_value = (0.0055, 0.0030, 0.0016, 1.0)  # dark pooled stain
    nt.links.new(pool_comb.outputs["Value"], mix_pool.inputs["Factor"])
    nt.links.new(mix_edge.outputs["Result"], mix_pool.inputs["A"])
    nt.links.new(mix_pool.outputs["Result"], bsdf.inputs["Base Color"])

    # Strictly MATTE wood, ZERO clear-coat shine
    _set_input(bsdf, "Metallic", 0.0)
    _set_input(bsdf, "Specular IOR Level", 0.20)
    _set_input(bsdf, "Coat Weight", 0.0)
    _set_input(bsdf, "Coat Roughness", 1.0)

    rough_map = nt.nodes.new("ShaderNodeMapRange")
    rough_map.inputs["To Min"].default_value = 0.76
    rough_map.inputs["To Max"].default_value = 0.94
    nt.links.new(mix_g.outputs["Result"], rough_map.inputs["Value"])
    nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    # Coarse grain + knife-carved facets + indented nicks bump
    b_grain_facet = nt.nodes.new("ShaderNodeMix")
    b_grain_facet.data_type = "FLOAT"
    b_grain_facet.inputs["Factor"].default_value = 0.26
    nt.links.new(mix_g.outputs["Result"], b_grain_facet.inputs["A"])
    nt.links.new(vor_facet.outputs["Distance"], b_grain_facet.inputs["B"])

    b_with_nicks = nt.nodes.new("ShaderNodeMath")
    b_with_nicks.operation = "SUBTRACT"
    nt.links.new(b_grain_facet.outputs["Result"], b_with_nicks.inputs[0])
    nick_sub = nt.nodes.new("ShaderNodeMath")
    nick_sub.operation = "MULTIPLY"
    nick_sub.inputs[1].default_value = 0.75
    nt.links.new(nick_mask.outputs["Result"], nick_sub.inputs[0])
    nt.links.new(nick_sub.outputs["Value"], b_with_nicks.inputs[1])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.44
    bump.inputs["Distance"].default_value = 0.009
    nt.links.new(b_with_nicks.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _mat_canvas_sling(prefix, seed=3):
    """Rough woven cream-brown unbleached cotton strip with coarse visible warp/weft and weathered stain."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_canvas")
    mat["aged"] = 1
    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Use UV coordinates along the strap so warp & weft follow the curved & twisted cloth strip!
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep_uv.inputs["Vector"])

    # Warp threads (along length u) and weft threads (across width v)
    w_warp = nt.nodes.new("ShaderNodeTexWave")
    w_warp.wave_type = "BANDS"
    w_warp.bands_direction = "Y"
    w_warp.inputs["Scale"].default_value = 11.0
    w_warp.inputs["Distortion"].default_value = 1.6
    w_warp.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["UV"], w_warp.inputs["Vector"])

    w_weft = nt.nodes.new("ShaderNodeTexWave")
    w_weft.wave_type = "BANDS"
    w_weft.bands_direction = "X"
    w_weft.inputs["Scale"].default_value = 110.0
    w_weft.inputs["Distortion"].default_value = 1.4
    w_weft.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["UV"], w_weft.inputs["Vector"])

    weave = nt.nodes.new("ShaderNodeMath")
    weave.operation = "MULTIPLY_ADD"
    weave.inputs[1].default_value = 0.52
    nt.links.new(w_warp.outputs["Fac"], weave.inputs[0])
    nt.links.new(w_weft.outputs["Fac"], weave.inputs[2])

    # Fine cotton yarn fuzz & tea-stained dirt blotches
    dirt = nt.nodes.new("ShaderNodeTexNoise")
    dirt.inputs["Scale"].default_value = 8.5 + (seed % 7)
    dirt.inputs["Detail"].default_value = 8.0
    dirt.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], dirt.inputs["Vector"])

    n_fuzz = nt.nodes.new("ShaderNodeTexNoise")
    n_fuzz.inputs["Scale"].default_value = 160.0
    n_fuzz.inputs["Detail"].default_value = 8.0
    n_fuzz.inputs["Roughness"].default_value = 0.85
    nt.links.new(tc.outputs["Object"], n_fuzz.inputs["Vector"])

    # Cream-brown unbleached cotton / burlap palette (matches warm oatmeal cloth in ref/full_1.png)
    col_ramp = nt.nodes.new("ShaderNodeValToRGB")
    col_ramp.color_ramp.elements[0].position = 0.22
    col_ramp.color_ramp.elements[0].color = (0.145, 0.102, 0.060, 1.0)  # tea-stained brown-tan
    e_mid = col_ramp.color_ramp.elements.new(0.55)
    e_mid.color = (0.255, 0.195, 0.122, 1.0)  # warm cream-brown cotton
    col_ramp.color_ramp.elements[2].position = 0.85
    col_ramp.color_ramp.elements[2].color = (0.365, 0.295, 0.200, 1.0)  # unbleached cream highlight
    nt.links.new(dirt.outputs["Fac"], col_ramp.inputs["Fac"])

    # Darken thread crevices via weave contrast
    w_ramp = nt.nodes.new("ShaderNodeValToRGB")
    w_ramp.color_ramp.elements[0].position = 0.15
    w_ramp.color_ramp.elements[0].color = (0.48, 0.42, 0.34, 1.0)
    w_ramp.color_ramp.elements[1].position = 0.82
    w_ramp.color_ramp.elements[1].color = (1.06, 1.04, 1.00, 1.0)
    nt.links.new(weave.outputs["Value"], w_ramp.inputs["Fac"])

    mix_w = nt.nodes.new("ShaderNodeMix")
    mix_w.data_type = "RGBA"
    mix_w.blend_type = "MULTIPLY"
    mix_w.inputs["Factor"].default_value = 0.82
    nt.links.new(col_ramp.outputs["Color"], mix_w.inputs["A"])
    nt.links.new(w_ramp.outputs["Color"], mix_w.inputs["B"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.06
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.55
    nt.links.new(mix_w.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(ao.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Roughness", 0.94)
    _set_input(bsdf, "Specular IOR Level", 0.12)
    _set_input(bsdf, "Sheen Weight", 0.80)
    _set_input(bsdf, "Sheen Roughness", 0.65)
    _set_input(bsdf, "Coat Weight", 0.0)

    b_mix = nt.nodes.new("ShaderNodeMix")
    b_mix.data_type = "FLOAT"
    b_mix.inputs["Factor"].default_value = 0.25
    nt.links.new(weave.outputs["Value"], b_mix.inputs["A"])
    nt.links.new(n_fuzz.outputs["Fac"], b_mix.inputs["B"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.005
    nt.links.new(b_mix.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _mat_stitch_thread(prefix, seed=5):
    """Coarse waxed tan-brown hand-sewing thread for sling end stitches."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_stitch")
    mat["aged"] = 1
    tc = nt.nodes.new("ShaderNodeTexCoord")

    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 85.0 + (seed % 7)
    n1.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.2
    ramp.color_ramp.elements[0].color = (0.075, 0.048, 0.026, 1.0)
    ramp.color_ramp.elements[1].position = 0.82
    ramp.color_ramp.elements[1].color = (0.195, 0.138, 0.082, 1.0)
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Roughness", 0.90)
    _set_input(bsdf, "Sheen Weight", 0.65)
    _set_input(bsdf, "Coat Weight", 0.0)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.003
    nt.links.new(n1.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _mat_bakelite_grip(prefix, seed=4):
    """Hand-carved dark stained walnut-brown pistol grip with coarse grip scratches, matte finish."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_grip")
    mat["aged"] = 1
    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 22.0 + (seed % 5)
    n1.inputs["Detail"].default_value = 9.0
    n1.inputs["Roughness"].default_value = 0.75
    n1.inputs["Distortion"].default_value = 1.2
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])

    # Dark walnut brown pistol grip with subtle hand-carved wood/checkering texture
    w1 = nt.nodes.new("ShaderNodeTexWave")
    w1.bands_direction = "DIAGONAL"
    w1.inputs["Scale"].default_value = 40.0
    w1.inputs["Distortion"].default_value = 8.5
    w1.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], w1.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.20
    ramp.color_ramp.elements[0].color = (0.009, 0.005, 0.0028, 1.0)  # deep walnut-umber
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.036, 0.020, 0.0105, 1.0)  # dark hand-rubbed walnut
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])

    pt_ramp = nt.nodes.new("ShaderNodeValToRGB")
    pt_ramp.color_ramp.elements[0].position = 0.514
    pt_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    pt_ramp.color_ramp.elements[1].position = 0.568
    pt_ramp.color_ramp.elements[1].color = (0.65, 0.65, 0.65, 1.0)
    nt.links.new(geom.outputs["Pointiness"], pt_ramp.inputs["Fac"])

    mix_e = nt.nodes.new("ShaderNodeMix")
    mix_e.data_type = "RGBA"
    mix_e.inputs["B"].default_value = (0.105, 0.065, 0.035, 1.0)  # rubbed paler walnut edges
    nt.links.new(pt_ramp.outputs["Color"], mix_e.inputs["Factor"])
    nt.links.new(ramp.outputs["Color"], mix_e.inputs["A"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.08
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.65
    nt.links.new(mix_e.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(ao.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Metallic", 0.0)
    _set_input(bsdf, "Specular IOR Level", 0.20)
    _set_input(bsdf, "Roughness", 0.84)
    _set_input(bsdf, "Coat Weight", 0.0)

    b_mix = nt.nodes.new("ShaderNodeMix")
    b_mix.data_type = "FLOAT"
    b_mix.inputs["Factor"].default_value = 0.72
    nt.links.new(w1.outputs["Fac"], b_mix.inputs["A"])
    nt.links.new(n1.outputs["Fac"], b_mix.inputs["B"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.34
    bump.inputs["Distance"].default_value = 0.006
    nt.links.new(b_mix.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


# ---------------------------------------------------------------------------
# 1. AK-47 Miniature Prop
# ---------------------------------------------------------------------------

def build_ak47(name="ak47"):
    """Build a handmade miniature AK-47 prop, 1.50 units long.

    Barrel points along +X, up is +Z, origin (0, 0, 0) at top of pistol grip.
    The curved ribbed magazine is a separate child object named `<name>_mag`.
    """
    root = _make_root(name)
    rng = random.Random(4701)

    mat_steel = _mat_worn_steel(name, seed=11)
    mat_wood = _mat_oiled_wood(name, seed=17, tint="walnut")
    mat_grip = _mat_bakelite_grip(name, seed=23)
    mat_canvas = _mat_canvas_sling(name, seed=29)
    mat_stitch = _mat_stitch_thread(name, seed=31)

    # Coordinate layout along X:
    #   Buttplate:        X = -0.42
    #   Receiver:         X = -0.04 .. +0.39 (bottom Z = 0.00)
    #   Pistol grip top:  X =  0.00, Z = 0.00
    #   Handguards:       X = +0.40 .. +0.67
    #   Gas block:        X = +0.76 .. +0.82
    #   Front sight:      X = +0.96 .. +1.02
    #   Muzzle tip:       X = +1.08  (total length = 1.50)

    # --- 1A. Stamped Receiver + Dust Cover + Rear Sight Block + Bolt ---
    bm_rec = bmesh.new()

    # Lower stamped receiver body with lengthwise stations so edges wobble softly
    rec_x = [-0.04, 0.015, 0.075, 0.14, 0.21, 0.28, 0.34, 0.39]
    rec_rings = []
    for x in rec_x:
        hw = 0.031
        z_bot = 0.000
        z_mid = 0.064
        rec_rings.append([
            (x, -hw, z_bot + 0.004),
            (x, -hw + 0.004, z_bot),
            (x,  hw - 0.004, z_bot),
            (x,  hw, z_bot + 0.004),
            (x,  hw, z_mid),
            (x, -hw, z_mid),
        ])
    _add_loft(bm_rec, rec_rings, closed_caps=True)

    # Domed top dust cover (stamped AKM cover with 3 slightly irregular transverse ribs)
    dc_stations = [
        (-0.042, 0.060, 0.072, 0.026),
        (-0.025, 0.062, 0.095, 0.030),
        ( 0.015, 0.062, 0.101, 0.031),
        ( 0.055, 0.062, 0.103, 0.031),
        ( 0.108, 0.062, 0.107, 0.032),   # rib 1
        ( 0.132, 0.062, 0.103, 0.031),
        ( 0.178, 0.062, 0.1065, 0.0318), # rib 2
        ( 0.202, 0.062, 0.103, 0.031),
        ( 0.249, 0.062, 0.1075, 0.032),  # rib 3
        ( 0.273, 0.062, 0.103, 0.031),
        ( 0.318, 0.062, 0.103, 0.0308),
        ( 0.356, 0.062, 0.101, 0.0305),
        ( 0.382, 0.062, 0.094, 0.028),
    ]
    dc_rings = []
    for x, z0, z1, hw in dc_stations:
        h = z1 - z0
        ring = []
        n_arc = 10
        for k in range(n_arc + 1):
            ang = math.pi * (k / n_arc)
            y = math.cos(ang) * hw
            z = z0 + math.sin(ang) * h
            ring.append((x, y, z))
        dc_rings.append(ring)
    _add_loft(bm_rec, dc_rings, closed_caps=True)

    # Dust cover rear release button
    _add_box(bm_rec, (-0.050, 0.0, 0.080), (0.022, 0.016, 0.016))

    # Rear sight block & tangent sight leaf (X = 0.36..0.445)
    _add_box(bm_rec, (0.402, 0.0, 0.082), (0.082, 0.056, 0.052))
    _add_box(bm_rec, (0.398, 0.0, 0.112), (0.086, 0.028, 0.012), rot=(0.0, -0.07, 0.0))
    _add_box(bm_rec, (0.375, 0.0, 0.116), (0.016, 0.038, 0.014))

    # Receiver side rivets — slightly irregular handmade pinheads/clay dots
    rivet_pts = [
        (0.010, 0.044), (-0.018, 0.024), (0.090, 0.024),
        (0.145, 0.024), (0.345, 0.048), (0.372, 0.026),
        (0.372, 0.048),
    ]
    for rx, rz in rivet_pts:
        for side in (-1.0, 1.0):
            jx = rng.uniform(-0.0022, 0.0022)
            jz = rng.uniform(-0.0022, 0.0022)
            r_base = 0.0056 * rng.uniform(0.84, 1.22)
            r_tip = r_base * rng.uniform(0.62, 0.85)
            protr = rng.uniform(0.0340, 0.0372)
            tilt_x = rng.uniform(-0.0012, 0.0012)
            tilt_z = rng.uniform(-0.0012, 0.0012)
            _add_cylinder(
                bm_rec,
                (rx + jx, side * 0.029, rz + jz),
                (rx + jx + tilt_x, side * protr, rz + jz + tilt_z),
                r_base,
                r_tip,
                segments=8,
            )

    # Magwell dimples
    for side in (-1.0, 1.0):
        _add_box(bm_rec, (0.225, side * 0.031, 0.028), (0.068, 0.0045, 0.016))

    # Bolt carrier & curved charging handle on the -Y (right) side
    _add_box(bm_rec, (0.285, -0.029, 0.068), (0.115, 0.016, 0.022))
    _add_segmented_cylinder(
        bm_rec,
        (0.282, -0.030, 0.067),
        (0.278, -0.064, 0.072),
        0.0088,
        0.0075,
        segments=10,
        rings_along=3,
    )
    _add_segmented_cylinder(
        bm_rec,
        (0.278, -0.060, 0.072),
        (0.274, -0.066, 0.088),
        0.0078,
        0.0060,
        segments=10,
        rings_along=2,
    )

    # Selector lever on -Y (right) side
    _add_cylinder(
        bm_rec,
        (0.055, -0.030, 0.045),
        (0.055, -0.041, 0.045),
        0.0125,
        0.0105,
        segments=12,
    )
    # Multi-station selector bar so it can wobble slightly like hand-cut tin/clay
    sel_rings = []
    for k in range(6):
        t = k / 5.0
        sx = 0.055 + 0.200 * t
        sz = 0.046 + 0.016 * t
        sel_rings.append([
            (sx, -0.0325, sz - 0.0095),
            (sx, -0.0395, sz - 0.0095),
            (sx, -0.0395, sz + 0.0095),
            (sx, -0.0325, sz + 0.0095),
        ])
    _add_loft(bm_rec, sel_rings, closed_caps=True)
    _add_box(bm_rec, (0.248, -0.045, 0.059), (0.022, 0.018, 0.014), rot=(0.0, -0.08, 0.0))

    # Trigger guard (single continuous hand-bent U-strap so corners stay watertight)
    tg_path = [
        (0.036,  0.004),
        (0.041, -0.024),
        (0.049, -0.048),
        (0.064, -0.055),
        (0.095, -0.056),
        (0.128, -0.055),
        (0.142, -0.048),
        (0.147, -0.024),
        (0.150,  0.004),
    ]
    tg_rings = []
    for idx_t, (tx, tz) in enumerate(tg_path):
        if idx_t == 0:
            dx, dz = tg_path[1][0] - tx, tg_path[1][1] - tz
        elif idx_t == len(tg_path) - 1:
            dx, dz = tx - tg_path[-2][0], tz - tg_path[-2][1]
        else:
            dx, dz = tg_path[idx_t + 1][0] - tg_path[idx_t - 1][0], tg_path[idx_t + 1][1] - tg_path[idx_t - 1][1]
        ln = max(1e-6, math.hypot(dx, dz))
        nx, nz = -dz / ln, dx / ln
        ht = 0.0052
        hw = 0.0092
        tg_rings.append([
            (tx + nx * ht, -hw, tz + nz * ht),
            (tx - nx * ht, -hw, tz - nz * ht),
            (tx - nx * ht,  hw, tz - nz * ht),
            (tx + nx * ht,  hw, tz + nz * ht),
        ])
    _add_loft(bm_rec, tg_rings, closed_caps=True)
    trig_pts = [
        (0.092,  0.002),
        (0.089, -0.014),
        (0.084, -0.028),
        (0.078, -0.039),
        (0.084, -0.047),
    ]
    trig_rings = []
    for tx, tz in trig_pts:
        trig_rings.append([
            (tx - 0.005, -0.0045, tz),
            (tx + 0.005, -0.0045, tz),
            (tx + 0.005,  0.0045, tz),
            (tx - 0.005,  0.0045, tz),
        ])
    _add_loft(bm_rec, trig_rings, closed_caps=True)
    _add_box(bm_rec, (0.158, 0.0, -0.022), (0.014, 0.022, 0.044), rot=(0.0, 0.22, 0.0))

    # Front handguard retainer band & forward sling loop
    _add_box(bm_rec, (0.678, 0.0, 0.044), (0.026, 0.060, 0.070))
    _add_cylinder(bm_rec, (0.678, 0.028, 0.036), (0.678, 0.045, 0.036), 0.0062, 0.0062, segments=8)
    _add_box(bm_rec, (0.678, 0.045, 0.032), (0.016, 0.008, 0.024))

    _subdivide_long_edges(bm_rec, max_len=0.048, max_passes=1)
    _bevel_sharp_edges(bm_rec, width=0.0042, segments=2, angle_deg=30.0)
    _hand_sculpt_bmesh(bm_rec, amp=0.0036, freq=16.0, seed=101, normal_bias=0.60)

    # Low-profile brushed paint beads tucked neatly INTO receiver seams & joints (not stray round pimples)
    rec_blobs = [
        (0.035, -0.0305, 0.062, (0.009, 0.0022, 0.0035)),
        (0.165, -0.0305, 0.063, (0.010, 0.0020, 0.0032)),
        (0.382, -0.0285, 0.084, (0.008, 0.0028, 0.0042)),
        (0.678, -0.0295, 0.066, (0.008, 0.0026, 0.0045)),
        (0.678,  0.0295, 0.048, (0.008, 0.0026, 0.0045)),
    ]
    for idx_b, (bx, by, bz, br) in enumerate(rec_blobs):
        _add_paint_blob(bm_rec, (bx, by, bz), radii=br, seed=140 + idx_b * 11)

    _finalize_mesh_obj(f"{name}_receiver", bm_rec, parent=root, mat=mat_steel)

    # --- 1B. Barrel, Gas Tube, Angled Gas Block, Cleaning Rod, Front Sight & Slant Brake ---
    bm_brl = bmesh.new()

    # Segmented barrel & gas tube so low-frequency handmade wobble is visible along length
    _add_segmented_cylinder(bm_brl, (0.38, 0.0, 0.052), (0.69, 0.0, 0.052), 0.0215, 0.0188, segments=16, rings_along=8)
    _add_segmented_cylinder(bm_brl, (0.69, 0.0, 0.052), (1.025, 0.0, 0.052), 0.0178, 0.0158, segments=16, rings_along=10)

    # Slant muzzle brake at tip (X = 1.022 .. 1.080)
    m_rings = []
    n_seg = 16
    for x_top, x_bot, r in [
        (1.022, 1.022, 0.0188),
        (1.066, 1.080, 0.0190),
        (1.064, 1.077, 0.0110),
        (1.032, 1.032, 0.0105),
    ]:
        ring = []
        for k in range(n_seg):
            ang = 2.0 * math.pi * k / n_seg
            y = math.cos(ang) * r
            z = 0.052 + math.sin(ang) * r
            t = 0.5 * (1.0 - math.sin(ang))
            x = x_top + (x_bot - x_top) * t
            ring.append((x, y, z))
        m_rings.append(ring)
    _add_loft(bm_brl, m_rings, closed_caps=True)

    # Cleaning rod tucked below barrel
    _add_segmented_cylinder(bm_brl, (0.675, 0.0, 0.027), (0.985, 0.0, 0.027), 0.0058, 0.0056, segments=10, rings_along=7)
    _add_cylinder(bm_brl, (0.985, 0.0, 0.027), (1.000, 0.0, 0.027), 0.0088, 0.0076, segments=10)

    # Gas tube
    _add_segmented_cylinder(bm_brl, (0.435, 0.0, 0.095), (0.785, 0.0, 0.095), 0.0178, 0.0170, segments=14, rings_along=8)

    # Iconic 45-degree angled gas block (X = 0.76..0.825)
    _add_cylinder(bm_brl, (0.775, 0.0, 0.052), (0.825, 0.0, 0.052), 0.0235, 0.0225, segments=14)
    _add_cylinder(bm_brl, (0.768, 0.0, 0.095), (0.800, 0.0, 0.095), 0.0215, 0.0195, segments=14)
    gb_rings = [
        [(0.774, -0.016, 0.054), (0.818, -0.016, 0.054), (0.818, 0.016, 0.054), (0.774, 0.016, 0.054)],
        [(0.770, -0.0155, 0.076), (0.810, -0.0155, 0.076), (0.810, 0.0155, 0.076), (0.770, 0.0155, 0.076)],
        [(0.766, -0.015, 0.098), (0.802, -0.015, 0.098), (0.802, 0.015, 0.098), (0.766, 0.015, 0.098)],
    ]
    _add_loft(bm_brl, gb_rings, closed_caps=True)
    _add_box(bm_brl, (0.800, 0.0, 0.032), (0.032, 0.016, 0.018))

    # Front sight tower + protective ears + sight post pin (X = 0.960..1.015)
    _add_cylinder(bm_brl, (0.955, 0.0, 0.052), (1.016, 0.0, 0.052), 0.0220, 0.0215, segments=14)
    fs_rings = [
        [(0.960, -0.014, 0.058), (1.014, -0.014, 0.058), (1.014, 0.014, 0.058), (0.960, 0.014, 0.058)],
        [(0.968, -0.013, 0.084), (1.011, -0.013, 0.084), (1.011, 0.013, 0.084), (0.968, 0.013, 0.084)],
        [(0.974, -0.012, 0.108), (1.008, -0.012, 0.108), (1.008, 0.012, 0.108), (0.974, 0.012, 0.108)],
    ]
    _add_loft(bm_brl, fs_rings, closed_caps=True)
    _add_cylinder(bm_brl, (0.991, -0.020, 0.106), (0.991, 0.020, 0.106), 0.0098, 0.0098, segments=12)
    for side in (-1.0, 1.0):
        ear_rings = [
            [(0.980, side * 0.013, 0.106), (1.004, side * 0.013, 0.106),
             (1.004, side * 0.019, 0.106), (0.980, side * 0.019, 0.106)],
            [(0.981, side * 0.016, 0.128), (1.003, side * 0.016, 0.128),
             (1.003, side * 0.022, 0.128), (0.981, side * 0.022, 0.128)],
            [(0.983, side * 0.009, 0.148), (1.001, side * 0.009, 0.148),
             (1.001, side * 0.014, 0.148), (0.983, side * 0.014, 0.148)],
        ]
        if side < 0:
            ear_rings = [list(reversed(r)) for r in ear_rings]
        _add_loft(bm_brl, ear_rings, closed_caps=True)
    _add_cylinder(bm_brl, (0.991, 0.0, 0.108), (0.991, 0.0, 0.137), 0.0040, 0.0030, segments=8)

    _bevel_sharp_edges(bm_brl, width=0.0028, segments=2, angle_deg=34.0)
    _hand_sculpt_bmesh(bm_brl, amp=0.0034, freq=18.0, seed=202, clamp_x=(0.37, 1.080), normal_bias=0.58)

    # Tiny paint/glue beads around gas block joint & front sight base (just like musket barrel bands!)
    brl_blobs = [
        (0.776, -0.020, 0.068, (0.006, 0.004, 0.005)),
        (0.818, -0.019, 0.056, (0.005, 0.004, 0.004)),
        (0.966, -0.018, 0.062, (0.006, 0.004, 0.005)),
        (1.016, -0.016, 0.056, (0.005, 0.0035, 0.004)),
    ]
    for idx_b, (bx, by, bz, br) in enumerate(brl_blobs):
        _add_paint_blob(bm_brl, (bx, by, bz), radii=br, seed=240 + idx_b * 13)

    _finalize_mesh_obj(f"{name}_barrel", bm_brl, parent=root, mat=mat_steel)

    # --- 1C. Hand-Carved Wooden Buttstock (with steel buttplate & rear sling swivel) ---
    bm_stk = bmesh.new()
    # Finer stations along X so knife facets, wobble & carved edges read organically
    stk_stations = [
        (-0.036,  0.068,  0.004, 0.029),
        (-0.066,  0.064, -0.005, 0.0265),
        (-0.102,  0.059, -0.020, 0.0245),
        (-0.145,  0.053, -0.041, 0.0242),
        (-0.192,  0.046, -0.064, 0.0252),
        (-0.242,  0.039, -0.088, 0.0265),
        (-0.295,  0.031, -0.113, 0.0278),
        (-0.352,  0.023, -0.139, 0.0290),
        (-0.410,  0.014, -0.165, 0.0300),
    ]
    stk_rings = []
    for x, zt, zb, hw in stk_stations:
        h = zt - zb
        zc = 0.5 * (zt + zb)
        pts_2d = [
            (0.0, 0.50),
            (0.68, 0.44),
            (0.98, 0.22),
            (1.00, -0.10),
            (0.84, -0.40),
            (0.0, -0.50),
            (-0.84, -0.40),
            (-1.00, -0.10),
            (-0.98, 0.22),
            (-0.68, 0.44),
        ]
        stk_rings.append([(x, uy * hw, zc + uz * h) for uy, uz in pts_2d])
    _add_loft(bm_stk, stk_rings, closed_caps=True)
    _bevel_sharp_edges(bm_stk, width=0.0055, segments=2, angle_deg=32.0)
    _hand_sculpt_bmesh(
        bm_stk,
        amp=0.0048,
        freq=12.0,
        seed=303,
        carve_facets=0.0024,
        nicks=9,
        nick_depth=0.0045,
        nick_radius=0.022,
        clamp_x=(-0.412, -0.030),
    )
    _finalize_mesh_obj(f"{name}_buttstock", bm_stk, parent=root, mat=mat_wood)

    # Steel buttplate + rear sling swivel on buttstock
    bm_bp = bmesh.new()
    bp_rings = []
    for x, hw in [(-0.406, 0.0318), (-0.420, 0.0308)]:
        zt, zb = 0.015, -0.167
        h = zt - zb
        zc = 0.5 * (zt + zb)
        pts_2d = [
            (0.0, 0.50), (0.68, 0.44), (0.98, 0.22), (1.00, -0.10), (0.84, -0.40),
            (0.0, -0.50), (-0.84, -0.40), (-1.00, -0.10), (-0.98, 0.22), (-0.68, 0.44),
        ]
        bp_rings.append([(x, uy * hw, zc + uz * h) for uy, uz in pts_2d])
    _add_loft(bm_bp, bp_rings, closed_caps=True)
    _add_box(bm_bp, (-0.365, 0.029, -0.135), (0.026, 0.010, 0.018))
    _add_cylinder(bm_bp, (-0.365, 0.032, -0.135), (-0.365, 0.046, -0.135), 0.0058, 0.0058, segments=8)
    _bevel_sharp_edges(bm_bp, width=0.0030, segments=2, angle_deg=34.0)
    _hand_sculpt_bmesh(bm_bp, amp=0.0032, freq=18.0, seed=355, clamp_x=(-0.420, -0.340))
    _finalize_mesh_obj(f"{name}_buttplate", bm_bp, parent=root, mat=mat_steel)

    # --- 1D. Hand-Carved Wooden Lower & Upper Handguards ---
    bm_hg = bmesh.new()

    lhg_stations = [
        (0.392, 0.062, 0.005, 0.031),
        (0.425, 0.062, 0.003, 0.0345),
        (0.468, 0.062, 0.0025, 0.0375),
        (0.515, 0.062, 0.003, 0.039),
        (0.558, 0.062, 0.005, 0.0375),
        (0.600, 0.062, 0.0085, 0.0345),
        (0.640, 0.062, 0.012, 0.031),
        (0.672, 0.062, 0.015, 0.028),
    ]
    lhg_rings = []
    for x, zt, zb, hw in lhg_stations:
        h = zt - zb
        pts = [
            (-hw * 0.90, zt),
            ( hw * 0.90, zt),
            ( hw * 1.00, zt - h * 0.28),
            ( hw * 0.95, zt - h * 0.65),
            ( hw * 0.60, zb + h * 0.08),
            ( 0.0,       zb),
            (-hw * 0.60, zb + h * 0.08),
            (-hw * 0.95, zt - h * 0.65),
            (-hw * 1.00, zt - h * 0.28),
        ]
        lhg_rings.append([(x, y, z) for y, z in pts])
    _add_loft(bm_hg, lhg_rings, closed_caps=True)

    uhg_stations = [
        (0.440, 0.072, 0.118, 0.027),
        (0.478, 0.071, 0.121, 0.0295),
        (0.525, 0.071, 0.122, 0.030),
        (0.575, 0.071, 0.122, 0.030),
        (0.618, 0.072, 0.1195, 0.0285),
        (0.655, 0.073, 0.114, 0.025),
    ]
    uhg_rings = []
    for x, zb, zt, hw in uhg_stations:
        h = zt - zb
        ring = []
        n_arc = 10
        for k in range(n_arc + 1):
            ang = math.pi * (k / n_arc)
            y = math.cos(ang) * hw
            z = zb + math.sin(ang) * h
            ring.append((x, y, z))
        uhg_rings.append(ring)
    _add_loft(bm_hg, uhg_rings, closed_caps=True)

    _bevel_sharp_edges(bm_hg, width=0.0046, segments=2, angle_deg=32.0)
    _hand_sculpt_bmesh(
        bm_hg,
        amp=0.0046,
        freq=15.0,
        seed=404,
        carve_facets=0.0022,
        nicks=7,
        nick_depth=0.0040,
        nick_radius=0.018,
    )
    _finalize_mesh_obj(f"{name}_handguards", bm_hg, parent=root, mat=mat_wood)

    # --- 1E. Hand-Carved Pistol Grip (origin at (0, 0, 0) = top of pistol grip) ---
    bm_pg = bmesh.new()
    pg_stations = [
        ( 0.000,  0.006, 0.024, 0.034),
        (-0.008, -0.028, 0.022, 0.033),
        (-0.020, -0.072, 0.025, 0.037),
        (-0.035, -0.120, 0.024, 0.036),
        (-0.048, -0.162, 0.022, 0.034),
        (-0.051, -0.172, 0.020, 0.031),
    ]
    pg_rings = []
    for xc, zc, hw, hd in pg_stations:
        ring = []
        n_seg = 12
        for k in range(n_seg):
            ang = 2.0 * math.pi * k / n_seg
            x = xc + math.cos(ang) * hd
            y = math.sin(ang) * hw
            ring.append((x, y, zc))
        pg_rings.append(ring)
    _add_loft(bm_pg, pg_rings, closed_caps=True)
    _bevel_sharp_edges(bm_pg, width=0.0040, segments=2, angle_deg=32.0)
    _hand_sculpt_bmesh(
        bm_pg,
        amp=0.0042,
        freq=16.0,
        seed=505,
        carve_facets=0.0020,
        nicks=5,
        nick_depth=0.0036,
        nick_radius=0.015,
    )
    _finalize_mesh_obj(f"{name}_pistol_grip", bm_pg, parent=root, mat=mat_grip)

    # --- 1F. Long Curved Ribbed Magazine (SEPARATE object `<name>_mag`) ---
    mag_origin = Vector((0.228, 0.0, 0.005))
    bm_mag = bmesh.new()

    R_curve = 0.55
    n_steps = 24
    theta_max = 0.64
    mag_depth = 0.120
    mag_hw = 0.0215

    def _mag_section_pts(th, hw, hd, wobble_seed=0):
        cx = R_curve * (1.0 - math.cos(th))
        cz = -R_curve * math.sin(th)
        rad_x = math.cos(th)
        rad_z = math.sin(th)
        local_2d = [
            ( hd,          0.0),
            ( hd * 0.88,   hw * 0.68),
            ( hd * 0.30,   hw * 0.96),
            (-hd * 0.42,   hw * 1.00),
            (-hd * 0.90,   hw * 0.86),
            (-hd,          0.0),
            (-hd * 0.90,  -hw * 0.86),
            (-hd * 0.42,  -hw * 1.00),
            ( hd * 0.30,  -hw * 0.96),
            ( hd * 0.88,  -hw * 0.68),
        ]
        pts = []
        for idx_p, (u_r, u_y) in enumerate(local_2d):
            if wobble_seed:
                # Slight per-rib hand-pressed waviness along each rib
                jw = 1.0 + 0.14 * math.sin(idx_p * 1.9 + wobble_seed)
                u_y *= jw
            pts.append((cx + u_r * rad_x, u_y, cz + u_r * rad_z))
        return pts

    mag_rings = [
        _mag_section_pts((i / n_steps) * theta_max, mag_hw, mag_depth * 0.5)
        for i in range(n_steps + 1)
    ]
    _add_loft(bm_mag, mag_rings, closed_caps=True)

    # Slightly irregular handmade stamped reinforcing ribs (staying parallel along the curve)
    rib_specs = [
        (0.140, 0.0046, 0.015),
        (0.252, 0.0039, 0.016),
        (0.360, 0.0048, 0.014),
        (0.470, 0.0041, 0.016),
        (0.560, 0.0045, 0.015),
    ]
    for idx_r, (rt, r_h, r_w) in enumerate(rib_specs):
        dt = rng.uniform(-0.003, 0.003)
        rib_rings = [
            _mag_section_pts(rt + dt - r_w, mag_hw * 0.98, mag_depth * 0.502),
            _mag_section_pts(rt + dt - r_w * 0.48, mag_hw + r_h, mag_depth * 0.515, wobble_seed=idx_r + 1),
            _mag_section_pts(rt + dt + r_w * 0.48, mag_hw + r_h * rng.uniform(0.92, 1.08), mag_depth * 0.515, wobble_seed=idx_r + 1),
            _mag_section_pts(rt + dt + r_w, mag_hw * 0.98, mag_depth * 0.502),
        ]
        _add_loft(bm_mag, rib_rings, closed_caps=True)

    # Flanged steel floorplate cap at bottom of magazine
    fp_rings = [
        _mag_section_pts(theta_max - 0.018, mag_hw + 0.0048, mag_depth * 0.545),
        _mag_section_pts(theta_max + 0.012, mag_hw + 0.0046, mag_depth * 0.542),
    ]
    _add_loft(bm_mag, fp_rings, closed_caps=True)

    _bevel_sharp_edges(bm_mag, width=0.0024, segments=2, angle_deg=38.0)
    _hand_sculpt_bmesh(bm_mag, amp=0.0034, freq=16.0, seed=606, normal_bias=0.62)

    # Subtle low-profile paint drip tucked along floorplate lip seam only
    cx_fp = R_curve * (1.0 - math.cos(theta_max - 0.015))
    cz_fp = -R_curve * math.sin(theta_max - 0.015)
    _add_paint_blob(
        bm_mag,
        (cx_fp + 0.015, -(mag_hw + 0.0025), cz_fp),
        radii=(0.008, 0.0022, 0.0032),
        seed=640,
    )

    _finalize_mesh_obj(
        f"{name}_mag",
        bm_mag,
        parent=root,
        mat=mat_steel,
        location=mag_origin,
    )

    # --- 1G. Rough Woven Cream-Brown Cotton Sling with Frayed Edges & Hand Stitches ---
    bm_slg = bmesh.new()
    uv_layer = bm_slg.loops.layers.uv.new("UVMap")

    p_rear = Vector((-0.365, 0.044, -0.135))
    p_front = Vector((0.678, 0.044, 0.032))
    n_slg = 48
    strap_w = 0.038
    strap_t = 0.0062

    pts_center = []
    for i in range(n_slg + 1):
        t = i / n_slg
        p = p_rear.lerp(p_front, t)
        sag = math.sin(math.pi * t)
        p.z -= 0.148 * (sag ** 1.15)
        p.y += 0.034 * (sag ** 0.85)
        # Organic hand-draped wave
        p.y += 0.008 * math.sin(math.pi * 3.0 * t + 0.4)
        p.z += 0.005 * math.sin(math.pi * 5.0 * t)
        pts_center.append(p)

    # Build strap loft manually with clean UVs & irregular frayed edge wobble
    bm_slg_rings = []
    frame_data = []  # store (p, tang, b_rot, n_rot, hw_top, hw_bot) for frayed threads & stitches
    for i, p in enumerate(pts_center):
        t = i / n_slg
        if i == 0:
            tang = (pts_center[1] - pts_center[0]).normalized()
        elif i == len(pts_center) - 1:
            tang = (pts_center[-1] - pts_center[-2]).normalized()
        else:
            tang = (pts_center[i + 1] - pts_center[i - 1]).normalized()

        side_n = Vector((0.0, 1.0, 0.0))
        binorm = tang.cross(side_n).normalized()
        normal = binorm.cross(tang).normalized()

        # Noticeable natural gentle cloth twist along the strip
        twist = 0.42 * math.sin(math.pi * t) + 0.18 * math.sin(math.tau * t + 0.5)
        b_rot = binorm * math.cos(twist) + normal * math.sin(twist)
        n_rot = -binorm * math.sin(twist) + normal * math.cos(twist)

        # Slightly jagged hand-cut/torn cotton edges
        hw_top = strap_w * 0.5 * (1.0 + 0.12 * math.sin(i * 1.7) + rng.uniform(-0.08, 0.08))
        hw_bot = strap_w * 0.5 * (1.0 + 0.12 * math.cos(i * 2.1) + rng.uniform(-0.08, 0.08))
        # Slightly doubled thickness near folded stitched ends
        end_fold = 1.65 if (t < 0.085 or t > 0.915) else 1.0
        ht = strap_t * 0.5 * end_fold

        ring_coords = [
            p + b_rot * hw_top,
            p + b_rot * (hw_top * 0.72) + n_rot * ht,
            p - b_rot * (hw_bot * 0.72) + n_rot * ht,
            p - b_rot * hw_bot,
            p - b_rot * (hw_bot * 0.72) - n_rot * ht,
            p + b_rot * (hw_top * 0.72) - n_rot * ht,
        ]
        bm_slg_rings.append([bm_slg.verts.new(co) for co in ring_coords])
        frame_data.append((p, tang, b_rot, n_rot, hw_top, hw_bot, ht))

    v_coords = [0.0, 0.18, 0.82, 1.0, 0.82, 0.18]
    for i in range(n_slg):
        r0 = bm_slg_rings[i]
        r1 = bm_slg_rings[i + 1]
        u0 = i / n_slg
        u1 = (i + 1) / n_slg
        for j in range(6):
            jn = (j + 1) % 6
            try:
                f = bm_slg.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
                f.material_index = 0
                uvs = [(u0, v_coords[j]), (u0, v_coords[jn]), (u1, v_coords[jn]), (u1, v_coords[j])]
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_layer].uv = uv
            except ValueError:
                pass
    for cap_verts in (list(reversed(bm_slg_rings[0])), bm_slg_rings[-1]):
        try:
            f = bm_slg.faces.new(cap_verts)
            f.material_index = 0
        except ValueError:
            pass

    # Add geometric FRAYED COTTON THREADS along both top & bottom edges of the strip
    def _add_thread_strand(bm_target, p_start, p_mid, p_end, radius, mat_idx):
        pts = [p_start, p_mid, p_end]
        rings_t = []
        for idx_pt, pt in enumerate(pts):
            if idx_pt == 0:
                td = (pts[1] - pts[0]).normalized()
            elif idx_pt == 2:
                td = (pts[2] - pts[1]).normalized()
            else:
                td = (pts[2] - pts[0]).normalized()
            ref = Vector((0.0, 0.0, 1.0)) if abs(td.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            u_d = ref.cross(td).normalized()
            v_d = td.cross(u_d).normalized()
            r_cur = radius * (1.0 - 0.55 * (idx_pt / 2.0))
            rings_t.append([
                bm_target.verts.new(pt + (u_d * math.cos(math.tau * k / 4) + v_d * math.sin(math.tau * k / 4)) * r_cur)
                for k in range(4)
            ])
        for ri in range(2):
            for k in range(4):
                kn = (k + 1) % 4
                try:
                    f = bm_target.faces.new((rings_t[ri][k], rings_t[ri][kn], rings_t[ri + 1][kn], rings_t[ri + 1][k]))
                    f.material_index = mat_idx
                except ValueError:
                    pass

    for i in range(1, n_slg):
        p, tang, b_rot, n_rot, hw_top, hw_bot, ht = frame_data[i]
        for edge_sign, hw_e in ((1.0, hw_top), (-1.0, hw_bot)):
            # Soft, fine frayed cotton wisps laid mostly ALONG the cut cloth edge (not stiff spikes!)
            n_fray = 2 if (i % 2 == 0) else 1
            for _ in range(n_fray):
                jitter_t = rng.uniform(-0.010, 0.010)
                p0 = p + tang * jitter_t + b_rot * (edge_sign * hw_e * 0.94) + n_rot * rng.uniform(-ht * 0.4, ht * 0.4)
                flen = rng.uniform(0.005, 0.012)
                t_sign = 1.0 if rng.random() > 0.5 else -1.0
                # Swept along the strap edge (~75% tangent, ~30% outward) like real unraveling cotton yarn
                out_dir = (
                    tang * (t_sign * rng.uniform(0.75, 1.0))
                    + b_rot * (edge_sign * rng.uniform(0.22, 0.48))
                    + n_rot * rng.uniform(-0.20, 0.20)
                ).normalized()
                p1 = p0 + out_dir * (flen * 0.55)
                curl_dir = (
                    tang * (t_sign * rng.uniform(0.65, 1.0))
                    + b_rot * (edge_sign * rng.uniform(0.05, 0.30))
                    + Vector((0.0, 0.0, -0.25))
                ).normalized()
                p2 = p1 + curl_dir * (flen * 0.48)
                _add_thread_strand(bm_slg, p0, p1, p2, radius=rng.uniform(0.00065, 0.00105), mat_idx=0)

    # Chunky visible HAND STITCHES (mat_index = 1) at both folded ends & near the buckle fold
    stitch_zones = [
        (3, 8),                  # rear swivel folded stitched tab
        (14, 17),                # buckle fold hand-stitched loop (visible in close-up!)
        (n_slg - 8, n_slg - 3),  # front swivel folded stitched tab
    ]
    for z_start, z_end in stitch_zones:
        for si in range(z_start, z_end + 1):
            p, tang, b_rot, n_rot, hw_top, hw_bot, ht = frame_data[si]
            for face_sign in (-1.0, 1.0):
                for band_k in range(3):
                    v_off = (-0.56 + band_k * 0.56) * (strap_w * 0.5)
                    s_len = rng.uniform(0.009, 0.014)
                    skew = rng.uniform(0.003, 0.006) * (1.0 if (si + band_k) % 2 == 0 else -1.0)
                    p_a = p + b_rot * (v_off - s_len * 0.5) + tang * (-skew) + n_rot * (face_sign * (ht + 0.0008))
                    p_b = p + b_rot * (v_off + s_len * 0.5) + tang * (skew) + n_rot * (face_sign * (ht + 0.0008))
                    p_m = (p_a + p_b) * 0.5 + n_rot * (face_sign * 0.0032)
                    _add_thread_strand(bm_slg, p_a, p_m, p_b, radius=0.0021, mat_idx=1)
            for edge_sign, hw_e in ((1.0, hw_top), (-1.0, hw_bot)):
                p_a = p + b_rot * (edge_sign * (hw_e - 0.004)) + n_rot * (ht + 0.0014)
                p_m = p + b_rot * (edge_sign * (hw_e + 0.0026)) + tang * rng.uniform(-0.002, 0.002)
                p_b = p + b_rot * (edge_sign * (hw_e - 0.004)) - n_rot * (ht + 0.0014)
                _add_thread_strand(bm_slg, p_a, p_m, p_b, radius=0.0021, mat_idx=1)

    slg_obj = _finalize_mesh_obj(f"{name}_sling", bm_slg, parent=root, mat=mat_canvas)
    slg_obj.data.materials.append(mat_stitch)

    # Hand-bent wire sling hooks & adjustment buckle (hand-painted pewter)
    bm_hw = bmesh.new()
    _add_box(bm_hw, (-0.345, 0.047, -0.145), (0.030, 0.014, 0.044), rot=(0.0, 0.30, 0.0))
    _add_box(bm_hw, (0.656, 0.048, 0.018), (0.030, 0.014, 0.044), rot=(0.0, -0.45, 0.0))
    mid_p = pts_center[int(n_slg * 0.35)]
    _add_box(bm_hw, mid_p, (0.032, 0.016, 0.048), rot=(0.0, 0.12, 0.0))
    _bevel_sharp_edges(bm_hw, width=0.0028, segments=2, angle_deg=34.0)
    _hand_sculpt_bmesh(bm_hw, amp=0.0030, freq=22.0, seed=707)
    _finalize_mesh_obj(f"{name}_sling_hardware", bm_hw, parent=root, mat=mat_steel)

    return root


# ---------------------------------------------------------------------------
# Deterministic pseudo-noise helpers for terrain & rocks (pure Python math)
# ---------------------------------------------------------------------------

def _hash2(ix, iy, seed):
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = n ^ (n >> 16)
    return (n & 0xFFFFFF) / 16777216.0


def _vnoise2(x, y, seed=1):
    ix = math.floor(x)
    iy = math.floor(y)
    fx = x - ix
    fy = y - iy
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    a = _hash2(ix, iy, seed)
    b = _hash2(ix + 1, iy, seed)
    c = _hash2(ix, iy + 1, seed)
    d = _hash2(ix + 1, iy + 1, seed)
    return (a * (1.0 - ux) + b * ux) * (1.0 - uy) + (c * (1.0 - ux) + d * ux) * uy


def _fbm2(x, y, seed=1, octaves=4):
    val = 0.0
    amp = 0.5
    freq = 1.0
    norm = 0.0
    for i in range(octaves):
        val += amp * (_vnoise2(x * freq, y * freq, seed + i * 31) * 2.0 - 1.0)
        norm += amp
        amp *= 0.5
        freq *= 2.07
    return val / norm


def _ridged2(x, y, seed=1, octaves=4):
    val = 0.0
    amp = 0.55
    freq = 1.0
    norm = 0.0
    for i in range(octaves):
        n = _vnoise2(x * freq, y * freq, seed + i * 47) * 2.0 - 1.0
        r = 1.0 - abs(n)
        val += amp * (r * r)
        norm += amp
        amp *= 0.5
        freq *= 2.13
    return val / norm


def _smoothstep(edge0, edge1, x):
    if edge1 == edge0:
        return 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# Mountain set procedural materials
# ---------------------------------------------------------------------------

def _mat_mountain_ground(prefix, variant=0):
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_ground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # Multi-scale soil/flock/rock noise
    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 0.65
    n_macro.inputs["Detail"].default_value = 8.0
    n_macro.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n_macro.inputs["Vector"])

    n_med = nt.nodes.new("ShaderNodeTexNoise")
    n_med.inputs["Scale"].default_value = 4.2
    n_med.inputs["Detail"].default_value = 10.0
    n_med.inputs["Roughness"].default_value = 0.78
    nt.links.new(tc.outputs["Object"], n_med.inputs["Vector"])

    n_flock = nt.nodes.new("ShaderNodeTexNoise")
    n_flock.inputs["Scale"].default_value = 28.0
    n_flock.inputs["Detail"].default_value = 12.0
    n_flock.inputs["Roughness"].default_value = 0.88
    nt.links.new(tc.outputs["Object"], n_flock.inputs["Vector"])

    # Rich dark earthy moss-turf & peat soil palette (matches ref/big.png tabletop)
    moss_ramp = nt.nodes.new("ShaderNodeValToRGB")
    moss_ramp.color_ramp.elements[0].position = 0.22
    moss_ramp.color_ramp.elements[0].color = (0.020, 0.018, 0.010, 1.0)  # rich dark wet soil
    e1 = moss_ramp.color_ramp.elements.new(0.48)
    e1.color = (0.044, 0.056, 0.015, 1.0)  # deep earthy forest moss
    e2 = moss_ramp.color_ramp.elements.new(0.74)
    e2.color = (0.088, 0.102, 0.024, 1.0)  # warm olive turf
    moss_ramp.color_ramp.elements[3].position = 0.92
    moss_ramp.color_ramp.elements[3].color = (0.140, 0.145, 0.038, 1.0)  # dry moss highlight
    nt.links.new(n_med.outputs["Fac"], moss_ramp.inputs["Fac"])

    # Mottled dusty grey-brown limestone scree/plaster for rocky slopes
    rock_ramp = nt.nodes.new("ShaderNodeValToRGB")
    rock_ramp.color_ramp.elements[0].position = 0.20
    rock_ramp.color_ramp.elements[0].color = (0.052, 0.046, 0.036, 1.0)
    e_r = rock_ramp.color_ramp.elements.new(0.55)
    e_r.color = (0.115, 0.102, 0.082, 1.0)
    rock_ramp.color_ramp.elements[2].position = 0.85
    rock_ramp.color_ramp.elements[2].color = (0.195, 0.175, 0.142, 1.0)
    nt.links.new(n_med.outputs["Fac"], rock_ramp.inputs["Fac"])

    # Slope mask from Normal Z (steeper -> more rocky plaster)
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])

    slope_map = nt.nodes.new("ShaderNodeMapRange")
    slope_map.inputs["From Min"].default_value = 0.76
    slope_map.inputs["From Max"].default_value = 0.96
    slope_map.inputs["To Min"].default_value = 1.0
    slope_map.inputs["To Max"].default_value = 0.0
    nt.links.new(sep_n.outputs["Z"], slope_map.inputs["Value"])

    # Combine slope with macro rock patches (variant 1 is much rockier)
    patch_bias = nt.nodes.new("ShaderNodeMapRange")
    patch_bias.inputs["From Min"].default_value = 0.34 if variant == 1 else 0.56
    patch_bias.inputs["From Max"].default_value = 0.66 if variant == 1 else 0.84
    patch_bias.inputs["To Min"].default_value = 0.0
    patch_bias.inputs["To Max"].default_value = 0.92 if variant == 1 else 0.42
    nt.links.new(n_macro.outputs["Fac"], patch_bias.inputs["Value"])

    rock_fac = nt.nodes.new("ShaderNodeMath")
    rock_fac.operation = "MAXIMUM"
    rock_fac.use_clamp = True
    nt.links.new(slope_map.outputs["Result"], rock_fac.inputs[0])
    nt.links.new(patch_bias.outputs["Result"], rock_fac.inputs[1])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    nt.links.new(rock_fac.outputs["Value"], mix_col.inputs["Factor"])
    nt.links.new(moss_ramp.outputs["Color"], mix_col.inputs["A"])
    nt.links.new(rock_ramp.outputs["Color"], mix_col.inputs["B"])

    # Fine gritty micro-speckle darkening so turf never looks smooth
    speck = nt.nodes.new("ShaderNodeMapRange")
    speck.inputs["From Min"].default_value = 0.25
    speck.inputs["From Max"].default_value = 0.78
    speck.inputs["To Min"].default_value = 0.58
    speck.inputs["To Max"].default_value = 1.18
    nt.links.new(n_flock.outputs["Fac"], speck.inputs["Value"])

    mix_sp = nt.nodes.new("ShaderNodeMix")
    mix_sp.data_type = "RGBA"
    mix_sp.blend_type = "MULTIPLY"
    mix_sp.inputs["Factor"].default_value = 0.85
    nt.links.new(mix_col.outputs["Result"], mix_sp.inputs["A"])
    nt.links.new(speck.outputs["Result"], mix_sp.inputs["B"])

    # Strong AO crevice darkening around rocks & moss
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.55
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.78
    nt.links.new(mix_sp.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(ao.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Roughness", 0.94)
    _set_input(bsdf, "Specular IOR Level", 0.16)
    _set_input(bsdf, "Sheen Weight", 0.35)

    # Tactile crusty flock + grit bump
    bump_mix = nt.nodes.new("ShaderNodeMix")
    bump_mix.data_type = "FLOAT"
    bump_mix.inputs["Factor"].default_value = 0.62
    nt.links.new(n_med.outputs["Fac"], bump_mix.inputs["A"])
    nt.links.new(n_flock.outputs["Fac"], bump_mix.inputs["B"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.82
    bump.inputs["Distance"].default_value = 0.055
    nt.links.new(bump_mix.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _mat_moss_tuft(prefix):
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_moss")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    oinfo = nt.nodes.new("ShaderNodeObjectInfo")

    n_fib = nt.nodes.new("ShaderNodeTexNoise")
    n_fib.inputs["Scale"].default_value = 38.0
    n_fib.inputs["Detail"].default_value = 12.0
    n_fib.inputs["Roughness"].default_value = 0.90
    nt.links.new(tc.outputs["Object"], n_fib.inputs["Vector"])

    # Vary hue/brightness per instanced moss tuft via Object Info Random
    comb = nt.nodes.new("ShaderNodeMix")
    comb.data_type = "FLOAT"
    comb.inputs["Factor"].default_value = 0.42
    nt.links.new(n_fib.outputs["Fac"], comb.inputs["A"])
    nt.links.new(oinfo.outputs["Random"], comb.inputs["B"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.16
    ramp.color_ramp.elements[0].color = (0.025, 0.042, 0.010, 1.0)
    e1 = ramp.color_ramp.elements.new(0.46)
    e1.color = (0.078, 0.112, 0.022, 1.0)
    e2 = ramp.color_ramp.elements.new(0.74)
    e2.color = (0.145, 0.175, 0.036, 1.0)
    ramp.color_ramp.elements[3].position = 0.92
    ramp.color_ramp.elements[3].color = (0.215, 0.215, 0.058, 1.0)
    nt.links.new(comb.outputs["Result"], ramp.inputs["Fac"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 6
    ao.inputs["Distance"].default_value = 0.22
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.72
    nt.links.new(ramp.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(ao.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Roughness", 0.96)
    _set_input(bsdf, "Specular IOR Level", 0.12)
    _set_input(bsdf, "Sheen Weight", 0.85)
    _set_input(bsdf, "Sheen Roughness", 0.72)
    _set_input(bsdf, "Sheen Tint", (0.45, 0.50, 0.18, 1.0))

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.92
    bump.inputs["Distance"].default_value = 0.028
    nt.links.new(n_fib.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _mat_dry_grass(prefix):
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_grass")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    oinfo = nt.nodes.new("ShaderNodeObjectInfo")

    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])

    # Height along blade (darker near root, golden dry tip) + per-instance random
    h_map = nt.nodes.new("ShaderNodeMapRange")
    h_map.inputs["From Min"].default_value = 0.0
    h_map.inputs["From Max"].default_value = 0.26
    h_map.inputs["To Min"].default_value = 0.15
    h_map.inputs["To Max"].default_value = 0.90
    nt.links.new(sep.outputs["Z"], h_map.inputs["Value"])

    mix_r = nt.nodes.new("ShaderNodeMix")
    mix_r.data_type = "FLOAT"
    mix_r.inputs["Factor"].default_value = 0.35
    nt.links.new(h_map.outputs["Result"], mix_r.inputs["A"])
    nt.links.new(oinfo.outputs["Random"], mix_r.inputs["B"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.15
    ramp.color_ramp.elements[0].color = (0.095, 0.088, 0.036, 1.0)
    e1 = ramp.color_ramp.elements.new(0.55)
    e1.color = (0.245, 0.205, 0.088, 1.0)
    ramp.color_ramp.elements[2].position = 0.90
    ramp.color_ramp.elements[2].color = (0.375, 0.315, 0.155, 1.0)
    nt.links.new(mix_r.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Roughness", 0.88)
    _set_input(bsdf, "Sheen Weight", 0.45)
    _set_input(bsdf, "Subsurface Weight", 0.12)
    _set_input(bsdf, "Subsurface Scale", 0.015)

    return mat


def _mat_plaster_limestone(prefix, suffix="rock", seed=1, dust_warmth=0.5):
    """Hand-painted plaster limestone for pebbles, boulders, cave face, stone wall."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_{suffix}")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    oinfo = nt.nodes.new("ShaderNodeObjectInfo")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # Horizontal geological strata + mottled hand-painted plaster wash
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.1, 1.1, 3.4)
    mapping.inputs["Location"].default_value = (seed * 3.1, seed * 1.7, 0.0)
    nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])

    n_wash = nt.nodes.new("ShaderNodeTexNoise")
    n_wash.inputs["Scale"].default_value = 2.4
    n_wash.inputs["Detail"].default_value = 10.0
    n_wash.inputs["Roughness"].default_value = 0.72
    n_wash.inputs["Distortion"].default_value = 0.65
    nt.links.new(mapping.outputs["Vector"], n_wash.inputs["Vector"])

    # Subtle geological sedimentary strata bands (organic, hand-painted feel)
    w_strata = nt.nodes.new("ShaderNodeTexWave")
    w_strata.wave_type = "BANDS"
    w_strata.bands_direction = "Z"
    w_strata.inputs["Scale"].default_value = 0.75
    w_strata.inputs["Distortion"].default_value = 11.0
    w_strata.inputs["Detail"].default_value = 6.0
    nt.links.new(mapping.outputs["Vector"], w_strata.inputs["Vector"])

    # Fine chalky plaster stipple / brush grain
    n_plaster = nt.nodes.new("ShaderNodeTexNoise")
    n_plaster.inputs["Scale"].default_value = 32.0
    n_plaster.inputs["Detail"].default_value = 10.0
    n_plaster.inputs["Roughness"].default_value = 0.86
    nt.links.new(tc.outputs["Object"], n_plaster.inputs["Vector"])

    # Combine mottled wash + gentle strata + per-object paint variation
    mix_ws = nt.nodes.new("ShaderNodeMix")
    mix_ws.data_type = "FLOAT"
    mix_ws.inputs["Factor"].default_value = 0.10
    nt.links.new(n_wash.outputs["Fac"], mix_ws.inputs["A"])
    nt.links.new(w_strata.outputs["Fac"], mix_ws.inputs["B"])

    mix_v = nt.nodes.new("ShaderNodeMix")
    mix_v.data_type = "FLOAT"
    mix_v.inputs["Factor"].default_value = 0.36
    nt.links.new(mix_ws.outputs["Result"], mix_v.inputs["A"])
    nt.links.new(oinfo.outputs["Random"], mix_v.inputs["B"])

    # Zagros grey-brown limestone painted-plaster palette
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.18
    ramp.color_ramp.elements[0].color = (
        0.072 + 0.025 * dust_warmth,
        0.068 + 0.020 * dust_warmth,
        0.062,
        1.0,
    )
    e1 = ramp.color_ramp.elements.new(0.52)
    e1.color = (
        0.165 + 0.042 * dust_warmth,
        0.152 + 0.034 * dust_warmth,
        0.132,
        1.0,
    )
    ramp.color_ramp.elements[2].position = 0.85
    ramp.color_ramp.elements[2].color = (
        0.295 + 0.045 * dust_warmth,
        0.272 + 0.038 * dust_warmth,
        0.232,
        1.0,
    )
    nt.links.new(mix_v.outputs["Result"], ramp.inputs["Fac"])

    # Dry-brushed pale plaster highlights on raised edges
    pt_ramp = nt.nodes.new("ShaderNodeValToRGB")
    pt_ramp.color_ramp.elements[0].position = 0.510
    pt_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    pt_ramp.color_ramp.elements[1].position = 0.562
    pt_ramp.color_ramp.elements[1].color = (0.45, 0.45, 0.45, 1.0)
    nt.links.new(geom.outputs["Pointiness"], pt_ramp.inputs["Fac"])

    mix_dry = nt.nodes.new("ShaderNodeMix")
    mix_dry.data_type = "RGBA"
    mix_dry.inputs["B"].default_value = (0.42, 0.39, 0.33, 1.0)
    nt.links.new(pt_ramp.outputs["Color"], mix_dry.inputs["Factor"])
    nt.links.new(ramp.outputs["Color"], mix_dry.inputs["A"])

    # Dark umber wash in crevices via AO
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.60
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.82
    nt.links.new(mix_dry.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(ao.outputs["Color"], mix_ao.inputs["B"])

    # Olive moss dusting on upward-facing rock ledges
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
    up_map = nt.nodes.new("ShaderNodeMapRange")
    up_map.inputs["From Min"].default_value = 0.64
    up_map.inputs["From Max"].default_value = 0.94
    up_map.inputs["To Min"].default_value = 0.0
    up_map.inputs["To Max"].default_value = 0.55
    nt.links.new(sep_n.outputs["Z"], up_map.inputs["Value"])

    moss_mul = nt.nodes.new("ShaderNodeMath")
    moss_mul.operation = "MULTIPLY"
    nt.links.new(up_map.outputs["Result"], moss_mul.inputs[0])
    nt.links.new(n_wash.outputs["Fac"], moss_mul.inputs[1])

    mix_moss = nt.nodes.new("ShaderNodeMix")
    mix_moss.data_type = "RGBA"
    mix_moss.inputs["B"].default_value = (0.078, 0.098, 0.028, 1.0)
    nt.links.new(moss_mul.outputs["Value"], mix_moss.inputs["Factor"])
    nt.links.new(mix_ao.outputs["Result"], mix_moss.inputs["A"])
    nt.links.new(mix_moss.outputs["Result"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Roughness", 0.93)
    _set_input(bsdf, "Specular IOR Level", 0.18)

    # Tactile hand-carved plaster + strata + chalk porosity bump
    b1 = nt.nodes.new("ShaderNodeMix")
    b1.data_type = "FLOAT"
    b1.inputs["Factor"].default_value = 0.42
    nt.links.new(mix_ws.outputs["Result"], b1.inputs["A"])
    nt.links.new(n_plaster.outputs["Fac"], b1.inputs["B"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.68
    bump.inputs["Distance"].default_value = 0.042
    nt.links.new(b1.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _mat_zagros_ridge(prefix, layer_idx=0):
    """Sculpted miniature mountain ridge material with gully snow streaks & atmospheric haze."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_ridge_{layer_idx}")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep_p.inputs["Vector"])
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])

    # Steep diagonal Zagros gully streaks for snow veins (not frosted caps!)
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value = (0.0, 0.45 if layer_idx % 2 == 0 else -0.40, 0.0)
    mapping.inputs["Scale"].default_value = (2.6, 0.85, 0.42)
    nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])

    n_streak = nt.nodes.new("ShaderNodeTexNoise")
    n_streak.inputs["Scale"].default_value = 1.65
    n_streak.inputs["Detail"].default_value = 9.0
    n_streak.inputs["Roughness"].default_value = 0.68
    n_streak.inputs["Distortion"].default_value = 1.35
    nt.links.new(mapping.outputs["Vector"], n_streak.inputs["Vector"])

    n_rock = nt.nodes.new("ShaderNodeTexNoise")
    n_rock.inputs["Scale"].default_value = 3.2
    n_rock.inputs["Detail"].default_value = 10.0
    n_rock.inputs["Roughness"].default_value = 0.76
    nt.links.new(tc.outputs["Object"], n_rock.inputs["Vector"])

    # Atmospheric fade per ridge layer (closer = dark rocky brown-slate, farther = misty slate blue-grey)
    haze_t = layer_idx * 0.44
    rock_dark = (
        0.075 + 0.045 * haze_t,
        0.078 + 0.055 * haze_t,
        0.088 + 0.085 * haze_t,
        1.0,
    )
    rock_light = (
        0.185 + 0.045 * haze_t,
        0.180 + 0.060 * haze_t,
        0.175 + 0.095 * haze_t,
        1.0,
    )
    snow_col = (
        0.72 - 0.12 * haze_t,
        0.74 - 0.10 * haze_t,
        0.78 - 0.04 * haze_t,
        1.0,
    )

    rock_ramp = nt.nodes.new("ShaderNodeValToRGB")
    rock_ramp.color_ramp.elements[0].position = 0.22
    rock_ramp.color_ramp.elements[0].color = rock_dark
    rock_ramp.color_ramp.elements[1].position = 0.80
    rock_ramp.color_ramp.elements[1].color = rock_light
    nt.links.new(n_rock.outputs["Fac"], rock_ramp.inputs["Fac"])

    # Snow streaks: sharp streaky gullies concentrated on mid-upper elevations
    z_min = 0.85 + layer_idx * 0.55
    z_max = 3.1 + layer_idx * 1.15
    z_map = nt.nodes.new("ShaderNodeMapRange")
    z_map.inputs["From Min"].default_value = z_min
    z_map.inputs["From Max"].default_value = z_max
    nt.links.new(sep_p.outputs["Z"], z_map.inputs["Value"])

    # Narrow streaky noise band (only high-value diagonal streaks become snow!)
    streak_ramp = nt.nodes.new("ShaderNodeValToRGB")
    streak_ramp.color_ramp.elements[0].position = 0.48
    streak_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    streak_ramp.color_ramp.elements[1].position = 0.66
    streak_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(n_streak.outputs["Fac"], streak_ramp.inputs["Fac"])

    snow_mul = nt.nodes.new("ShaderNodeMath")
    snow_mul.operation = "MULTIPLY"
    nt.links.new(z_map.outputs["Result"], snow_mul.inputs[0])
    nt.links.new(streak_ramp.outputs["Color"], snow_mul.inputs[1])

    # Also allow delicate crest dusting on very top ridges
    crest_ramp = nt.nodes.new("ShaderNodeValToRGB")
    crest_ramp.color_ramp.elements[0].position = 0.84
    crest_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    crest_ramp.color_ramp.elements[1].position = 0.98
    crest_ramp.color_ramp.elements[1].color = (0.65, 0.65, 0.65, 1.0)
    nt.links.new(z_map.outputs["Result"], crest_ramp.inputs["Fac"])

    snow_comb = nt.nodes.new("ShaderNodeMath")
    snow_comb.operation = "MAXIMUM"
    snow_comb.use_clamp = True
    nt.links.new(snow_mul.outputs["Value"], snow_comb.inputs[0])
    nt.links.new(crest_ramp.outputs["Color"], snow_comb.inputs[1])

    mix_snow = nt.nodes.new("ShaderNodeMix")
    mix_snow.data_type = "RGBA"
    mix_snow.inputs["B"].default_value = snow_col
    nt.links.new(snow_comb.outputs["Value"], mix_snow.inputs["Factor"])
    nt.links.new(rock_ramp.outputs["Color"], mix_snow.inputs["A"])
    nt.links.new(mix_snow.outputs["Result"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Roughness", 0.93)
    _set_input(bsdf, "Specular IOR Level", 0.16)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.68
    bump.inputs["Distance"].default_value = 0.07
    nt.links.new(n_rock.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _mat_painted_backdrop(prefix):
    """Curved hand-painted grey-blue overcast studio backdrop with visible brush clouds."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_backdrop")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    # Horizontal broad painted brush strokes for clouds
    map_cloud = nt.nodes.new("ShaderNodeMapping")
    map_cloud.inputs["Scale"].default_value = (1.6, 1.0, 4.4)
    nt.links.new(tc.outputs["Generated"], map_cloud.inputs["Vector"])

    n_cloud = nt.nodes.new("ShaderNodeTexNoise")
    n_cloud.inputs["Scale"].default_value = 2.8
    n_cloud.inputs["Detail"].default_value = 7.0
    n_cloud.inputs["Roughness"].default_value = 0.64
    n_cloud.inputs["Distortion"].default_value = 1.05
    nt.links.new(map_cloud.outputs["Vector"], n_cloud.inputs["Vector"])

    # Finer visible bristle/brushstroke texture
    map_brush = nt.nodes.new("ShaderNodeMapping")
    map_brush.inputs["Scale"].default_value = (3.0, 1.0, 22.0)
    nt.links.new(tc.outputs["Generated"], map_brush.inputs["Vector"])

    n_brush = nt.nodes.new("ShaderNodeTexNoise")
    n_brush.inputs["Scale"].default_value = 14.0
    n_brush.inputs["Detail"].default_value = 8.0
    n_brush.inputs["Roughness"].default_value = 0.72
    nt.links.new(map_brush.outputs["Vector"], n_brush.inputs["Vector"])

    # Deeper moody slate grey-blue sky gradient matching ref/big.png
    sky_grad = nt.nodes.new("ShaderNodeValToRGB")
    sky_grad.color_ramp.elements[0].position = 0.06
    sky_grad.color_ramp.elements[0].color = (0.28, 0.32, 0.37, 1.0)
    e1 = sky_grad.color_ramp.elements.new(0.42)
    e1.color = (0.145, 0.185, 0.240, 1.0)
    sky_grad.color_ramp.elements[2].position = 0.90
    sky_grad.color_ramp.elements[2].color = (0.085, 0.115, 0.165, 1.0)
    nt.links.new(sep.outputs["Z"], sky_grad.inputs["Fac"])

    # Painted cloudy brush billows
    cloud_ramp = nt.nodes.new("ShaderNodeValToRGB")
    cloud_ramp.color_ramp.elements[0].position = 0.36
    cloud_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    cloud_ramp.color_ramp.elements[1].position = 0.72
    cloud_ramp.color_ramp.elements[1].color = (0.72, 0.72, 0.72, 1.0)
    nt.links.new(n_cloud.outputs["Fac"], cloud_ramp.inputs["Fac"])

    cloud_brush = nt.nodes.new("ShaderNodeMath")
    cloud_brush.operation = "MULTIPLY"
    nt.links.new(cloud_ramp.outputs["Color"], cloud_brush.inputs[0])
    nt.links.new(n_brush.outputs["Fac"], cloud_brush.inputs[1])

    cloud_fac = nt.nodes.new("ShaderNodeMath")
    cloud_fac.operation = "MULTIPLY_ADD"
    cloud_fac.use_clamp = True
    cloud_fac.inputs[1].default_value = 0.68
    nt.links.new(cloud_ramp.outputs["Color"], cloud_fac.inputs[0])
    nt.links.new(cloud_brush.outputs["Value"], cloud_fac.inputs[2])

    mix_sky = nt.nodes.new("ShaderNodeMix")
    mix_sky.data_type = "RGBA"
    mix_sky.inputs["B"].default_value = (0.38, 0.42, 0.47, 1.0)
    nt.links.new(cloud_fac.outputs["Value"], mix_sky.inputs["Factor"])
    nt.links.new(sky_grad.outputs["Color"], mix_sky.inputs["A"])

    nt.links.new(mix_sky.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(mix_sky.outputs["Result"], bsdf.inputs["Emission Color"])
    _set_input(bsdf, "Emission Strength", 0.24)
    _set_input(bsdf, "Roughness", 0.96)
    _set_input(bsdf, "Specular IOR Level", 0.04)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.025
    nt.links.new(n_brush.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _mat_cotton_mist(prefix):
    """Soft wispy teased cotton-wool mist shader (fast, clean in Cycles at 32 samples)."""
    mat, nt, bsdf, out = _new_material(f"{prefix}_mat_mist")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.46

    # Horizontally pulled cotton-wool fibers
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (0.65, 1.0, 2.2)
    nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])

    n_wisp = nt.nodes.new("ShaderNodeTexNoise")
    n_wisp.inputs["Scale"].default_value = 2.8
    n_wisp.inputs["Detail"].default_value = 9.0
    n_wisp.inputs["Roughness"].default_value = 0.76
    n_wisp.inputs["Distortion"].default_value = 1.6
    nt.links.new(mapping.outputs["Vector"], n_wisp.inputs["Vector"])

    # Soft edge feathering: (1 - Facing)^2.2 -> delicate airy wisps, never solid wall
    inv_f = nt.nodes.new("ShaderNodeMath")
    inv_f.operation = "SUBTRACT"
    inv_f.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv_f.inputs[1])

    edge_pow = nt.nodes.new("ShaderNodeMath")
    edge_pow.operation = "POWER"
    edge_pow.inputs[1].default_value = 2.25
    nt.links.new(inv_f.outputs["Value"], edge_pow.inputs[0])

    # Delicate teased cotton-wool density (airy & semi-translucent!)
    wisp_ramp = nt.nodes.new("ShaderNodeValToRGB")
    wisp_ramp.color_ramp.elements[0].position = 0.34
    wisp_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    wisp_ramp.color_ramp.elements[1].position = 0.78
    wisp_ramp.color_ramp.elements[1].color = (0.48, 0.48, 0.48, 1.0)
    nt.links.new(n_wisp.outputs["Fac"], wisp_ramp.inputs["Fac"])

    alpha_mul = nt.nodes.new("ShaderNodeMath")
    alpha_mul.operation = "MULTIPLY"
    alpha_mul.use_clamp = True
    nt.links.new(edge_pow.outputs["Value"], alpha_mul.inputs[0])
    nt.links.new(wisp_ramp.outputs["Color"], alpha_mul.inputs[1])

    _set_input(bsdf, "Base Color", (0.84, 0.86, 0.88, 1.0))
    _set_input(bsdf, "Roughness", 0.96)
    _set_input(bsdf, "Specular IOR Level", 0.04)
    _set_input(bsdf, "Sheen Weight", 0.95)
    _set_input(bsdf, "Sheen Roughness", 0.82)
    _set_input(bsdf, "Subsurface Weight", 0.45)
    _set_input(bsdf, "Subsurface Scale", 0.25)
    _set_input(bsdf, "Emission Color", (0.76, 0.79, 0.83, 1.0))
    _set_input(bsdf, "Emission Strength", 0.05)

    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(alpha_mul.outputs["Value"], mix_sh.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(bsdf.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    return mat


# ---------------------------------------------------------------------------
# Reusable miniature natural geometry builders
# ---------------------------------------------------------------------------

def _create_moss_clump_mesh(mesh_name, mat, seed):
    """Plush, irregular miniature flock/lichen moss pad made of organic bumpy tufts."""
    rng = random.Random(seed)
    bm = bmesh.new()
    n_lobes = rng.randint(5, 8)
    for k in range(n_lobes):
        ox = rng.uniform(-0.18, 0.18)
        oy = rng.uniform(-0.18, 0.18)
        r = rng.uniform(0.055, 0.115)
        rz = r * rng.uniform(0.32, 0.62)
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        for v in ret["verts"]:
            p = v.co
            jit = 0.72 + 0.56 * _fbm2(p.x * 2.8 + k * 7.3, p.y * 2.8 + p.z * 1.9, seed=seed + k, octaves=2)
            v.co = Vector((
                ox + p.x * r * jit,
                oy + p.y * r * jit,
                max(-0.025, p.z * rz * jit + rz * 0.28),
            ))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.materials.append(mat)
    mesh.update()
    return mesh


def _create_grass_tuft_mesh(mesh_name, mat, seed):
    rng = random.Random(seed)
    bm = bmesh.new()
    n_blades = rng.randint(9, 13)
    for k in range(n_blades):
        ang = (2.0 * math.pi * k / n_blades) + rng.uniform(-0.28, 0.28)
        lean = rng.uniform(0.07, 0.19)
        h = rng.uniform(0.14, 0.30)
        w = rng.uniform(0.010, 0.017)
        rx = rng.uniform(-0.04, 0.04)
        ry = rng.uniform(-0.04, 0.04)
        dx = math.cos(ang)
        dy = math.sin(ang)
        px = -dy
        py = dx

        # 3-segment gracefully arching grass blade (6 tris per blade)
        levels = [
            (0.00, 0.00, 1.00),
            (0.38, 0.22, 0.78),
            (0.75, 0.62, 0.42),
            (1.00, 1.00, 0.00),
        ]
        prev = None
        for frac_z, frac_out, frac_w in levels:
            cx = rx + dx * lean * frac_out
            cy = ry + dy * lean * frac_out
            cz = h * frac_z - 0.01
            if frac_w <= 0.01:
                tip = bm.verts.new((cx, cy, cz))
                if prev is not None:
                    bm.faces.new((prev[0], prev[1], tip))
            else:
                v0 = bm.verts.new((cx - px * w * frac_w, cy - py * w * frac_w, cz))
                v1 = bm.verts.new((cx + px * w * frac_w, cy + py * w * frac_w, cz))
                if prev is not None:
                    bm.faces.new((prev[0], prev[1], v1, v0))
                prev = (v0, v1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.materials.append(mat)
    mesh.update()
    return mesh


def _create_rock_bmesh(radius_xyz, seed=1, subdivs=3, stratify=0.35):
    """Build a sculpted painted-plaster limestone rock/pebble/boulder."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdivs, radius=1.0)
    rx, ry, rz = radius_xyz
    rng = random.Random(seed)
    # Random angular fracture planes for natural chiselled limestone ledges
    planes = []
    for _ in range(7):
        n = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.5, 1.0))).normalized()
        d = rng.uniform(0.64, 0.88)
        planes.append((n, d))

    for v in bm.verts:
        p = v.co.copy()
        # Broad + medium craggy plaster displacement
        n1 = _fbm2(p.x * 1.8 + p.z * 0.8, p.y * 1.8 - p.z * 0.6, seed=seed, octaves=4)
        n2 = _ridged2(p.x * 3.2 - p.y * 1.1, p.z * 3.2 + p.x * 0.7, seed=seed + 17, octaves=3)
        # Stepped Zagros limestone bedding strata
        strata = math.sin(p.z * 11.0 + n1 * 2.6) * stratify * 0.16
        rad = 0.92 + 0.24 * n1 + 0.14 * n2 + strata
        p *= rad
        # Gently flatten against fracture planes (sculpted rock faces)
        for pn, pd in planes:
            proj = p.dot(pn)
            if proj > pd:
                p -= pn * ((proj - pd) * 0.58)
        # Flatten underside slightly so boulders seat firmly into terrain
        if p.z < -0.45:
            p.z = -0.45 + (p.z + 0.45) * 0.30
        v.co = Vector((p.x * rx, p.y * ry, p.z * rz))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _create_pebble_mesh(mesh_name, mat, seed):
    rng = random.Random(seed)
    bm = _create_rock_bmesh(
        (rng.uniform(0.055, 0.105), rng.uniform(0.045, 0.090), rng.uniform(0.030, 0.058)),
        seed=seed,
        subdivs=2,
        stratify=0.18,
    )
    mesh = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.materials.append(mat)
    mesh.update()
    return mesh


def _ground_height_fn(x, y, variant=0):
    """Deterministic ground height function for `build_mountain_set`.

    Strictly keeps |z| < 0.05 for |x| < 3 and |y| < 2.
    """
    seed = 101 if variant == 0 else 211
    # Distance outside the central flat actor stage (|x| < 3, |y| < 2)
    dx = max(0.0, abs(x) - 2.95)
    dy = max(0.0, abs(y) - 1.95)
    dist_out = math.hypot(dx, dy)
    stage_blend = _smoothstep(0.0, 2.2, dist_out)

    # Gentle micro-undulation inside stage (strictly <= +/-0.035)
    micro = 0.030 * _fbm2(x * 0.45, y * 0.45, seed=seed + 7, octaves=3)

    # Outer gentle rocky relief
    relief = 0.48 * _fbm2(x * 0.22, y * 0.24, seed=seed, octaves=4)
    # Slight natural rise toward the back ridge (y > 3.0) and side flanks (|x| > 4.5)
    back_rise = _smoothstep(2.6, 8.8, y) * (0.95 if variant == 0 else 1.35)
    side_rise = _smoothstep(3.8, 8.8, abs(x)) * (0.55 if variant == 0 else 1.05)

    extra = 0.0
    if variant == 1:
        # Rockier stepped scree terraces & rising back-left cliff shoulder around (-4.5, 4.8)
        scree = 0.28 * _ridged2(x * 0.35, y * 0.35, seed=seed + 19, octaves=3)
        cave_d = math.hypot((x + 4.4) * 0.55, (y - 4.8) * 0.65)
        cave_shoulder = (1.0 - _smoothstep(0.0, 2.8, cave_d)) * 1.15
        extra = scree + cave_shoulder

    z = micro + stage_blend * (relief + back_rise + side_rise + extra)

    # Hard guarantee for actor stage flatness: |z| <= 0.045 inside |x| < 3, |y| < 2
    if abs(x) < 3.0 and abs(y) < 2.0:
        z = max(-0.045, min(0.045, z))
    return z


# ---------------------------------------------------------------------------
# 6. Mountain Set (variant 0 = open grassy ridge, variant 1 = rockier high pass)
# ---------------------------------------------------------------------------

def build_mountain_set(name="mountain_set", variant=0):
    """Build a miniature tabletop Zagros mountain set.

    Ground is 18 x 14 (nearly flat |z|<0.05 for |x|<3, |y|<2), populated with
    instanced moss, dry grass tufts, pebbles, boulders, 3 layers of sculpted
    Zagros ridges at y=6..11 with snow streaks, a curved painted cloudy backdrop
    at y=13, and soft white cotton-wool mist clumps at y=4..7.

    variant=0: open grassy ridge
    variant=1: rockier high pass with more boulders and a cave-like rock face at back left
    """
    variant = 1 if int(variant) == 1 else 0
    rng = random.Random(6001 + variant * 997)
    root = _make_root(name)
    col = _get_collection()

    # Materials
    mat_ground = _mat_mountain_ground(name, variant=variant)
    mat_moss = _mat_moss_tuft(name)
    mat_grass = _mat_dry_grass(name)
    mat_rock = _mat_plaster_limestone(name, suffix="boulder", seed=12 + variant * 7, dust_warmth=0.55)
    mat_pebble = _mat_plaster_limestone(name, suffix="pebble", seed=31 + variant * 5, dust_warmth=0.45)
    mat_backdrop = _mat_painted_backdrop(name)
    mat_mist = _mat_cotton_mist(name)

    # --- 6A. Ground Terrain (18 x 14: x in [-9, 9], y in [-4.5, 9.5]) ---
    bm_g = bmesh.new()
    nx, ny = 104, 82
    x0, x1 = -9.0, 9.0
    y0, y1 = -4.5, 9.5
    grid = []
    for iy in range(ny + 1):
        ty = iy / ny
        y = y0 + (y1 - y0) * ty
        row = []
        for ix in range(nx + 1):
            tx = ix / nx
            x = x0 + (x1 - x0) * tx
            z = _ground_height_fn(x, y, variant=variant)
            row.append(bm_g.verts.new((x, y, z)))
        grid.append(row)

    for iy in range(ny):
        for ix in range(nx):
            bm_g.faces.new((
                grid[iy][ix],
                grid[iy][ix + 1],
                grid[iy + 1][ix + 1],
                grid[iy + 1][ix],
            ))
    _finalize_mesh_obj(f"{name}_ground", bm_g, parent=root, mat=mat_ground, smooth=True, col=col)

    # --- 6B. Instanced Moss Tufts (rich plush stop-motion mossy tabletop carpet) ---
    moss_meshes = [
        _create_moss_clump_mesh(f"{name}_moss_mesh_{k}", mat_moss, seed=700 + k * 23 + variant * 11)
        for k in range(4)
    ]
    n_moss = 520 if variant == 0 else 260
    for i in range(n_moss):
        x = rng.uniform(-7.8, 7.8)
        y = rng.uniform(-3.8, 5.8)
        in_stage = abs(x) < 2.6 and abs(y) < 1.5
        if in_stage and rng.random() < (0.28 if variant == 0 else 0.60):
            continue
        z = _ground_height_fn(x, y, variant=variant)
        mesh = moss_meshes[i % len(moss_meshes)]
        obj = bpy.data.objects.new(f"{name}_moss_{i:03d}", mesh)
        s = rng.uniform(0.75, 1.65) if not in_stage else rng.uniform(0.55, 1.05)
        obj.location = (x, y, z - 0.015)
        obj.rotation_euler = (
            rng.uniform(-0.14, 0.14),
            rng.uniform(-0.14, 0.14),
            rng.uniform(0.0, math.tau),
        )
        obj.scale = (s * rng.uniform(0.85, 1.40), s * rng.uniform(0.85, 1.40), s * rng.uniform(0.55, 1.0))
        col.objects.link(obj)
        obj.parent = root

    # --- 6C. Instanced Dry Grass Tufts ---
    grass_meshes = [
        _create_grass_tuft_mesh(f"{name}_grass_mesh_{k}", mat_grass, seed=820 + k * 29 + variant * 13)
        for k in range(3)
    ]
    n_grass = 175 if variant == 0 else 95
    for i in range(n_grass):
        x = rng.uniform(-7.5, 7.5)
        y = rng.uniform(-3.4, 5.6)
        in_stage = abs(x) < 2.4 and abs(y) < 1.4
        if in_stage and rng.random() < 0.72:
            continue
        z = _ground_height_fn(x, y, variant=variant)
        mesh = grass_meshes[i % len(grass_meshes)]
        obj = bpy.data.objects.new(f"{name}_grass_{i:03d}", mesh)
        s = rng.uniform(0.75, 1.45) if not in_stage else rng.uniform(0.55, 0.85)
        obj.location = (x, y, z - 0.01)
        obj.rotation_euler = (
            rng.uniform(-0.12, 0.12),
            rng.uniform(-0.12, 0.12),
            rng.uniform(0.0, math.tau),
        )
        obj.scale = (s, s, s * rng.uniform(0.85, 1.25))
        col.objects.link(obj)
        obj.parent = root

    # --- 6D. Instanced Pebbles ---
    pebble_meshes = [
        _create_pebble_mesh(f"{name}_pebble_mesh_{k}", mat_pebble, seed=910 + k * 37 + variant * 17)
        for k in range(5)
    ]
    n_pebbles = 130 if variant == 0 else 230
    for i in range(n_pebbles):
        x = rng.uniform(-7.4, 7.4)
        y = rng.uniform(-3.6, 5.6)
        z = _ground_height_fn(x, y, variant=variant)
        mesh = pebble_meshes[i % len(pebble_meshes)]
        obj = bpy.data.objects.new(f"{name}_pebble_{i:03d}", mesh)
        s = rng.uniform(0.55, 1.75) if variant == 1 else rng.uniform(0.45, 1.35)
        if abs(x) < 2.6 and abs(y) < 1.6:
            s *= 0.65
        obj.location = (x, y, z + 0.005)
        obj.rotation_euler = (
            rng.uniform(-0.4, 0.4),
            rng.uniform(-0.4, 0.4),
            rng.uniform(0.0, math.tau),
        )
        obj.scale = (s, s * rng.uniform(0.75, 1.25), s * rng.uniform(0.65, 1.1))
        col.objects.link(obj)
        obj.parent = root

    # --- 6E. Sculpted Limestone Boulders ---
    if variant == 0:
        boulder_specs = [
            (-5.4,  2.8, (0.85, 0.68, 0.58)),
            (-4.2,  3.8, (0.62, 0.54, 0.45)),
            (-6.5, -0.8, (0.95, 0.72, 0.62)),
            ( 4.6,  2.5, (0.92, 0.75, 0.66)),
            ( 5.8,  3.4, (1.10, 0.82, 0.75)),
            ( 6.4, -0.5, (0.78, 0.64, 0.52)),
            ( 3.5,  4.1, (0.55, 0.48, 0.42)),
            (-2.6,  4.4, (0.66, 0.52, 0.44)),
            (-3.8, -2.5, (0.48, 0.38, 0.30)),
            ( 3.9, -2.4, (0.52, 0.44, 0.32)),
        ]
    else:
        # Variant 1: rockier high pass with heavier boulder clusters framing the pass
        boulder_specs = [
            (-5.6,  1.2, (1.15, 0.90, 0.82)),
            (-4.3,  2.0, (0.82, 0.68, 0.62)),
            (-6.2, -1.2, (1.05, 0.85, 0.76)),
            (-3.7, -1.8, (0.64, 0.52, 0.46)),
            (-2.9,  2.6, (0.56, 0.48, 0.44)),
            ( 3.8,  1.8, (1.08, 0.86, 0.88)),
            ( 5.0,  2.6, (1.35, 1.05, 1.15)),
            ( 6.3,  0.8, (1.18, 0.92, 0.95)),
            ( 4.5, -1.2, (0.88, 0.72, 0.64)),
            ( 3.4, -2.2, (0.62, 0.50, 0.42)),
            ( 2.9,  3.5, (0.95, 0.78, 0.76)),
            ( 1.4,  4.4, (0.86, 0.66, 0.68)),
            (-0.6,  4.7, (0.78, 0.62, 0.58)),
            ( 5.9,  4.3, (1.42, 1.02, 1.28)),
            (-6.8,  3.1, (1.30, 0.96, 1.12)),
            ( 2.4,  2.5, (0.44, 0.38, 0.34)),
            (-2.8, -2.6, (0.42, 0.36, 0.28)),
            ( 5.4, -2.4, (0.76, 0.62, 0.52)),
        ]

    for idx, (bx, by, br) in enumerate(boulder_specs):
        bz = _ground_height_fn(bx, by, variant=variant)
        bm_b = _create_rock_bmesh(br, seed=1200 + idx * 41 + variant * 100, subdivs=3, stratify=0.40)
        _finalize_mesh_obj(
            f"{name}_boulder_{idx:02d}",
            bm_b,
            parent=root,
            mat=mat_rock,
            smooth=True,
            location=(bx, by, bz + br[2] * 0.06),
            rotation=(rng.uniform(-0.16, 0.16), rng.uniform(-0.16, 0.16), rng.uniform(0.0, math.tau)),
            col=col,
        )

    # --- 6F. Variant 1: Sculpted Stratified Cave-like Rock Face at Back Left ---
    if variant == 1:
        # Build one continuous domed/sculpted limestone cliff outcrop with a recessed arched cave hollow
        # whose silhouette descends organically down to ground on both right and top!
        bm_cave = bmesh.new()
        cnx, cnz = 64, 44
        cgrid = []
        for iz in range(cnz + 1):
            tz = iz / cnz
            row = []
            for ix in range(cnx + 1):
                tx = ix / cnx
                lu = -4.2 + 6.8 * tx  # -4.2 (far left off-frame) to +2.6 (descending right shoulder)
                # Natural descending ridge height profile along lu (tall on left/over cave, slopes down on right!)
                shoulder_r = 1.0 - _smoothstep(0.65, 2.55, lu)
                max_h_u = 0.15 + (3.35 * (shoulder_r ** 0.78))
                max_h_u += 0.35 * _fbm2(lu * 0.55, 1.7, seed=2129, octaves=3) * shoulder_r
                lz = -0.65 + (max_h_u + 0.65) * tz

                # Front-to-back arch profile: curves smoothly back at top & right shoulder
                y_env = (1.0 - tz * tz * 0.65) * (0.25 + 0.75 * shoulder_r)
                y_front = 1.65 - 1.85 * y_env

                # Carved arched cave mouth centered at lu = -0.35, lz = 0.0..1.65
                cx_n = (lu + 0.35) / 1.02
                cz_n = (lz - 0.12) / 1.55
                arch_r = math.hypot(cx_n, max(0.0, cz_n))
                cave_mask = (1.0 - _smoothstep(0.60, 1.05, arch_r)) * _smoothstep(-0.18, 0.14, lz)
                cave_recess = cave_mask * 2.10

                # Craggy stratified limestone rock face displacement & brow overhang
                strata = 0.16 * math.sin(lz * 6.5 + _fbm2(lu * 0.65, lz * 0.45, seed=2101, octaves=2) * 2.6)
                crag = 0.34 * _fbm2(lu * 0.85, lz * 0.85, seed=2107, octaves=4)
                ridge_n = 0.20 * _ridged2(lu * 1.35, lz * 1.35, seed=2113, octaves=3)
                brow = (1.0 - _smoothstep(0.0, 1.35, math.hypot((lu + 0.35) * 0.65, lz - 1.95))) * (-0.48)

                ly = y_front + cave_recess + brow + (strata + crag + ridge_n) * (0.35 + 0.65 * y_env)
                row.append(bm_cave.verts.new((lu, ly, lz)))
            cgrid.append(row)

        for iz in range(cnz):
            for ix in range(cnx):
                bm_cave.faces.new((
                    cgrid[iz][ix],
                    cgrid[iz][ix + 1],
                    cgrid[iz + 1][ix + 1],
                    cgrid[iz + 1][ix],
                ))

        # Smoothly close top-back slope into the hillside behind
        back_bot = [bm_cave.verts.new((cgrid[0][ix].co.x, 3.0, -0.65)) for ix in range(cnx + 1)]
        for ix in range(cnx):
            bm_cave.faces.new((cgrid[cnz][ix], cgrid[cnz][ix + 1], back_bot[ix + 1], back_bot[ix]))

        cave_base_z = _ground_height_fn(-3.4, 4.4, variant=1)
        _finalize_mesh_obj(
            f"{name}_cave_face",
            bm_cave,
            parent=root,
            mat=mat_rock,
            smooth=True,
            location=(-3.35, 4.35, cave_base_z - 0.10),
            rotation=(0.0, 0.0, -0.30),
            col=col,
        )

        # Dark shadowed cave interior liner tucked inside the carved hollow
        mat_cave_dark, nt_cd, bsdf_cd, _ = _new_material(f"{name}_mat_cave_interior")
        _set_input(bsdf_cd, "Base Color", (0.010, 0.009, 0.009, 1.0))
        _set_input(bsdf_cd, "Roughness", 0.98)
        _set_input(bsdf_cd, "Specular IOR Level", 0.02)
        bm_cd = _create_rock_bmesh((1.12, 0.75, 1.20), seed=2199, subdivs=2, stratify=0.12)
        _finalize_mesh_obj(
            f"{name}_cave_interior",
            bm_cd,
            parent=root,
            mat=mat_cave_dark,
            smooth=True,
            location=(-3.82, 5.55, cave_base_z + 0.74),
            rotation=(0.0, 0.0, -0.30),
            col=col,
        )

    # --- 6G. 3 Layers of Sculpted Miniature Zagros Ridges at y = 6..11 ---
    ridge_configs = [
        # (y_center, x_half, depth, base_z, max_h, seed, peak_profile)
        (6.7,  12.0, 2.2, -0.3, 2.45 if variant == 0 else 2.85, 3101 + variant * 19,
         [(-9.2, 1.85), (-5.2, 1.55), (-1.4, 1.15), (2.2, 1.50), (6.4, 2.05), (9.8, 2.30)]),
        (8.7,  14.2, 2.6, -0.3, 4.05 if variant == 0 else 4.35, 3203 + variant * 23,
         [(-11.0, 3.1), (-7.2, 3.45), (-3.5, 2.95), (0.6, 2.65), (4.4, 3.75), (8.2, 3.35), (11.8, 3.6)]),
        (10.7, 16.5, 2.9, -0.3, 5.45 if variant == 0 else 5.80, 3307 + variant * 29,
         [(-13.0, 4.3), (-8.5, 4.95), (-4.4, 4.45), (-0.8, 5.15), (3.2, 4.35), (7.0, 5.35), (12.0, 4.6)]),
    ]

    for layer_idx, (yc, xh, depth, bz, max_h, rseed, peaks) in enumerate(ridge_configs):
        mat_ridge = _mat_zagros_ridge(name, layer_idx=layer_idx)
        bm_r = bmesh.new()
        rnx, rny = 136, 28
        rgrid = []
        for iy in range(rny + 1):
            ty = iy / rny
            y_off = (ty - 0.5) * depth
            env_y = math.sin(math.pi * ty) ** 0.72
            row = []
            for ix in range(rnx + 1):
                tx = ix / rnx
                x = -xh + 2.0 * xh * tx
                # Broader overlapping Zagros massif shoulders (not pointy cartoon cones!)
                pk_h = 0.42 * max_h
                for px, ph in peaks:
                    d = (x - px) / (3.4 + layer_idx * 0.65)
                    pk_h = max(pk_h, ph * math.exp(-d * d * 0.72))
                # Multi-scale geological ridges, crags, and terraced limestone benches
                serr = _ridged2(x * 0.44, (y_off + yc) * 0.48, seed=rseed, octaves=4)
                gully = _fbm2(x * 0.68 + y_off * 0.55, y_off * 0.72, seed=rseed + 71, octaves=4)
                end_taper = 1.0 - 0.30 * (_smoothstep(xh * 0.80, xh, abs(x)))
                raw_h = (pk_h * (0.72 + 0.38 * serr) + 0.46 * gully) * env_y * end_taper
                # Subtle Zagros geological bench terracing
                terrace = 0.08 * math.sin(raw_h * 5.2 + x * 0.45)
                z = bz + max(0.0, raw_h + terrace * env_y)
                y_wob = yc + y_off + 0.38 * _fbm2(x * 0.28, layer_idx * 2.0, seed=rseed + 13, octaves=2)
                row.append(bm_r.verts.new((x, y_wob, z)))
            rgrid.append(row)

        for iy in range(rny):
            for ix in range(rnx):
                bm_r.faces.new((
                    rgrid[iy][ix],
                    rgrid[iy][ix + 1],
                    rgrid[iy + 1][ix + 1],
                    rgrid[iy + 1][ix],
                ))

        _finalize_mesh_obj(
            f"{name}_ridge_{layer_idx}",
            bm_r,
            parent=root,
            mat=mat_ridge,
            smooth=True,
            col=col,
        )

    # --- 6H. Big Curved Painted Cloudy Backdrop at y = 13 ---
    bm_bg = bmesh.new()
    bnx, bnz = 56, 20
    bg_grid = []
    for iz in range(bnz + 1):
        tz = iz / bnz
        z = -1.2 + 13.8 * tz
        row = []
        for ix in range(bnx + 1):
            tx = ix / bnx
            # Curved studio cyclorama centered at y = 13.0, curving slightly forward at far sides
            u = tx * 2.0 - 1.0  # -1..+1
            x = u * 18.5
            y = 13.0 - 2.4 * (u * u)
            row.append(bm_bg.verts.new((x, y, z)))
        bg_grid.append(row)

    for iz in range(bnz):
        for ix in range(bnx):
            # Face normal pointing toward -Y (toward camera)
            bm_bg.faces.new((
                bg_grid[iz][ix],
                bg_grid[iz + 1][ix],
                bg_grid[iz + 1][ix + 1],
                bg_grid[iz][ix + 1],
            ))
    _finalize_mesh_obj(
        f"{name}_backdrop",
        bm_bg,
        parent=root,
        mat=mat_backdrop,
        smooth=True,
        col=col,
        recalc_normals=False,
    )

    # --- 6I. Soft White Cotton-Wool Mist Clumps near y = 4..7 ---
    mist_specs = [
        # Separated wispy cotton-wool puffs nestled between the foreground plateau & Zagros ridges
        (-5.8, 5.2, 0.90, 1.8, 0.85, 0.58),
        (-2.6, 5.6, 0.82, 1.9, 0.90, 0.55),
        ( 0.8, 5.5, 0.78, 2.0, 0.90, 0.52),
        ( 4.2, 5.1, 0.92, 1.9, 0.85, 0.58),
        ( 7.2, 5.6, 1.10, 2.0, 0.95, 0.68),
        (-4.8, 6.7, 1.55, 2.3, 1.05, 0.72),
        (-1.2, 6.9, 1.38, 2.2, 1.00, 0.68),
        ( 2.4, 6.7, 1.48, 2.3, 1.05, 0.72),
        ( 5.8, 6.5, 1.62, 2.2, 1.00, 0.74),
        (-2.2, 4.4, 0.48, 1.3, 0.62, 0.34),
        ( 2.5, 4.3, 0.45, 1.4, 0.65, 0.35),
    ]
    for idx, (mx, my, mz, rx, ry, rz) in enumerate(mist_specs):
        # Slightly shift mist in variant 1 so cave entrance stays readable
        if variant == 1 and mx < -1.5 and my < 5.2:
            my += 0.9
            mz += 0.25
        bm_m = bmesh.new()
        bmesh.ops.create_icosphere(bm_m, subdivisions=2, radius=1.0)
        mseed = 4100 + idx * 37 + variant * 101
        for v in bm_m.verts:
            p = v.co
            wob = 1.0 + 0.34 * _fbm2(p.x * 1.8 + p.z, p.y * 1.8 - p.x, seed=mseed, octaves=3)
            v.co = Vector((p.x * rx * wob, p.y * ry * wob, p.z * rz * wob))
        _finalize_mesh_obj(
            f"{name}_mist_{idx:02d}",
            bm_m,
            parent=root,
            mat=mat_mist,
            smooth=True,
            location=(mx, my, mz),
            rotation=(0.0, 0.0, rng.uniform(-0.25, 0.25)),
            col=col,
        )

    return root


# ---------------------------------------------------------------------------
# 5. Dry-Stone Defensive Wall
# ---------------------------------------------------------------------------

def _create_wall_stone_bmesh(sx, sy, sz, seed=1):
    """Sculpt an angular hand-split painted-plaster Zagros limestone wall block."""
    bm = bmesh.new()
    # Start from a subdivided box so stones read as angular split limestone slabs, not round potatoes!
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True)
    rng = random.Random(seed)

    # 4 oblique chisel/fracture planes to give irregular dry-stone polygonal facets
    planes = []
    for _ in range(4):
        n = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.7, 0.9))).normalized()
        planes.append((n, rng.uniform(0.42, 0.56)))

    # Slight trapezoid/wedge taper so stones interlock organically
    taper_x = rng.uniform(-0.16, 0.16)
    taper_z = rng.uniform(-0.14, 0.14)

    for v in bm.verts:
        p = v.co.copy()  # in [-0.5, 0.5]^3
        # Apply oblique split planes
        for pn, pd in planes:
            proj = p.dot(pn)
            if proj > pd:
                p -= pn * ((proj - pd) * 0.92)
        # Taper & hand-carved plaster irregularities
        p.x *= (1.0 + taper_z * p.z)
        p.z *= (1.0 + taper_x * p.x)
        n1 = _fbm2(p.x * 3.1 + p.z * 1.4, p.y * 3.1 - p.z * 1.1, seed=seed, octaves=3)
        n2 = _ridged2(p.x * 4.5, p.y * 4.5 + p.z * 2.5, seed=seed + 19, octaves=2)
        p += p.normalized() * (0.095 * n1 + 0.045 * (n2 - 0.5))
        v.co = Vector((p.x * sx, p.y * sy, p.z * sz))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def build_stone_wall(name="stone_wall", length=6.0, height=0.95, seed=1):
    """Build a dry-stone defensive wall along X centred at the origin.

    2 to 3 stones deep, irregular grey-brown painted-plaster limestone,
    moss tufts and dust in the gaps, uneven rugged top.
    """
    rng = random.Random(5001 + int(seed) * 131)
    root = _make_root(name)
    col = _get_collection()

    # Two subtly varied limestone plaster washes (cool grey-brown & warm ochre-grey)
    mat_stone_cool = _mat_plaster_limestone(name, suffix="limestone_cool", seed=seed + 19, dust_warmth=0.22)
    mat_stone_warm = _mat_plaster_limestone(name, suffix="limestone_warm", seed=seed + 43, dust_warmth=0.82)
    mat_moss = _mat_moss_tuft(name)

    # Dusty dark dry-earth/rubble fill material for deep interior crevices
    mat_dust, nt_d, bsdf_d, _ = _new_material(f"{name}_mat_dust")
    tc_d = nt_d.nodes.new("ShaderNodeTexCoord")
    n_d = nt_d.nodes.new("ShaderNodeTexNoise")
    n_d.inputs["Scale"].default_value = 18.0
    n_d.inputs["Detail"].default_value = 9.0
    n_d.inputs["Roughness"].default_value = 0.85
    nt_d.links.new(tc_d.outputs["Object"], n_d.inputs["Vector"])
    r_d = nt_d.nodes.new("ShaderNodeValToRGB")
    r_d.color_ramp.elements[0].position = 0.2
    r_d.color_ramp.elements[0].color = (0.038, 0.034, 0.026, 1.0)
    r_d.color_ramp.elements[1].position = 0.8
    r_d.color_ramp.elements[1].color = (0.125, 0.112, 0.088, 1.0)
    nt_d.links.new(n_d.outputs["Fac"], r_d.inputs["Fac"])
    nt_d.links.new(r_d.outputs["Color"], bsdf_d.inputs["Base Color"])
    _set_input(bsdf_d, "Roughness", 0.96)
    bump_d = nt_d.nodes.new("ShaderNodeBump")
    bump_d.inputs["Strength"].default_value = 0.72
    bump_d.inputs["Distance"].default_value = 0.022
    nt_d.links.new(n_d.outputs["Fac"], bump_d.inputs["Height"])
    nt_d.links.new(bump_d.outputs["Normal"], bsdf_d.inputs["Normal"])

    half_l = length * 0.5
    base_thick = 0.70
    top_thick = 0.48

    def _top_profile(x):
        """Rugged uneven defensive dry-stone parapet top height along X."""
        u = x / max(half_l, 0.01)
        wave = 0.16 * _fbm2(x * 0.68, 2.3, seed=seed + 77, octaves=3)
        notch = -0.09 * math.exp(-((x - 0.55) / 0.55) ** 2)
        end_drop = _smoothstep(0.74, 1.04, abs(u)) * (height * 0.34)
        return max(height * 0.42, height + wave + notch - end_drop)

    # --- 5A. Recessed Dusty Earth/Rubble Core (fills interior gaps with shadow & dust) ---
    bm_core = bmesh.new()
    cn = max(24, int(length * 6))
    core_rings = []
    for i in range(cn + 1):
        x = -half_l * 0.92 + (length * 0.92) * (i / cn)
        h_top = _top_profile(x) - 0.15
        wb = base_thick * 0.28
        wt = top_thick * 0.22
        jit = 0.025 * _fbm2(x * 1.6, 5.1, seed=seed + 9, octaves=2)
        core_rings.append([
            (x, -wb + jit, -0.02),
            (x,  wb + jit, -0.02),
            (x,  wt + jit, max(0.14, h_top)),
            (x, -wt + jit, max(0.14, h_top)),
        ])
    _add_loft(bm_core, core_rings, closed_caps=True)
    _finalize_mesh_obj(f"{name}_gap_dust", bm_core, parent=root, mat=mat_dust, smooth=True, col=col)

    # --- 5B. Stacked Angular Dry-Stone Courses (2 to 3 stones deep) ---
    n_courses = max(4, int(round(height / 0.19)))
    stone_idx = 0
    gap_spots = []

    for c in range(n_courses):
        c_frac = c / max(1, n_courses - 1)
        z_center_base = (c + 0.5) * (height / n_courses)
        wall_w = base_thick * (1.0 - c_frac) + top_thick * c_frac

        if c < n_courses - 1:
            rows = [
                (-wall_w * 0.31, 0.26, 1.00),  # front face (-Y)
                ( 0.00,          0.22, 0.80),  # middle hearting row (3rd stone deep!)
                ( wall_w * 0.31, 0.26, 1.00),  # back face (+Y)
            ]
        else:
            # Uneven rough capstone course (2 stones deep)
            rows = [
                (-wall_w * 0.22, 0.27, 0.95),
                ( wall_w * 0.22, 0.27, 0.95),
            ]

        for r_i, (y_off, sy_base, size_mult) in enumerate(rows):
            x_cur = -half_l + rng.uniform(0.02, 0.14)
            if (c + r_i) % 2 == 1:
                x_cur += rng.uniform(0.10, 0.22)

            while x_cur < half_l - 0.12:
                # Wide mix of slab widths (flat broad slabs + shorter chunky wedges!)
                sx = rng.uniform(0.22, 0.62) * (1.12 - 0.18 * c_frac) * size_mult
                if x_cur + sx > half_l + 0.02:
                    sx = max(0.18, half_l - x_cur)
                xc = x_cur + sx * 0.5
                h_local = _top_profile(xc)

                # Skip occasional top-course spots for rugged defensive gaps
                if c == n_courses - 1 and rng.random() < 0.12:
                    x_cur += sx * 0.65
                    continue

                z_target = z_center_base * (h_local / max(height, 0.01))
                # Vary stone heights organically (thin flat slabs mixed with taller blocks)
                sz = (h_local / n_courses) * rng.uniform(0.76, 1.26)
                sy = sy_base * rng.uniform(0.84, 1.24)

                if c == 0:
                    zc = sz * 0.44 - 0.02
                else:
                    zc = z_target + rng.uniform(-0.025, 0.032)

                yc = y_off + rng.uniform(-0.042, 0.042)
                yc += 0.06 * math.sin(xc * 0.72 + seed)

                bm_st = _create_wall_stone_bmesh(
                    sx, sy, sz, seed=5200 + seed * 1000 + stone_idx * 17
                )
                rot = (
                    rng.uniform(-0.08, 0.08),
                    rng.uniform(-0.10, 0.10),
                    rng.uniform(-0.14, 0.14),
                )
                mat_pick = mat_stone_cool if rng.random() < 0.55 else mat_stone_warm
                _finalize_mesh_obj(
                    f"{name}_stone_{stone_idx:03d}",
                    bm_st,
                    parent=root,
                    mat=mat_pick,
                    smooth=True,
                    location=(xc, yc, zc),
                    rotation=rot,
                    col=col,
                )
                stone_idx += 1

                # Record tucked crevices for moss
                if r_i != 1 and abs(xc) < half_l * 0.88 and rng.random() < 0.30:
                    side_sign = -1.0 if y_off < 0 else 1.0
                    gap_spots.append((
                        min(half_l * 0.88, max(-half_l * 0.88, x_cur + sx)),
                        yc + side_sign * (sy * 0.46),
                        zc - sz * 0.32 + rng.uniform(-0.02, 0.04),
                        side_sign,
                        c == n_courses - 1,
                    ))

                gap = rng.uniform(0.012, 0.050)
                if gap > 0.032 and r_i != 1 and rng.random() < 0.50:
                    bm_ch = _create_wall_stone_bmesh(
                        0.12, 0.14, 0.075, seed=5900 + stone_idx * 23
                    )
                    _finalize_mesh_obj(
                        f"{name}_stone_{stone_idx:03d}",
                        bm_ch,
                        parent=root,
                        mat=mat_stone_warm,
                        smooth=True,
                        location=(x_cur + sx + gap * 0.35, yc, zc - sz * 0.22),
                        rotation=(rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(0, 3.14)),
                        col=col,
                    )
                    stone_idx += 1

                x_cur += sx + gap

    # A few loose tumbled limestone stones resting around the wall base
    for k in range(max(4, int(length * 1.4))):
        lx = rng.uniform(-half_l * 0.95, half_l * 0.95)
        side = -1.0 if rng.random() < 0.65 else 1.0
        ly = side * rng.uniform(base_thick * 0.52, base_thick * 0.82)
        lsx = rng.uniform(0.14, 0.28)
        lsy = rng.uniform(0.12, 0.22)
        lsz = rng.uniform(0.08, 0.15)
        bm_l = _create_wall_stone_bmesh(lsx, lsy, lsz, seed=6100 + seed * 41 + k * 19)
        _finalize_mesh_obj(
            f"{name}_stone_{stone_idx:03d}",
            bm_l,
            parent=root,
            mat=mat_stone_cool if k % 2 == 0 else mat_stone_warm,
            smooth=True,
            location=(lx, ly, lsz * 0.36),
            rotation=(rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(0, math.tau)),
            col=col,
        )
        stone_idx += 1

    # --- 5C. Instanced Moss Tufts Tucked into Gaps, Base, and Uneven Top ---
    moss_meshes = [
        _create_moss_clump_mesh(f"{name}_moss_mesh_{k}", mat_moss, seed=5600 + seed * 37 + k * 19)
        for k in range(3)
    ]
    for k in range(int(length * 3.2)):
        gx = rng.uniform(-half_l * 0.88, half_l * 0.88)
        side = -1.0 if rng.random() < 0.68 else 1.0
        gap_spots.append((gx, side * (base_thick * 0.45), rng.uniform(0.01, 0.08), side, False))
    for k in range(int(length * 2.0)):
        gx = rng.uniform(-half_l * 0.85, half_l * 0.85)
        gap_spots.append((gx, rng.uniform(-0.15, 0.15), _top_profile(gx) - 0.03, 0.0, True))

    for m_idx, (gx, gy, gz, side_sign, is_top) in enumerate(gap_spots):
        mesh = moss_meshes[m_idx % len(moss_meshes)]
        obj = bpy.data.objects.new(f"{name}_moss_{m_idx:03d}", mesh)
        s = rng.uniform(0.30, 0.62) if not is_top else rng.uniform(0.35, 0.68)
        obj.location = (gx, gy, gz)
        if is_top:
            obj.rotation_euler = (rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), rng.uniform(0, math.tau))
        else:
            obj.rotation_euler = (
                side_sign * rng.uniform(0.45, 0.95),
                rng.uniform(-0.22, 0.22),
                rng.uniform(0, math.tau),
            )
        obj.scale = (s * rng.uniform(0.8, 1.3), s * rng.uniform(0.8, 1.3), s * rng.uniform(0.55, 0.95))
        col.objects.link(obj)
        obj.parent = root

    return root


# ---------------------------------------------------------------------------
# 4. Kurdistan Flag (Ala Rengîn) + Looping Cloth Wave
# ---------------------------------------------------------------------------

def _mat_kurdistan_flag(prefix):
    """Procedural woven-cloth Kurdistan flag: red/white/green stripes + 21-ray yellow sun."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_cloth")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep_uv.inputs["Vector"])

    # --- Horizontal stripes (v in 0..1 from bottom to top) ---
    # Bottom 1/3: Green | Middle 1/3: White | Top 1/3: Red
    # Use tiny soft fabric-seam transitions (~0.006)
    m_green_white = nt.nodes.new("ShaderNodeMapRange")
    m_green_white.inputs["From Min"].default_value = 0.330
    m_green_white.inputs["From Max"].default_value = 0.336
    nt.links.new(sep_uv.outputs["Y"], m_green_white.inputs["Value"])

    m_white_red = nt.nodes.new("ShaderNodeMapRange")
    m_white_red.inputs["From Min"].default_value = 0.664
    m_white_red.inputs["From Max"].default_value = 0.670
    nt.links.new(sep_uv.outputs["Y"], m_white_red.inputs["Value"])

    col_green = (0.024, 0.255, 0.052, 1.0)
    col_white = (0.82, 0.79, 0.72, 1.0)
    col_red = (0.54, 0.024, 0.022, 1.0)
    col_sun = (0.88, 0.56, 0.022, 1.0)

    mix_gw = nt.nodes.new("ShaderNodeMix")
    mix_gw.data_type = "RGBA"
    mix_gw.inputs["A"].default_value = col_green
    mix_gw.inputs["B"].default_value = col_white
    nt.links.new(m_green_white.outputs["Result"], mix_gw.inputs["Factor"])

    mix_gwr = nt.nodes.new("ShaderNodeMix")
    mix_gwr.data_type = "RGBA"
    mix_gwr.inputs["B"].default_value = col_red
    nt.links.new(m_white_red.outputs["Result"], mix_gwr.inputs["Factor"])
    nt.links.new(mix_gw.outputs["Result"], mix_gwr.inputs["A"])

    # --- 21-ray Yellow Sun (Roj) centered at UV (0.5, 0.5), aspect-corrected (1.30 x 0.85) ---
    du = nt.nodes.new("ShaderNodeMath")
    du.operation = "SUBTRACT"
    du.inputs[1].default_value = 0.5
    nt.links.new(sep_uv.outputs["X"], du.inputs[0])

    dx = nt.nodes.new("ShaderNodeMath")
    dx.operation = "MULTIPLY"
    dx.inputs[1].default_value = 1.30
    nt.links.new(du.outputs["Value"], dx.inputs[0])

    dv = nt.nodes.new("ShaderNodeMath")
    dv.operation = "SUBTRACT"
    dv.inputs[1].default_value = 0.5
    nt.links.new(sep_uv.outputs["Y"], dv.inputs[0])

    dy = nt.nodes.new("ShaderNodeMath")
    dy.operation = "MULTIPLY"
    dy.inputs[1].default_value = 0.85
    nt.links.new(dv.outputs["Value"], dy.inputs[0])

    # r = hypot(dx, dy)
    dx2 = nt.nodes.new("ShaderNodeMath")
    dx2.operation = "MULTIPLY"
    nt.links.new(dx.outputs["Value"], dx2.inputs[0])
    nt.links.new(dx.outputs["Value"], dx2.inputs[1])

    dy2 = nt.nodes.new("ShaderNodeMath")
    dy2.operation = "MULTIPLY"
    nt.links.new(dy.outputs["Value"], dy2.inputs[0])
    nt.links.new(dy.outputs["Value"], dy2.inputs[1])

    r2 = nt.nodes.new("ShaderNodeMath")
    r2.operation = "ADD"
    nt.links.new(dx2.outputs["Value"], r2.inputs[0])
    nt.links.new(dy2.outputs["Value"], r2.inputs[1])

    r = nt.nodes.new("ShaderNodeMath")
    r.operation = "SQRT"
    nt.links.new(r2.outputs["Value"], r.inputs[0])

    # theta = atan2(dy, dx), shifted so ray 0 points straight up (+pi/2)
    ang = nt.nodes.new("ShaderNodeMath")
    ang.operation = "ARCTAN2"
    nt.links.new(dy.outputs["Value"], ang.inputs[0])
    nt.links.new(dx.outputs["Value"], ang.inputs[1])

    ang_shift = nt.nodes.new("ShaderNodeMath")
    ang_shift.operation = "SUBTRACT"
    ang_shift.inputs[1].default_value = math.pi * 0.5
    nt.links.new(ang.outputs["Value"], ang_shift.inputs[0])

    # 21 periodic triangular rays around 2*pi
    ray_scaled = nt.nodes.new("ShaderNodeMath")
    ray_scaled.operation = "MULTIPLY_ADD"
    ray_scaled.inputs[1].default_value = 21.0 / (2.0 * math.pi)
    ray_scaled.inputs[2].default_value = 0.5
    nt.links.new(ang_shift.outputs["Value"], ray_scaled.inputs[0])

    ray_fr = nt.nodes.new("ShaderNodeMath")
    ray_fr.operation = "FRACT"
    nt.links.new(ray_scaled.outputs["Value"], ray_fr.inputs[0])

    ray_ctr = nt.nodes.new("ShaderNodeMath")
    ray_ctr.operation = "SUBTRACT"
    ray_ctr.inputs[1].default_value = 0.5
    nt.links.new(ray_fr.outputs["Value"], ray_ctr.inputs[0])

    ray_abs = nt.nodes.new("ShaderNodeMath")
    ray_abs.operation = "ABSOLUTE"
    nt.links.new(ray_ctr.outputs["Value"], ray_abs.inputs[0])

    # t_ray = 0 at ray tip, 1 at valley between rays
    t_ray = nt.nodes.new("ShaderNodeMath")
    t_ray.operation = "MULTIPLY"
    t_ray.inputs[1].default_value = 2.0
    nt.links.new(ray_abs.outputs["Value"], t_ray.inputs[0])

    # Star boundary radius: R_out = 0.255 (extends cleanly into red & green), R_in = 0.118
    r_bound = nt.nodes.new("ShaderNodeMapRange")
    r_bound.inputs["From Min"].default_value = 0.0
    r_bound.inputs["From Max"].default_value = 1.0
    r_bound.inputs["To Min"].default_value = 0.255
    r_bound.inputs["To Max"].default_value = 0.118
    nt.links.new(t_ray.outputs["Value"], r_bound.inputs["Value"])

    # Signed distance: r - r_bound (< 0 inside sun)
    sdf_sun = nt.nodes.new("ShaderNodeMath")
    sdf_sun.operation = "SUBTRACT"
    nt.links.new(r.outputs["Value"], sdf_sun.inputs[0])
    nt.links.new(r_bound.outputs["Result"], sdf_sun.inputs[1])

    sun_mask = nt.nodes.new("ShaderNodeMapRange")
    sun_mask.inputs["From Min"].default_value = -0.004
    sun_mask.inputs["From Max"].default_value = 0.004
    sun_mask.inputs["To Min"].default_value = 1.0
    sun_mask.inputs["To Max"].default_value = 0.0
    nt.links.new(sdf_sun.outputs["Value"], sun_mask.inputs["Value"])

    mix_sun = nt.nodes.new("ShaderNodeMix")
    mix_sun.data_type = "RGBA"
    mix_sun.inputs["B"].default_value = col_sun
    nt.links.new(sun_mask.outputs["Result"], mix_sun.inputs["Factor"])
    nt.links.new(mix_gwr.outputs["Result"], mix_sun.inputs["A"])

    # --- Woven cotton-linen fabric micro-weave + mountain weathering ---
    w_u = nt.nodes.new("ShaderNodeTexWave")
    w_u.wave_type = "BANDS"
    w_u.bands_direction = "X"
    w_u.inputs["Scale"].default_value = 95.0
    w_u.inputs["Distortion"].default_value = 0.5
    nt.links.new(tc.outputs["UV"], w_u.inputs["Vector"])

    w_v = nt.nodes.new("ShaderNodeTexWave")
    w_v.wave_type = "BANDS"
    w_v.bands_direction = "Y"
    w_v.inputs["Scale"].default_value = 65.0
    w_v.inputs["Distortion"].default_value = 0.5
    nt.links.new(tc.outputs["UV"], w_v.inputs["Vector"])

    weave = nt.nodes.new("ShaderNodeMath")
    weave.operation = "MULTIPLY_ADD"
    weave.inputs[1].default_value = 0.5
    nt.links.new(w_u.outputs["Fac"], weave.inputs[0])
    nt.links.new(w_v.outputs["Fac"], weave.inputs[2])

    n_wear = nt.nodes.new("ShaderNodeTexNoise")
    n_wear.inputs["Scale"].default_value = 4.5
    n_wear.inputs["Detail"].default_value = 7.0
    n_wear.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["UV"], n_wear.inputs["Vector"])

    # Subtle dusty edge aging (handmade miniature cloth never looks sterile)
    wear_ramp = nt.nodes.new("ShaderNodeValToRGB")
    wear_ramp.color_ramp.elements[0].position = 0.15
    wear_ramp.color_ramp.elements[0].color = (0.76, 0.74, 0.68, 1.0)
    wear_ramp.color_ramp.elements[1].position = 0.85
    wear_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(n_wear.outputs["Fac"], wear_ramp.inputs["Fac"])

    mix_dust = nt.nodes.new("ShaderNodeMix")
    mix_dust.data_type = "RGBA"
    mix_dust.blend_type = "MULTIPLY"
    mix_dust.inputs["Factor"].default_value = 0.45
    nt.links.new(mix_sun.outputs["Result"], mix_dust.inputs["A"])
    nt.links.new(wear_ramp.outputs["Color"], mix_dust.inputs["B"])

    # Subtle weave thread shading
    mix_wv = nt.nodes.new("ShaderNodeMix")
    mix_wv.data_type = "RGBA"
    mix_wv.blend_type = "MULTIPLY"
    mix_wv.inputs["Factor"].default_value = 0.12
    nt.links.new(mix_dust.outputs["Result"], mix_wv.inputs["A"])
    nt.links.new(weave.outputs["Value"], mix_wv.inputs["B"])
    nt.links.new(mix_wv.outputs["Result"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Roughness", 0.90)
    _set_input(bsdf, "Specular IOR Level", 0.14)
    _set_input(bsdf, "Sheen Weight", 0.78)
    _set_input(bsdf, "Sheen Roughness", 0.72)
    _set_input(bsdf, "Subsurface Weight", 0.08)
    _set_input(bsdf, "Subsurface Scale", 0.02)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.24
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(weave.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _mat_flag_pole_wood(prefix, seed=41):
    """Weathered hand-whittled mountain wood for the flagpole."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_pole")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (14.0, 14.0, 1.4)
    nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 2.6
    wave.inputs["Distortion"].default_value = 8.5
    wave.inputs["Detail"].default_value = 6.0
    nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])

    n_f = nt.nodes.new("ShaderNodeTexNoise")
    n_f.inputs["Scale"].default_value = 32.0 + seed * 0.1
    n_f.inputs["Detail"].default_value = 8.0
    nt.links.new(mapping.outputs["Vector"], n_f.inputs["Vector"])

    mix_g = nt.nodes.new("ShaderNodeMix")
    mix_g.data_type = "FLOAT"
    mix_g.inputs["Factor"].default_value = 0.45
    nt.links.new(wave.outputs["Fac"], mix_g.inputs["A"])
    nt.links.new(n_f.outputs["Fac"], mix_g.inputs["B"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.18
    ramp.color_ramp.elements[0].color = (0.11, 0.065, 0.035, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.28, 0.18, 0.10, 1.0)
    nt.links.new(mix_g.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Roughness", 0.78)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.005
    nt.links.new(mix_g.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _mat_aged_brass(prefix, suffix="brass", seed=51):
    """Worn oxidized miniature brass for pole finial, binocular trim, etc."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_{suffix}")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 28.0 + seed * 0.2
    n1.inputs["Detail"].default_value = 8.0
    n1.inputs["Roughness"].default_value = 0.70
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (0.22, 0.16, 0.055, 1.0)
    ramp.color_ramp.elements[1].position = 0.80
    ramp.color_ramp.elements[1].color = (0.64, 0.46, 0.14, 1.0)
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])

    pt = nt.nodes.new("ShaderNodeValToRGB")
    pt.color_ramp.elements[0].position = 0.51
    pt.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    pt.color_ramp.elements[1].position = 0.56
    pt.color_ramp.elements[1].color = (0.75, 0.75, 0.75, 1.0)
    nt.links.new(geom.outputs["Pointiness"], pt.inputs["Fac"])

    mix_b = nt.nodes.new("ShaderNodeMix")
    mix_b.data_type = "RGBA"
    mix_b.inputs["B"].default_value = (0.82, 0.64, 0.24, 1.0)
    nt.links.new(pt.outputs["Color"], mix_b.inputs["Factor"])
    nt.links.new(ramp.outputs["Color"], mix_b.inputs["A"])
    nt.links.new(mix_b.outputs["Result"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Metallic", 0.88)
    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.inputs["To Min"].default_value = 0.26
    rmap.inputs["To Max"].default_value = 0.52
    nt.links.new(n1.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.003
    nt.links.new(n1.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def flag_wave(root, phase=0.0):
    """Re-shape the Kurdistan flag cloth for `phase` in [0, 1], looping seamlessly."""
    cloth = None
    for child in root.children_recursive:
        if child.type == "MESH" and (
            child.name == f"{root.name}_cloth" or child.name.endswith("_cloth")
        ):
            cloth = child
            break
    if cloth is None or cloth.data is None:
        return

    nx = int(cloth.get("neon_flag_nx", 40))
    ny = int(cloth.get("neon_flag_ny", 26))
    w = float(cloth.get("neon_flag_w", 1.30))
    h = float(cloth.get("neon_flag_h", 0.85))
    x0 = float(cloth.get("neon_flag_x0", 0.028))
    z0 = float(cloth.get("neon_flag_z0", 1.88))

    mesh = cloth.data
    expected = (nx + 1) * (ny + 1)
    if len(mesh.vertices) != expected:
        return

    ph = float(phase) % 1.0
    tau = math.tau

    verts = mesh.vertices
    idx = 0
    for iy in range(ny + 1):
        v = iy / ny  # 0 (bottom) .. 1 (top)
        for ix in range(nx + 1):
            u = ix / nx  # 0 (pole hoist) .. 1 (free fly edge)
            # Zero motion at hoist edge (pinned to pole), growing smoothly along fly
            env = u ** 1.18
            # Primary traveling mountain breeze billow + secondary flutter harmonic (both loop on ph in 0..1)
            w1 = math.sin(tau * (1.28 * u - ph) + 0.42 * v) * 0.145 * env
            w2 = math.sin(tau * (2.55 * u - 2.0 * ph) - 0.85 * v + 0.7) * 0.036 * (u ** 1.45)
            # Subtle fabric ripple along top/bottom hem
            hem_curl = math.sin(tau * (1.8 * u - ph) + 1.4) * 0.015 * (u ** 1.5) * (1.0 - 2.0 * abs(v - 0.5))

            y = w1 + w2 + hem_curl
            # Natural gravity drape + gentle vertical flutter & X foreshortening so cloth doesn't stretch
            dz_sag = -0.072 * (u ** 1.55) + 0.024 * math.cos(tau * (1.15 * u - ph) + 0.3 * v) * env
            dx_pull = -0.052 * (u ** 1.65) * (0.72 + 0.28 * math.cos(tau * (2.0 * u - 2.0 * ph)))

            x = x0 + u * w + dx_pull
            z = z0 + v * h + dz_sag
            verts[idx].co = (x, y, z)
            idx += 1

    mesh.update()


def build_flag(name="flag"):
    """Build the Kurdistan flag (cloth 1.3 x 0.85) on a wooden pole 2.8 tall.

    Origin is at the wooden pole's base (0, 0, 0). Pole rises along +Z to 2.8.
    Flag extends along +X. Use `flag_wave(root, phase)` for looping animation.
    """
    root = _make_root(name)
    col = _get_collection()

    mat_pole = _mat_flag_pole_wood(name, seed=41)
    mat_brass = _mat_aged_brass(name, suffix="finial", seed=47)
    mat_cloth = _mat_kurdistan_flag(name)
    mat_twine = _mat_canvas_sling(name, seed=53)

    # --- 4A. Hand-carved Wooden Pole (height = 2.80, origin at base Z = 0) ---
    bm_pole = bmesh.new()
    n_seg_z = 22
    n_rad = 14
    pole_rings = []
    for iz in range(n_seg_z + 1):
        t = iz / n_seg_z
        z = t * 2.74  # main wooden shaft 0.0 .. 2.74, brass finial tops it out at 2.80
        r = 0.033 * (1.0 - 0.22 * t)
        # Very subtle handmade whittled organic curve
        ox = 0.008 * math.sin(t * math.pi * 1.4)
        oy = 0.006 * math.sin(t * math.pi * 2.1 + 0.5)
        ring = []
        for k in range(n_rad):
            ang = math.tau * k / n_rad
            # Slight whittled radius variation
            rk = r * (1.0 + 0.03 * math.sin(ang * 3.0 + t * 9.0))
            ring.append((ox + math.cos(ang) * rk, oy + math.sin(ang) * rk, z))
        pole_rings.append(ring)
    _add_loft(bm_pole, pole_rings, closed_caps=True)
    _finalize_mesh_obj(f"{name}_pole", bm_pole, parent=root, mat=mat_pole, smooth=True, col=col)

    # Worn brass finial ball & collar capping the pole at exactly Z = 2.80
    bm_fin = bmesh.new()
    _add_cylinder(bm_fin, (0.0, 0.0, 2.715), (0.0, 0.0, 2.745), 0.030, 0.025, segments=14)
    ret_sp = bmesh.ops.create_uvsphere(
        bm_fin, u_segments=14, v_segments=10, radius=0.032,
        matrix=Matrix.Translation((0.0, 0.0, 2.768)),
    )
    _finalize_mesh_obj(f"{name}_finial", bm_fin, parent=root, mat=mat_brass, smooth=True, col=col)

    # Twine / cloth binding ties lashing the flag hoist to the pole
    bm_ties = bmesh.new()
    for tz in (1.92, 2.30, 2.69):
        _add_cylinder(bm_ties, (0.0, 0.0, tz - 0.014), (0.0, 0.0, tz + 0.014), 0.034, 0.034, segments=14)
        _add_cylinder(bm_ties, (0.018, 0.0, tz), (0.042, 0.0, tz), 0.007, 0.007, segments=8)
    _finalize_mesh_obj(f"{name}_ties", bm_ties, parent=root, mat=mat_twine, smooth=True, col=col)

    # --- 4B. Kurdistan Flag Cloth (1.30 wide x 0.85 tall) ---
    nx, ny = 40, 26
    w, h = 1.30, 0.85
    x0, z0 = 0.028, 1.88  # top of cloth at Z = 2.73 just under the brass finial!

    bm_c = bmesh.new()
    uv_layer = bm_c.loops.layers.uv.new("UVMap")
    verts_grid = []
    for iy in range(ny + 1):
        v = iy / ny
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            row.append(bm_c.verts.new((x0 + u * w, 0.0, z0 + v * h)))
        verts_grid.append(row)

    for iy in range(ny):
        for ix in range(nx):
            f = bm_c.faces.new((
                verts_grid[iy][ix],
                verts_grid[iy][ix + 1],
                verts_grid[iy + 1][ix + 1],
                verts_grid[iy + 1][ix],
            ))
            uvs = [
                (ix / nx, iy / ny),
                ((ix + 1) / nx, iy / ny),
                ((ix + 1) / nx, (iy + 1) / ny),
                (ix / nx, (iy + 1) / ny),
            ]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    cloth_obj = _finalize_mesh_obj(
        f"{name}_cloth", bm_c, parent=root, mat=mat_cloth, smooth=True, col=col, recalc_normals=False
    )
    # Store cloth dimensions as custom props for stateless looping `flag_wave`
    cloth_obj["neon_flag_nx"] = nx
    cloth_obj["neon_flag_ny"] = ny
    cloth_obj["neon_flag_w"] = w
    cloth_obj["neon_flag_h"] = h
    cloth_obj["neon_flag_x0"] = x0
    cloth_obj["neon_flag_z0"] = z0

    # Add subtle Solidify modifier for physical woven-fabric edge thickness on both sides
    sol = cloth_obj.modifiers.new(name="cloth_thickness", type="SOLIDIFY")
    sol.thickness = 0.010
    sol.offset = 0.0

    # Give it an initial living mountain breeze pose
    flag_wave(root, phase=0.15)
    return root


# ---------------------------------------------------------------------------
# 3. Curled Old Paper Map (0.9 x 0.6, origin at centre, facing -Y)
# ---------------------------------------------------------------------------

def _mat_old_map(prefix):
    """Aged parchment mountain map with procedural topographic contour lines & fold creases."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_map")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])

    # --- Base aged parchment paper + tea-stain mottling + darker edges ---
    n_paper = nt.nodes.new("ShaderNodeTexNoise")
    n_paper.inputs["Scale"].default_value = 5.5
    n_paper.inputs["Detail"].default_value = 8.0
    n_paper.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["UV"], n_paper.inputs["Vector"])

    n_fiber = nt.nodes.new("ShaderNodeTexNoise")
    n_fiber.inputs["Scale"].default_value = 95.0
    n_fiber.inputs["Detail"].default_value = 10.0
    n_fiber.inputs["Roughness"].default_value = 0.85
    nt.links.new(tc.outputs["UV"], n_fiber.inputs["Vector"])

    paper_ramp = nt.nodes.new("ShaderNodeValToRGB")
    paper_ramp.color_ramp.elements[0].position = 0.18
    paper_ramp.color_ramp.elements[0].color = (0.42, 0.31, 0.155, 1.0)
    e_mid = paper_ramp.color_ramp.elements.new(0.55)
    e_mid.color = (0.64, 0.52, 0.31, 1.0)
    paper_ramp.color_ramp.elements[2].position = 0.88
    paper_ramp.color_ramp.elements[2].color = (0.76, 0.65, 0.42, 1.0)
    nt.links.new(n_paper.outputs["Fac"], paper_ramp.inputs["Fac"])

    # Edge darkening vignette (aged handled margins)
    du = nt.nodes.new("ShaderNodeMath")
    du.operation = "SUBTRACT"
    du.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["X"], du.inputs[0])
    adu = nt.nodes.new("ShaderNodeMath")
    adu.operation = "ABSOLUTE"
    nt.links.new(du.outputs["Value"], adu.inputs[0])

    dv = nt.nodes.new("ShaderNodeMath")
    dv.operation = "SUBTRACT"
    dv.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["Y"], dv.inputs[0])
    adv = nt.nodes.new("ShaderNodeMath")
    adv.operation = "ABSOLUTE"
    nt.links.new(dv.outputs["Value"], adv.inputs[0])

    edge_max = nt.nodes.new("ShaderNodeMath")
    edge_max.operation = "MAXIMUM"
    nt.links.new(adu.outputs["Value"], edge_max.inputs[0])
    nt.links.new(adv.outputs["Value"], edge_max.inputs[1])

    vig_map = nt.nodes.new("ShaderNodeMapRange")
    vig_map.inputs["From Min"].default_value = 0.34
    vig_map.inputs["From Max"].default_value = 0.50
    vig_map.inputs["To Min"].default_value = 0.0
    vig_map.inputs["To Max"].default_value = 0.48
    nt.links.new(edge_max.outputs["Value"], vig_map.inputs["Value"])

    mix_vig = nt.nodes.new("ShaderNodeMix")
    mix_vig.data_type = "RGBA"
    mix_vig.inputs["B"].default_value = (0.28, 0.19, 0.085, 1.0)
    nt.links.new(vig_map.outputs["Result"], mix_vig.inputs["Factor"])
    nt.links.new(paper_ramp.outputs["Color"], mix_vig.inputs["A"])

    # --- Topographic Mountain Contour Lines (iso-lines of smooth 2D elevation noise) ---
    map_topo = nt.nodes.new("ShaderNodeMapping")
    map_topo.inputs["Scale"].default_value = (1.5, 1.0, 1.0)
    map_topo.inputs["Location"].default_value = (1.7, 3.2, 0.0)
    nt.links.new(tc.outputs["UV"], map_topo.inputs["Vector"])

    n_elev = nt.nodes.new("ShaderNodeTexNoise")
    n_elev.inputs["Scale"].default_value = 2.7
    n_elev.inputs["Detail"].default_value = 3.2
    n_elev.inputs["Roughness"].default_value = 0.46
    nt.links.new(map_topo.outputs["Vector"], n_elev.inputs["Vector"])

    # Fine contour intervals (18 levels)
    c_mul = nt.nodes.new("ShaderNodeMath")
    c_mul.operation = "MULTIPLY"
    c_mul.inputs[1].default_value = 18.0
    nt.links.new(n_elev.outputs["Fac"], c_mul.inputs[0])

    c_fr = nt.nodes.new("ShaderNodeMath")
    c_fr.operation = "FRACT"
    nt.links.new(c_mul.outputs["Value"], c_fr.inputs[0])

    c_sub = nt.nodes.new("ShaderNodeMath")
    c_sub.operation = "SUBTRACT"
    c_sub.inputs[1].default_value = 0.5
    nt.links.new(c_fr.outputs["Value"], c_sub.inputs[0])

    c_abs = nt.nodes.new("ShaderNodeMath")
    c_abs.operation = "ABSOLUTE"
    nt.links.new(c_sub.outputs["Value"], c_abs.inputs[0])

    # Crisp thin sepia topographic contour lines
    c_line = nt.nodes.new("ShaderNodeMapRange")
    c_line.inputs["From Min"].default_value = 0.025
    c_line.inputs["From Max"].default_value = 0.075
    c_line.inputs["To Min"].default_value = 0.58
    c_line.inputs["To Max"].default_value = 0.0
    nt.links.new(c_abs.outputs["Value"], c_line.inputs["Value"])

    # Thicker index contours every 4th line (4.5 levels)
    ci_mul = nt.nodes.new("ShaderNodeMath")
    ci_mul.operation = "MULTIPLY"
    ci_mul.inputs[1].default_value = 4.5
    nt.links.new(n_elev.outputs["Fac"], ci_mul.inputs[0])
    ci_fr = nt.nodes.new("ShaderNodeMath")
    ci_fr.operation = "FRACT"
    nt.links.new(ci_mul.outputs["Value"], ci_fr.inputs[0])
    ci_sub = nt.nodes.new("ShaderNodeMath")
    ci_sub.operation = "SUBTRACT"
    ci_sub.inputs[1].default_value = 0.5
    nt.links.new(ci_fr.outputs["Value"], ci_sub.inputs[0])
    ci_abs = nt.nodes.new("ShaderNodeMath")
    ci_abs.operation = "ABSOLUTE"
    nt.links.new(ci_sub.outputs["Value"], ci_abs.inputs[0])

    ci_line = nt.nodes.new("ShaderNodeMapRange")
    ci_line.inputs["From Min"].default_value = 0.014
    ci_line.inputs["From Max"].default_value = 0.042
    ci_line.inputs["To Min"].default_value = 0.78
    ci_line.inputs["To Max"].default_value = 0.0
    nt.links.new(ci_abs.outputs["Value"], ci_line.inputs["Value"])

    # Printed neatline map border (u in [0.055, 0.945], v in [0.075, 0.925])
    # Mask contours strictly inside the neatline border!
    in_x = nt.nodes.new("ShaderNodeMapRange")
    in_x.inputs["From Min"].default_value = 0.435
    in_x.inputs["From Max"].default_value = 0.445
    in_x.inputs["To Min"].default_value = 1.0
    in_x.inputs["To Max"].default_value = 0.0
    nt.links.new(adu.outputs["Value"], in_x.inputs["Value"])

    in_y = nt.nodes.new("ShaderNodeMapRange")
    in_y.inputs["From Min"].default_value = 0.415
    in_y.inputs["From Max"].default_value = 0.425
    in_y.inputs["To Min"].default_value = 1.0
    in_y.inputs["To Max"].default_value = 0.0
    nt.links.new(adv.outputs["Value"], in_y.inputs["Value"])

    inside = nt.nodes.new("ShaderNodeMath")
    inside.operation = "MULTIPLY"
    nt.links.new(in_x.outputs["Result"], inside.inputs[0])
    nt.links.new(in_y.outputs["Result"], inside.inputs[1])

    # Thin neatline border frame right around the inside boundary
    bx_d = nt.nodes.new("ShaderNodeMath")
    bx_d.operation = "SUBTRACT"
    bx_d.inputs[1].default_value = 0.442
    nt.links.new(adu.outputs["Value"], bx_d.inputs[0])
    bx_a = nt.nodes.new("ShaderNodeMath")
    bx_a.operation = "ABSOLUTE"
    nt.links.new(bx_d.outputs["Value"], bx_a.inputs[0])
    bx_l = nt.nodes.new("ShaderNodeMapRange")
    bx_l.inputs["From Min"].default_value = 0.002
    bx_l.inputs["From Max"].default_value = 0.006
    bx_l.inputs["To Min"].default_value = 0.72
    bx_l.inputs["To Max"].default_value = 0.0
    nt.links.new(bx_a.outputs["Value"], bx_l.inputs["Value"])
    bx_clip = nt.nodes.new("ShaderNodeMath")
    bx_clip.operation = "MULTIPLY"
    nt.links.new(bx_l.outputs["Result"], bx_clip.inputs[0])
    nt.links.new(in_y.outputs["Result"], bx_clip.inputs[1])

    by_d = nt.nodes.new("ShaderNodeMath")
    by_d.operation = "SUBTRACT"
    by_d.inputs[1].default_value = 0.422
    nt.links.new(adv.outputs["Value"], by_d.inputs[0])
    by_a = nt.nodes.new("ShaderNodeMath")
    by_a.operation = "ABSOLUTE"
    nt.links.new(by_d.outputs["Value"], by_a.inputs[0])
    by_l = nt.nodes.new("ShaderNodeMapRange")
    by_l.inputs["From Min"].default_value = 0.002
    by_l.inputs["From Max"].default_value = 0.007
    by_l.inputs["To Min"].default_value = 0.72
    by_l.inputs["To Max"].default_value = 0.0
    nt.links.new(by_a.outputs["Value"], by_l.inputs["Value"])
    by_clip = nt.nodes.new("ShaderNodeMath")
    by_clip.operation = "MULTIPLY"
    nt.links.new(by_l.outputs["Result"], by_clip.inputs[0])
    nt.links.new(in_x.outputs["Result"], by_clip.inputs[1])

    border_l = nt.nodes.new("ShaderNodeMath")
    border_l.operation = "MAXIMUM"
    nt.links.new(bx_clip.outputs["Value"], border_l.inputs[0])
    nt.links.new(by_clip.outputs["Value"], border_l.inputs[1])

    # Combine fine & index contours inside neatline
    contours = nt.nodes.new("ShaderNodeMath")
    contours.operation = "MAXIMUM"
    nt.links.new(c_line.outputs["Result"], contours.inputs[0])
    nt.links.new(ci_line.outputs["Result"], contours.inputs[1])

    contours_in = nt.nodes.new("ShaderNodeMath")
    contours_in.operation = "MULTIPLY"
    nt.links.new(contours.outputs["Value"], contours_in.inputs[0])
    nt.links.new(inside.outputs["Value"], contours_in.inputs[1])

    ink_all = nt.nodes.new("ShaderNodeMath")
    ink_all.operation = "MAXIMUM"
    ink_all.use_clamp = True
    nt.links.new(contours_in.outputs["Value"], ink_all.inputs[0])
    nt.links.new(border_l.outputs["Value"], ink_all.inputs[1])

    # Mix faint faded sepia-brown contour ink onto aged parchment
    mix_ink = nt.nodes.new("ShaderNodeMix")
    mix_ink.data_type = "RGBA"
    mix_ink.inputs["B"].default_value = (0.16, 0.105, 0.052, 1.0)
    nt.links.new(ink_all.outputs["Value"], mix_ink.inputs["Factor"])
    nt.links.new(mix_vig.outputs["Result"], mix_ink.inputs["A"])

    # --- Faint reddish-ochre mountain pass trail / ridge route across map ---
    n_trail = nt.nodes.new("ShaderNodeTexNoise")
    n_trail.inputs["Scale"].default_value = 1.9
    n_trail.inputs["Detail"].default_value = 2.0
    nt.links.new(tc.outputs["UV"], n_trail.inputs["Vector"])
    tr_sub = nt.nodes.new("ShaderNodeMath")
    tr_sub.operation = "SUBTRACT"
    tr_sub.inputs[1].default_value = 0.50
    nt.links.new(n_trail.outputs["Fac"], tr_sub.inputs[0])
    tr_abs = nt.nodes.new("ShaderNodeMath")
    tr_abs.operation = "ABSOLUTE"
    nt.links.new(tr_sub.outputs["Value"], tr_abs.inputs[0])
    tr_line = nt.nodes.new("ShaderNodeMapRange")
    tr_line.inputs["From Min"].default_value = 0.004
    tr_line.inputs["From Max"].default_value = 0.016
    tr_line.inputs["To Min"].default_value = 0.55
    tr_line.inputs["To Max"].default_value = 0.0
    nt.links.new(tr_abs.outputs["Value"], tr_line.inputs["Value"])
    tr_in = nt.nodes.new("ShaderNodeMath")
    tr_in.operation = "MULTIPLY"
    nt.links.new(tr_line.outputs["Result"], tr_in.inputs[0])
    nt.links.new(inside.outputs["Value"], tr_in.inputs[1])

    mix_trail = nt.nodes.new("ShaderNodeMix")
    mix_trail.data_type = "RGBA"
    mix_trail.inputs["B"].default_value = (0.36, 0.11, 0.06, 1.0)
    nt.links.new(tr_in.outputs["Value"], mix_trail.inputs["Factor"])
    nt.links.new(mix_ink.outputs["Result"], mix_trail.inputs["A"])

    # --- Worn white/dark fold crease lines at u=0.33, u=0.67, v=0.50 ---
    def _crease_mask(sock, pos, half_w=0.012):
        sub = nt.nodes.new("ShaderNodeMath")
        sub.operation = "SUBTRACT"
        sub.inputs[1].default_value = pos
        nt.links.new(sock, sub.inputs[0])
        ab = nt.nodes.new("ShaderNodeMath")
        ab.operation = "ABSOLUTE"
        nt.links.new(sub.outputs["Value"], ab.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.0
        mr.inputs["From Max"].default_value = half_w
        mr.inputs["To Min"].default_value = 1.0
        mr.inputs["To Max"].default_value = 0.0
        nt.links.new(ab.outputs["Value"], mr.inputs["Value"])
        return mr.outputs["Result"]

    cr1 = _crease_mask(sep.outputs["X"], 0.333, 0.016)
    cr2 = _crease_mask(sep.outputs["X"], 0.667, 0.016)
    cr3 = _crease_mask(sep.outputs["Y"], 0.500, 0.020)

    cr_12 = nt.nodes.new("ShaderNodeMath")
    cr_12.operation = "MAXIMUM"
    nt.links.new(cr1, cr_12.inputs[0])
    nt.links.new(cr2, cr_12.inputs[1])
    cr_all = nt.nodes.new("ShaderNodeMath")
    cr_all.operation = "MAXIMUM"
    nt.links.new(cr_12.outputs["Value"], cr_all.inputs[0])
    nt.links.new(cr3, cr_all.inputs[1])

    # Slightly worn pale fibrous paper along fold creases
    cr_scale = nt.nodes.new("ShaderNodeMath")
    cr_scale.operation = "MULTIPLY"
    cr_scale.inputs[1].default_value = 0.32
    nt.links.new(cr_all.outputs["Value"], cr_scale.inputs[0])

    mix_cr = nt.nodes.new("ShaderNodeMix")
    mix_cr.data_type = "RGBA"
    mix_cr.inputs["B"].default_value = (0.78, 0.70, 0.52, 1.0)
    nt.links.new(cr_scale.outputs["Value"], mix_cr.inputs["Factor"])
    nt.links.new(mix_trail.outputs["Result"], mix_cr.inputs["A"])
    nt.links.new(mix_cr.outputs["Result"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Roughness", 0.90)
    _set_input(bsdf, "Specular IOR Level", 0.14)
    _set_input(bsdf, "Sheen Weight", 0.35)
    _set_input(bsdf, "Subsurface Weight", 0.14)
    _set_input(bsdf, "Subsurface Scale", 0.015)

    # Paper fiber + fold crease bump
    b_comb = nt.nodes.new("ShaderNodeMix")
    b_comb.data_type = "FLOAT"
    b_comb.inputs["Factor"].default_value = 0.55
    nt.links.new(n_fiber.outputs["Fac"], b_comb.inputs["A"])
    nt.links.new(cr_all.outputs["Value"], b_comb.inputs["B"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.005
    nt.links.new(b_comb.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_map(name="map"):
    """Build a curled old paper map 0.9 x 0.6, origin at centre, facing -Y.

    Features curled scroll edges, physical fold creases, slightly worn handmade
    paper border, and procedural topographic contour lines.
    """
    root = _make_root(name)
    col = _get_collection()
    mat_map = _mat_old_map(name)

    w, h = 0.90, 0.60
    nx, nz = 54, 38

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    grid = []

    for iz in range(nz + 1):
        v = iz / nz  # 0 (bottom) .. 1 (top)
        row = []
        for ix in range(nx + 1):
            u = ix / nx  # 0 (left) .. 1 (right)
            # Base flat centered coords in X (-0.45..0.45) and Z (-0.30..0.30)
            x0 = (u - 0.5) * w
            z0 = (v - 0.5) * h

            # Subtle deckled/worn paper edge wobble
            edge_wob_x = 0.004 * _fbm2(v * 9.0, u * 2.0, seed=301, octaves=2)
            edge_wob_z = 0.004 * _fbm2(u * 9.0, v * 2.0, seed=307, octaves=2)

            # Curled scroll edges along left & right (curling softly forward toward -Y)
            curl_l = _smoothstep(0.24, 0.0, u)
            curl_r = _smoothstep(0.76, 1.0, u)
            # Scroll arc pulls X slightly inward as edge curls toward -Y
            x = x0 + edge_wob_x + 0.042 * (curl_l ** 2.1) - 0.045 * (curl_r ** 2.1)
            y_curl = -0.095 * (curl_l ** 1.8) - 0.105 * (curl_r ** 1.8)

            # Slight top/bottom corner dog-ear curl (handmade used map feel!)
            corner_tr = _smoothstep(0.72, 1.0, u) * _smoothstep(0.68, 1.0, v)
            corner_bl = _smoothstep(0.26, 0.0, u) * _smoothstep(0.30, 0.0, v)
            y_corner = 0.028 * corner_tr - 0.022 * corner_bl

            # Gentle overall hand-held bow + physical fold creases at u=1/3, u=2/3, v=1/2
            y_bow = 0.022 * math.sin(math.pi * u) + 0.015 * math.cos(math.pi * (v - 0.5))
            # Sharp physical crease troughs/peaks at the 3 map fold lines
            f1 = 0.012 * math.exp(-((u - 0.333) / 0.022) ** 2)
            f2 = -0.011 * math.exp(-((u - 0.667) / 0.022) ** 2)
            f3 = 0.010 * math.exp(-((v - 0.500) / 0.028) ** 2)
            # Subtle organic paper crumple
            crumple = 0.007 * _fbm2(u * 5.2, v * 4.5, seed=313, octaves=3)

            y = y_curl + y_corner + y_bow + f1 + f2 + f3 + crumple
            z = z0 + edge_wob_z - 0.012 * (curl_l * (0.5 - v))

            row.append(bm.verts.new((x, y, z)))
        grid.append(row)

    for iz in range(nz):
        for ix in range(nx):
            # Winding so front normal faces -Y (toward camera)
            f = bm.faces.new((
                grid[iz][ix],
                grid[iz][ix + 1],
                grid[iz + 1][ix + 1],
                grid[iz + 1][ix],
            ))
            uvs = [
                (ix / nx, iz / nz),
                ((ix + 1) / nx, iz / nz),
                ((ix + 1) / nx, (iz + 1) / nz),
                (ix / nx, (iz + 1) / nz),
            ]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    sheet = _finalize_mesh_obj(
        f"{name}_sheet", bm, parent=root, mat=mat_map, smooth=True, col=col, recalc_normals=False
    )
    sol = sheet.modifiers.new(name="paper_thickness", type="SOLIDIFY")
    sol.thickness = 0.007
    sol.offset = 0.0

    return root


# ---------------------------------------------------------------------------
# 2. Vintage Field Binoculars (0.42 wide, origin at centre, looking along -Y)
# ---------------------------------------------------------------------------

def _mat_worn_olive_brass(prefix, seed=61):
    """Hand-painted matte worn black over clay/metal with brushed strokes, brown crevice wash & dry-brushed brass edges."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_body")
    mat["aged"] = 1
    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # Directional brush strokes along binocular barrels (Y)
    map_b = nt.nodes.new("ShaderNodeMapping")
    map_b.inputs["Scale"].default_value = (44.0, 5.5, 44.0)
    map_b.inputs["Location"].default_value = (seed * 0.7, seed * 0.3, 0.0)
    nt.links.new(tc.outputs["Object"], map_b.inputs["Vector"])

    n_brush = nt.nodes.new("ShaderNodeTexNoise")
    n_brush.inputs["Scale"].default_value = 3.2
    n_brush.inputs["Detail"].default_value = 10.0
    n_brush.inputs["Roughness"].default_value = 0.76
    n_brush.inputs["Distortion"].default_value = 0.35
    nt.links.new(map_b.outputs["Vector"], n_brush.inputs["Vector"])

    # Tactile hand-painted acrylic stipple / clay micro-texture
    n_stipple = nt.nodes.new("ShaderNodeTexNoise")
    n_stipple.inputs["Scale"].default_value = 125.0
    n_stipple.inputs["Detail"].default_value = 10.0
    n_stipple.inputs["Roughness"].default_value = 0.80
    nt.links.new(tc.outputs["Object"], n_stipple.inputs["Vector"])

    # Broad patchy paint wear / hand-mixed dark charcoal variation
    n_wear = nt.nodes.new("ShaderNodeTexNoise")
    n_wear.inputs["Scale"].default_value = 22.0 + (seed % 7)
    n_wear.inputs["Detail"].default_value = 8.0
    n_wear.inputs["Roughness"].default_value = 0.70
    nt.links.new(tc.outputs["Object"], n_wear.inputs["Vector"])

    paint_pat = nt.nodes.new("ShaderNodeMix")
    paint_pat.data_type = "FLOAT"
    paint_pat.inputs["Factor"].default_value = 0.45
    nt.links.new(n_brush.outputs["Fac"], paint_pat.inputs["A"])
    nt.links.new(n_wear.outputs["Fac"], paint_pat.inputs["B"])

    # Dull hand-painted charcoal-black acrylic paint (true matte black-charcoal, NOT brown woodgrain!)
    paint_ramp = nt.nodes.new("ShaderNodeValToRGB")
    paint_ramp.color_ramp.elements[0].position = 0.22
    paint_ramp.color_ramp.elements[0].color = (0.014, 0.015, 0.017, 1.0)
    e_m = paint_ramp.color_ramp.elements.new(0.56)
    e_m.color = (0.030, 0.031, 0.033, 1.0)
    paint_ramp.color_ramp.elements[2].position = 0.88
    paint_ramp.color_ramp.elements[2].color = (0.054, 0.054, 0.056, 1.0)
    nt.links.new(paint_pat.outputs["Result"], paint_ramp.inputs["Fac"])

    # Dry-brushed tarnished brass ONLY on sharp worn corners, prism rims & dent ridges (threshold 0.526..0.576)
    pt_ramp = nt.nodes.new("ShaderNodeValToRGB")
    pt_ramp.color_ramp.elements[0].position = 0.526
    pt_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    pt_ramp.color_ramp.elements[1].position = 0.576
    pt_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(geom.outputs["Pointiness"], pt_ramp.inputs["Fac"])

    bristle = nt.nodes.new("ShaderNodeMapRange")
    bristle.inputs["From Min"].default_value = 0.42
    bristle.inputs["From Max"].default_value = 0.78
    bristle.inputs["To Min"].default_value = 0.0
    bristle.inputs["To Max"].default_value = 0.92
    nt.links.new(n_brush.outputs["Fac"], bristle.inputs["Value"])

    brass_fac = nt.nodes.new("ShaderNodeMath")
    brass_fac.operation = "MULTIPLY"
    brass_fac.use_clamp = True
    nt.links.new(pt_ramp.outputs["Color"], brass_fac.inputs[0])
    nt.links.new(bristle.outputs["Result"], brass_fac.inputs[1])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs["B"].default_value = (0.38, 0.27, 0.085, 1.0)  # hand-brushed antique brass edge scuff
    nt.links.new(brass_fac.outputs["Value"], mix_col.inputs["Factor"])
    nt.links.new(paint_ramp.outputs["Color"], mix_col.inputs["A"])

    # Warm brown wash & dust pooled in crevices via AO
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.065

    crev = nt.nodes.new("ShaderNodeMapRange")
    crev.inputs["From Min"].default_value = 0.22
    crev.inputs["From Max"].default_value = 0.80
    crev.inputs["To Min"].default_value = 0.62
    crev.inputs["To Max"].default_value = 0.0
    nt.links.new(ao.outputs["AO"], crev.inputs["Value"])

    mix_wash = nt.nodes.new("ShaderNodeMix")
    mix_wash.data_type = "RGBA"
    mix_wash.inputs["B"].default_value = (0.042, 0.030, 0.018, 1.0)
    nt.links.new(crev.outputs["Result"], mix_wash.inputs["Factor"])
    nt.links.new(mix_col.outputs["Result"], mix_wash.inputs["A"])
    nt.links.new(mix_wash.outputs["Result"], bsdf.inputs["Base Color"])

    # Matte acrylic black paint (~0.14 metallic) -> brushed brass scuffs (~0.62 metallic) on edges
    met_mix = nt.nodes.new("ShaderNodeMix")
    met_mix.data_type = "FLOAT"
    met_mix.inputs["A"].default_value = 0.14
    met_mix.inputs["B"].default_value = 0.62
    nt.links.new(brass_fac.outputs["Value"], met_mix.inputs["Factor"])
    nt.links.new(met_mix.outputs["Result"], bsdf.inputs["Metallic"])

    # Roughness 0.48..0.82: velvety hand-painted matte black, softer metallic sheen on brass edge wear
    rgh_base = nt.nodes.new("ShaderNodeMapRange")
    rgh_base.inputs["From Min"].default_value = 0.20
    rgh_base.inputs["From Max"].default_value = 0.80
    rgh_base.inputs["To Min"].default_value = 0.60
    rgh_base.inputs["To Max"].default_value = 0.80
    nt.links.new(paint_pat.outputs["Result"], rgh_base.inputs["Value"])

    rgh_mix = nt.nodes.new("ShaderNodeMix")
    rgh_mix.data_type = "FLOAT"
    rgh_mix.inputs["B"].default_value = 0.46
    nt.links.new(brass_fac.outputs["Value"], rgh_mix.inputs["Factor"])
    nt.links.new(rgh_base.outputs["Result"], rgh_mix.inputs["A"])
    nt.links.new(rgh_mix.outputs["Result"], bsdf.inputs["Roughness"])

    _set_input(bsdf, "Specular IOR Level", 0.34)
    _set_input(bsdf, "Coat Weight", 0.0)

    b_mix = nt.nodes.new("ShaderNodeMix")
    b_mix.data_type = "FLOAT"
    b_mix.inputs["Factor"].default_value = 0.45
    nt.links.new(n_brush.outputs["Fac"], b_mix.inputs["A"])
    nt.links.new(n_stipple.outputs["Fac"], b_mix.inputs["B"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.26
    bump.inputs["Distance"].default_value = 0.005
    nt.links.new(b_mix.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _mat_binoc_painted_brass(prefix, seed=67):
    """Hand-painted brushed tarnished antique brass (matches spyglass/musket metallic hobby-paint finish)."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_brass")
    mat["aged"] = 1
    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # Fine hand-brushed metallic gold/brass strokes
    map_b = nt.nodes.new("ShaderNodeMapping")
    map_b.inputs["Scale"].default_value = (42.0, 9.0, 42.0)
    map_b.inputs["Location"].default_value = (seed * 0.4, seed * 0.9, 0.0)
    nt.links.new(tc.outputs["Object"], map_b.inputs["Vector"])

    n_brush = nt.nodes.new("ShaderNodeTexNoise")
    n_brush.inputs["Scale"].default_value = 3.8
    n_brush.inputs["Detail"].default_value = 10.0
    n_brush.inputs["Roughness"].default_value = 0.76
    nt.links.new(map_b.outputs["Vector"], n_brush.inputs["Vector"])

    n_mottle = nt.nodes.new("ShaderNodeTexNoise")
    n_mottle.inputs["Scale"].default_value = 34.0 + seed * 0.2
    n_mottle.inputs["Detail"].default_value = 8.0
    n_mottle.inputs["Roughness"].default_value = 0.74
    nt.links.new(tc.outputs["Object"], n_mottle.inputs["Vector"])

    pat = nt.nodes.new("ShaderNodeMix")
    pat.data_type = "FLOAT"
    pat.inputs["Factor"].default_value = 0.46
    nt.links.new(n_brush.outputs["Fac"], pat.inputs["A"])
    nt.links.new(n_mottle.outputs["Fac"], pat.inputs["B"])

    # Rich tarnished bronze-brass acrylic paint (dark antique tarnish -> warm rubbed brass -> brushed highlight)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (0.075, 0.050, 0.014, 1.0)  # deep oxidized bronze tarnish
    e_m = ramp.color_ramp.elements.new(0.55)
    e_m.color = (0.255, 0.180, 0.048, 1.0)  # brushed antique brass paint
    ramp.color_ramp.elements[2].position = 0.88
    ramp.color_ramp.elements[2].color = (0.460, 0.340, 0.108, 1.0)  # rubbed warm gold-brass streak
    nt.links.new(pat.outputs["Result"], ramp.inputs["Fac"])

    # Pale brushed gold-brass highlights on raised knurling & rim ridges
    pt = nt.nodes.new("ShaderNodeValToRGB")
    pt.color_ramp.elements[0].position = 0.512
    pt.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    pt.color_ramp.elements[1].position = 0.560
    pt.color_ramp.elements[1].color = (0.85, 0.85, 0.85, 1.0)
    nt.links.new(geom.outputs["Pointiness"], pt.inputs["Fac"])

    mix_b = nt.nodes.new("ShaderNodeMix")
    mix_b.data_type = "RGBA"
    mix_b.inputs["B"].default_value = (0.64, 0.50, 0.20, 1.0)
    nt.links.new(pt.outputs["Color"], mix_b.inputs["Factor"])
    nt.links.new(ramp.outputs["Color"], mix_b.inputs["A"])

    # Dark umber wash & grime pooled in knurling valleys & bezel seams
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.065

    crev = nt.nodes.new("ShaderNodeMapRange")
    crev.inputs["From Min"].default_value = 0.25
    crev.inputs["From Max"].default_value = 0.86
    crev.inputs["To Min"].default_value = 0.88
    crev.inputs["To Max"].default_value = 0.0
    nt.links.new(ao.outputs["AO"], crev.inputs["Value"])

    mix_w = nt.nodes.new("ShaderNodeMix")
    mix_w.data_type = "RGBA"
    mix_w.inputs["B"].default_value = (0.032, 0.021, 0.009, 1.0)
    nt.links.new(crev.outputs["Result"], mix_w.inputs["Factor"])
    nt.links.new(mix_b.outputs["Result"], mix_w.inputs["A"])
    nt.links.new(mix_w.outputs["Result"], bsdf.inputs["Base Color"])

    # Metallic acrylic brass paint (0.62..0.78 on brushed metal, 0.08 in brown wash crevices)
    met_dry = nt.nodes.new("ShaderNodeMix")
    met_dry.data_type = "FLOAT"
    met_dry.inputs["A"].default_value = 0.62
    met_dry.inputs["B"].default_value = 0.78
    nt.links.new(pt.outputs["Color"], met_dry.inputs["Factor"])

    met_fin = nt.nodes.new("ShaderNodeMix")
    met_fin.data_type = "FLOAT"
    met_fin.inputs["B"].default_value = 0.08
    nt.links.new(crev.outputs["Result"], met_fin.inputs["Factor"])
    nt.links.new(met_dry.outputs["Result"], met_fin.inputs["A"])
    nt.links.new(met_fin.outputs["Result"], bsdf.inputs["Metallic"])

    # Soft brushed satin metallic highlights (0.42..0.64), matte in crevices (0.84)
    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.inputs["To Min"].default_value = 0.42
    rmap.inputs["To Max"].default_value = 0.64
    nt.links.new(pat.outputs["Result"], rmap.inputs["Value"])

    rfin = nt.nodes.new("ShaderNodeMix")
    rfin.data_type = "FLOAT"
    rfin.inputs["B"].default_value = 0.84
    nt.links.new(crev.outputs["Result"], rfin.inputs["Factor"])
    nt.links.new(rmap.outputs["Result"], rfin.inputs["A"])
    nt.links.new(rfin.outputs["Result"], bsdf.inputs["Roughness"])

    _set_input(bsdf, "Coat Weight", 0.0)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.0045
    nt.links.new(pat.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _mat_optical_lens(prefix):
    """Dark vintage miniature glass/resin lens with subtle dusty rim patina."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_lens")
    mat["aged"] = 1
    tc = nt.nodes.new("ShaderNodeTexCoord")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35

    n_dust = nt.nodes.new("ShaderNodeTexNoise")
    n_dust.inputs["Scale"].default_value = 60.0
    n_dust.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], n_dust.inputs["Vector"])

    # Subtle vintage dark slate-teal glass sheen
    mix_c = nt.nodes.new("ShaderNodeMix")
    mix_c.data_type = "RGBA"
    mix_c.inputs["A"].default_value = (0.012, 0.020, 0.026, 1.0)
    mix_c.inputs["B"].default_value = (0.042, 0.088, 0.105, 1.0)
    nt.links.new(lw.outputs["Facing"], mix_c.inputs["Factor"])
    nt.links.new(mix_c.outputs["Result"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Metallic", 0.10)
    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.inputs["To Min"].default_value = 0.10
    rmap.inputs["To Max"].default_value = 0.26
    nt.links.new(n_dust.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])
    _set_input(bsdf, "Specular IOR Level", 0.65)
    _set_input(bsdf, "Coat Weight", 0.45)
    _set_input(bsdf, "Coat Roughness", 0.14)
    return mat


def _add_knurled_cylinder(bm, p0, p1, radius, teeth=28, depth=0.0035):
    """Add a finely knurled focus-wheel / bezel ring along axis p0 -> p1."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = v1 - v0
    length = axis.length
    if length < 1e-6:
        return
    z_dir = axis.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z_dir.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    x_dir = ref.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    n_pts = teeth * 2
    rings = []
    for t in (0.0, 0.12, 0.50, 0.88, 1.0):
        c = v0 + axis * t
        ch = 0.0 if 0.05 < t < 0.95 else 0.002
        ring = []
        for k in range(n_pts):
            ang = math.tau * k / n_pts
            r = (radius - ch) + (depth if (k % 2 == 0 and 0.05 < t < 0.95) else 0.0)
            pt = c + (x_dir * math.cos(ang) + y_dir * math.sin(ang)) * r
            ring.append(pt)
        rings.append(ring)
    _add_loft(bm, rings, closed_caps=True)


def build_binoculars(name="binoculars"):
    """Build handmade vintage military binoculars, 0.42 wide, origin at centre, looking along -Y.

    Hand-painted black and brushed tarnished brass, softly dented and wobbly like a stop-motion prop.
    """
    root = _make_root(name)
    col = _get_collection()

    mat_body = _mat_worn_olive_brass(name, seed=61)
    mat_brass = _mat_binoc_painted_brass(name, seed=67)
    mat_lens = _mat_optical_lens(name)

    x_obj = 0.132
    x_eye = 0.088

    bm_body = bmesh.new()
    bm_brass = bmesh.new()
    bm_lens = bmesh.new()

    for side in (-1.0, 1.0):
        xo = side * x_obj
        xe = side * x_eye

        # --- Front tapered objective barrel (segmented so wobble & dents sculpt cleanly) ---
        _add_segmented_cylinder(bm_body, (xo, -0.022, 0.0), (xo, -0.158, 0.0), 0.068, 0.0765, segments=24, rings_along=6)
        _add_segmented_cylinder(bm_body, (xo, -0.042, 0.0), (xo, -0.128, 0.0), 0.0715, 0.0755, segments=24, rings_along=4)

        # Worn painted brass front bezel rim ring
        bez_rings = []
        n_seg = 24
        for y_pos, r_ring in [
            (-0.155, 0.0772),
            (-0.167, 0.0774),
            (-0.178, 0.0772),
            (-0.182, 0.0740),
            (-0.178, 0.0652),
            (-0.156, 0.0640),
        ]:
            bez_rings.append([
                (xo + math.cos(math.tau * k / n_seg) * r_ring,
                 y_pos,
                 math.sin(math.tau * k / n_seg) * r_ring)
                for k in range(n_seg)
            ])
        _add_loft(bm_brass, bez_rings, closed_caps=True)

        # Objective glass lens dome recessed inside front bezel (facing -Y)
        lens_rings = []
        for frac, y_l in [(1.0, -0.158), (0.65, -0.165), (0.28, -0.169), (0.04, -0.171)]:
            r_l = 0.065 * frac
            lens_rings.append([
                (xo + math.cos(math.tau * k / 20) * r_l,
                 y_l,
                 math.sin(math.tau * k / 20) * r_l)
                for k in range(20)
            ])
        _add_loft(bm_lens, lens_rings, closed_caps=True)

        # --- Iconic Porro-prism kidney/stadium housing (segmented for organic handmade feel) ---
        _add_segmented_cylinder(bm_body, (xo, -0.032, 0.0), (xo, 0.086, 0.0), 0.0665, 0.0665, segments=22, rings_along=5)
        _add_segmented_cylinder(bm_body, (xe, -0.032, 0.0), (xe, 0.086, 0.0), 0.056, 0.056, segments=22, rings_along=5)
        _add_box(bm_body, ((xo + xe) * 0.5, 0.027, 0.0), (abs(xo - xe), 0.118, 0.112))

        # Exposed hand-painted brass prism end-plate trim bezels
        for y_plate in (-0.031, 0.085):
            _add_cylinder(bm_brass, (xo, y_plate - 0.0028, 0.0), (xo, y_plate + 0.0028, 0.0), 0.0672, 0.0672, segments=22)
            _add_cylinder(bm_brass, (xe, y_plate - 0.0028, 0.0), (xe, y_plate + 0.0028, 0.0), 0.0564, 0.0564, segments=22)

        # Brass strap lug boss tucked neatly on outer prism shoulder (within X <= 0.208)
        _add_box(bm_brass, (xo + side * 0.063, 0.028, 0.012), (0.018, 0.028, 0.022))

        # --- Eyepiece collar, ocular focus tube, knurled diopter ring & eyecup (+Y) ---
        _add_cylinder(bm_brass, (xe, 0.086, 0.0), (xe, 0.104, 0.0), 0.042, 0.038, segments=20)
        _add_segmented_cylinder(bm_body, (xe, 0.102, 0.0), (xe, 0.145, 0.0), 0.035, 0.033, segments=20, rings_along=3)
        _add_knurled_cylinder(bm_brass, (xe, 0.118, 0.0), (xe, 0.136, 0.0), 0.0365, teeth=22, depth=0.0024)
        ec_rings = []
        for y_ec, r_ec in [
            (0.142, 0.034),
            (0.168, 0.043),
            (0.178, 0.042),
            (0.176, 0.033),
            (0.150, 0.026),
        ]:
            ec_rings.append([
                (xe + math.cos(math.tau * k / 20) * r_ec,
                 y_ec,
                 math.sin(math.tau * k / 20) * r_ec)
                for k in range(20)
            ])
        _add_loft(bm_body, ec_rings, closed_caps=True)

        _add_cylinder(bm_lens, (xe, 0.146, 0.0), (xe, 0.154, 0.0), 0.026, 0.024, segments=16)

    # --- Central Hinge Bridge, Arms & Knurled Brass Focus Wheel ---
    _add_segmented_cylinder(bm_body, (0.0, -0.058, 0.0), (0.0, 0.102, 0.0), 0.020, 0.020, segments=16, rings_along=4)
    _add_cylinder(bm_brass, (0.0, -0.068, 0.0), (0.0, -0.056, 0.0), 0.023, 0.022, segments=16)
    _add_cylinder(bm_brass, (0.0, 0.098, 0.0), (0.0, 0.112, 0.0), 0.022, 0.019, segments=16)

    _add_box(bm_body, (0.0, -0.024, 0.0), (0.165, 0.026, 0.028))
    _add_box(bm_body, (0.0, 0.074, 0.0), (0.155, 0.024, 0.026))
    _add_box(bm_brass, (0.0, 0.108, 0.0), (0.176, 0.014, 0.018))

    _add_knurled_cylinder(bm_brass, (0.0, 0.008, 0.0), (0.0, 0.054, 0.0), 0.036, teeth=26, depth=0.0040)
    _add_cylinder(bm_body, (0.0, 0.014, 0.0), (0.0, 0.048, 0.0), 0.0345, 0.0345, segments=20)

    _bevel_sharp_edges(bm_body, width=0.0026, segments=2, angle_deg=32.0)
    _bevel_sharp_edges(bm_brass, width=0.0018, segments=2, angle_deg=36.0)

    # Handmade wobble & real localized field dents on barrels and brass bezels!
    _hand_sculpt_bmesh(bm_body, amp=0.0024, freq=26.0, seed=611, clamp_x=(-0.209, 0.209), normal_bias=0.65)
    _hand_sculpt_bmesh(bm_brass, amp=0.0018, freq=28.0, seed=619, clamp_x=(-0.210, 0.210), normal_bias=0.62)

    binoc_dents = [
        # Dent on left objective front brass rim (top-outer)
        ((-0.178, -0.175, 0.058), (0.65, 0.15, -0.75), 0.034, 0.0075),
        # Dent on right objective barrel mid-upper slope
        (( 0.168, -0.105, 0.062), (-0.55, 0.0, -0.82), 0.040, 0.0068),
        # Smaller ding on left prism shoulder
        ((-0.182,  0.022, 0.045), (0.78, 0.0, -0.62), 0.032, 0.0052),
        # Slight ding on right front brass rim (bottom-outer)
        (( 0.192, -0.172, -0.042), (-0.80, 0.10, 0.55), 0.030, 0.0062),
    ]
    _apply_dents(bm_body, binoc_dents)
    _apply_dents(bm_brass, binoc_dents)

    # Subtle low-profile paint/glue beads tucked strictly into barrel-to-prism seams
    _add_paint_blob(bm_body, (-0.138, -0.032, 0.064), radii=(0.006, 0.0025, 0.0025), seed=631)
    _add_paint_blob(bm_body, ( 0.122, -0.032, 0.063), radii=(0.006, 0.0025, 0.0025), seed=637)

    _finalize_mesh_obj(f"{name}_body", bm_body, parent=root, mat=mat_body, smooth=True, col=col)
    _finalize_mesh_obj(f"{name}_brass", bm_brass, parent=root, mat=mat_brass, smooth=True, col=col)
    _finalize_mesh_obj(f"{name}_lenses", bm_lens, parent=root, mat=mat_lens, smooth=True, col=col)

    return root


# ---------------------------------------------------------------------------
# 7. Campfire with Ring of Stones, Twigs, Glowing Embers, Sooty Tea Kettle
# ---------------------------------------------------------------------------

def _mat_charred_embers(prefix):
    """Ash, black charcoal, and pulsing red-orange glowing embers."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_embers")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Radial distance from campfire center in XY
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    x2 = nt.nodes.new("ShaderNodeMath")
    x2.operation = "MULTIPLY"
    nt.links.new(sep.outputs["X"], x2.inputs[0])
    nt.links.new(sep.outputs["X"], x2.inputs[1])
    y2 = nt.nodes.new("ShaderNodeMath")
    y2.operation = "MULTIPLY"
    nt.links.new(sep.outputs["Y"], y2.inputs[0])
    nt.links.new(sep.outputs["Y"], y2.inputs[1])
    r2 = nt.nodes.new("ShaderNodeMath")
    r2.operation = "ADD"
    nt.links.new(x2.outputs["Value"], r2.inputs[0])
    nt.links.new(y2.outputs["Value"], r2.inputs[1])
    rad = nt.nodes.new("ShaderNodeMath")
    rad.operation = "SQRT"
    nt.links.new(r2.outputs["Value"], rad.inputs[0])

    # Hot core falloff (glows hot inside r < 0.42, cool grey ash outside)
    rad_mask = nt.nodes.new("ShaderNodeMapRange")
    rad_mask.inputs["From Min"].default_value = 0.08
    rad_mask.inputs["From Max"].default_value = 0.46
    rad_mask.inputs["To Min"].default_value = 1.0
    rad_mask.inputs["To Max"].default_value = 0.0
    nt.links.new(rad.outputs["Value"], rad_mask.inputs["Value"])

    # Organic mottled ash & glowing coal clusters (distorted multi-scale noise, NO hex grid!)
    n_ash = nt.nodes.new("ShaderNodeTexNoise")
    n_ash.inputs["Scale"].default_value = 12.0
    n_ash.inputs["Detail"].default_value = 10.0
    n_ash.inputs["Roughness"].default_value = 0.85
    nt.links.new(tc.outputs["Object"], n_ash.inputs["Vector"])

    n_coals = nt.nodes.new("ShaderNodeTexNoise")
    n_coals.inputs["Scale"].default_value = 18.0
    n_coals.inputs["Detail"].default_value = 8.0
    n_coals.inputs["Roughness"].default_value = 0.72
    n_coals.inputs["Distortion"].default_value = 1.6
    nt.links.new(tc.outputs["Object"], n_coals.inputs["Vector"])

    # Dark charcoal & powdery grey wood ash base color
    ash_ramp = nt.nodes.new("ShaderNodeValToRGB")
    ash_ramp.color_ramp.elements[0].position = 0.22
    ash_ramp.color_ramp.elements[0].color = (0.014, 0.013, 0.013, 1.0)
    ash_ramp.color_ramp.elements[1].position = 0.82
    ash_ramp.color_ramp.elements[1].color = (0.105, 0.100, 0.095, 1.0)
    nt.links.new(n_ash.outputs["Fac"], ash_ramp.inputs["Fac"])
    nt.links.new(ash_ramp.outputs["Color"], bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.96)
    _set_input(bsdf, "Specular IOR Level", 0.08)

    # Organic glowing coal hot-spots peeking beneath ash
    coal_hot = nt.nodes.new("ShaderNodeMapRange")
    coal_hot.inputs["From Min"].default_value = 0.44
    coal_hot.inputs["From Max"].default_value = 0.76
    coal_hot.inputs["To Min"].default_value = 0.0
    coal_hot.inputs["To Max"].default_value = 1.0
    nt.links.new(n_coals.outputs["Fac"], coal_hot.inputs["Value"])

    glow_fac = nt.nodes.new("ShaderNodeMath")
    glow_fac.operation = "MULTIPLY"
    nt.links.new(coal_hot.outputs["Result"], glow_fac.inputs[0])
    nt.links.new(rad_mask.outputs["Result"], glow_fac.inputs[1])

    # Deep cherry red -> rich glowing orange -> warm amber coals (stays saturated under AgX)
    em_ramp = nt.nodes.new("ShaderNodeValToRGB")
    em_ramp.color_ramp.elements[0].position = 0.08
    em_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    e1 = em_ramp.color_ramp.elements.new(0.35)
    e1.color = (0.65, 0.035, 0.002, 1.0)
    e2 = em_ramp.color_ramp.elements.new(0.70)
    e2.color = (1.0, 0.20, 0.008, 1.0)
    em_ramp.color_ramp.elements[3].position = 0.95
    em_ramp.color_ramp.elements[3].color = (1.0, 0.52, 0.04, 1.0)
    nt.links.new(glow_fac.outputs["Value"], em_ramp.inputs["Fac"])
    nt.links.new(em_ramp.outputs["Color"], bsdf.inputs["Emission Color"])

    # Named Value node animated by `fire_flicker(root, phase)`
    pulse_val = nt.nodes.new("ShaderNodeValue")
    pulse_val.name = "ember_pulse"
    pulse_val.outputs[0].default_value = 4.6
    em_str = nt.nodes.new("ShaderNodeMath")
    em_str.operation = "MULTIPLY"
    nt.links.new(glow_fac.outputs["Value"], em_str.inputs[0])
    nt.links.new(pulse_val.outputs[0], em_str.inputs[1])
    nt.links.new(em_str.outputs["Value"], bsdf.inputs["Emission Strength"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.78
    bump.inputs["Distance"].default_value = 0.025
    nt.links.new(n_ash.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _mat_charred_twig(prefix):
    """Weathered mountain bark transitioning to blackened glowing charred ends near the fire center."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_twig")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Distance from campfire origin (inner tips char & glow faintly!)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    x2 = nt.nodes.new("ShaderNodeMath")
    x2.operation = "MULTIPLY"
    nt.links.new(sep.outputs["X"], x2.inputs[0])
    nt.links.new(sep.outputs["X"], x2.inputs[1])
    y2 = nt.nodes.new("ShaderNodeMath")
    y2.operation = "MULTIPLY"
    nt.links.new(sep.outputs["Y"], y2.inputs[0])
    nt.links.new(sep.outputs["Y"], y2.inputs[1])
    r2 = nt.nodes.new("ShaderNodeMath")
    r2.operation = "ADD"
    nt.links.new(x2.outputs["Value"], r2.inputs[0])
    nt.links.new(y2.outputs["Value"], r2.inputs[1])
    rad = nt.nodes.new("ShaderNodeMath")
    rad.operation = "SQRT"
    nt.links.new(r2.outputs["Value"], rad.inputs[0])

    n_bark = nt.nodes.new("ShaderNodeTexNoise")
    n_bark.inputs["Scale"].default_value = 26.0
    n_bark.inputs["Detail"].default_value = 9.0
    n_bark.inputs["Roughness"].default_value = 0.80
    nt.links.new(tc.outputs["Object"], n_bark.inputs["Vector"])

    bark_ramp = nt.nodes.new("ShaderNodeValToRGB")
    bark_ramp.color_ramp.elements[0].position = 0.2
    bark_ramp.color_ramp.elements[0].color = (0.09, 0.06, 0.035, 1.0)
    bark_ramp.color_ramp.elements[1].position = 0.85
    bark_ramp.color_ramp.elements[1].color = (0.24, 0.17, 0.10, 1.0)
    nt.links.new(n_bark.outputs["Fac"], bark_ramp.inputs["Fac"])

    char_mask = nt.nodes.new("ShaderNodeMapRange")
    char_mask.inputs["From Min"].default_value = 0.16
    char_mask.inputs["From Max"].default_value = 0.36
    char_mask.inputs["To Min"].default_value = 1.0
    char_mask.inputs["To Max"].default_value = 0.0
    nt.links.new(rad.outputs["Value"], char_mask.inputs["Value"])

    mix_ch = nt.nodes.new("ShaderNodeMix")
    mix_ch.data_type = "RGBA"
    mix_ch.inputs["B"].default_value = (0.015, 0.014, 0.013, 1.0)
    nt.links.new(char_mask.outputs["Result"], mix_ch.inputs["Factor"])
    nt.links.new(bark_ramp.outputs["Color"], mix_ch.inputs["A"])
    nt.links.new(mix_ch.outputs["Result"], bsdf.inputs["Base Color"])

    # Faint glowing ember edge on the very hottest inner wood tips (r < 0.22)
    tip_glow = nt.nodes.new("ShaderNodeMapRange")
    tip_glow.inputs["From Min"].default_value = 0.06
    tip_glow.inputs["From Max"].default_value = 0.22
    tip_glow.inputs["To Min"].default_value = 1.0
    tip_glow.inputs["To Max"].default_value = 0.0
    nt.links.new(rad.outputs["Value"], tip_glow.inputs["Value"])

    g_mul = nt.nodes.new("ShaderNodeMath")
    g_mul.operation = "MULTIPLY"
    nt.links.new(tip_glow.outputs["Result"], g_mul.inputs[0])
    nt.links.new(n_bark.outputs["Fac"], g_mul.inputs[1])

    _set_input(bsdf, "Emission Color", (1.0, 0.24, 0.015, 1.0))
    em_s = nt.nodes.new("ShaderNodeMath")
    em_s.operation = "MULTIPLY"
    em_s.inputs[1].default_value = 2.6
    nt.links.new(g_mul.outputs["Value"], em_s.inputs[0])
    nt.links.new(em_s.outputs["Value"], bsdf.inputs["Emission Strength"])

    _set_input(bsdf, "Roughness", 0.92)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.008
    nt.links.new(n_bark.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _mat_sooty_kettle(prefix):
    """Hammered vintage metal campfire tea kettle heavily blackened with rising carbon soot."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_kettle")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])

    # Hammered tin/aluminum dimples + rising smoke soot streaks
    n_ham = nt.nodes.new("ShaderNodeTexNoise")
    n_ham.inputs["Scale"].default_value = 34.0
    n_ham.inputs["Detail"].default_value = 7.0
    n_ham.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n_ham.inputs["Vector"])

    map_soot = nt.nodes.new("ShaderNodeMapping")
    map_soot.inputs["Scale"].default_value = (1.8, 1.8, 0.75)
    nt.links.new(tc.outputs["Object"], map_soot.inputs["Vector"])

    n_soot = nt.nodes.new("ShaderNodeTexNoise")
    n_soot.inputs["Scale"].default_value = 8.5
    n_soot.inputs["Detail"].default_value = 8.0
    n_soot.inputs["Roughness"].default_value = 0.72
    n_soot.inputs["Distortion"].default_value = 0.85
    nt.links.new(map_soot.outputs["Vector"], n_soot.inputs["Vector"])

    # Kettle local Z goes from 0.0 (fire-scorched base) to ~0.26 (lid)
    z_soot = nt.nodes.new("ShaderNodeMapRange")
    z_soot.inputs["From Min"].default_value = 0.02
    z_soot.inputs["From Max"].default_value = 0.22
    z_soot.inputs["To Min"].default_value = 1.0
    z_soot.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["Z"], z_soot.inputs["Value"])

    # Combine Z gradient with rising soot wisps
    soot_add = nt.nodes.new("ShaderNodeMath")
    soot_add.operation = "MULTIPLY_ADD"
    soot_add.inputs[1].default_value = 0.85
    nt.links.new(z_soot.outputs["Result"], soot_add.inputs[0])
    nt.links.new(n_soot.outputs["Fac"], soot_add.inputs[2])

    soot_mask = nt.nodes.new("ShaderNodeMapRange")
    soot_mask.inputs["From Min"].default_value = 0.45
    soot_mask.inputs["From Max"].default_value = 0.95
    soot_mask.inputs["To Min"].default_value = 0.0
    soot_mask.inputs["To Max"].default_value = 1.0
    nt.links.new(soot_add.outputs["Value"], soot_mask.inputs["Value"])

    # Worn dull tin/tinned-copper kettle top mixed with matte black campfire soot on bottom
    metal_ramp = nt.nodes.new("ShaderNodeValToRGB")
    metal_ramp.color_ramp.elements[0].position = 0.25
    metal_ramp.color_ramp.elements[0].color = (0.18, 0.165, 0.145, 1.0)
    metal_ramp.color_ramp.elements[1].position = 0.80
    metal_ramp.color_ramp.elements[1].color = (0.42, 0.39, 0.34, 1.0)
    nt.links.new(n_ham.outputs["Fac"], metal_ramp.inputs["Fac"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs["B"].default_value = (0.016, 0.015, 0.015, 1.0)  # velvety carbon soot
    nt.links.new(soot_mask.outputs["Result"], mix_col.inputs["Factor"])
    nt.links.new(metal_ramp.outputs["Color"], mix_col.inputs["A"])
    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])

    # Metallic drops from 0.84 (bare kettle) to 0.04 (thick matte soot)
    met_mix = nt.nodes.new("ShaderNodeMix")
    met_mix.data_type = "FLOAT"
    met_mix.inputs["A"].default_value = 0.84
    met_mix.inputs["B"].default_value = 0.04
    nt.links.new(soot_mask.outputs["Result"], met_mix.inputs["Factor"])
    nt.links.new(met_mix.outputs["Result"], bsdf.inputs["Metallic"])

    # Roughness jumps from 0.36 (worn metal) to 0.95 (powdery black soot)
    rgh_mix = nt.nodes.new("ShaderNodeMix")
    rgh_mix.data_type = "FLOAT"
    rgh_mix.inputs["A"].default_value = 0.36
    rgh_mix.inputs["B"].default_value = 0.95
    nt.links.new(soot_mask.outputs["Result"], rgh_mix.inputs["Factor"])
    nt.links.new(rgh_mix.outputs["Result"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(n_ham.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _mat_flame(prefix):
    """Soft feathered miniature flame shader (warm yellow core -> orange -> transparent tips)."""
    mat, nt, bsdf, out = _new_material(f"{prefix}_mat_flame")
    nt.nodes.remove(bsdf)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45

    n_fl = nt.nodes.new("ShaderNodeTexNoise")
    n_fl.inputs["Scale"].default_value = 4.2
    n_fl.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Generated"], n_fl.inputs["Vector"])

    # Vertical color gradient: saturated golden-amber core -> deep orange -> crimson tip
    col_ramp = nt.nodes.new("ShaderNodeValToRGB")
    col_ramp.color_ramp.elements[0].position = 0.05
    col_ramp.color_ramp.elements[0].color = (1.0, 0.62, 0.05, 1.0)
    e1 = col_ramp.color_ramp.elements.new(0.42)
    e1.color = (1.0, 0.22, 0.008, 1.0)
    col_ramp.color_ramp.elements[2].position = 0.88
    col_ramp.color_ramp.elements[2].color = (0.65, 0.03, 0.001, 1.0)
    nt.links.new(sep.outputs["Z"], col_ramp.inputs["Fac"])

    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 4.2
    nt.links.new(col_ramp.outputs["Color"], em.inputs["Color"])

    # Soft wispy silhouette feathering (delicate glowing flame tongues, never thick white blobs)
    inv_f = nt.nodes.new("ShaderNodeMath")
    inv_f.operation = "SUBTRACT"
    inv_f.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv_f.inputs[1])

    edge_soft = nt.nodes.new("ShaderNodeMath")
    edge_soft.operation = "POWER"
    edge_soft.inputs[1].default_value = 1.9
    nt.links.new(inv_f.outputs["Value"], edge_soft.inputs[0])

    z_fade = nt.nodes.new("ShaderNodeMapRange")
    z_fade.inputs["From Min"].default_value = 0.12
    z_fade.inputs["From Max"].default_value = 0.92
    z_fade.inputs["To Min"].default_value = 0.85
    z_fade.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["Z"], z_fade.inputs["Value"])

    op1 = nt.nodes.new("ShaderNodeMath")
    op1.operation = "MULTIPLY"
    nt.links.new(edge_soft.outputs["Value"], op1.inputs[0])
    nt.links.new(z_fade.outputs["Result"], op1.inputs[1])

    op2 = nt.nodes.new("ShaderNodeMath")
    op2.operation = "MULTIPLY"
    op2.use_clamp = True
    nt.links.new(op1.outputs["Value"], op2.inputs[0])
    nt.links.new(n_fl.outputs["Fac"], op2.inputs[1])

    op_boost = nt.nodes.new("ShaderNodeMath")
    op_boost.operation = "MULTIPLY"
    op_boost.use_clamp = True
    op_boost.inputs[1].default_value = 1.85
    nt.links.new(op2.outputs["Value"], op_boost.inputs[0])

    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(op_boost.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    return mat


def fire_flicker(root, phase=0.0):
    """Animate campfire flames, ember glow, and warm firelight for `phase` in [0, 1], looping."""
    ph = float(phase) % 1.0
    tau = math.tau

    # Multi-harmonic looping flicker waveform (natural campfire crackle)
    f1 = math.sin(tau * ph)
    f2 = math.sin(tau * 2.0 * ph + 1.3)
    f3 = math.sin(tau * 3.0 * ph + 2.7)
    flick = 0.50 * f1 + 0.32 * f2 + 0.18 * f3  # roughly in [-1, 1]

    for child in root.children_recursive:
        # 1. Warm point light flicker (energy, subtle jitter, warm tint)
        if child.type == "LIGHT" and child.data is not None:
            base_e = float(child.get("neon_base_energy", 38.0))
            child.data.energy = base_e * (1.0 + 0.30 * flick)
            bx = float(child.get("neon_base_x", 0.0))
            by = float(child.get("neon_base_y", 0.0))
            bz = float(child.get("neon_base_z", 0.28))
            child.location = (
                bx + 0.022 * math.sin(tau * 2.0 * ph + 0.5),
                by + 0.022 * math.cos(tau * 3.0 * ph + 1.1),
                bz + 0.018 * flick,
            )
            g_ch = max(0.34, min(0.58, 0.44 + 0.07 * flick))
            child.data.color = (1.0, g_ch, 0.10 + 0.04 * max(0.0, flick))

        # 2. Flame tongue sway & vertical stretch
        elif child.type == "MESH" and "_flame_" in child.name:
            idx = int(child.get("neon_flame_idx", 0))
            ang_off = idx * 1.95
            s_z = 1.0 + 0.24 * math.sin(tau * 2.0 * ph + ang_off) + 0.12 * math.sin(tau * 3.0 * ph + ang_off * 1.7)
            s_xy = 1.0 - 0.09 * math.sin(tau * 2.0 * ph + ang_off)
            child.scale = (s_xy, s_xy, max(0.62, s_z))
            child.rotation_euler = (
                0.16 * math.sin(tau * ph + ang_off),
                0.16 * math.cos(tau * 2.0 * ph + ang_off * 0.7),
                float(child.get("neon_base_rz", 0.0)) + 0.22 * math.sin(tau * ph + ang_off),
            )

        # 3. Ember material emission pulse
        elif child.type == "MESH" and child.name.endswith("_embers") and child.data:
            for mat in child.data.materials:
                if mat and mat.node_tree:
                    val_node = mat.node_tree.nodes.get("ember_pulse")
                    if val_node is not None:
                        val_node.outputs[0].default_value = 3.8 + 1.65 * flick


def _mat_campfire_plaster_pebble(prefix, seed=73):
    """Warm hand-painted plaster pebbles for the campfire ring (mottled terracotta/ochre/taupe washes + fire-side soot)."""
    mat, nt, bsdf, _ = _new_material(f"{prefix}_mat_ring_stone")
    mat["aged"] = 1
    tc = nt.nodes.new("ShaderNodeTexCoord")
    oinfo = nt.nodes.new("ShaderNodeObjectInfo")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # High-enough scale for 0.25-unit pebbles so mottled watercolor/plaster brushstrokes show clearly on each stone!
    n_wash = nt.nodes.new("ShaderNodeTexNoise")
    n_wash.inputs["Scale"].default_value = 15.0
    n_wash.inputs["Detail"].default_value = 10.0
    n_wash.inputs["Roughness"].default_value = 0.76
    n_wash.inputs["Distortion"].default_value = 0.75
    nt.links.new(tc.outputs["Object"], n_wash.inputs["Vector"])

    # Fine chalky plaster porosity & mineral speckle
    n_plaster = nt.nodes.new("ShaderNodeTexNoise")
    n_plaster.inputs["Scale"].default_value = 72.0 + (seed % 7)
    n_plaster.inputs["Detail"].default_value = 11.0
    n_plaster.inputs["Roughness"].default_value = 0.88
    nt.links.new(tc.outputs["Object"], n_plaster.inputs["Vector"])

    # Combine brush wash with stronger per-pebble random so each painted plaster pebble has its own warm hue/value
    mix_v = nt.nodes.new("ShaderNodeMix")
    mix_v.data_type = "FLOAT"
    mix_v.inputs["Factor"].default_value = 0.52
    nt.links.new(n_wash.outputs["Fac"], mix_v.inputs["A"])
    nt.links.new(oinfo.outputs["Random"], mix_v.inputs["B"])

    # Warm painted-plaster pebble palette (varied terracotta-umber -> warm stone taupe -> ochre-buff -> pale warm plaster)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.18
    ramp.color_ramp.elements[0].color = (0.062, 0.044, 0.032, 1.0)  # deep warm umber-taupe plaster wash
    e1 = ramp.color_ramp.elements.new(0.45)
    e1.color = (0.148, 0.096, 0.066, 1.0)  # warm dusty terracotta-brown plaster
    e2 = ramp.color_ramp.elements.new(0.72)
    e2.color = (0.215, 0.172, 0.125, 1.0)  # warm ochre-buff sandstone plaster
    ramp.color_ramp.elements[3].position = 0.92
    ramp.color_ramp.elements[3].color = (0.285, 0.245, 0.195, 1.0)  # pale warm cream-grey limestone plaster
    nt.links.new(mix_v.outputs["Result"], ramp.inputs["Fac"])

    # Fine mineral grit speckling so surfaces read as real painted plaster, never smooth dough
    speck = nt.nodes.new("ShaderNodeMapRange")
    speck.inputs["From Min"].default_value = 0.28
    speck.inputs["From Max"].default_value = 0.78
    speck.inputs["To Min"].default_value = 0.62
    speck.inputs["To Max"].default_value = 1.15
    nt.links.new(n_plaster.outputs["Fac"], speck.inputs["Value"])

    mix_sp = nt.nodes.new("ShaderNodeMix")
    mix_sp.data_type = "RGBA"
    mix_sp.blend_type = "MULTIPLY"
    mix_sp.inputs["Factor"].default_value = 0.72
    nt.links.new(ramp.outputs["Color"], mix_sp.inputs["A"])
    nt.links.new(speck.outputs["Result"], mix_sp.inputs["B"])

    # Chalky warm cream dry-brush on raised pebble ridges
    pt_ramp = nt.nodes.new("ShaderNodeValToRGB")
    pt_ramp.color_ramp.elements[0].position = 0.510
    pt_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    pt_ramp.color_ramp.elements[1].position = 0.558
    pt_ramp.color_ramp.elements[1].color = (0.62, 0.62, 0.62, 1.0)
    nt.links.new(geom.outputs["Pointiness"], pt_ramp.inputs["Fac"])

    mix_dry = nt.nodes.new("ShaderNodeMix")
    mix_dry.data_type = "RGBA"
    mix_dry.inputs["B"].default_value = (0.38, 0.31, 0.23, 1.0)
    nt.links.new(pt_ramp.outputs["Color"], mix_dry.inputs["Factor"])
    nt.links.new(mix_sp.outputs["Result"], mix_dry.inputs["A"])

    # Charred soot smudge on inner fire-facing side of each ring pebble (local +Y faces campfire center)
    sep_obj = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep_obj.inputs["Vector"])

    soot_map = nt.nodes.new("ShaderNodeMapRange")
    soot_map.inputs["From Min"].default_value = 0.005
    soot_map.inputs["From Max"].default_value = 0.095
    soot_map.inputs["To Min"].default_value = 0.0
    soot_map.inputs["To Max"].default_value = 0.75
    nt.links.new(sep_obj.outputs["Y"], soot_map.inputs["Value"])

    soot_mod = nt.nodes.new("ShaderNodeMath")
    soot_mod.operation = "MULTIPLY"
    soot_mod.use_clamp = True
    nt.links.new(soot_map.outputs["Result"], soot_mod.inputs[0])
    nt.links.new(n_wash.outputs["Fac"], soot_mod.inputs[1])

    mix_soot = nt.nodes.new("ShaderNodeMix")
    mix_soot.data_type = "RGBA"
    mix_soot.inputs["B"].default_value = (0.022, 0.015, 0.011, 1.0)
    nt.links.new(soot_mod.outputs["Value"], mix_soot.inputs["Factor"])
    nt.links.new(mix_dry.outputs["Result"], mix_soot.inputs["A"])

    # Warm dark umber wash pooled in crevices via AO
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.38

    ao_ramp = nt.nodes.new("ShaderNodeValToRGB")
    ao_ramp.color_ramp.elements[0].position = 0.22
    ao_ramp.color_ramp.elements[0].color = (0.24, 0.16, 0.10, 1.0)
    ao_ramp.color_ramp.elements[1].position = 0.85
    ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao.outputs["AO"], ao_ramp.inputs["Fac"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.82
    nt.links.new(mix_soot.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(ao_ramp.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Metallic", 0.0)
    _set_input(bsdf, "Roughness", 0.94)
    _set_input(bsdf, "Specular IOR Level", 0.14)
    _set_input(bsdf, "Coat Weight", 0.0)

    b_mix = nt.nodes.new("ShaderNodeMix")
    b_mix.data_type = "FLOAT"
    b_mix.inputs["Factor"].default_value = 0.58
    nt.links.new(n_wash.outputs["Fac"], b_mix.inputs["A"])
    nt.links.new(n_plaster.outputs["Fac"], b_mix.inputs["B"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.78
    bump.inputs["Distance"].default_value = 0.036
    nt.links.new(b_mix.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _create_plaster_pebble_bmesh(sx, sy, sz, seed=1):
    """Create a plump, softly rounded hand-shaped plaster pebble with subtle carved facets & flat base."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    rng = random.Random(seed)
    rx = sx * 0.5
    ry = sy * 0.5
    rz = sz * 0.5
    asym_x = rng.uniform(-0.16, 0.16)
    asym_y = rng.uniform(-0.14, 0.14)
    # 3 subtle sculpted plaster plane facets so pebbles look hand-molded rather than smooth pillows
    facet_dirs = [
        Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0.2, 1.0))).normalized()
        for _ in range(3)
    ]
    for v in bm.verts:
        p = v.co.copy()
        n1 = _fbm3(p.x * 1.55, p.y * 1.55, p.z * 1.55, seed=seed, octaves=3)
        n2 = _fbm3(p.x * 4.2, p.y * 4.2, p.z * 4.2, seed=seed + 53, octaves=2)
        egg = 1.0 + asym_x * p.x + asym_y * p.y
        rad = egg * (1.0 + 0.18 * n1 + 0.065 * n2)
        for fd in facet_dirs:
            d = p.dot(fd)
            if d > 0.72:
                rad *= 1.0 - 0.16 * (d - 0.72)
        x = p.x * rx * rad
        y = p.y * ry * rad
        z = p.z * rz * rad
        if z < -0.52 * rz:
            z = -0.52 * rz + (z + 0.52 * rz) * 0.25
        v.co = Vector((x, y, z))
    return bm


def build_campfire(name="campfire"):
    """Build a miniature mountain campfire: ring of warm painted-plaster pebbles, twigs, embers, and sooty tea kettle.

    Origin sits at ground center (0, 0, 0). Use `fire_flicker(root, phase)` to animate.
    """
    rng = random.Random(7001)
    root = _make_root(name)
    col = _get_collection()

    mat_stone = _mat_campfire_plaster_pebble(name, seed=73)
    mat_embers = _mat_charred_embers(name)
    mat_twig = _mat_charred_twig(name)
    mat_kettle = _mat_sooty_kettle(name)
    mat_handle_wood = _mat_oiled_wood(name, seed=79, tint="brown")
    mat_flame = _mat_flame(name)

    # --- 7A. Ring of 11 Warm Painted-Plaster Pebbles (radius ~0.58) ---
    n_stones = 11
    for i in range(n_stones):
        ang = (math.tau * i / n_stones) + rng.uniform(-0.10, 0.10)
        rad = rng.uniform(0.52, 0.59)
        sx = rng.uniform(0.25, 0.35)
        sy = rng.uniform(0.20, 0.28)
        sz = rng.uniform(0.15, 0.22)
        bm_s = _create_plaster_pebble_bmesh(sx, sy, sz, seed=7100 + i * 29)
        _finalize_mesh_obj(
            f"{name}_stone_{i:02d}",
            bm_s,
            parent=root,
            mat=mat_stone,
            smooth=True,
            location=(math.cos(ang) * rad, math.sin(ang) * rad, sz * 0.38 - 0.008),
            rotation=(rng.uniform(-0.10, 0.10), rng.uniform(-0.10, 0.10), ang + math.pi * 0.5),
            col=col,
        )

    # Two flatter hearth trivet plaster pebbles tucked on the right-front edge of the embers to support the kettle
    for k, (hx, hy) in enumerate([(0.34, -0.10), (0.36, 0.10)]):
        bm_h = _create_plaster_pebble_bmesh(0.21, 0.16, 0.11, seed=7250 + k * 17)
        _finalize_mesh_obj(
            f"{name}_hearth_{k}",
            bm_h,
            parent=root,
            mat=mat_stone,
            smooth=True,
            location=(hx, hy, 0.048),
            rotation=(0.0, 0.0, 0.3 * k),
            col=col,
        )

    # --- 7B. Mounded Ash & Glowing Ember Bed + Chunky Charcoal Coals ---
    bm_em = bmesh.new()
    # Domed irregular ash mound (r = 0.52)
    n_rad_s, n_ring_s = 28, 10
    center_v = bm_em.verts.new((0.0, 0.0, 0.095))
    rings_em = []
    for ir in range(1, n_ring_s + 1):
        tr = ir / n_ring_s
        r_cur = 0.54 * tr
        z_cur = 0.095 * (1.0 - tr * tr) - 0.01 * tr
        ring = []
        for ia in range(n_rad_s):
            ang = math.tau * ia / n_rad_s
            x = math.cos(ang) * r_cur
            y = math.sin(ang) * r_cur
            wob = 0.022 * _fbm2(x * 5.2, y * 5.2, seed=7301, octaves=3) * (1.0 - tr * 0.5)
            ring.append(bm_em.verts.new((x, y, max(-0.01, z_cur + wob))))
        rings_em.append(ring)

    for ia in range(n_rad_s):
        ian = (ia + 1) % n_rad_s
        bm_em.faces.new((center_v, rings_em[0][ia], rings_em[0][ian]))
    for ir in range(len(rings_em) - 1):
        for ia in range(n_rad_s):
            ian = (ia + 1) % n_rad_s
            bm_em.faces.new((
                rings_em[ir][ia],
                rings_em[ir + 1][ia],
                rings_em[ir + 1][ian],
                rings_em[ir][ian],
            ))

    # Add 22 chunky glowing charcoal lumps scattered across the ember bed
    for k in range(22):
        ang = rng.uniform(0.0, math.tau)
        dist = rng.uniform(0.02, 0.36)
        cx, cy = math.cos(ang) * dist, math.sin(ang) * dist
        cz = 0.095 * (1.0 - (dist / 0.54) ** 2) + 0.012
        sub_bm = _create_wall_stone_bmesh(
            rng.uniform(0.06, 0.12), rng.uniform(0.045, 0.085), rng.uniform(0.035, 0.065),
            seed=7400 + k * 13,
        )
        mat_xf = Matrix.Translation((cx, cy, cz)) @ Euler(
            (rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)), "XYZ"
        ).to_matrix().to_4x4()
        bmesh.ops.transform(sub_bm, matrix=mat_xf, verts=sub_bm.verts)
        vmap = {v: bm_em.verts.new(v.co) for v in sub_bm.verts}
        for f in sub_bm.faces:
            try:
                bm_em.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                pass
        sub_bm.free()

    _finalize_mesh_obj(f"{name}_embers", bm_em, parent=root, mat=mat_embers, smooth=True, col=col)

    # --- 7C. Gnarled Charred Twigs & Kindling Sticks ---
    bm_tw = bmesh.new()
    # Lay 13 gnarled crooked twigs radiating/crisscrossing into the central embers
    # (leave a clear seat on the +X side at (0.34, 0.0) for the tea kettle!)
    twig_angles = [0.65, 1.15, 1.65, 2.10, 2.55, 3.05, 3.55, 4.05, 4.55, 5.10, 5.55, 1.40, 3.85]
    for idx, base_ang in enumerate(twig_angles):
        ang = base_ang + rng.uniform(-0.14, 0.14)
        length = rng.uniform(0.42, 0.66)
        r_base = rng.uniform(0.020, 0.035)
        r_tip = r_base * rng.uniform(0.55, 0.85)
        # Outer end rests near stone ring, inner end leans up into center teepee
        p_out = Vector((math.cos(ang) * rng.uniform(0.36, 0.50), math.sin(ang) * rng.uniform(0.36, 0.50), 0.055))
        p_in = Vector((
            math.cos(ang + math.pi) * rng.uniform(-0.04, 0.12),
            math.sin(ang + math.pi) * rng.uniform(-0.04, 0.12),
            rng.uniform(0.11, 0.24) if idx >= 6 else rng.uniform(0.08, 0.15),
        ))
        # Build crooked 5-segment gnarled twig loft
        n_s = 5
        tw_rings = []
        axis_dir = (p_in - p_out).normalized()
        up_ref = Vector((0.0, 0.0, 1.0))
        side_v = axis_dir.cross(up_ref).normalized()
        perp_v = side_v.cross(axis_dir).normalized()
        for s in range(n_s + 1):
            t = s / n_s
            pt = p_out.lerp(p_in, t)
            # Slight natural woody bend
            bend = math.sin(math.pi * t) * rng.uniform(-0.028, 0.028)
            pt += side_v * bend + perp_v * (0.015 * math.sin(math.pi * 2.0 * t))
            rad = r_base * (1.0 - t) + r_tip * t
            ring = []
            for k in range(8):
                ka = math.tau * k / 8
                rk = rad * (1.0 + 0.12 * math.sin(ka * 3.0 + idx))
                ring.append(pt + (side_v * math.cos(ka) + perp_v * math.sin(ka)) * rk)
            tw_rings.append(ring)
        _add_loft(bm_tw, tw_rings, closed_caps=True)

        # Occasional small side fork stub on twigs
        if idx % 3 == 0:
            p_mid = p_out.lerp(p_in, 0.35)
            p_fork = p_mid + side_v * rng.uniform(0.07, 0.13) + Vector((0.0, 0.0, 0.05))
            _add_cylinder(bm_tw, p_mid, p_fork, r_base * 0.55, r_base * 0.30, segments=7)

    _finalize_mesh_obj(f"{name}_twigs", bm_tw, parent=root, mat=mat_twig, smooth=True, col=col)

    # --- 7D. Sooty Kurdish Campfire Tea Kettle (resting on hearth stones over edge embers) ---
    kettle_pos = Vector((0.32, 0.0, 0.095))
    kettle_rot = (0.04, -0.05, -0.55)  # angled charmingly toward camera-front-right

    bm_k = bmesh.new()
    # Lathe bulbous squat kettle body profile: (radius, z)
    k_profile = [
        (0.004, 0.000),
        (0.135, 0.002),
        (0.158, 0.022),
        (0.172, 0.070),
        (0.164, 0.125),
        (0.135, 0.172),
        (0.102, 0.194),  # neck lip
        (0.108, 0.202),  # rolled rim bead
        (0.096, 0.205),  # lid seat
        (0.088, 0.224),  # domed lid
        (0.050, 0.240),
        (0.016, 0.248),  # knob stem
        (0.026, 0.262),  # lid finial knob
        (0.018, 0.275),
        (0.002, 0.279),
    ]
    n_lathe = 26
    k_rings = []
    for rad, kz in k_profile:
        k_rings.append([
            (math.cos(math.tau * j / n_lathe) * rad,
             math.sin(math.tau * j / n_lathe) * rad,
             kz)
            for j in range(n_lathe)
        ])
    _add_loft(bm_k, k_rings, closed_caps=True)

    # Graceful S-curved pouring spout on +X side of kettle
    spout_pts = [
        ((0.140, 0.0, 0.075), 0.036),
        ((0.185, 0.0, 0.098), 0.030),
        ((0.218, 0.0, 0.145), 0.024),
        ((0.238, 0.0, 0.196), 0.019),
        ((0.262, 0.0, 0.222), 0.017),
    ]
    sp_rings = []
    for s_i, (sp_c, sp_r) in enumerate(spout_pts):
        p = Vector(sp_c)
        if s_i == 0:
            t_dir = (Vector(spout_pts[1][0]) - p).normalized()
        elif s_i == len(spout_pts) - 1:
            t_dir = (p - Vector(spout_pts[-2][0])).normalized()
        else:
            t_dir = (Vector(spout_pts[s_i + 1][0]) - Vector(spout_pts[s_i - 1][0])).normalized()
        n1 = Vector((0.0, 1.0, 0.0))
        n2 = t_dir.cross(n1).normalized()
        sp_rings.append([
            p + (n1 * math.cos(math.tau * j / 14) + n2 * math.sin(math.tau * j / 14)) * sp_r
            for j in range(14)
        ])
    _add_loft(bm_k, sp_rings, closed_caps=True)

    # Arched wire bail handle curving over the top of the kettle (Y ears at +/-0.125)
    # Mounting ear lugs on +/-Y shoulders
    for side in (-1.0, 1.0):
        _add_box(bm_k, (0.0, side * 0.124, 0.186), (0.026, 0.022, 0.036))

    bail_rings = []
    n_bail = 24
    for ib in range(n_bail + 1):
        ang = math.pi * (ib / n_bail)  # 0 (+Y) -> pi/2 (top) -> pi (-Y)
        py = math.cos(ang) * 0.148
        pz = 0.188 + math.sin(ang) * 0.178
        # Slight backward tilt of bail handle
        px = -0.025 * math.sin(ang)
        p = Vector((px, py, pz))
        tang = Vector((0.0, -math.sin(ang), math.cos(ang))).normalized()
        n1 = Vector((1.0, 0.0, 0.0))
        n2 = tang.cross(n1).normalized()
        r_w = 0.0085
        bail_rings.append([
            p + (n1 * math.cos(math.tau * j / 10) + n2 * math.sin(math.tau * j / 10)) * r_w
            for j in range(10)
        ])
    _add_loft(bm_k, bail_rings, closed_caps=True)

    kettle_obj = _finalize_mesh_obj(
        f"{name}_kettle",
        bm_k,
        parent=root,
        mat=mat_kettle,
        smooth=True,
        location=kettle_pos,
        rotation=kettle_rot,
        col=col,
    )

    # Carved wooden grip sleeve around the top center of the kettle bail handle
    bm_kg = bmesh.new()
    _add_cylinder(bm_kg, (-0.025, -0.055, 0.365), (-0.025, 0.055, 0.365), 0.017, 0.017, segments=14)
    _bevel_sharp_edges(bm_kg, width=0.004, segments=2, angle_deg=45.0)
    _finalize_mesh_obj(
        f"{name}_kettle_grip",
        bm_kg,
        parent=kettle_obj,
        mat=mat_handle_wood,
        smooth=True,
        col=col,
    )

    # --- 7E. Delicate Flickering Flame Tongues ---
    flame_specs = [
        # (offset_xy, height, radius, base_rz)
        ((-0.04,  0.00, 0.09), 0.34, 0.068, 0.0),
        (( 0.05, -0.04, 0.09), 0.25, 0.052, 1.3),
        ((-0.11,  0.05, 0.09), 0.23, 0.048, 2.6),
        (( 0.01,  0.07, 0.09), 0.20, 0.044, 4.1),
        ((-0.02, -0.07, 0.09), 0.18, 0.040, 5.2),
    ]
    for f_i, (floc, fh, fr, brz) in enumerate(flame_specs):
        bm_f = bmesh.new()
        n_v = 12
        n_c = 12
        f_rings = []
        for iv in range(n_v + 1):
            t = iv / n_v
            # Teardrop flame silhouette tapering gracefully to a curly tip
            rad = fr * (math.sin(math.pi * (t ** 0.72)) ** 0.85) * (1.0 - 0.35 * t)
            rad = max(0.003, rad)
            # Gentle S-sway along height
            ox = 0.025 * math.sin(t * math.pi * 1.6 + f_i) * t
            oy = 0.020 * math.cos(t * math.pi * 1.3 + f_i * 1.4) * t
            f_rings.append([
                (ox + math.cos(math.tau * j / n_c) * rad,
                 oy + math.sin(math.tau * j / n_c) * rad,
                 t * fh)
                for j in range(n_c)
            ])
        _add_loft(bm_f, f_rings, closed_caps=True)
        fl_obj = _finalize_mesh_obj(
            f"{name}_flame_{f_i}",
            bm_f,
            parent=root,
            mat=mat_flame,
            smooth=True,
            location=floc,
            rotation=(0.0, 0.0, brz),
            col=col,
        )
        fl_obj["neon_flame_idx"] = f_i
        fl_obj["neon_base_rz"] = brz
        # Flames should not cast opaque shadows on twigs/kettle
        fl_obj.visible_shadow = False

    # --- 7F. Warm Campfire Point Light (animated by `fire_flicker`) ---
    l_data = bpy.data.lights.new(f"{name}_fire_light_data", type="POINT")
    l_data.energy = 38.0
    l_data.color = (1.0, 0.44, 0.10)
    l_data.shadow_soft_size = 0.16
    l_obj = bpy.data.objects.new(f"{name}_fire_light", l_data)
    l_obj.location = (-0.02, 0.0, 0.28)
    l_obj["neon_base_energy"] = 38.0
    l_obj["neon_base_x"] = -0.02
    l_obj["neon_base_y"] = 0.0
    l_obj["neon_base_z"] = 0.28
    col.objects.link(l_obj)
    l_obj.parent = root

    fire_flicker(root, phase=0.12)
    return root
