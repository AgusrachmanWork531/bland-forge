import pytest
from blandforge.render_analysis import analyze_png
np=pytest.importorskip("numpy")
cv2=pytest.importorskip("cv2")

def test_symmetry_and_coverage(tmp_path):
    arr=np.zeros((100,100,4),dtype=np.uint8)
    arr[25:75,30:70]=[40,80,220,255]
    path=tmp_path/"frame.png"
    assert cv2.imwrite(str(path),arr)
    result=analyze_png(path)
    assert result["coverage"]==pytest.approx(.2)
    assert result["silhouette_symmetry"]==1
    assert not result["touches_frame"]
    assert len(result["silhouette"].splitlines())==24

def test_empty_mask(tmp_path):
    path=tmp_path/"empty.png"
    cv2.imwrite(str(path),np.zeros((20,20,4),dtype=np.uint8))
    assert not analyze_png(path)["valid"]
