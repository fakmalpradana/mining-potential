"""Shared model functions for Option D (Tellus mineral potential mapping).

This file is the toolbox that every team member calls from their notebook.
Models that used in this project:

    lr      Linear regression (task="reg") or logistic regression (task="clf")
    dt      Decision tree (regression or classification)
    rf      Random forest (regression or classification)
    kmeans  K-means clustering (see fit_kmeans and kmeans_ari)

Optional scalers, applied to the features before the model:

    standard  StandardScaler   -> mean 0, standard deviation 1
    minmax    MinMaxScaler     -> every feature squeezed into 0..1
    power     PowerTransformer -> Yeo-Johnson power transform, makes skewed features more bell-shaped
    None      no scaling (trees and forests do not need it)

All supervised models are validated with spatial block cross-validation:
every row must carry a ``fold`` column (0-4) from ``sample_folds.parquet``
or ``grid_folds.parquet``. Never use a random split.
"""

from __future__ import annotations  # lets us write type hints such as "str | None" on older Python

from pathlib import Path  # handles file paths in the same way on Mac, Windows and Linux

import numpy as np  # fast maths on arrays of numbers
import pandas as pd  # tables (DataFrames)
from sklearn.cluster import KMeans  # k-means clustering
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor  # random forests
from sklearn.inspection import permutation_importance  # measures how much each feature matters
from sklearn.linear_model import LinearRegression, LogisticRegression  # linear and logistic regression
from sklearn.metrics import accuracy_score, adjusted_rand_score, f1_score, mean_squared_error, r2_score  # scores
from sklearn.pipeline import make_pipeline  # chains "scaler -> model" into one object
from sklearn.preprocessing import MinMaxScaler, PowerTransformer, StandardScaler  # the three scalers
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor  # decision trees

# ---------------------------------------------------------------------------
# Settings shared by the whole team
# ---------------------------------------------------------------------------

RANDOM_STATE = 42  # fixed random seed, so every run gives the same result

# Path to the 250 m grid template made by Hyatma (used by to_raster)
GRID_TEMPLATE = Path(__file__).resolve().parents[1] / "data" / "processed" / "grid_250m.tif"

# The 13 model features, exactly as named in data contract and features_soil_sites.parquet
FEATURES = [
    "mag_tmi",  # total magnetic intensity anomaly (nT)
    "mag_hgrad",  # horizontal gradient of the magnetic field (nT/m)
    "mag_vd1",  # first vertical derivative of the magnetic field (nT/m)
    "k_pct",  # potassium from radiometrics (%)
    "eu_ppm",  # equivalent uranium from radiometrics (ppm)
    "eth_ppm",  # equivalent thorium from radiometrics (ppm)
    "k_eth",  # potassium / thorium ratio
    "eu_eth",  # uranium / thorium ratio
    "cond",  # electrical conductivity from the EM survey
    "elev_m",  # elevation (m)
    "slope_deg",  # terrain slope (degrees)
    "grav_bouguer",  # Bouguer gravity anomaly (mGal)
    "dist_fault_m",  # distance to the nearest mapped fault (m)
]

FEATURES_FULL = FEATURES + ["rock_class"]  # core model features: the 13 above plus the rock type

CATEGORICAL = ["rock_class"]  # features that are categories, not numbers (turned into 0/1 columns)

# The three scalers, by name. Each entry is a small function that creates a fresh scaler.
SCALERS = {
    "standard": lambda: StandardScaler(),  # mean 0, standard deviation 1
    "minmax": lambda: MinMaxScaler(),  # rescale every feature to the range 0..1
    "power": lambda: PowerTransformer(method="yeo-johnson"),  # reduce skew, then mean 0 and std 1
}

# Models collection, grouped by task. Each entry creates a fresh, untrained model.
MODELS = {
    "reg": {  # regression: predict a number, e.g. log10 As
        "lr": lambda: LinearRegression(),  # straight-line (linear) relationship
        "dt": lambda: DecisionTreeRegressor(min_samples_leaf=20, random_state=RANDOM_STATE),  # one tree; >=20 samples per leaf
        "rf": lambda: RandomForestRegressor(n_estimators=500, n_jobs=-1, random_state=RANDOM_STATE),  # 500 trees, all CPU cores
    },
    "clf": {  # classification: predict a class, e.g. rock_class
        "lr": lambda: LogisticRegression(max_iter=2000),  # logistic regression; 2000 steps to converge
        "dt": lambda: DecisionTreeClassifier(min_samples_leaf=20, random_state=RANDOM_STATE),  # one tree
        "rf": lambda: RandomForestClassifier(n_estimators=500, n_jobs=-1, random_state=RANDOM_STATE),  # 500 trees
    },
}

# Scaler used when scaler="auto": linear models need scaled features, tree models do not
DEFAULT_SCALER = {
    "lr": "standard",  # linear and logistic regression -> standardise
    "dt": None,  # decision tree -> no scaling
    "rf": None,  # random forest -> no scaling
}


# ---------------------------------------------------------------------------
# Small helpers (names starting with "_" are used inside this file only)
# ---------------------------------------------------------------------------


def _design_matrix(df: pd.DataFrame, features: list[str], columns: list[str] | None = None) -> pd.DataFrame:
    """Return the feature table X: selected columns, with rock_class turned into 0/1 columns."""
    X = df[features].copy()  # copy only the feature columns
    cats = [c for c in CATEGORICAL if c in features]  # which of them are categories
    if cats:  # if rock_class is used...
        X = pd.get_dummies(X, columns=cats, prefix=cats, dtype=float)  # ...one column per class (one-hot)
    if columns is not None:  # when predicting, use exactly the same columns as in training
        X = X.reindex(columns=columns, fill_value=0.0)  # add missing classes as 0, drop unknown ones
    return X.astype(float)  # all numbers as float


def _make_scaler(name: str | None):
    """Create the scaler called `name`, or return None for no scaling."""
    if name is None:  # no scaler requested
        return None  # nothing to create
    if name not in SCALERS:  # unknown name -> clear error message
        raise ValueError(f"scaler '{name}' is not available: choose from {sorted(SCALERS)} or None")
    return SCALERS[name]()  # create a fresh scaler


def _make_model(model: str, task: str, scaler: str | None = "auto"):
    """Create an untrained model, with a scaler in front of it when needed."""
    if task not in MODELS:  # only "reg" and "clf" are supervised tasks
        raise ValueError("task must be 'reg' or 'clf' (use fit_kmeans for clustering)")
    if model not in MODELS[task]:  # unknown model name -> clear error message
        raise ValueError(f"model '{model}' is not available for task '{task}': choose from {sorted(MODELS[task])}")
    estimator = MODELS[task][model]()  # create the model itself
    scaler_name = DEFAULT_SCALER[model] if scaler == "auto" else scaler  # pick the scaler
    scaler_obj = _make_scaler(scaler_name)  # create it (or None)
    if scaler_obj is None:  # no scaling
        return estimator  # just the model
    return make_pipeline(scaler_obj, estimator)  # scaler first, then the model


# ---------------------------------------------------------------------------
# Supervised models: train, validate, predict
# ---------------------------------------------------------------------------


def fit_evaluate(df: pd.DataFrame, target: str, features: list[str], model: str, task: str = "reg",
                 scaler: str | None = "auto") -> dict:
    """Train and score a model with spatial block cross-validation.

    Parameters
    ----------
    df : table with the feature columns, the target column, ``fold`` and,
        for soil sites, ``sample_id``.
    target : column to predict, for example ``as_log`` (reg) or ``rock_class`` (clf).
    features : ``FEATURES`` or ``FEATURES_FULL`` (or a subset for ablations).
    model : ``lr``, ``dt`` or ``rf``.
    task : ``reg`` (regression) or ``clf`` (classification).
    scaler : ``auto`` (default per model), ``standard``, ``minmax``, ``power`` or None.

    Returns
    -------
    dict with
      ``scores``: table ``fold, rmse, r2`` (reg) or ``fold, accuracy, f1_macro`` (clf)
      ``oof``: table ``sample_id, y_true, y_pred`` (out-of-fold predictions)
      ``importance``: table ``feature, importance_mean, importance_std`` (permutation importance)
    """
    missing = [c for c in [*features, target, "fold"] if c not in df.columns]  # required columns not found
    if missing:  # stop early with a clear message
        raise KeyError(f"missing columns: {missing}")
    data = df.dropna(subset=[target]).reset_index(drop=True)  # drop rows without a target value
    if "sample_id" in data.columns:  # soil sites are identified by sample_id
        ids = data["sample_id"]  # keep the ids for the out-of-fold table
    else:  # grid cells are identified by cell_id (or by row number as a fallback)
        ids = data.get("cell_id", pd.Series(data.index))  # cell ids
    X_all = _design_matrix(data, features)  # feature table
    y_all = data[target]  # target values

    rows, oof, importances = [], [], []  # collect results of every fold here
    for fold in sorted(data["fold"].unique()):  # loop over folds 0, 1, 2, 3, 4
        test = data["fold"] == fold  # True for rows in the test fold (blocks never seen in training)
        est = _make_model(model, task, scaler)  # fresh, untrained model for this fold
        est.fit(X_all[~test], y_all[~test])  # train on the other four folds
        pred = est.predict(X_all[test])  # predict the test fold
        y_true = y_all[test]  # the real values of the test fold
        if task == "reg":  # regression scores
            rows.append({"fold": int(fold),  # fold number
                         "rmse": float(np.sqrt(mean_squared_error(y_true, pred))),  # typical error size
                         "r2": float(r2_score(y_true, pred))})  # share of variation explained (1 = perfect)
        else:  # classification scores
            rows.append({"fold": int(fold),  # fold number
                         "accuracy": float(accuracy_score(y_true, pred)),  # share of correct classes
                         "f1_macro": float(f1_score(y_true, pred, average="macro"))})  # F1 averaged over classes
        oof.append(pd.DataFrame({"sample_id": ids[test].values,  # which sample
                                 "y_true": y_true.values,  # its real value
                                 "y_pred": pred}))  # its out-of-fold prediction
        pi = permutation_importance(est, X_all[test], y_true, n_repeats=5,  # shuffle each feature 5 times
                                    random_state=RANDOM_STATE, n_jobs=-1)  # and measure the drop in score
        importances.append(pd.Series(pi.importances_mean, index=X_all.columns))  # store per feature

    imp = pd.concat(importances, axis=1)  # one column per fold
    importance = pd.DataFrame({"feature": imp.index,  # feature name
                               "importance_mean": imp.mean(axis=1).values,  # average over folds
                               "importance_std": imp.std(axis=1).fillna(0).values})  # spread over folds
    importance = importance.sort_values("importance_mean", ascending=False).reset_index(drop=True)  # most important first
    return {"scores": pd.DataFrame(rows),  # score per fold
            "oof": pd.concat(oof, ignore_index=True),  # all out-of-fold predictions
            "importance": importance}  # feature importance


def predict_grid(df_train: pd.DataFrame, target: str, features: list[str], grid_df: pd.DataFrame,
                 model: str = "rf", scaler: str | None = "auto") -> pd.DataFrame:
    """Train on all of ``df_train`` and predict every cell of ``features_grid250.parquet``.

    Returns a table ``cell_id, y_pred``.
    """
    data = df_train.dropna(subset=[target])  # training rows with a target value
    X = _design_matrix(data, features)  # training features
    est = _make_model(model, "reg", scaler)  # fresh regression model
    est.fit(X, data[target])  # train on everything (no folds: this is the final map model)
    X_grid = _design_matrix(grid_df, features, columns=list(X.columns))  # grid features, same columns as training
    return pd.DataFrame({"cell_id": grid_df["cell_id"].values,  # which grid cell
                         "y_pred": est.predict(X_grid)})  # predicted value for that cell


# ---------------------------------------------------------------------------
# Unsupervised model: k-means
# ---------------------------------------------------------------------------


def fit_kmeans(df: pd.DataFrame, features: list[str], n_clusters: int = 5, scaler: str | None = "standard",
               id_col: str = "cell_id") -> pd.DataFrame:
    """Group rows into `n_clusters` clusters with k-means.

    Returns a table ``<id_col>, cluster`` (cluster as int16), as in kmeans_grid.parquet.
    """
    X = _design_matrix(df, features)  # feature table
    scaler_obj = _make_scaler(scaler)  # k-means uses distances, so scaling matters
    if scaler_obj is not None:  # scale the features if requested
        X = scaler_obj.fit_transform(X)  # learn the scaling and apply it
    km = KMeans(n_clusters=n_clusters, n_init=10, random_state=RANDOM_STATE)  # 10 random starts, keep the best
    labels = km.fit_predict(X)  # find the clusters and label every row
    return pd.DataFrame({id_col: df[id_col].values,  # row id
                         "cluster": labels.astype("int16")})  # cluster number


def kmeans_ari(df: pd.DataFrame, features: list[str], k_values=range(2, 11), label_col: str = "rock_class",
               scaler: str | None = "standard") -> pd.DataFrame:
    """Compare k-means clusters with the geology map for several k (Adjusted Rand Index).

    ARI = 1 means the clusters match the rock classes perfectly, 0 means no better than random.
    Returns a table ``k, ari``, as in kmeans_ari.csv.
    """
    id_col = "cell_id" if "cell_id" in df.columns else "sample_id"  # how rows are identified
    rows = []  # one result per k
    for k in k_values:  # try every number of clusters
        clusters = fit_kmeans(df, features, n_clusters=k, scaler=scaler, id_col=id_col)  # run k-means
        ari = adjusted_rand_score(df[label_col], clusters["cluster"])  # agreement with the rock classes
        rows.append({"k": int(k), "ari": float(ari)})  # store
    return pd.DataFrame(rows)  # table k, ari


# ---------------------------------------------------------------------------
# Output to a map
# ---------------------------------------------------------------------------


def to_raster(pred_df: pd.DataFrame, value_col: str | list[str], out_path: str | Path,
              template: str | Path = GRID_TEMPLATE) -> Path:
    """Write predictions to a GeoTIFF on the ``grid_250m.tif`` grid.

    ``value_col`` is one column name (1 band) or a list of names (one band each,
    in that order), e.g. ``["y_pred", "percentile"]`` for potential_as.tif.
    ``cell_id`` = row * width + col of the template. Output follows the
    general rules: float32, nodata -9999, same transform and CRS.
    """
    import rasterio  # imported here so the rest of the file works without rasterio

    columns = [value_col] if isinstance(value_col, str) else list(value_col)  # always work with a list
    with rasterio.open(template) as src:  # open the grid template
        profile = src.profile.copy()  # copy its settings (CRS, transform, size)
        height, width = src.height, src.width  # number of rows and columns
    cell_ids = pred_df["cell_id"].to_numpy(dtype="int64")  # where each prediction goes
    profile.update(dtype="float32", count=len(columns), nodata=-9999, compress="deflate")  # bands, type, nodata
    out_path = Path(out_path)  # make sure it is a Path
    with rasterio.open(out_path, "w", **profile) as dst:  # create the output file
        for band, col in enumerate(columns, start=1):  # one band per column (band numbers start at 1)
            arr = np.full(height * width, -9999.0, dtype="float32")  # start with "no data" everywhere
            arr[cell_ids] = pred_df[col].to_numpy(dtype="float32")  # fill the predicted cells
            dst.write(arr.reshape(height, width), band)  # write this band
    return out_path  # return where the file was saved
