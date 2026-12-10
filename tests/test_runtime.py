import json
from pathlib import Path
import subprocess
from unittest.mock import patch
import pytest
from blandforge.runtime import build_asset, history, plan_asset
from blandforge.mcp_server import run_dir

def test_planning():
    result=plan_asset({"name":"tree","category":"tree"})
    assert result["parts"][0]["name"]=="trunk"
    assert result["spatial"]["parts"]>=5

def test_path_traversal():
    with pytest.raises(ValueError):
        run_dir("../escape")

def test_build_failure_is_recorded(tmp_path):
    with patch("blandforge.runtime.locate_blender",return_value="/fake/blender"), patch("blandforge.runtime.subprocess.run",return_value=subprocess.CompletedProcess([],1)):
        result=build_asset({"name":"test","category":"prop","preview":False},tmp_path)
    assert not result["passed"]
    assert result["artifacts"]=={}
    assert history(tmp_path)[0]["passed"]==0

def test_budget_retry_and_export_manifest(tmp_path):
    calls=[]
    def worker(cmd,**kwargs):
        out=Path(cmd[cmd.index("--out")+1]); s=json.loads((out/"spec.json").read_text())
        calls.append(s["detail"])
        passed=len(calls)>1
        (out/"geometry.json").write_text(json.dumps({"passed":passed,"defects":[] if passed else [{"code":"TRIANGLE_BUDGET","detail":"test"}]}))
        if passed:
            for name in ("asset.blend","asset.fbx","asset.glb"): (out/name).write_bytes(b"test")
        return subprocess.CompletedProcess(cmd,0)
    with patch("blandforge.runtime.locate_blender",return_value="/fake/blender"), patch("blandforge.runtime.subprocess.run",side_effect=worker):
        result=build_asset({"name":"test","category":"prop","preview":False},tmp_path)
    assert result["passed"]
    assert calls==pytest.approx([.6,.2])
    assert len(result["artifacts"])==3
    assert all(len(v["sha256"])==64 for v in result["artifacts"].values())

def test_missing_artifact_fails(tmp_path):
    def worker(cmd,**kwargs):
        out=Path(cmd[cmd.index("--out")+1])
        (out/"geometry.json").write_text('{"passed":true,"defects":[]}')
        return subprocess.CompletedProcess(cmd,0)
    with patch("blandforge.runtime.locate_blender",return_value="/fake/blender"), patch("blandforge.runtime.subprocess.run",side_effect=worker):
        report=build_asset({"name":"test","category":"prop","preview":False},tmp_path)
    assert not report["passed"]
    assert report["attempts"][-1]["defects"][0]["code"]=="MISSING_OUTPUT"
