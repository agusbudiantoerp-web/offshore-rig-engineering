"""Linear 3D Euler-Bernoulli frame FEM foundation (SI units).

This is a first-order elastic frame solver. It does not model shear deformation,
plasticity, geometric nonlinearity, buckling, fatigue, joint flexibility, or
code resistance. Member ends are rigid in this foundation; connection labels
are carried as metadata only.
"""
from __future__ import annotations
import math
from typing import Any
import numpy as np

DOF_PER_NODE = 6
DOF_NAMES = ("UX", "UY", "UZ", "RX", "RY", "RZ")


def _positive(value: Any, label: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be finite and positive.") from exc
    if not math.isfinite(result) or result <= 0:
        raise ValueError(f"{label} must be finite and positive.")
    return result


def section_properties(profile: dict) -> dict:
    """Return gross elastic section properties in SI units."""
    shape = str(profile.get("section_shape", "")).upper()
    t = _positive(profile.get("wall_thickness_m"), "wall_thickness_m")
    if shape == "PIPE":
        do = _positive(profile.get("outer_diameter_m"), "outer_diameter_m")
        di = do - 2.0 * t
        if di <= 0:
            raise ValueError("PIPE requires OD > 2t.")
        area = math.pi / 4.0 * (do**2 - di**2)
        inertia = math.pi / 64.0 * (do**4 - di**4)
        iy = iz = inertia
        torsion = 2.0 * inertia
    elif shape in ("BOX", "RHS", "SHS"):
        b = _positive(profile.get("section_width_m"), "section_width_m")
        h = _positive(profile.get("section_depth_m"), "section_depth_m")
        bi, hi = b - 2*t, h - 2*t
        if bi <= 0 or hi <= 0:
            raise ValueError("BOX/RHS/SHS requires both outer dimensions > 2t.")
        area = b*h - bi*hi
        iy = (b*h**3 - bi*hi**3) / 12.0
        iz = (h*b**3 - hi*bi**3) / 12.0
        bm, hm = b-t, h-t
        median_area = bm*hm
        torsion = 4.0 * median_area**2 / (2.0*(bm+hm)/t)
    else:
        raise ValueError(f"Unsupported section_shape: {shape!r}.")
    if not all(math.isfinite(v) and v > 0 for v in (area, iy, iz, torsion)):
        raise ValueError("Derived section properties are not finite and positive.")
    return {"area_m2": area, "Iy_m4": iy, "Iz_m4": iz,
            "J_m4": torsion, "torsion_method": "EXACT_CIRCULAR" if shape == "PIPE" else "THIN_WALLED_BREdT_APPROX"}


def local_axes(start_xyz, end_xyz, reference="GLOBAL_Z", roll_deg=0.0) -> np.ndarray:
    """Rows of returned matrix are local x,y,z unit vectors expressed globally."""
    p0, p1 = np.asarray(start_xyz, dtype=float), np.asarray(end_xyz, dtype=float)
    if p0.shape != (3,) or p1.shape != (3,) or not np.all(np.isfinite([*p0, *p1])):
        raise ValueError("Element end coordinates must be finite 3-vectors.")
    delta = p1-p0
    length = float(np.linalg.norm(delta))
    if length <= 1e-12:
        raise ValueError("Zero-length element is not permitted.")
    ex = delta/length
    refs = {"GLOBAL_X": np.array([1.,0.,0.]), "GLOBAL_Y": np.array([0.,1.,0.]),
            "GLOBAL_Z": np.array([0.,0.,1.])}
    if reference not in refs:
        raise ValueError("local_y_reference must be GLOBAL_X, GLOBAL_Y or GLOBAL_Z.")
    ref = refs[reference]
    ey_raw = ref - np.dot(ref, ex)*ex
    norm = float(np.linalg.norm(ey_raw))
    if norm <= 1e-10:
        raise ValueError("Selected local-y reference is parallel to the member; choose another axis.")
    ey = ey_raw/norm
    ez = np.cross(ex, ey)
    angle = math.radians(float(roll_deg))
    if not math.isfinite(angle):
        raise ValueError("Section roll angle must be finite.")
    ey, ez = math.cos(angle)*ey + math.sin(angle)*ez, -math.sin(angle)*ey + math.cos(angle)*ez
    return np.vstack((ex, ey, ez))


def element_local_stiffness(length: float, props: dict, elastic_modulus_pa: float,
                            poisson_ratio: float = 0.3) -> np.ndarray:
    """12x12 Euler-Bernoulli 3D frame stiffness, local DOF order per node UX,UY,UZ,RX,RY,RZ."""
    L = _positive(length, "element length")
    E = _positive(elastic_modulus_pa, "elastic_modulus_pa")
    nu = float(poisson_ratio)
    if not math.isfinite(nu) or not (-0.99 < nu < 0.49):
        raise ValueError("Poisson ratio must be finite and between -0.99 and 0.49.")
    A, Iy, Iz, J = (props[k] for k in ("area_m2", "Iy_m4", "Iz_m4", "J_m4"))
    G = E/(2*(1+nu))
    k = np.zeros((12,12), dtype=float)
    def pair(indices, block):
        k[np.ix_(indices, indices)] += block
    pair([0,6], E*A/L*np.array([[1.,-1.],[-1.,1.]]))
    pair([3,9], G*J/L*np.array([[1.,-1.],[-1.,1.]]))
    # Local-y translation and local-z rotation: bending about local z.
    c = E*Iz/L**3
    pair([1,5,7,11], c*np.array([
        [12,6*L,-12,6*L], [6*L,4*L**2,-6*L,2*L**2],
        [-12,-6*L,12,-6*L], [6*L,2*L**2,-6*L,4*L**2]]))
    # Local-z translation and local-y rotation: bending about local y.
    c = E*Iy/L**3
    pair([2,4,8,10], c*np.array([
        [12,-6*L,-12,-6*L], [-6*L,4*L**2,6*L,2*L**2],
        [-12,6*L,12,6*L], [-6*L,2*L**2,6*L,4*L**2]]))
    return k


def element_transformation(rotation: np.ndarray) -> np.ndarray:
    r = np.asarray(rotation, dtype=float)
    if r.shape != (3,3) or not np.all(np.isfinite(r)):
        raise ValueError("Rotation matrix must be finite 3x3.")
    if not np.allclose(r@r.T, np.eye(3), atol=1e-9) or np.linalg.det(r) < 0.999999:
        raise ValueError("Local axes must form a right-handed orthonormal basis.")
    T = np.zeros((12,12))
    for offset in (0,3,6,9):
        T[offset:offset+3, offset:offset+3] = r
    return T


def model_connectivity_diagnostic(joints: list[dict], members: list[dict]) -> dict:
    """Report graph connectivity, isolated joints and duplicate member pairs.

    This is a topology diagnostic only; connected topology does not prove
    kinematic stability, adequate restraints, or valid structural detailing.
    """
    ids = [str(j.get("joint_id", "")) for j in joints]
    if any(not jid for jid in ids) or len(ids) != len(set(ids)):
        raise ValueError("Joint IDs must be nonblank and unique for connectivity diagnostics.")
    known = set(ids)
    adjacency = {jid: set() for jid in ids}
    pair_counts = {}
    for member in members:
        mid = str(member.get("member_id", ""))
        a, b = str(member.get("start_joint", "")), str(member.get("end_joint", ""))
        if not mid or a not in known or b not in known or a == b:
            raise ValueError(f"{mid or '<unnamed member>'}: invalid connectivity references.")
        pair = tuple(sorted((a, b)))
        pair_counts[pair] = pair_counts.get(pair, 0) + 1
        adjacency[a].add(b)
        adjacency[b].add(a)
    components = []
    unseen = set(ids)
    while unseen:
        root = min(unseen)
        stack = [root]
        component = set()
        while stack:
            current = stack.pop()
            if current in component:
                continue
            component.add(current)
            unseen.discard(current)
            stack.extend(adjacency[current] - component)
        components.append(sorted(component))
    isolated = sorted(jid for jid in ids if not adjacency[jid])
    duplicate_pairs = [
        {"joint_pair": list(pair), "member_count": count}
        for pair, count in sorted(pair_counts.items()) if count > 1
    ]
    return {
        "joint_count": len(ids),
        "member_count": len(members),
        "connected_component_count": len(components),
        "connected_components": components,
        "isolated_joint_ids": isolated,
        "duplicate_member_joint_pairs": duplicate_pairs,
        "topologically_connected": len(components) <= 1 and not isolated,
        "diagnostic": "GRAPH_CONNECTIVITY_ONLY",
        "engineering_status": "REVIEW REQUIRED",
    }



def model_geometry_quality_diagnostic(
    joints: list[dict], members: list[dict],
    coincident_tolerance_m: float = 1e-6,
    short_member_ratio: float = 1e-4,
) -> dict:
    """Report coordinate validity, near-coincident joints and relative short members.

    Short-member screening is relative to the model bounding-box diagonal; it is
    a configurable screening threshold, not a universal engineering limit.
    """
    tol = _positive(coincident_tolerance_m, "coincident_tolerance_m")
    ratio_limit = _positive(short_member_ratio, "short_member_ratio")
    ids = [str(j.get("joint_id", "")) for j in joints]
    if any(not jid for jid in ids) or len(ids) != len(set(ids)):
        raise ValueError("Joint IDs must be nonblank and unique for geometry diagnostics.")
    coords = {}
    for joint in joints:
        jid = str(joint["joint_id"])
        try:
            point = np.array([joint["x_m"], joint["y_m"], joint["z_m"]], dtype=float)
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{jid}: coordinates must be three finite values in metres.") from exc
        if point.shape != (3,) or not np.all(np.isfinite(point)):
            raise ValueError(f"{jid}: coordinates must be three finite values in metres.")
        coords[jid] = point
    if coords:
        points = np.vstack(list(coords.values()))
        span = float(np.linalg.norm(np.max(points, axis=0) - np.min(points, axis=0)))
    else:
        span = 0.0
    near_pairs = []
    ordered_ids = sorted(ids)
    for i, a in enumerate(ordered_ids):
        for b in ordered_ids[i+1:]:
            distance = float(np.linalg.norm(coords[a] - coords[b]))
            if distance <= tol:
                near_pairs.append({"joint_pair": [a, b], "distance_m": distance})
    member_lengths = []
    short_members = []
    for member in members:
        mid = str(member.get("member_id", ""))
        a, b = str(member.get("start_joint", "")), str(member.get("end_joint", ""))
        if not mid or a not in coords or b not in coords or a == b:
            raise ValueError(f"{mid or '<unnamed member>'}: invalid geometry joint references.")
        length = float(np.linalg.norm(coords[b] - coords[a]))
        if not math.isfinite(length) or length <= tol:
            raise ValueError(f"{mid}: zero-length or tolerance-level member ({length:.6g} m).")
        row = {"member_id": mid, "length_m": length,
               "length_to_model_span": length / span if span > 0 else None}
        member_lengths.append(row)
        if span > 0 and length / span <= ratio_limit:
            short_members.append(row)
    lengths = [row["length_m"] for row in member_lengths]
    return {
        "joint_count": len(ids), "member_count": len(members),
        "model_bounding_box_diagonal_m": span,
        "coincident_tolerance_m": tol,
        "near_coincident_joint_pairs": near_pairs,
        "short_member_ratio_threshold": ratio_limit,
        "short_member_candidates": short_members,
        "minimum_member_length_m": min(lengths) if lengths else None,
        "maximum_member_length_m": max(lengths) if lengths else None,
        "diagnostic": "GEOMETRY_SANITY_SCREEN_ONLY",
        "engineering_status": "REVIEW REQUIRED",
    }



def member_stiffness_scale_diagnostic(element_data: list[dict]) -> dict:
    """Compare elastic member stiffness scales; not a stability or design check."""
    rows = []
    for element in element_data:
        mid = str(element.get("member_id", ""))
        length = _positive(element.get("length_m"), f"{mid} length")
        E = _positive(element.get("E_pa"), f"{mid} elastic modulus")
        props = element.get("section_properties") or {}
        A = _positive(props.get("area_m2"), f"{mid} area")
        Iy = _positive(props.get("Iy_m4"), f"{mid} Iy")
        Iz = _positive(props.get("Iz_m4"), f"{mid} Iz")
        rows.append({
            "member_id": mid,
            "axial_EA_over_L_N_per_m": E*A/length,
            "bending_12EIy_over_L3_N_per_m": 12*E*Iy/length**3,
            "bending_12EIz_over_L3_N_per_m": 12*E*Iz/length**3,
        })
    def spread(key):
        if not rows:
            return {"minimum": None, "maximum": None, "max_to_min_ratio": None,
                    "minimum_member_id": None, "maximum_member_id": None}
        low = min(rows, key=lambda row: row[key])
        high = max(rows, key=lambda row: row[key])
        return {"minimum": low[key], "maximum": high[key],
                "max_to_min_ratio": high[key]/low[key] if low[key] > 0 else float("inf"),
                "minimum_member_id": low["member_id"],
                "maximum_member_id": high["member_id"]}
    return {
        "member_scales": rows,
        "axial_EA_over_L": spread("axial_EA_over_L_N_per_m"),
        "bending_12EIy_over_L3": spread("bending_12EIy_over_L3_N_per_m"),
        "bending_12EIz_over_L3": spread("bending_12EIz_over_L3_N_per_m"),
        "diagnostic": "ELASTIC_MEMBER_STIFFNESS_SCALE_COMPARISON",
        "engineering_status": "REVIEW REQUIRED",
    }


def assemble_global_stiffness(model: dict, poisson_ratio: float = 0.3) -> dict:
    """Assemble K for canonical joint/member/profile model. All members are rigid-ended."""
    joints = model.get("joints", [])
    members = model.get("members", [])
    profiles = {str(p.get("profile_id")): p for p in model.get("profile_catalog", [])}
    if not joints or not members:
        raise ValueError("Canonical model must contain joints and members.")
    ids = [str(j.get("joint_id", "")) for j in joints]
    if len(ids) != len(set(ids)) or any(not x for x in ids):
        raise ValueError("Joint IDs must be nonblank and unique.")
    node_index = {jid:i for i,jid in enumerate(ids)}
    xyz = {str(j["joint_id"]): np.array([j["x_m"],j["y_m"],j["z_m"]], dtype=float) for j in joints}
    ndof = len(joints)*6
    K = np.zeros((ndof,ndof), dtype=float)
    element_data = []
    member_ids = set()
    for m in members:
        mid = str(m.get("member_id", ""))
        if not mid or mid in member_ids:
            raise ValueError("Member IDs must be nonblank and unique.")
        member_ids.add(mid)
        a,b = str(m.get("start_joint","")),str(m.get("end_joint",""))
        if a not in node_index or b not in node_index or a == b:
            raise ValueError(f"{mid}: invalid start/end joint references.")
        profile = profiles.get(str(m.get("profile_id","")))
        if profile is None:
            # Allow canonical members carrying explicit section dimensions without profile_id.
            profile = m
        props = section_properties(profile)
        mat = m.get("material_properties") or {}
        E_mpa = mat.get("elastic_modulus_mpa", profile.get("elastic_modulus_mpa", 200000.0))
        E = _positive(E_mpa, f"{mid} elastic modulus")*1e6
        rot = local_axes(xyz[a], xyz[b], m.get("local_y_reference","GLOBAL_Z"), m.get("section_roll_deg",0.0))
        L = float(np.linalg.norm(xyz[b]-xyz[a]))
        kl = element_local_stiffness(L, props, E, poisson_ratio)
        T = element_transformation(rot)
        kg = T.T@kl@T
        dofs = [node_index[a]*6+i for i in range(6)] + [node_index[b]*6+i for i in range(6)]
        K[np.ix_(dofs,dofs)] += kg
        element_data.append({"member_id":mid,"length_m":L,"dofs":dofs,"rotation_local_from_global":rot,
                             "section_properties":props,"E_pa":E,"local_stiffness":kl,"global_stiffness":kg,
                             "connection_metadata":{"start":m.get("start_connection_type"),"end":m.get("end_connection_type")}})
    connectivity = model_connectivity_diagnostic(joints, members)
    geometry_quality = model_geometry_quality_diagnostic(joints, members)
    stiffness_scales = member_stiffness_scale_diagnostic(element_data)
    return {"K_global_N_per_m":K,"node_index":node_index,"joint_coordinates":{jid:xyz[jid].tolist() for jid in ids},"joints":joints,"element_data":element_data,
            "connectivity_diagnostic": connectivity,
            "geometry_quality_diagnostic": geometry_quality,
            "member_stiffness_scale_diagnostic": stiffness_scales,
            "dof_count":ndof,"assembly":"DIRECT_STIFFNESS_3D_FRAME","member_end_assumption":"RIGID"}



def stiffness_condition_diagnostic(matrix: np.ndarray) -> dict:
    """Diagnose a free stiffness matrix using diagonal-equilibrated eigenvalues.

    Translation and rotation DOFs have different units; diagonal scaling makes
    the reported spectrum less sensitive to that unit disparity. This is a
    diagnostic only and never modifies the matrix used by the solver.
    """
    K = np.asarray(matrix, dtype=float)
    if K.ndim != 2 or K.shape[0] != K.shape[1]:
        raise ValueError("Free stiffness matrix must be square.")
    if not np.all(np.isfinite(K)):
        raise ValueError("Free stiffness matrix contains nonfinite values.")
    if K.size == 0:
        return {
            "matrix_size": 0, "symmetry_error_ratio": 0.0,
            "scaled_min_eigenvalue": None, "scaled_max_eigenvalue": None,
            "scaled_condition_number": 1.0, "numerical_rank": 0,
            "near_singular": False, "engineering_status": "REVIEW REQUIRED",
        }
    norm = max(float(np.linalg.norm(K, ord="fro")), np.finfo(float).tiny)
    symmetry_error = float(np.linalg.norm(K-K.T, ord="fro") / norm)
    if symmetry_error > 1e-10:
        raise ValueError(
            f"Free stiffness matrix is not symmetric within tolerance "
            f"(relative error {symmetry_error:.3e})."
        )
    diagonal = np.diag(K)
    if np.any(~np.isfinite(diagonal)) or np.any(diagonal <= 0.0):
        raise ValueError("Free stiffness matrix has nonpositive diagonal entries.")
    inv_sqrt = 1.0 / np.sqrt(diagonal)
    scaled = (inv_sqrt[:, None] * K) * inv_sqrt[None, :]
    scaled = 0.5 * (scaled + scaled.T)
    eigenvalues = np.linalg.eigvalsh(scaled)
    largest = float(eigenvalues[-1])
    smallest = float(eigenvalues[0])
    tolerance = float(np.finfo(float).eps * max(1, K.shape[0]) * max(abs(largest), 1.0))
    numerical_rank = int(np.count_nonzero(eigenvalues > tolerance))
    near_singular = bool(smallest <= tolerance)
    condition = (
        float(largest / smallest)
        if smallest > tolerance and largest > 0.0
        else float("inf")
    )
    return {
        "matrix_size": int(K.shape[0]),
        "symmetry_error_ratio": symmetry_error,
        "scaled_min_eigenvalue": smallest,
        "scaled_max_eigenvalue": largest,
        "scaled_condition_number": condition,
        "numerical_rank": numerical_rank,
        "near_singular": near_singular,
        "rank_tolerance": tolerance,
        "diagnostic": "DIAGONALLY_EQUILIBRATED_SYMMETRIC_EIGENVALUE_CHECK",
        "engineering_status": "REVIEW REQUIRED",
    }

def solve_displacements(assembly: dict, nodal_loads: dict, restraints: dict,
                        residual_tolerance: float = 1e-8) -> dict:
    """Solve static linear equilibrium with prescribed zero-displacement restraints."""
    K = np.asarray(assembly["K_global_N_per_m"], dtype=float)
    n = int(assembly["dof_count"])
    if K.shape != (n,n) or not np.all(np.isfinite(K)):
        raise ValueError("Global stiffness matrix has invalid shape or nonfinite entries.")
    F = np.zeros(n)
    node_index = assembly["node_index"]
    for jid, values in nodal_loads.items():
        if jid not in node_index:
            raise ValueError(f"Load references unknown joint {jid}.")
        if len(values) != 6 or not np.all(np.isfinite(np.asarray(values,dtype=float))):
            raise ValueError(f"{jid}: load must contain six finite values [Fx,Fy,Fz,Mx,My,Mz] in N/Nm.")
        F[node_index[jid]*6:node_index[jid]*6+6] += np.asarray(values,dtype=float)
    fixed = set()
    for jid, flags in restraints.items():
        if jid not in node_index or len(flags) != 6:
            raise ValueError(f"{jid}: restraint must reference a joint and six Boolean flags.")
        if any(not isinstance(v,(bool,np.bool_)) for v in flags):
            raise ValueError(f"{jid}: restraint flags must be Boolean.")
        fixed.update(node_index[jid]*6+i for i,v in enumerate(flags) if v)
    free = np.array([i for i in range(n) if i not in fixed], dtype=int)
    fixed_arr = np.array(sorted(fixed),dtype=int)
    U = np.zeros(n)
    if free.size:
        Kff = K[np.ix_(free,free)]
        conditioning = stiffness_condition_diagnostic(Kff)
        if conditioning["near_singular"]:
            raise ValueError(
                "Singular or numerically singular free stiffness matrix; internal mechanism detected "
                f"(rank {conditioning['numerical_rank']} of {conditioning['matrix_size']}; "
                f"scaled minimum eigenvalue {conditioning['scaled_min_eigenvalue']:.3e})."
            )
        try:
            U[free] = np.linalg.solve(Kff,F[free])
        except np.linalg.LinAlgError as exc:
            raise ValueError("Singular free stiffness matrix: model is unstable or insufficiently restrained.") from exc
    R = K@U-F
    scale = max(1.0,float(np.linalg.norm(F)))
    free_residual = float(np.linalg.norm(R[free])/scale) if free.size else 0.0
    if free_residual > residual_tolerance:
        raise ValueError(f"Equilibrium residual {free_residual:.3e} exceeds tolerance.")
    return {"joint_displacements":{jid:U[i*6:(i+1)*6].tolist() for jid,i in node_index.items()},
            "reactions":{jid:R[i*6:(i+1)*6].tolist() for jid,i in node_index.items() if any(i*6+j in fixed for j in range(6))},
            "free_dof_count":int(free.size),"restrained_dof_count":int(fixed_arr.size),
            "free_equilibrium_residual_ratio":free_residual,
            "numerical_conditioning": conditioning if free.size else stiffness_condition_diagnostic(np.zeros((0,0))),
            "solver":"NUMPY_DENSE_LINEAR_STATIC",
            "engineering_status":"REVIEW REQUIRED"}
