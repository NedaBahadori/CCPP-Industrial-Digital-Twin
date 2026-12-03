from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
import yaml
from scipy import stats


class CCPPDataAuditor:

    """
    Phase 1 pipeline for CCPP data audit:
    - Load configuration
    - Load data
    - Validate contract
    - Perform statistical checks
    - Detect outliers
    - Compute correlations
    - Generate figures and JSON report
    """
    def __init__(self, config_path:str="config/config.yaml")-> None:
        self.config_path=Path(config_path)
        self.config=self._load_config()

        self.project_root = Path(__file__).resolve().parent.parent
        self.raw_data_path = self.project_root / self.config["paths"]["raw_data"]

        

        self.project_name=self.config["project"]["name"]
        self.version=self.config["project"]["version"]

        
        self.reports_dir=Path(self.config["paths"]["reports_dir"])            
        self.figures_dir=Path(self.config["paths"]["figures_dir"]) 

        
        self.metrics_dir=Path(self.config["paths"]["metrics_dir"]) 
        self.logs_dir=Path(self.config["paths"]["logs_dir"])
        self.output_report=Path(self.config["paths"]["output_report"])

        self.required_columns=self.config["data_contract"]["required_columns"]
        self.features=self.config["data_contract"]["features"]
        self.target=self.config["data_contract"]["target"]
        self.physical_ranges=self.config["data_contract"]["physical_ranges"]
        self.numeric_columns=self.config["data_contract"]["numeric_columns"]

        self.duplicate_threshold=self.config["quality_rules"]["duplicate_threshold"]
        self.missing_threshold = self.config["quality_rules"]["missing_threshold"]
        self.outlier_zscore_threshold = self.config["quality_rules"]["outlier_zscore_threshold"]
        self.outlier_iqr_multiplier = self.config["quality_rules"]["outlier_iqr_multiplier"]
        self.correlation_threshold = self.config["quality_rules"]["correlation_threshold"]

        self.dpi=self.config["visualization"]["dpi"]
        self.histogram_bins=self.config["visualization"]["histogram_bins"]
        
        self.figsize_distribution = tuple(self.config["visualization"]["figsize_distribution"])
        self.figsize_boxplots = tuple(self.config["visualization"]["figsize_boxplots"])
        self.figsize_heatmap = tuple(self.config["visualization"]["figsize_heatmap"])
        self.figsize_lowess_per_plot = tuple(self.config["visualization"]["figsize_lowess_per_plot"])

        self._ensure_directories()
        self.logger=self._setup_logging()

        self.df:Optional[pd.DataFrame] = None
        self.report:Dict[str, Any] = {}
        
 #------------------------------------------------------------------   
    def _load_config(self)->Dict[str, Any]:    
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")

        with open(self.config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
 #------------------------------------------------------------------   

    def _ensure_directories(self)->None:
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.figures_dir.mkdir(parents=True, exist_ok=True)

        self.metrics_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)        
 #------------------------------------------------------------------   

    def _setup_logging(self)->logging.logger:
        logger=logging.getLogger("CCPPDataAuditor")
        logger.setLevel(getattr(logging, self.config["logging"]["level"].upper(), logging.INFO))
        logger.propagate=False

        if not logger.handlers:
            formatter=logging.Formatter("%(asctime)s | %(levelname) | %(name)s | % (message)s")
            
            file_handler=logging.FileHandler(self.logs_dir/ self.config["logging"]["file_name"])
            file_handler.setFormatter(formatter)

            stream_handler=logging.StreamHandler()
            stream_handler.setFormatter(formatter)

            logger.addHandler(file_handler)
            logger.addHandler(stream_handler)
            
        return logger    
 #------------------------------------------------------------------   

    def load_data(self)->pd.DataFrame:
        if not self.raw_data_path.exists():
            raise FileNotFoundError(f"Raw data file not found : {self.raw_data_path}")

        self.logger.info("Loading Data From %s", self.raw_data_path)

        if self.raw_data_path.suffix.lower() in [".xlsx", ".xls"]:
            df=pd.read_excel(self.raw_data_path)
            
        elif self.raw_data_path.suffix.lower() ==".csv":
            df=pd.read_csv(self.raw_data_path)

        else:
            raise ValueError(f"Unsupported file format: {self.raw_data_path}")

        self.df=df
        self.logger.info("Data loaded successfully.Shape: %s", df.shape)

        return df
 #------------------------------------------------------------------   
    
    @staticmethod
    def _to_python_scaler(value:Any)->Any:
        if pd.isna(value):
            return None

        if isinstance(value, (np.integer, np.int64, np.int32)):
            return int(value)

        if isinstance(value, (np.floating, np.float64, np.float32)):
            return float(value)

        if isinstance(value, (np.bool_,)):
            return bool(value)

        return value

 #------------------------------------------------------------------   
    
    def _safe_jsonify(self, obj:Any)->Any:
        if isinstance(obj, dict):
            return {str(k): self._safe_jsonify(v) for k, v in obj.items()}

        if isinstance(obj, list):
            return [self._safe_jsonify(v) for v in obj]

            
        if isinstance(obj, tuple):
            return [self._safe_jsonify(v) for v in obj]

        if isinstance(obj, (np.integer, np.int32, np.int64)):
            return int(obj)

        if isinstance(obj, (np.floating, np.float32, np.float64)):
            return float(obj)

        if isinstance(obj, (np.bool,)):
            return bool(obj)

        if isinstance(obj, (np.ndarray,)):
            return obj.tolist()

        return self._to_python_scaler(obj)
 #------------------------------------------------------------------   

    def validate_contract(self)->Dict[str, Any]:
        if self.df is None:
            raise RuntimeError("DataFrame is not loaded")

        self.logger.info("Validating data contract")

        results: Dict[str, Any]={}

        missing_columns= [col for col in self.required_columns if col not in self.df.columns]

        extra_columns=[col for col in self.df.columns if col not in self.required_columns]

        results["missing_columns"]=missing_columns
        results["extra_columns"]=extra_columns
        results["column_count"]=int(len(self.df.columns))
        results["row_count"]=int(len(self.df))

        for col in self.required_columns:
            if col in self.df.columns:
                non_numeric_count=int(pd.to_numeric(self.df[col], errors="coerce").isna().sum()-
                                                                           self.df[col].isna().sum())
    
                results.setdefault("non_numeric_values", {})[col]=non_numeric_count
    
        contract_ok = len(missing_columns)==0
        results["contract_ok"]=contract_ok
    
        return results
 #------------------------------------------------------------------   
    
    def basic_quality_checks(self)->Dict[str, Any]:
        if self.df is None:
            raise RuntimeError("DataFrame is not loaded")

        self.logger.info("Running basic quality check")

        results:Dict[str, Any]={}

        duplicate_rows=int(self.df.duplicated().sum())
        duplicate_ratio=float(duplicate_rows/len(self.df) if len(self.df)>0 else 0.0)

        missing_by_column=self.df.isna().sum().to_dict()
        missing_ratio_by_column=(self.df.isna().mean()).to_dict()

        results["duplicate_rows"]=duplicate_rows
        results["duplicate_ratio"]= duplicate_ratio
        results["missing_by_column"]={str(k):float(v) for k, v in missing_by_column.items()}
        results["missing_ratio_by_column"]={str(k):float(v) for k, v in missing_ratio_by_column.items()}

        if duplicate_ratio > self.duplicate_threshold:
            self.logger.warning("Duplicate_ratio %.4f exceed threshold .4f", duplicate_ratio, 
                                self.dupliate_threshold)

        return results
 #------------------------------------------------------------------   

    
    def enforce_numeric_columns(self)->Dict[str, Any]:
        if self.df is None:
            raise RuntimeError("DataFrame is not loaded")

        self.logger.info("Enforcing numeric dtype for configured columns")

        conversion_report={}

        for col in self.numeric_columns:
            if col not in self.df.columns:
                conversion_report[col]={"status":"missing_column", "converted_na_count": None,}
                continue

            before_na=int(self.df[col].isna().sum())
            self.df[col]=pd.to_numeric(self.df[col], errors="coerce")
            after_na=int(self.df[col].isna().sum())

            conversion_report[col]={"status": "converted",
                                    "before_na": before_na,
                                    "after_na": after_na, 
                                    "newly_introduced_na": int(max(after_na-before_na, 0)),
                                    "dtype": str(self.df[col].dtype)}
        return conversion_report
        
 #------------------------------------------------------------------   

    def physical_range_validation(self)->Dict[str, Any]:
        if self.df is None:
            raise RuntimeError("Dataframe is not loaded.")

        self.logger.info("checking phtsical range")

        results: Dict[str, Any]={}

        for col, (min_val, max_val) in self.physical_ranges.items():
            if col not in self.df.columns:
                results[col]={"status": "missing_columns"}
                continue

            series=pd.to_numeric(self.df[col], errors="coerce")
            valid_mask=series.notna()

            below=int((series<min_val).sum())
            above=int((series>max_val).sum())
            valid=int(valid_mask.sum())

            results[col]={"min_allowed": float(min_val),
                          "max_allowed": float(max_val),
                          "below_min_count": below,
                          "above_max_count":above,
                          "valid_count": valid,
                          "invalid_count": int(below+above),}
        return results
 #------------------------------------------------------------------   
        
    def statistical_summary(self)->Dict[Any, str]:
        if self.df is None:
            raise RuntimeError("Dataframe is not loaded.")

        self.logger.info("Computing statistical summary")

        summary:Dict[str, Any]={}

        for col in self.numeric_columns:
            if col not in self.df.columns:
                continue
            series=pd.to_numeric(self.df[col], errors="coerce").dropna()
            
            if series.empty:
                summary[col]={"status":"no_valid_data"}
                continue

            summary[col]={"count":int(series.count()),
                          "mean": float(series.mean()),
                          "median": float(series.median()),
                          "std": float(series.std(ddof=1)),
                          "min": float(series.min()),
                          "p25": float(series.quantile(0.25)),
                          "p75": float(series.quantile(0.75)),
                          "max": float(series.max()),
                          "skew": float(stats.skew(series, bias=False)),
                          "kurtosis": float(stats.kurtosis(series, bias=False)),}

        return summary
 #------------------------------------------------------------------   
    
    def outlier_analysis(self)->Dict[str, Any]:
        if self.df is None:
            raise RuntimeError("Dataframe is not loaded.")

        self.logger.info("Performing outlier analysis")

        results:Dict[str, Any]={}

        for col in self.numeric_columns:
            if col not in self.df.columns:
                continue
            
            series=pd.to_numeric(self.df[col], errors="coerce").dropna()

            if series.empty:
                results={"status": "no_valid_data"}
                continue
                               
            zscores=np.abs(stats.zscore(series, nan_policy="omit"))

            z_outliers=int(np.sum(zscores > self.outlier_zscore_threshold))

            q1=series.quantile(0.25)
            q3=series.quantile(0.75)
            iqr=q3-q1

            lower_bound=q1-self.outlier_iqr_multiplier*iqr
            upper_bound=q3+self.outlier_iqr_multiplier *iqr

            iqr_outliers=int(((series<lower_bound) | (series> upper_bound)).sum())

            results[col]={"zscore_outliers": z_outliers,
                          "iqr_outliers": iqr_outliers,
                          "iqr_lower_bound": float(lower_bound),
                          "iqr_upper_bound": float(upper_bound),}
        return results        

#------------------------------------------------------------------   
      
    def correlation_analysis(self)->Dict[str, Any]:
        if self.df is None:
            raise RuntimeError("Dataframe is not loaded.")

        self.logger.info("Computing correlations")

        available_columns=[col for col in self.numeric_columns if col in self.df.columns]

        numeric_df=self.df[available_columns].apply(pd.to_numeric, errors="coerce")

        pearson=numeric_df.corr(method="pearson")
        spearman=numeric_df.corr(method="spearman")

        return{"pearson": pearson,
               "spearman": spearman,}

#------------------------------------------------------------------   
                              
    def generate_visual_artifacts(self, corrs: Dict[str, Any]) -> None:
        if self.df is None:
            raise RuntimeError("Dataframe is not loaded.")

        self.logger.info("Generating visual artifacts")
        available_columns=[col for col in self.numeric_columns if col in self.df.columns]

        if not available_columns:
            self.logger.warning("No available numeric columns for visualization.")
            return 

        sns.set_theme(style="whitegrid", context="notebook")
        

        # 1- Distribution

        n_columns=3
        n_rows=int(np.ceil(len(available_columns)/ n_columns))

        fig, axes=plt.subplots(n_rows, n_columns, figsize=self.figsize_distribution,)

        axes=np.array(axes).reshape(-1)

        for idx, column in enumerate(available_columns):
            valid_series=pd.to_numeric(self.df[column], errors="coerce").dropna()
            
            if valid_series.empty:
                axes[idx].text(0.5,0.5,"No valid data", ha="center", va="center")
                axes[idx].set_title(f"Distribution of {column}")
                axes[idx].set_axis_off()
                continue

            sns.histplot(valid_series, kde=True, bins=self.histogram_bins, color="#1f77b4", ax=axes[idx])
            axes[idx].set_title(f"Distribution of {column}", fontsize=11, fontweight="bold")
            axes[idx].set_xlabel(column)
            axes[idx].set_ylabel("frequency")

        for idx in range(len(available_columns), len(axes)):
            axes[idx].axis("off")

        fig.tight_layout()
        fig.savefig(self.figures_dir/"feature_distribution.png", dpi=self.dpi, bbox_inches="tight")
        plt.close(fig)


    # 2. Boxplots     

        fig, axes=plt.subplots(1, len(available_columns), figsize=self.figsize_boxplots,)
        axes=np.atleast_1d(axes)

        for idx, column in enumerate(available_columns):
            valid_series=pd.to_numeric(self.df[column], errors="coerce").dropna()

            if valid_series.empty:
                axes[idx].text(0.5,0.5, "no_valid_data", ha="center", va="center")
                axes[idx].set_title(f"Spread:{column}")
                axes[idx].set_axis_off()
                continue

            sns.boxplot(y=valid_series, color="#aec7e8", width=0.4, ax=axes[idx])
            axes[idx].set_title(f"spread:{column}", fontsize=11, fontweight="bold")
            axes[idx].set_ylabel(column)

        fig.tight_layout()
        fig.savefig(self.figures_dir/"boxplot_spread.png", dpi=self.dpi, bbox_inches="tight")
        plt.close(fig)
                                
    # 3. Pearson correlation heatmap 

        pearson_corr=corrs.get("pearson")
        if pearson_corr is not None and not pearson_corr.empty:
            fig,axes=plt.subplots(figsize=self.figsize_heatmap)
            sns.heatmap(pearson_corr, annot=True, cmap="vlag", fmt=".3f", cbar=True, square=True, ax=axes,)
            axes.set_title("Pearson Correlation Heatmap", fontsize=12, fontweight="bold")
            fig.tight_layout()
            fig.savefig(self.figures_dir / "correlation_heatmap_pearson.png", dpi=self.dpi, bbox_inches="tight")
            plt.close(fig)

        # 4. Spearman correlation heatmap

        spearman_corr = corrs.get("spearman")
        if spearman_corr is not None and not spearman_corr.empty:
            fig, ax = plt.subplots(figsize=self.figsize_heatmap)
            sns.heatmap(spearman_corr, annot=True, cmap="vlag", fmt=".3f", cbar=True, square=True, ax=ax,)
            ax.set_title("Spearman Correlation Heatmap", fontsize=12, fontweight="bold")
            fig.tight_layout()
            fig.savefig(self.figures_dir / "correlation_heatmap_spearman.png", dpi=self.dpi, bbox_inches="tight")
            plt.close(fig)
                               
        # 5. LOWESS feature-target relationships
        # Locally Weighted Scatterplot Smoothing

        available_features=[f for f in self.features if f in self.df.columns]

        if self.target not in self.df.columns:
            self.logger.warning("Target column not found.LOWESS plots skipped")
            return

        if not available_features:
            self.logger.warning("No feature columns available for LOWESS plots.")
            return

        fig, axes=plt.subplots(1, len(available_features), 
          figsize=(self.figsize_lowess_per_plot[0] * len(available_features), self.figsize_lowess_per_plot[1]),)

        axes=np.atleast_1d(axes)

        for idx, feature in enumerate(available_features):
            valid_data=self.df[[feature, self.target]].copy()
            valid_data[feature]=pd.to_numeric(valid_data[feature], errors="coerce")
            valid_data[self.target]=pd.to_numeric(valid_data[self.target], errors="coerce")
            valid_data=valid_data.dropna()

            if len(valid_data) < 3:
                axes[idx].text(0.5, 0.5, "Insufficient valid data", ha="center", va="center")
                axes[idx].set_title(f"{feature} vs {self.target}")
                axes[idx].set_axis_off()
                continue
            try:
                sns.regplot(data=valid_data, x=feature, y=self.target, lowess=True,
                            scatter_kws={"alpha":0.15, "s": 8, "color":"#2ca02c"},
                            line_kws={"color": "crimson", "linewidth": 2},
                            ax=axes[idx],)
                axes[idx].set_title(f"{feature} vs {self.target} (LOWESS)", fontsize=11, fontweight="bold")
                axes[idx].set_xlabel(feature)
                axes[idx].set_ylabel(self.target)
            
            except Exception as exc:
                self.logger.warning("Could not generate LOWESS plot for '%s': %s", feature, exc)
                axes[idx].text(0.5, 0.5, "Plot failed", ha="center", va="center")
                axes[idx].set_axis_off()

        fig.tight_layout()
        fig.savefig(self.figures_dir / "feature_target_lowess.png", dpi=self.dpi, bbox_inches="tight")
        plt.close(fig)

        self.logger.info("Visual artifacts generated successfully.")
        
 #------------------------------------------------------------------   

    
    def build_report(self)->Dict[str, Any]:
        if self.df is None:
            raise RuntimeError("Dataframe is not loaded.")

        self.logger.info("Building phase 1 report")

        contract=self.validate_contract()
        quality=self.basic_quality_checks()
        conversion=self.enforce_numeric_columns()
        physical = self.physical_range_validation()
        summary = self.statistical_summary()
        outliers = self.outlier_analysis()
        corrs = self.correlation_analysis()

        self.generate_visual_artifacts(corrs)

        pearson_corr=corrs["pearson"]
        spearman_corr=corrs["spearman"]

        high_corr_pairs=[]

        cols=list(pearson_corr.columns)

        for i in range(len(cols)):
            for j in range(i+1, len(cols)):
                val=pearson_corr.iloc[i,j]

                if pd.notna(val) and abs(val) >= self.correlation_threshold:
                    high_corr_pairs.append({"feature_1": cols[i],
                                            "feature_2": cols[j],
                                            "pearson": float(val),
                                            "spearman": float(spearman_corr.iloc[i,j]) if 
                                                pd.notna(spearman_corr.iloc[i,j]) else None,})

        self.report={"project": {"name": self.project_name, "version": self.version},
                     "dataset": {"source": str(self.raw_data_path), "shape":[int(self.df.shape[0]),
                                                                             int(self.df.shape[1])],
                     "columns": [str(c) for c in self.df.columns.tolist()],},
                     "contract_validation": contract,
                     "quality_checks": quality,
                     "dtype_conversion": conversion,
                     "physical_range_validation": physical,
                     "statistical_summary": summary,
                     "outlier_analysis": outliers,
                     "correlation_analysis": {"pearson": pearson_corr.round(6).to_dict(),
                                              "spearman": spearman_corr.round(6).to_dict(),
                                              "high_corr_pairs": high_corr_pairs,},
                     "sign_off_recommendation": self._recommend_signoff(contract, quality, physical),}


        self._save_metrics(summary, outliers, quality)
        self._save_report()

        return self.report
                          
 #------------------------------------------------------------------   
        
    def _recommend_signoff(self, contract:Dict[str, Any], quality:Dict[str, Any], physical)->Dict[str, Any]: 

        contract_ok=contract.get("contract_ok", False)
        duplicate_ratio=quality.get("duplicate_ratio", 1)
        
        ### این قسمت دارد بررسی می‌کند که آیا در اطلاعات physical حداقل یک مشکل فیزیکی/اعتباری در داده‌ها وجود دارد یا نه.

        has_physical_issues=False

        for _,v in physical.items():
            if isinstance(v, dict) and v.get("invalid_count", 0)>0:
                has_physical_issues=True
                break

        recommended=bool(contract_ok and duplicate_ratio<=self.duplicate_threshold and not has_physical_issues)

        return {"recommended": recommended,
                "reason": ("Data contract and quality checks are acceptable." if recommended
                else "Review missing columns, duplicates, or physical-range violations before sign-off."),}

 #------------------------------------------------------------------

    def _save_metrics(self, summary:Dict[str, Any], outliers:Dict[str, Any], quality: Dict[str, Any],) -> None:

        summary_path=self.metrics_dir/ "statistical_summary.json"
        outlier_path = self.metrics_dir / "outlier_analysis.json"
        quality_path = self.metrics_dir / "quality_checks.json"

        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(self._safe_jsonify(summary), f, ensure_ascii=False, indent=2)

        with open(outlier_path, "w", encoding="utf-8") as f:
            json.dump(self._safe_jsonify(outliers), f, ensure_ascii=False, indent=2)

        with open(quality_path, "w", encoding="utf-8") as f:
            json.dump(self._safe_jsonify(quality), f, ensure_ascii=False, indent=2)

#------------------------------------------------------------------

    def _save_report(self) -> None:
        with open(self.output_report, "w", encoding="utf-8") as f:
            json.dump(self._safe_jsonify(self.report), f, ensure_ascii=False, indent=2)

        self.logger.info("Final report saved to %s", self.output_report)

#------------------------------------------------------------------
                      
    def run(self) -> Dict[str, Any]:
        self.load_data()
        report = self.build_report()
        self.logger.info("Phase 1 pipeline completed successfully.")
        return report

#------------------------------------------------------------------

def main() -> None:
    auditor = CCPPDataAuditor(config_path="../config/config.yaml")
    auditor.run()


if __name__ == "__main__":
    main()
               

                
            
                          

                                 


                              
        




























            




    