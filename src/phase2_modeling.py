from __future__ import annotations

import json
import logging
import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import yaml

from pathlib import Path
from typing import Any, Dict, List, Tuple
from scipy import stats
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import (
    max_error,
    mean_absolute_error,
    root_mean_squared_error,
    mean_absolute_percentage_error,
    mean_squared_error,
    r2_score,
)
from sklearn.model_selection import KFold, RandomizedSearchCV, cross_validate, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from statsmodels.stats.outliers_influence import variance_inflation_factor


class CCPPModelTrainer:
    """
    Production-Grade Senior Phase 2 Pipeline for CCPP:
    - Deterministic train/test split & data artifact persistence (Parquet)
    - Multicollinearity diagnostics (VIF)
    - Full pipeline feature engineering & scaling
    - Model benchmarking (Baseline to Ensembles)
    - Hyperparameter Tuning (RandomizedSearchCV)
    - Residual diagnostics & visualization generation
    - Feature Importance analysis
    - Model packaging (.joblib) & Model Card metadata export
    """

    def __init__(self, config_path: str = "../config/config.ya ml") -> None:
        self.config_path = Path(config_path)
        self.config = self._load_config()
####################################################################

        self.project_name = self.config.get("project", {}).get("name", "CCPP Power Output Prediction")
        
        phase2_cfg = self.config.get("phase2", {})
        self.phase_name = phase2_cfg.get("name", "Model Benchmarking & Tuning")
        self.version = phase2_cfg.get("version", "2.0.0")

###################################################################
        
        # ریشه اصلی پروژه (CCPP)
        self.project_root = self.config_path.resolve().parent.parent

        # خواندن تنظیمات مسیرها
        paths = self.config.get("paths", {})

        # تبدیل تمامی مسیرها به مسیرهای مطلق بر اساس project_root
        self.raw_data_path = (self.project_root / paths.get("raw_data", "data/raw/Folds5x2_pp.xlsx")).resolve()
        self.processed_dir = (self.project_root / paths.get("processed_dir", "data/processed")).resolve()
        self.models_dir = (self.project_root / paths.get("models_dir", "models")).resolve()
        self.reports_dir = (self.project_root / paths.get("reports_dir", "reports")).resolve()
        self.figures_dir = (self.project_root / paths.get("figures_dir", "reports/figures")).resolve()
        self.metrics_dir = (self.project_root / paths.get("metrics_dir", "reports/metrics")).resolve()
        self.logs_dir = (self.project_root / paths.get("logs_dir", "reports/logs")).resolve()

    

##################################################################################################     
         
    # config
    
        self.features:List[str]=self.config["data_contract"]["features"]
        self.target:str=self.config["data_contract"]["target"]
    
        modeling_cfg=self.config.get("modeling",{})
        self.test_size:float=modeling_cfg.get("test_size", 0.2)
        self.random_state:int=modeling_cfg.get("random_state", 42)
        self.cv_folds:int=modeling_cfg.get("cv_folds", 5)
        self.poly_degree: int = modeling_cfg.get("poly_degree", 2)
        self.n_iter_search: int = modeling_cfg.get("n_iter_search", 15)
    
        self._ensure_directories()
        self.logger=self._setup_logging()
    
        self.df:pd.DataFrame|None=None
        self.X_train:pd.DataFrame|None=None
        self.X_test:pd.DataFrame|None=None
        self.y_train:pd.Series|None=None
        self.y_test:pd.Series|None=None
    
        self.benchmark_results:Dict[str, Any]={}
        self.best_model_name:str|None=None
        self.best_pipeline: Pipeline | None = None
        self.feature_importances: Dict[str, float] = {}

    def _load_config(self)->Dict[str, Any]:
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found:{self.config_path}")

        with open(self.config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
            
    def _ensure_directories(self)->None:
        for p in [self.processed_dir, self.models_dir, self.reports_dir, self.figures_dir,
                  self.metrics_dir, self.logs_dir]:
            p.mkdir(parents=True, exist_ok=True)

    def _setup_logging(self)->logging.Logger:
        logger=logging.getLogger("CCPPModelTrainer")
        logger.setLevel(getattr(logging,self.config.get("logging",{}).get("level","INFO").upper(),logging.INFO))
        logger.propagate=False

        if not logger.handlers:
            formatter=logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
            file_handler=logging.FileHandler(self.logs_dir/"phase2_modeling_log", encoding="utf-8")
            file_handler.setFormatter(formatter)
            stream_handler=logging.StreamHandler()
            stream_handler.setFormatter(formatter)

            logger.addHandler(file_handler)
            logger.addHandler(stream_handler)
        return logger

    def load_and_split_data(self)->Tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
        """Loads data, removes duplicates, splits train/test and persists to parquet."""

        self.logger.info("Loading raw dataset from %s", self.raw_data_path)
        if self.raw_data_path.suffix.lower() in [".xlsx", ".xls"]:
            self.df=pd.read_excel(self.raw_data_path)
        
        elif self.raw_data_path.suffix.lower()==".csv":
            self.df=pd.read_csv(self.raw_data_path)
        else:
            raise ValueError(f"Unsupported foramt: {self.raw_data_path.suffix}")

        initial_len=len(self.df)
        self.df=self.df.drop_duplicates().dropna(subset=self.features+[self.target])
        self.logger.info("Dataset shape after clean-up: %s(dropped %d duplicates)", self.df.shape, 
                         initial_len - len(self.df))

        X=self.df[self.features]
        y=self.df[self.target]
            
        self.X_train, self.X_test, self.y_train, self.y_test=train_test_split(X, y, 
                                                   test_size=self.test_size, random_state=self.random_state)               

    # Persist data artifacts for reproducibility and Phase 3 (Digital Twin)

        train_df=pd.concat([self.X_train, self.y_train], axis=1)
        test_df=pd.concat([self.X_test, self.y_test], axis=1)

        train_df.to_parquet(self.processed_dir/"train.parquet", index=False)
        test_df.to_parquet(self.processed_dir/"test.parquet", index=False)

        self.logger.info("Train set (%d rows) and Test set (%d rows) saved as parquet", 
                          len(train_df), len(test_df))

        return self.X_train, self.X_test, self.y_train, self.y_test


    def compute_vif(self)->Dict[str, float]:

        """Calculates Variance Inflation Factor (VIF) to detect multicollinearity."""
        if self.X_train is None:
            raise RuntimeError("Data must be loaded before VIF calculation.")

        self.logger.info("Computing VIF for feature set...")
        X_const=self.X_train.copy()
        X_const["const"]=1.0

        vif_data={}
        for col in self.features:
            idx=X_const.columns.get_loc(col)
            vif_val=variance_inflation_factor(X_const.values, idx)
            vif_data[col]=float(round(vif_val, 4))

            self.logger.info("VIF-%s: %.4f", col, vif_val) 
            
        with open(self.metrics_dir/"vif_analysis.json", "w", encoding="utf-8") as f:
            json.dump(vif_data, f, indent=2)

        return vif_data


    def _get_candidate_pipelines(self) -> Dict[str, Pipeline]:
        """Builds candidate pipelines."""

        return {
            "dummy_baseline": Pipeline([("regressor", DummyRegressor(strategy="mean"))]),
            "linear_regression": Pipeline([("scalar", StandardScaler()), ("Regressor", LinearRegression())]),
            
            "poly_ridge": Pipeline([("scaler", StandardScaler()), 
                                    ("poly", PolynomialFeatures(degree=self.poly_degree, include_bias=False)),
                                    ("regressor", Ridge(alpha=10.0, random_state=self.random_state))]),
                    
            "random_forest": Pipeline([("scaler", StandardScaler()),
              ("regressor", RandomForestRegressor(n_estimators=100, random_state=self.random_state, n_jobs=-1))]),
            
            "extra_trees": Pipeline([("scaler", StandardScaler()),
                ("regressor", ExtraTreesRegressor(n_estimators=100, random_state=self.random_state, n_jobs=-1))]),
            
            "hist_gradient_boosting": Pipeline([("scaler", StandardScaler()),
                ("regressor", HistGradientBoostingRegressor(max_iter=150, random_state=self.random_state))]),
             }

    def benchmark_models(self)->Dict[str, Any]:
        """Performs 5-Fold Cross Validation and computes baseline to advanced metrics."""

        if self.X_train is None or self.y_train is None:
            raise RuntimeError("Split data first.")

        cv=KFold(n_splits=self.cv_folds, shuffle=True, random_state=self.random_state)
        scoring=["neg_mean_absolute_error", "neg_root_mean_squared_error", "r2"]
        pipelines=self._get_candidate_pipelines()

        self.logger.info("starting candidate models benchmark(CV=%d)...", self.cv_folds)

        results={}

        for name, pipe in pipelines.items():
            cv_out=cross_validate(pipe, self.X_train, self.y_train, cv=cv, scoring=scoring, n_jobs=-1)

            # Fit on train and evaluate on hold-out test    
            pipe.fit(self.X_train, self.y_train)
            y_pred=pipe.predict(self.X_test)

            mae=float(mean_absolute_error(self.y_test, y_pred))
            rmse=float(root_mean_squared_error(self.y_test, y_pred))
            r2=float(r2_score(self.y_test, y_pred))
            mape=float(mean_absolute_percentage_error(self.y_test, y_pred))
            max_err=float(max_error(self.y_test, y_pred))

            results[name]={
                "cv_rmse_mean": float(-cv_out["test_neg_root_mean_squared_error"].mean()),
                "cv_rmse_std": float(cv_out["test_neg_root_mean_squared_error"].std()),
                "cv_mae_mean": float(-cv_out["test_neg_mean_absolute_error"].mean()),
                "cv_r2_mean": float(cv_out["test_r2"].mean()),
                "test_mae": round(mae, 4),
                "test_rmse": round(rmse, 4),
                "test_r2": round(r2, 4),
                "test_mape_percent": round(mape, 4),
                "test_max_error": round(max_err, 4),}

            self.logger.info("[%s]-> Test_RMSE: %.4f | MAE : %.4f | R2: %.4f", name, rmse, mae, r2)
        self.benchmark_results=results
        return results

    def tune_and_select_best_model(self)->Pipeline:
        """Fine-tunes the top ensemble models using RandomizedSearchCV."""
        
        self.logger.info("tuning best ensemble model.")
        param_distributions={
               "regressor__learning_rate":stats.uniform(0.01,0.2),
               "regressor__max_iter": stats.randint(100, 300),
               "regressor__max_leaf_nodes":stats.randint(15,63),
               "regressor__min_samples_leaf":stats.randint(10,50),
               "regressor__l2_regularization":stats.uniform(0.0,1.0),}

        base_pipeline=Pipeline([
                                ("scaler", StandardScaler()),
                                ("regressor", HistGradientBoostingRegressor(random_state=self.random_state))]) 
        
        search=RandomizedSearchCV(base_pipeline, param_distributions=param_distributions, 
                                n_iter=self.n_iter_search, cv=self.cv_folds, 
                scoring="neg_root_mean_squared_error", random_state=self.random_state, n_jobs=-1, refit=True)
                
        search.fit(self.X_train, self.y_train)

        self.best_model_name="Tuned_HistGradientBoosting"
        self.best_pipeline=search.best_estimator_
        self.best_params_ = search.best_params_
        self.logger.info("Tuning complete. Best_params:%s", self.best_params_)

        return self.best_pipeline

    def perform_diagnostics_and_plots(self)->Dict[str, Any]:
        """Generates Residual Diagnostics, Actual vs Predicted, and Feature Importance artifacts."""

        if self.best_pipeline is None or self.X_test is None:
            raise("Model Tuning must be completed")

        self.logger.info("Running model diagnostics and generating visualizations...")
        y_pred=self.best_pipeline.predict(self.X_test)

        residuals=self.y_test - y_pred

        # 1. Final Test Metrics

        final_metrics={
            "model_name": self.best_model_name,
            "test_rmse": float(round(np.sqrt(mean_squared_error(self.y_test, y_pred)),4)),
            "test_mae": float(round(mean_absolute_error(self.y_test, y_pred),4)),
            "test_r2": float(round(r2_score(self.y_test, y_pred),4)),
            "test_mape_percent": float(round(mean_absolute_percentage_error(self.y_test, y_pred)*100, 4)),
            "test_max_error": float(round(max_error(self.y_test, y_pred),4)),
            "residual_mean": float(round(np.mean(residuals),4)),
            "residual_std": float(round(np.std(residuals), 4)),}

        # 2. Visual Artifacts
        sns.set_theme(style="whitegrid", font_scale=0.9, 
                     rc={
                        "font.size": 7,           # سایز پایه فونت‌ها
                        "axes.labelsize": 7,      # سایز برچسب محورها (xlabel و ylabel)
                        "axes.titlesize": 8,     # سایز عنوان هر ساب‌پلات
                        "xtick.labelsize": 7,     # سایز اعداد محور افقی
                        "ytick.labelsize": 7      # سایز اعداد محور عمودی
    })
        fig, axes=plt.subplots(2, 2, figsize=(7,4))

        # (a) Actual vs Predicted

        axes[0,0].scatter(self.y_test, y_pred, alpha=0.3, color="#1f77b4", s=15)
        min_v, max_v=min(self.y_test.min(), y_pred.min()), max(self.y_test.max(), y_pred.max())
        axes[0,0].plot([min_v, max_v], [min_v, max_v], color="red", linestyle='--', lw=2)
        axes[0, 0].set_title(f"Actual vs Predicted (R²: {final_metrics['test_r2']:.4f})", fontweight="bold")
        axes[0, 0].set_xlabel(f"Actual {self.target} (MW)")
        axes[0, 0].set_ylabel(f"Predicted {self.target} (MW)")

        # (b) Residuals vs Predicted

        axes[0,1].scatter(y_pred, residuals, alpha=0.3, color="#ff7f0e", s=15)
        axes[0,1].axhline(0, color="black", linestyle='--', lw=1.5)
        axes[0, 1].set_title("Residuals vs Predicted (Homoscedasticity Check)", fontweight="bold")
        axes[0, 1].set_xlabel(f"Predicted {self.target}")
        axes[0, 1].set_ylabel("Residual (Actual - Predicted)")

        # (c) Residual Distribution (Normality Check)
        
        sns.histplot(residuals, kde=True, ax=axes[1,0], color="#2ca02c", bins=40)
        axes[1, 0].set_title("Residual Distribution (Error Normality)", fontweight="bold")
        axes[1, 0].set_xlabel("Residual")


        # (d) Permutation Feature Importance

        from sklearn.inspection import permutation_importance

        perm_res=permutation_importance(self.best_pipeline, self.X_test, self.y_test, n_repeats=5,
                                        random_state=self.random_state)

        sorted_idx=perm_res.importances_mean.argsort()

        axes[1,1].barh(np.array(self.features)[sorted_idx], perm_res.importances_mean[sorted_idx],
                                                                                    color="#9467bd")

        axes[1, 1].set_title("Permutation Feature Importance", fontweight="bold")
        axes[1, 1].set_xlabel("Mean Importance (Drop in R² score)")

        fig.tight_layout()
        fig.savefig(self.figures_dir / "model_evaluation_diagnostics.png", dpi=300, bbox_inches="tight")
        plt.close(fig)

        self.feature_importances={
            feat : float(round(imp,5)) for feat, imp in zip(self.features, perm_res.importances_mean)}

        return final_metrics

    def export_artifacts(self, final_metrics: Dict[str, Any]) -> None:
        """Saves final pipeline, metadata, and Model Card."""

        model_save_path=self.models_dir/"ccpp_best_pipeline.joblib"
        joblib.dump(self.best_pipeline, model_save_path)
        self.logger.info("Production pipeline saved to %s", model_save_path)

        model_card={

            "project_name": self.project_name,
            "version": self.version,
            "best_model_name": self.best_model_name,
            "model_path": str(model_save_path),
            "input_features": self.features,
            "target_variable": self.target,
            "train_samples": int(len(self.X_train)),
            "test_samples": int(len(self.X_test)),
            "feature_importances": self.feature_importances,
            "final_test_metrics": final_metrics,
            "benchmark_comparison": self.benchmark_results,
        }

        with open(self.metrics_dir / "model_evaluation_metrics.json", "w", encoding="utf-8") as f:
            json.dump(model_card, f, indent=2)

        self.logger.info("Model card & metrics saved successfully.")


    def run(self) -> Dict[str, Any]:
        self.load_and_split_data()
        self.compute_vif()
        self.benchmark_models()
        self.tune_and_select_best_model()
        final_metrics = self.perform_diagnostics_and_plots()
        self.export_artifacts(final_metrics)
        self.logger.info("Phase 2 Pipeline finished successfully.")
        return final_metrics


def main() -> None:
    config_file = Path(__file__).resolve().parent.parent / "config" / "config.yaml"
    trainer = CCPPModelTrainer(config_path=str(config_file))
    trainer.run()
    
    
if __name__ == "__main__":
    main()
















        





