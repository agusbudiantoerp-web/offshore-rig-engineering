import pytest

from engineering_validation.geometry.fem_support_restraints import (
    SUPPORT_PRESETS,
    build_support_restraints,
)


def test_unassigned_joints_remain_free_without_inference():
    joints = [{"joint_id": "A", "x_m": 0, "y_m": 0, "z_m": 0},
              {"joint_id": "B", "x_m": 0, "y_m": 0, "z_m": 5}]
    rows = build_support_restraints(joints)
    assert [row["joint_id"] for row in rows] == ["A", "B"]
    assert all(not any(row[dof] for dof in ("UX", "UY", "UZ", "RX", "RY", "RZ")) for row in rows)


@pytest.mark.parametrize("support_type,expected", [
    ("FREE", (False, False, False, False, False, False)),
    ("PINNED", (True, True, True, False, False, False)),
    ("FIXED", (True, True, True, True, True, True)),
    ("ROLLER_Z", (False, False, True, False, False, False)),
])
def test_support_presets_map_to_fem_dof_order(support_type, expected):
    row = build_support_restraints([{"joint_id": "A"}], {"A": support_type})[0]
    assert tuple(row[dof] for dof in ("UX", "UY", "UZ", "RX", "RY", "RZ")) == expected
    assert SUPPORT_PRESETS[support_type] == expected


def test_support_assignments_are_case_insensitive():
    row = build_support_restraints([{"joint_id": "A"}], {"A": "pinned"})[0]
    assert row["UX"] and row["UY"] and row["UZ"]
    assert not row["RX"] and not row["RY"] and not row["RZ"]


def test_unknown_joint_and_support_type_are_rejected():
    with pytest.raises(ValueError, match="unknown joints"):
        build_support_restraints([{"joint_id": "A"}], {"B": "FIXED"})
    with pytest.raises(ValueError, match="Unsupported support type"):
        build_support_restraints([{"joint_id": "A"}], {"A": "SPRING"})


def test_duplicate_or_missing_joint_ids_are_rejected():
    with pytest.raises(ValueError, match="unique"):
        build_support_restraints([{"joint_id": "A"}, {"joint_id": "A"}])
    with pytest.raises(ValueError, match="unique"):
        build_support_restraints([{}])
