"""Smoke tests for the models.py interface, on synthetic data."""

import numpy as np  # random numbers for fake data
import pandas as pd  # tables
import pytest  # test framework

from src.models import FEATURES, FEATURES_FULL, fit_evaluate, fit_kmeans, kmeans_ari, predict_grid


def _fake_sites(n=200, seed=0):
    """Make a small fake soil-site table with a real signal in mag_tmi and k_pct."""
    rng = np.random.default_rng(seed)  # random generator with a fixed seed
    df = pd.DataFrame({f: rng.normal(size=n).astype("float32") for f in FEATURES})  # random features
    df["sample_id"] = [f"S{i:04d}" for i in range(n)]  # ids S0000, S0001, ...
    df["rock_class"] = rng.integers(0, 4, size=n).astype("int16")  # 4 fake rock classes
    df["fold"] = rng.integers(0, 5, size=n).astype("int8")  # 5 folds
    df["as_log"] = df["mag_tmi"] * 0.8 + df["k_pct"] * 0.3 + rng.normal(scale=0.2, size=n)  # target with signal
    return df  # fake table


@pytest.mark.parametrize("model", ["lr", "dt", "rf"])  # run the test once per regression model
def test_fit_evaluate_regression(model):
    out = fit_evaluate(_fake_sites(), "as_log", FEATURES_FULL, model, task="reg")  # train and score
    assert list(out["scores"].columns) == ["fold", "rmse", "r2"]  # score columns
    assert len(out["scores"]) == 5  # one row per fold
    assert list(out["oof"].columns) == ["sample_id", "y_true", "y_pred"]  # out-of-fold columns
    assert list(out["importance"].columns) == ["feature", "importance_mean", "importance_std"]  # importance columns


@pytest.mark.parametrize("model", ["lr", "dt", "rf"])  # run the test once per classification model
def test_fit_evaluate_classification(model):
    out = fit_evaluate(_fake_sites(), "rock_class", FEATURES, model, task="clf")  # train and score
    assert list(out["scores"].columns) == ["fold", "accuracy", "f1_macro"]  # score columns


@pytest.mark.parametrize("scaler", ["standard", "minmax", "power", None])  # every scaler option
def test_scalers(scaler):
    out = fit_evaluate(_fake_sites(), "as_log", FEATURES, "lr", scaler=scaler)  # linear model with this scaler
    assert len(out["scores"]) == 5  # it ran on all folds


def test_rf_learns_signal():
    rf = fit_evaluate(_fake_sites(), "as_log", FEATURES, "rf")["scores"]["r2"].mean()  # mean R2 of the forest
    assert rf > 0.3  # the fake signal is strong, so the forest must find it


def test_predict_grid_shape():
    train = _fake_sites()  # training table
    grid = _fake_sites(50, seed=1).drop(columns=["sample_id", "as_log", "fold"])  # fake grid
    grid["cell_id"] = np.arange(50, dtype="int64")  # grid cell ids
    out = predict_grid(train, "as_log", FEATURES_FULL, grid)  # predict
    assert list(out.columns) == ["cell_id", "y_pred"]  # output columns
    assert len(out) == 50  # one prediction per cell


def test_kmeans():
    df = _fake_sites().rename(columns={"sample_id": "cell_id"})  # k-means works on grid cells
    clusters = fit_kmeans(df, FEATURES, n_clusters=3)  # three clusters
    assert list(clusters.columns) == ["cell_id", "cluster"]  # output columns
    assert clusters["cluster"].nunique() == 3  # three clusters found
    ari = kmeans_ari(df, FEATURES, k_values=[2, 3])  # compare with rock_class
    assert list(ari.columns) == ["k", "ari"] and len(ari) == 2  # one row per k


def test_unknown_model_rejected():
    with pytest.raises(ValueError):  # must raise a clear error
        fit_evaluate(_fake_sites(), "as_log", FEATURES, "ridge", task="reg")  # ridge is not allowed


def test_unknown_scaler_rejected():
    with pytest.raises(ValueError):  # must raise a clear error
        fit_evaluate(_fake_sites(), "as_log", FEATURES, "lr", scaler="robust")  # not one of the three scalers


def test_to_raster_two_bands(tmp_path):
    import rasterio  # GeoTIFF reader and writer
    from rasterio.transform import from_origin  # builds a pixel grid

    from src.models import to_raster  # function under test

    template = tmp_path / "grid.tif"  # small fake template
    with rasterio.open(template, "w", driver="GTiff", width=4, height=3, count=1, dtype="uint8",
                       crs="EPSG:29902", transform=from_origin(0, 750, 250, 250)) as dst:  # 3 x 4 cells
        dst.write(np.ones((3, 4), dtype="uint8"), 1)  # fill with ones
    pred = pd.DataFrame({"cell_id": [0, 5], "y_pred": [1.5, 2.5], "percentile": [10.0, 90.0]})  # two cells
    out = to_raster(pred, ["y_pred", "percentile"], tmp_path / "out.tif", template=template)  # write 2 bands
    with rasterio.open(out) as src:  # read it back
        assert src.count == 2 and src.nodata == -9999  # two bands, nodata set
        assert src.read(2)[1, 1] == 90.0  # cell_id 5 = row 1, col 1 holds the percentile
