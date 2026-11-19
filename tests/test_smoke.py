"""M0 toolchain smoke test: core imports, version capture, parquet roundtrip."""

import importlib.metadata as im
import sys


def test_python_311():
    assert sys.version_info[:2] == (3, 11)


def test_core_imports_and_versions():
    import matplotlib
    import numpy
    import pandas
    import pyarrow
    import scipy
    import statsmodels

    assert matplotlib is not None
    assert numpy is not None
    assert pandas is not None
    assert pyarrow is not None
    assert scipy is not None
    assert statsmodels is not None
    for pkg in ("pandas", "numpy", "pyarrow", "statsmodels", "scipy", "matplotlib", "yfinance"):
        assert im.version(pkg), f"missing version metadata: {pkg}"


def test_dataframe_parquet_roundtrip(tmp_path):
    import pandas as pd

    df = pd.DataFrame({"x": [1.0, 2.0, 3.0]}, index=pd.date_range("2024-01-01", periods=3))
    p = tmp_path / "smoke.parquet"
    df.to_parquet(p, engine="pyarrow", compression="zstd")
    back = pd.read_parquet(p, engine="pyarrow")
    pd.testing.assert_frame_equal(back, df, check_freq=False)
