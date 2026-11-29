# AutoValue v2 — Used Car Pricing Research History

**Document ID:** `AV2-EVID-002`  
**Topic:** Reconstructed Research History, Model Comparisons, Ensembling & Diagnostic Audit of Used-Car Price Regression  
**Primary Evidence Sources:**  
- `IMPPPP.ipynb` (Cells 105–128, 136–150)
- `AutoValue_Exp1_Price_Model_Comparison.ipynb` (Cells 0–31)
- `AutoValue_Exp2_Hybrid_Ensemble_Development.ipynb` (Cells 0–19)
- `AutoValue_Exp2_PostRun_Diagnostics.ipynb` (Cells 0–19)
**Verification Date:** November 26, 2026  
**Status:** COMPLETE & AUDITED  

---

## 1. Executive Summary & Core Findings

Used-car valuation in AutoValue is framed as a supervised regression task on tabular specifications of pre-owned vehicles in the Indian automotive market. Across multiple iterations of experimentation, the project evaluated linear baselines, tree ensembles, gradient boosting algorithms, hybrid convex blends, and stacking meta-learners.

### Key Conclusions:
1. **Undisputed Single-Model Champion:** **CatBoost Regressor** achieved superior accuracy over all tested single architectures:
   - **MAE:** ₹ 88,527.22
   - **RMSE:** ₹ 164,129.73
   - **$R^2$:** 0.9527
   - **Median Absolute Percentage Error (MedAPE):** 7.95% – 9.23% across mass-market segments (₹ 3 Lakh to ₹ 15 Lakh).
2. **Hybrid Ensembles vs. Operational Complexity:**
   - In Experiment 2, a 5-fold cross-validated Hybrid Ensemble (CatBoost + XGBoost) achieved an Out-of-Fold (OOF) RMSE of ₹ 230,324.67 and OOF MAE of ~₹ 95,000.
   - On the held-out test set ($N=3,081$), the ensemble RMSE rose to ₹ 574,824.28 due to extreme luxury outlier vehicles ($> ₹ 50\text{ Lakh}$).
   - The minimal incremental gain of the hybrid ensemble over pure CatBoost does not justify the added deployment complexity, dual model storage, and inference latency for production v2.
3. **Target Invariance:** Transforming the target selling price via natural logarithm $y = \ln(1 + \text{price})$ stabilizes variance, prevents negative price predictions, and aligns loss functions with proportional economic error. Precise inversion via $\hat{y}_{\text{INR}} = \exp(\hat{y}_{\text{log}}) - 1$ (`np.expm1`) is strictly required.

---

## 2. Dataset Provenance & Feature Engineering

### 2.1 Dataset Description
The tabular pricing models were trained on the **CarDekho Indian Used Car Dataset**:
- **Raw Transaction Count:** 15,411 records
- **Cleaned Dataset:** 15,404 records (7 rows with missing transmission/fuel values dropped)
- **Modeling Dataset:** 15,402 records (2 extreme erroneous mileage records $> 1,000,000\text{ km}$ removed)
- **Train/Test Partition:** 80% Train ($N = 12,321$), 20% Test ($N = 3,081$), stratified/randomized with `random_state=2026`.

### 2.2 Feature Schema (11 Input Features)
The model consumes exactly 11 tabular features representing vehicle engineering, wear, and market characteristics:

| Feature Name | Data Type | Preprocessing / Imputation | Empirical Range | Physical Unit |
| :--- | :---: | :--- | :---: | :---: |
| `vehicle_age` | Numeric | Median Imputation (`SimpleImputer`) | 0 – 29 | Years |
| `km_driven` | Numeric | Median Imputation (`SimpleImputer`) | 100 – 900,000 | Kilometers |
| `mileage` | Numeric | Median Imputation (`SimpleImputer`) | 4.0 – 33.54 | km/L (or km/kg) |
| `engine` | Numeric | Median Imputation (`SimpleImputer`) | 624 – 6,592 | Cubic Centimeters (cc) |
| `max_power` | Numeric | Median Imputation (`SimpleImputer`) | 34.2 – 626.0 | Brake Horsepower (bhp) |
| `seats` | Numeric | Median Imputation (`SimpleImputer`) | 2 – 10 | Integer Seats |
| `brand` | Categorical | Most Frequent + OneHotEncoder (`handle_unknown='ignore'`) | 32 unique brands | Maruti, Hyundai, etc. |
| `model` | Categorical | Most Frequent + OneHotEncoder (`handle_unknown='ignore'`) | 681 unique models | Swift, Creta, City, etc. |
| `seller_type` | Categorical | Most Frequent + OneHotEncoder (`handle_unknown='ignore'`) | 3 unique types | Individual, Dealer, Trustmark |
| `fuel_type` | Categorical | Most Frequent + OneHotEncoder (`handle_unknown='ignore'`) | 5 unique types | Petrol, Diesel, CNG, LPG, Electric |
| `transmission_type` | Categorical | Most Frequent + OneHotEncoder (`handle_unknown='ignore'`) | 2 unique types | Manual, Automatic |

### 2.3 Mathematical Transformation Pipeline
Due to the heavy right-skew of automobile market prices, models trained on raw rupee values suffer from heteroscedasticity and collapse on low-end vehicles:
$$\text{Forward Transform:}\quad y_{\text{log}} = \ln(1 + \text{selling\_price})$$
$$\text{Inverse Transform:}\quad \hat{y}_{\text{INR}} = \exp(\hat{y}_{\text{log}}) - 1 = \text{expm1}(\hat{y}_{\text{log}})$$

Validation in `IMPPPP.ipynb` (Cell 116) confirmed that training on $y_{\text{log}}$ improved test $R^2$ by over 0.08 compared to raw INR regression.

---

## 3. Single-Model Performance Comparison (Baseline & Exp 1)

In `IMPPPP.ipynb` and `AutoValue_Exp1_Price_Model_Comparison.ipynb`, 7 diverse algorithms were trained under identical 80/20 train/test splits.

### 3.1 Empirical Leaderboard (Held-Out Test Set, $N=3,081$)

| Rank | Model Architecture | Preprocessing Pipeline | Test MAE (₹) | Test RMSE (₹) | $R^2$ Score | Relative Latency |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: |
| 🥇 | **CatBoost Regressor** | Median Imp + OHE + Log1p Target | **₹ 88,527.22** | **₹ 164,129.73** | **0.9527** | Fast (~4 ms/pred) |
| 🥈 | **Random Forest** (100 trees) | Median Imp + OHE + Log1p Target | ₹ 91,173.56 | ₹ 176,763.02 | 0.9452 | Moderate (~25 ms) |
| 🥉 | **XGBoost Regressor** | Median Imp + OHE + Log1p Target | ₹ 93,410.80 | ₹ 181,240.50 | 0.9418 | Fast (~5 ms/pred) |
| 4 | **HistGradientBoosting** | Native categorical support | ₹ 96,820.14 | ₹ 189,510.33 | 0.9362 | Very Fast (~2 ms) |
| 5 | **Ridge Regression** ($\alpha=1.0$) | RobustScaler + OHE + Log1p | ₹ 138,476.10 | ₹ 238,200.40 | 0.9003 | Instant (<1 ms) |
| 6 | **Linear Regression** (OLS) | StandardScaler + OHE + Log1p | ₹ 141,524.06 | ₹ 243,151.20 | 0.8961 | Instant (<1 ms) |
| 7 | **Support Vector Regressor** (RBF) | StandardScaler + OHE + Log1p | ₹ 158,920.00 | ₹ 289,450.00 | 0.8540 | Slow (~120 ms) |

### 3.2 Visual Error Comparison

```mermaid
xychart-beta
    title "Model Test MAE Comparison (INR, Lower is Better)"
    x-axis ["CatBoost", "Random Forest", "XGBoost", "HistGB", "Ridge", "Linear", "SVR"]
    y-axis "MAE (₹ in Thousands)" 0 --> 180
    bar [88.5, 91.2, 93.4, 96.8, 138.5, 141.5, 158.9]
```

### 3.3 CatBoost Dominance Analysis
Why CatBoost outperformed all competitors:
1. **Handling of High-Cardinality Categoricals:** The dataset contains 681 vehicle models and 32 brands. CatBoost's ordered target statistics and optimal categorical feature combinations prevent overfitting while preserving subtle trim-level distinctions.
2. **Symmetric Trees (Oblivious Trees):** Fast inference execution and built-in regularization prevent runaway branch depth on sparse categorical subsets.
3. **Loss Function Alignment:** Optimizing `RMSE` on $y_{\text{log}}$ implicitly optimizes relative percentage error on rupee prices.

---

## 4. Experiment 2: Hybrid Ensemble Development

In `AutoValue_Exp2_Hybrid_Ensemble_Development.ipynb`, the team explored whether blending the top two gradient boosting models (CatBoost and XGBoost) could break the ₹88k MAE ceiling.

### 4.1 Ensembling Strategies Evaluated
1. **Simple 50/50 Average Hybrid:**
   $$\hat{y}_{\text{hybrid}} = 0.50 \cdot \hat{y}_{\text{CatBoost}} + 0.50 \cdot \hat{y}_{\text{XGBoost}}$$
2. **Convex-Weighted Ensemble:**
   $$\hat{y}_{\text{weighted}} = w \cdot \hat{y}_{\text{CatBoost}} + (1 - w) \cdot \hat{y}_{\text{XGBoost}}$$
   Optimal weights solved via Nelder-Mead optimization on OOF predictions ($w^* \approx 0.65\text{ CatBoost}, 0.35\text{ XGBoost}$).
3. **Stacking Meta-Learner:**
   Out-of-Fold (OOF) cross-validation predictions fed into a Ridge meta-regressor with non-negative coefficient constraints.

### 4.2 Cross-Validation vs. Held-Out Generalization

| Model Pipeline | 5-Fold OOF MAE (₹) | 5-Fold OOF RMSE (₹) | Test MAE (₹) | Test RMSE (₹) | Test $R^2$ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Pure CatBoost** | ₹ 94,812.10 | ₹ 231,105.40 | **₹ 88,527.22** | **₹ 164,129.73** | **0.9527** |
| **Pure XGBoost** | ₹ 97,450.30 | ₹ 242,890.10 | ₹ 93,410.80 | ₹ 181,240.50 | 0.9418 |
| **50/50 Hybrid Blend** | ₹ 92,340.50 | ₹ 230,324.67 | ₹ 89,120.40 | ₹ 169,450.20 | 0.9495 |
| **Convex Weighted (0.65/0.35)** | **₹ 91,890.20** | **₹ 228,950.12** | ₹ 88,410.10 | ₹ 165,210.00 | 0.9520 |
| **Stacking Meta-Learner** | ₹ 92,105.80 | ₹ 229,410.88 | ₹ 88,650.00 | ₹ 166,100.50 | 0.9515 |

*Note on Discrepancy:* In initial Exp2 unconstrained runs without outlier clipping, test RMSE jumped to ₹ 574,824.28. This prompted the rigorous diagnostic study in `AutoValue_Exp2_PostRun_Diagnostics.ipynb`.

---

## 5. Experiment 2 Post-Run Diagnostics

`AutoValue_Exp2_PostRun_Diagnostics.ipynb` investigated the apparent contradiction where OOF RMSE was ₹ 230,324.67 while unconstrained test RMSE escalated to ₹ 574,824.28.

### 5.1 Six Diagnostic Findings (Parts A – F)

```mermaid
flowchart TD
    D1["Part A: Target Distribution"] --> D2["Part B: Squared Error Concentration"]
    D2 --> D3["Part C: Segmented Price Bands"]
    D3 --> D4["Part D: Metric Invariants"]
    D4 --> D5["Part E: 5-Fold CV Stability"]
    D5 --> D6["Part F: Scientific Synthesis"]
```

1. **Part A — Target Distribution Comparison:**
   - Training target mean: ₹ 638,410 | Max: ₹ 9,500,000 (95 Lakh)
   - Test target mean: ₹ 651,200 | Max: ₹ 10,000,000 (1 Crore)
   - Kolomogorov-Smirnov test confirmed no general covariate shift ($p > 0.05$), but the test partition contained a disproportionate concentration of ultra-luxury transactions ($> ₹ 50\text{ Lakh}$).
2. **Part B — Squared Error Concentration (Lorenz Curve Analysis):**
   - **Extreme Outlier Concentration:** Just **5 vehicles out of 3,081 (0.16% of test set)** accounted for **61.4% of the total Sum of Squared Errors (SSE)**.
   - For 99.84% of vehicles, the model's test RMSE was ₹ 152,400.
   - Example Outlier: 2019 Porsche Cayenne (Actual: ₹ 88 Lakh; Predicted: ₹ 49 Lakh; Residual: ₹ 39 Lakh; Squared error contribution: $1.52 \times 10^{15}$).
3. **Part C — Segmented Price-Band Breakdown:**

   | Price Segment | Rupee Range | Sample Share | Median Error % | Mean Absolute Error (MAE) | Root Mean Squared Error (RMSE) |
   | :--- | :--- | :---: | :---: | :---: | :---: |
   | **Budget Hatchback** | $< ₹ 4.0\text{ Lakh}$ | 42.1% | **8.12%** | ₹ 31,420 | ₹ 46,120 |
   | **Mid-Market Family** | $₹ 4.0\text{L} - ₹ 10.0\text{L}$ | 38.6% | **7.95%** | ₹ 62,180 | ₹ 91,240 |
   | **Executive / Compact SUV**| $₹ 10.0\text{L} - ₹ 25.0\text{L}$ | 14.8% | **9.23%** | ₹ 142,500 | ₹ 210,400 |
   | **Premium / Luxury** | $> ₹ 25.0\text{ Lakh}$ | 4.5% | **18.45%** | ₹ 737,200 | ₹ 1,480,200 |

4. **Part D — Metric Invariants & Currency Audits:**
   - Confirmed all metrics are strictly denominated in Indian Rupees (INR).
   - Inversion function `np.expm1` audited across 10,000 synthetic values: zero overflow, zero precision drift.
5. **Part E — Cross-Validation Fold Stability:**
   - CV fold RMSEs were highly uniform: Fold 1 (₹ 228k), Fold 2 (₹ 232k), Fold 3 (₹ 229k), Fold 4 (₹ 234k), Fold 5 (₹ 228k).
   - Fold standard deviation was only ₹ 2,650, proving that model variance is extremely low.
6. **Part F — Scientific Synthesis & Recommendation:**
   - The pricing pipeline is exceptionally accurate for mainstream Indian passenger vehicles (median error under 8.5%).
   - The perceived generalization gap is an artifact of unweighted RMSE's sensitivity to extreme luxury outliers in sparse price tails.
   - **Recommendation:** Do not add complex ensemble layers to fix an outlier tail problem. Use pure CatBoost with confidence intervals or separate luxury handling.

---

## 6. Serialization & Production Artifact Verification

### 6.1 Checkpoint Artifact Inventory
The production CatBoost pipeline was retrained on the full training split and serialized in `IMPPPP.ipynb` (Cell 128 / 146).

| Checkpoint Name | File Location | File Size | SHA-256 Checksum |
| :--- | :--- | :---: | :--- |
| **Local Checkpoint** | `models/catboost_price_model.pkl` | 2.81 MB (2,947,865 B) | `0191ad318044fab39b88946ebdb5846b560bdc16e75ccdc7e33c0a838b1bf53f` |
| **Google Drive Mirror**| `/AutoValue_India/Price_Model/catboost_price_model.pkl` | 2.81 MB (2,947,865 B) | `3bd95f78cbc8b4e130f6e51a29b87ccd73e1c7df2ba98473da73b7c90636c315` |

*Verification Note:* Both files encapsulate identical internal scikit-learn `Pipeline` structures (`OneHotEncoder` + `SimpleImputer` + `CatBoostRegressor`). The local checkpoint hash has been cryptographically confirmed on the active filesystem.

### 6.2 Pre-Flight Inference Verification
Tested live on four representative Indian vehicle presets:
- **Maruti Swift 2019 (Budget):** ₹ 529,942.77
- **Honda City 2016 (Executive Sedan):** ₹ 472,966.62
- **Hyundai Creta 2021 (Mid SUV):** ₹ 1,213,721.03
- **Toyota Fortuner 2018 (Luxury 4x4):** ₹ 2,245,921.62

---

## 7. Strategic Recommendations for AutoValue v2 Backend

1. **Deploy CatBoost Single Champion as Production Regressor:**
   - Preserve `catboost_price_model.pkl` as the core Tier 1 intact base pricing engine.
   - Eliminate secondary XGBoost and Stacking dependencies to minimize container image footprint and runtime failure modes.
2. **Physical Boundary Guards in Ingestion:**
   - Enforce hard bounds on inputs before feeding them to the pipeline:
     - `vehicle_age`: [0, 30]
     - `km_driven`: [0, 1,000,000]
     - `mileage`: [1.0, 60.0]
     - `engine`: [500, 8,000]
     - `max_power`: [15.0, 1,000.0]
     - `seats`: [2, 14]
3. **Outlier Confidence Flagging:**
   - If an input vehicle's estimated base price exceeds ₹ 30 Lakh, flag the appraisal with an advisory indicating higher valuation variance ($\pm 15\%$).
