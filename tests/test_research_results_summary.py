"""Reporting contracts: complete evidence only and correctly weighted sparse counts."""
import sys,json,hashlib
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from update_research_results import pooled_sparse, completed_result, ROOT


def test_sparse_table_uses_visible_sample_micro_not_point_macro():
    rows=[dict(clip='cloth',method='tracker',metrics=dict(position_count=1,pck={'4':1.})),dict(clip='cloth',method='tracker',metrics=dict(position_count=9,pck={'4':0.}))]
    result=pooled_sparse(rows)[0]
    assert result['visible_samples']==10 and result['correct_at4']==1 and result['pck4']==.1


def test_report_not_promoted_before_whole_pipeline_completion():
    # Files inside project scope so provenance remains portable relative paths.
    import tempfile
    with tempfile.TemporaryDirectory(dir=ROOT/'results') as raw:
        root=Path(raw);marker=root/'completion.json';report=root/'report.json';report.write_text('{"summary":[]}')
        assert completed_result(marker,report,{}) is None
        marker.write_text('{"status":"failed"}')
        assert completed_result(marker,report,{}) is None


def test_completed_report_must_match_sealed_fingerprint():
    import tempfile
    with tempfile.TemporaryDirectory(dir=ROOT/'results') as raw:
        root=Path(raw);marker=root/'completion.json';report=root/'report.json';report.write_text('{"summary":[]}')
        marker.write_text(json.dumps(dict(status='completed',report_sha256=hashlib.sha256(report.read_bytes()).hexdigest())))
        assert completed_result(marker,report,{})=={'summary':[]}
        report.write_text('{"summary":["changed after sealing"]}')
        with pytest.raises(AssertionError):completed_result(marker,report,{})
