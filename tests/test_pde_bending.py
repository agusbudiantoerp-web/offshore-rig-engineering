import numpy as np
import pytest

from engineering_validation.pde_bending import bending_moment_resultant


def test_bending_resultant_uses_magnitude_and_combines_orthogonal_components():
    assert bending_moment_resultant(np.array([-3.0, -4.0])) == pytest.approx(5.0)
    assert bending_moment_resultant(np.array([3.0, 4.0])) == pytest.approx(5.0)


@pytest.mark.parametrize("values", [[1.0], [1.0, 2.0, 3.0], [1.0, float("nan")]])
def test_bending_resultant_rejects_invalid_components(values):
    with pytest.raises(ValueError):
        bending_moment_resultant(values)



def test_reviewed_pde_notebook_uses_resultant_bending_postprocessing():
    import json
    from pathlib import Path

    notebook = Path(__file__).resolve().parents[1] / "engineering_validation" / "reviewed_notebooks" / "pde_pipe_v33c_reviewed.ipynb"
    payload = json.loads(notebook.read_text(encoding="utf-8"))
    code = "\n".join(
        "".join(cell.get("source", [])) if isinstance(cell.get("source", []), list) else str(cell.get("source", ""))
        for cell in payload.get("cells", []) if cell.get("cell_type") == "code"
    )
    assert "ben=bending_moment_resultant(ben0[1:])" in code
    assert "strain=ben*d0/(2*E*I)" in code
    assert "ben=np.max(ben0[1:])" not in code
