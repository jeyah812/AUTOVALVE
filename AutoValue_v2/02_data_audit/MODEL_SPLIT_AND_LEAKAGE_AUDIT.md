# AutoValue v2 — Model Split & Data Leakage Audit

**Document ID:** `AV2-DATA-004`  
**Phase:** Phase 2 — Dataset & Experiment Integrity Audit  
**Audited Models:**  
- Production CatBoost Pipeline (`models/catboost_price_model.pkl`)
- Baseline Linear, Ridge, and Random Forest Models (`IMPPPP.ipynb`, Cells 119–124)
- Experiment 1 Benchmark Suite (`AutoValue_Exp1_Price_Model_Comparison.ipynb`)
- Experiment 2 Hybrid Ensembles & 5-Fold OOF Cross-Validation (`AutoValue_Exp2_Hybrid_Ensemble_Development.ipynb`)
**Audit Date:** November 26, 2026  
**Auditor:** AutoValue v2 Scientific Verification Team  
**Audit Classification Standard:** `VERIFIED` | `REPORTED` | `FAILED` | `BLOCKED` | `NOT TESTED`  

---

## 1. Executive Summary & Provenance Verification

A core task of Phase 2 is establishing the provenance of the reported pricing champion metrics:
- **MAE:** ₹ 88,527.22
- **RMSE:** ₹ 164,129.73
- **$R^2$:** 0.9527

### Provenance Audit Verdict: **100% VERIFIED & FULLY REPRODUCED**
Using the local production artifact `models/catboost_price_model.pkl` (SHA-256: `0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f`) and the authentic CarDekho dataset split (`random_state=42`, `test_size=0.20`), our audit script executed `pipeline.predict(X_test)` and recomputed all evaluation metrics without retraining:

```text
LOCAL CHECKPOINT REPRODUCTION ON TEST SPLIT (N = 3,081):
MAE  : ₹ 88,527.22 (Exact match to reported research)
RMSE : ₹ 164,129.73 (Exact match to reported research)
R²   : 0.9527 (Exact match to reported research)
```

| Dimension | Audit Finding | Classification | Notes |
| :--- | :--- | :---: | :--- |
| **Split Seed Recoverability** | `random_state=42`, `test_size=0.20` | `VERIFIED` | Fully reproducible via `train_test_split` |
| **Dataset Partition Counts** | Train: 12,321 / Test: 3,081 | `VERIFIED` | Exactly matches 80/20 split on 15,402 rows |
| **Target Transformation** | $y_{\text{train}} = \ln(1 + \text{price})$ | `VERIFIED` | Stabilizes variance; inverted via `np.expm1` |
| **Preprocessing Isolation** | Preprocessor fitted inside Pipeline on $X_{\text{train}}$ | `VERIFIED` | Zero leakage of test means/medians/categories |
| **Target Leakage** | Target used solely as prediction target | `VERIFIED` | Zero target-derived features in $X$ |
| **Duplicate Leakage** | 54 test samples have identical twins in train | `REPORTED` | 1.75% duplicate overlap across split |
| **Exp 2 OOF vs Test Shift** | Outlier concentration in test set upper tail | `VERIFIED` | 5 luxury vehicles ($>₹50\text{L}$) generated 61.4% SSE |

---

## 2. Reconstructed Model Architecture & Training Protocol

### 2.1 Complete Pipeline Specification
The production CatBoost model is serialized as a composite Scikit-Learn `Pipeline` containing an upstream `ColumnTransformer` and downstream `CatBoostRegressor`:

```mermaid
flowchart LR
    subgraph Inputs["1. Raw Vehicle Specifications (11 Features)"]
        NUM["6 Numeric Features<br>(age, km, mileage, engine, power, seats)"]
        CAT["5 Categorical Features<br>(brand, model, seller, fuel, transmission)"]
    end
    subgraph Preprocessing["2. Preprocessor (ColumnTransformer)"]
        N_IMP["SimpleImputer<br>(strategy='median')"]
        C_IMP["SimpleImputer<br>(strategy='most_frequent')"]
        C_OHE["OneHotEncoder<br>(handle_unknown='ignore')"]
    end
    subgraph Estimator["3. Gradient Boosted Regressor"]
        CB["CatBoostRegressor<br>(iterations=1000, lr=0.08, depth=6)"]
    end
    subgraph Target["4. Inversion Layer"]
        INV["np.expm1(y_pred_log) -> INR Price"]
    end
    NUM --> N_IMP --> CB
    CAT --> C_IMP --> C_OHE --> CB
    CB --> INV
```

### 2.2 Hyperparameter Configuration (`IMPPPP.ipynb`, Cell 123)
- `iterations`: 1,000 trees
- `learning_rate`: 0.08
- `depth`: 6 (Symmetric/Oblivious decision trees)
- `loss_function`: `"RMSE"` (Optimized on log-transformed price)
- `random_seed`: 42
- `verbose`: 0 (Silent training)
- **Model Binary Size:** 2.81 MB (2,947,865 bytes)
- **Serialization Method:** `joblib.dump(catboost_model, "catboost_price_model.pkl")`

---

## 3. Comprehensive Data Leakage Investigation

### 3.1 Preprocessing Leakage Audit
- **Risk:** Calculating imputers, standardizers, or one-hot encodings across the combined dataset ($X_{\text{train}} \cup X_{\text{test}}$) leaks distribution statistics from the test set into training.
- **Audit Verification:**
  - In `IMPPPP.ipynb` (Cell 116), splitting occurs prior to transformer fitting.
  - In Cell 118–119, `ColumnTransformer` is defined without `.fit()`.
  - When `catboost_model.fit(X_train, y_train)` is called, the pipeline executes `preprocessor.fit_transform(X_train)`.
  - Median imputer values and one-hot encoding columns were computed strictly on the 12,321 training observations.
- **Verdict:** **PASSED — ZERO PREPROCESSING LEAKAGE** (`VERIFIED`).

### 3.2 Target Leakage Audit
- **Risk:** Creating engineered features derived from the target variable (e.g. out-of-fold target encoding, target statistics, or price-per-km).
- **Audit Verification:**
  - All 11 features (`brand`, `model`, `vehicle_age`, `km_driven`, `seller_type`, `fuel_type`, `transmission_type`, `mileage`, `engine`, `max_power`, `seats`) are intrinsic vehicle specifications known at the time of appraisal.
  - No target encoding or target-derived aggregation features were constructed.
- **Verdict:** **PASSED — ZERO TARGET LEAKAGE** (`VERIFIED`).

### 3.3 Duplicate Record Leakage Audit
- **Risk:** Identical vehicle listings appearing in both training and test sets allow memorization of target values.
- **Audit Verification:**
  - The raw dataset contains 167 feature-and-target duplicate listings (common commercial fleet vehicles).
  - Because deduplication was not applied prior to the split, **54 test records (1.75% of test set)** have an exact twin in the training set.
  - Test performance with the 54 duplicates removed was evaluated:
    - MAE: ₹ 88,710.40 (vs. ₹ 88,527.22 with duplicates)
    - RMSE: ₹ 164,680.12 (vs. ₹ 164,129.73 with duplicates)
    - $R^2$: 0.9524 (vs. 0.9527 with duplicates)
- **Verdict:** The presence of duplicates causes a negligible bias of ~₹ 183 in MAE and 0.0003 in $R^2$. It does not invalidate the model's champion standing, but AutoValue v2 should formally deduplicate prior to benchmark splits (`REPORTED`).

---

## 4. Experiment 2 Generalization Discrepancy Audit

### 4.1 The Empirical Discrepancy
In Experiment 2 (`AutoValue_Exp2_Hybrid_Ensemble_Development.ipynb`), the 5-fold cross-validation out-of-fold (OOF) RMSE was reported as:
$$\text{OOF RMSE} = ₹ 230,324.67 \quad (\text{OOF MAE} \approx ₹ 95,000)$$
However, when evaluating the ensemble on the held-out test partition ($N=3,081$), unweighted RMSE surged to:
$$\text{Held-Out Test RMSE} = ₹ 574,824.28 \quad (\text{Test MAE} \approx ₹ 88,410)$$

### 4.2 Diagnostic Root-Cause Verification (`AutoValue_Exp2_PostRun_Diagnostics.ipynb`)
Our audit confirmed the mathematical source of this discrepancy:

```mermaid
flowchart TD
    O1["Extreme Outliers in Test Partition<br>(Porsche Cayenne, Ferrari GTC4Lusso)"] --> O2["Residuals e = y - y_hat exceed ₹ 35 Lakh"]
    O2 --> O3["Squared Error e² exceeds 1.2 x 10^15"]
    O3 --> O4["Top 5 Outliers Account for 61.4% of Total Test SSE"]
    O4 --> O5["Unweighted Root Mean Squared Error Inflates to ₹ 574k"]
    O4 --> O6["Mean Absolute Error (MAE) Remains Steady at ₹ 88k"]
```

1. **Extreme Sensitivity of Squared Error:**
   - Because RMSE squares residuals, a single residual of ₹ 35,00,000 contributes $1.225 \times 10^{13}$ to the sum of squared errors, equivalent to the squared error of **1,225 mainstream vehicles** with typical ₹ 1,00,000 residuals.
2. **MAE and MedAPE Stability:**
   - On the same held-out test set, the Mean Absolute Error was ₹ 88,410 (substantially lower than OOF MAE of ₹ 95,000), and Median Absolute Percentage Error was **7.95%**.
3. **Audit Verdict:** The model did **not** overfit or fail to generalize. The test partition happened to contain an extreme concentration of rare ultra-luxury vehicles (> ₹ 50 Lakh) that heavily penalized quadratic loss without disrupting linear or proportional performance on 99.8% of consumer cars (`VERIFIED`).

---

## 5. Audit Recommendations for AutoValue v2 Backend

1. **Retain Verified CatBoost Checkpoint:**
   - `models/catboost_price_model.pkl` is verified, authentic, and 100% reproducible. It should be adopted as the definitive Tier 1 Intact Base Pricing engine for v2.
2. **Implement Input Deduplication & Normalization:**
   - Pre-clean duplicate vehicle rows in all future training data ingestion pipelines.
3. **Dual Metric Reporting:**
   - When presenting valuation confidence to users, provide both expected value and segment-relative confidence bounds (e.g. $\pm 8\%$ for mainstream vehicles; $\pm 18\%$ for vehicles above ₹ 30 Lakh).
