import numpy as np
import pandas as pd
import patsy
import statsmodels.api as sm
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.stattools import durbin_watson
from statsmodels.tsa.arima.model import ARIMA
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def run_econometric_and_ml_models(merged_df: pd.DataFrame) -> dict:
    """
    1. Builds declarative Patsy design matrices (interactions & treatment contrasts).
    2. Fits OLS cannibalization model & runs residual diagnostics.
    3. Fits ARIMA time-series model on weekly category demand.
    4. Trains a leak-free scikit-learn Pipeline to predict units_sold.
    """
    df = merged_df.copy()
    df["log_facings"] = np.log1p(df["shelf_facings"])

    formula = (
        "units_sold ~ log_facings + competitor_facings + price + promo_flag "
        "+ log_facings:C(brand_tier, Treatment(reference='Mainstream')) + C(category)"
    )
    y_patsy, X_patsy = patsy.dmatrices(formula, data=df, return_type="dataframe")

    ols_model = sm.OLS(y_patsy, X_patsy).fit()
    bp_stat, bp_pval, _, _ = het_breuschpagan(ols_model.resid, ols_model.model.exog)
    dw_stat = float(durbin_watson(ols_model.resid))

    weekly_ts = (
        df[df["category"] == "Beverages"]
        .groupby("week_num")["units_sold"]
        .sum()
        .sort_index()
    )
    arima_fit = ARIMA(weekly_ts.values, order=(1, 0, 1)).fit()
    arima_aic = float(arima_fit.aic)

    feature_cols = [
        "shelf_facings", "competitor_facings", "price", "promo_flag",
        "store_sqft", "category", "brand_tier", "region"
    ]
    X = df[feature_cols]
    y = df["units_sold"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    num_features = ["shelf_facings", "competitor_facings", "price", "promo_flag", "store_sqft"]
    cat_features = ["category", "brand_tier", "region"]

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]), num_features),
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_features),
        ]
    )

    ml_pipeline = Pipeline([
        ("prep", preprocessor),
        ("regressor", Ridge(alpha=1.0)),
    ])

    ml_pipeline.fit(X_train, y_train)
    preds = ml_pipeline.predict(X_test)

    rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
    r2 = float(r2_score(y_test, preds))

    return {
        "ols_r2": float(ols_model.rsquared),
        "cannibalization_coef": float(ols_model.params["competitor_facings"]),
        "own_shelf_coef": float(ols_model.params["log_facings"]),
        "breusch_pagan_pval": float(bp_pval),
        "durbin_watson": dw_stat,
        "arima_aic": arima_aic,
        "ml_test_rmse": rmse,
        "ml_test_r2": r2,
        "ols_summary_text": str(ols_model.summary()),
    }
