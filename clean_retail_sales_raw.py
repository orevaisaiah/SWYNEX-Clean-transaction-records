import os
import tempfile
from pathlib import Path

import pandas as pd

# ==========================================
# 1. CONFIGURATION
# ==========================================
BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "input" / "retail-sales-raw.csv"
TEMPLATE_FILE = BASE_DIR / "input" / "validation-template.csv"
OUTPUT_FOLDER = BASE_DIR / "output"

DATE_FORMAT = "%Y-%m-%d"  # Change if your input uses another date format


REQUIRED_COLUMNS = [
    "order_id",
    "date",
    "category",
    "quantity",
    "region",
    "unit_price",
    "unit_cost",
    "returned",
]

# ==========================================================
# 2. LOAD DATA
# ==========================================================


def load_data(file_path):

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Input file not found: {file_path}")

    if os.path.getsize(file_path) == 0:
        raise ValueError("The input file is empty.")

    try:
        df = pd.read_csv(file_path)

    except pd.errors.EmptyDataError:
        raise ValueError("The input file contains no readable data.")

    if df.empty:
        raise ValueError("The CSV file contains no transaction records.")

    missing_columns = [
        column for column in REQUIRED_COLUMNS if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    return df


# ==========================================================
# 3. INSPECT DATA
# ==========================================================


def inspect_data(df):

    print("\n========== DATA INSPECTION ==========")

    print("\nDataset shape:")
    print(df.shape)

    print("\nDataset information:")
    df.info()

    print("\nMissing values:")
    print(df.isnull().sum())

    print("\nExact duplicate rows:")
    print(df.duplicated().sum())

    print("\nRepeated order IDs:")
    print(df["order_id"].duplicated(keep=False).sum())

    print("\n=====================================")


# ==========================================================
# 4. REMOVE EXACT DUPLICATES
# ==========================================================


def remove_duplicates(df):

    original_count = len(df)

    cleaned_df = df.drop_duplicates(keep="first").copy()

    duplicates_removed = original_count - len(cleaned_df)

    return cleaned_df, duplicates_removed


# ==========================================================
# 5. CLEAN AND VALIDATE DATA
# ==========================================================


def clean_data(df):

    df = df.copy()

    # Clean text columns
    for column in ["category", "region"]:
        df[column] = df[column].astype("string").str.strip()

    # Convert dates
    df["date"] = pd.to_datetime(df["date"], errors="coerce", dayfirst=True)

    # Convert numeric columns
    numeric_columns = ["quantity", "unit_price", "unit_cost", "returned"]

    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    # Identify repeated order IDs
    duplicate_order_ids = df[df["order_id"].duplicated(keep=False)].copy()

    # Identify invalid records
    conditions = {
        "Missing order ID": (
            df["order_id"].isna()
            | df["order_id"].astype("string").str.strip().eq("").fillna(True)
        ),
        "Invalid date": df["date"].isna(),
        "Missing or invalid quantity": (df["quantity"].isna()),
        "Missing or invalid unit price": (df["unit_price"].isna()),
        "Missing or invalid unit cost": (df["unit_cost"].isna()),
        "Missing or invalid returned value": (~df["returned"].isin([0, 1])),
    }

    # Combine invalid conditions
    invalid_mask = pd.Series(False, index=df.index)

    for condition in conditions.values():
        invalid_mask = invalid_mask | condition.fillna(False)

    # Separate valid and quarantined records
    quarantined = df[invalid_mask].copy()

    valid = df[~invalid_mask].copy()

    # Add quarantine reasons
    quarantine_reasons = []

    for index in quarantined.index:
        reasons = []

        for reason, condition in conditions.items():
            if bool(condition.loc[index]):
                reasons.append(reason)

        quarantine_reasons.append("; ".join(reasons))

    quarantined["quarantine_reason"] = quarantine_reasons

    # IMPORTANT: Return THREE values
    return (valid, quarantined, duplicate_order_ids)


# ==========================================================
# 6. CALCULATE PROFITABILITY
# ==========================================================


def calculate_profitability(df):

    df = df.copy()

    df["revenue"] = df["quantity"] * df["unit_price"]

    df["total_cost"] = df["quantity"] * df["unit_cost"]

    df["profit"] = df["revenue"] - df["total_cost"]

    # Returned transactions have zero financial values
    returned_mask = df["returned"].eq(1)

    df.loc[returned_mask, ["revenue", "total_cost", "profit"]] = 0

    return df


# ==========================================================
# 7. GENERATE QUALITY LOG AS TXT
# ==========================================================


def generate_quality_log(original_df, cleaned_df, quarantined_df, duplicates_removed):

    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    quality_path = os.path.join(OUTPUT_FOLDER, "quality-log.txt")

    if not quarantined_df.empty:
        reason_counts = (
            quarantined_df["quarantine_reason"].str.split("; ").explode().value_counts()
        )

    else:
        reason_counts = pd.Series(dtype=int)

    log_content = f"""
RETAIL PROFITABILITY PROJECT
DATA QUALITY LOG
==================================================

1. DATASET SUMMARY

Original records: {len(original_df)}

Exact duplicate rows removed: {duplicates_removed}

Records after duplicate removal:
{len(original_df) - duplicates_removed}

Valid records retained: {len(cleaned_df)}

Records quarantined: {len(quarantined_df)}


2. DATA QUALITY ISSUES

Exact duplicate rows:
Action: Removed exact duplicates, keeping first occurrence.
Result: {duplicates_removed} duplicate rows removed.

Repeated order IDs:
Action: Flagged for inspection.
Result: Records retained for review.

Invalid dates:
Action: Quarantined invalid dates.
Result: {reason_counts.get("Invalid date", 0)} affected records.

Missing or invalid unit prices:
Action: Quarantined affected records.
Result: {reason_counts.get("Missing or invalid unit price", 0)} affected records.

Missing or invalid unit costs:
Action: Quarantined affected records.
Result: {reason_counts.get("Missing or invalid unit cost", 0)} affected records.

Missing or invalid quantities:
Action: Quarantined affected records.
Result: {reason_counts.get("Missing or invalid quantity", 0)} affected records.

Missing or invalid order IDs:
Action: Quarantined affected records.
Result: {reason_counts.get("Missing order ID", 0)} affected records.

Missing or invalid returned values:
Action: Quarantined affected records.
Result: {reason_counts.get("Missing or invalid returned value", 0)} affected records.


3. PROFITABILITY CALCULATIONS

Revenue = Quantity x Unit Price

Total Cost = Quantity x Unit Cost

Profit = Revenue - Total Cost

Returned transactions were assigned zero revenue,
total cost and profit based on the project assumption.


4. CLEANING ACTIONS

- Removed exact duplicate records.
- Standardized category and region spacing.
- Converted dates to datetime format.
- Converted numeric columns to numeric data types.
- Quarantined invalid records.
- Flagged repeated order IDs.
- Calculated revenue, total cost and profit.


5. OUTPUT FILES

retail-sales-clean.csv
quarantined-records.csv
duplicate-order-ids.csv
quality-log.txt
validation-template-completed.csv


6. CONCLUSION

The transaction dataset was inspected and cleaned.

Valid records were retained for profitability analysis.
Invalid records were separated for further inspection.

==================================================
END OF QUALITY LOG
==================================================
"""

    with open(quality_path, "w", encoding="utf-8") as file:
        file.write(log_content)

    print("\nQuality log saved:", quality_path)

    return quality_path


# ==========================================================
# 8. SAVE OUTPUT FILES
# ==========================================================


def save_outputs(
    original_df, cleaned_df, quarantined_df, duplicate_order_ids, duplicates_removed
):

    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    cleaned_df.to_csv(
        os.path.join(OUTPUT_FOLDER, "retail-sales-clean.csv"), index=False
    )

    quarantined_df.to_csv(
        os.path.join(OUTPUT_FOLDER, "quarantined-records.csv"), index=False
    )

    duplicate_order_ids.to_csv(
        os.path.join(OUTPUT_FOLDER, "duplicate-order-ids.csv"), index=False
    )

    generate_quality_log(original_df, cleaned_df, quarantined_df, duplicates_removed)

    print("\nAll output files saved successfully.")


# ==========================================================
# 9. T01: NORMAL INPUT TEST
# ==========================================================


def test_normal_input():

    print("\nRunning T01: Normal Input Test")

    try:
        original_df = load_data(INPUT_FILE)

        inspect_data(original_df)

        df, duplicates_removed = remove_duplicates(original_df)

        valid, quarantined, duplicate_ids = clean_data(df)

        valid = calculate_profitability(valid)

        if valid.empty:
            raise ValueError("No valid transaction records were retained.")

        save_outputs(original_df, valid, quarantined, duplicate_ids, duplicates_removed)

        observed = (
            f"Successfully processed {len(original_df)} "
            f"original records. Removed {duplicates_removed} "
            f"exact duplicates, retained {len(valid)} valid "
            f"records and quarantined {len(quarantined)} records."
        )

        print("T01 passed.")

        return {
            "test_id": "T01",
            "expected": (
                "Full file processes successfully; duplicates "
                "removed, invalid records quarantined and "
                "valid records retained."
            ),
            "observed": observed,
            "pass_fail": "PASS",
            "evidence": (
                "See output/retail-sales-clean.csv, "
                "output/quarantined-records.csv and "
                "output/quality-log.txt."
            ),
        }

    except Exception as error:  # noqa: BLE001
        print("T01 Error:", error)

        return {
            "test_id": "T01",
            "expected": (
                "Full file processes successfully; duplicates "
                "removed, invalid records quarantined and "
                "valid records retained."
            ),
            "observed": str(error),
            "pass_fail": "FAIL",
            "evidence": "See terminal error message.",
        }


# ==========================================================
# 10. T02: MISSING OR EMPTY INPUT TEST
# ==========================================================


def test_missing_or_empty_input():

    print("\nRunning T02: Missing or Empty Input Test")

    results = []

    with tempfile.TemporaryDirectory() as temp_folder:
        missing_file = os.path.join(temp_folder, "missing.csv")

        empty_file = os.path.join(temp_folder, "empty.csv")

        header_only_file = os.path.join(temp_folder, "header-only.csv")

        # Create empty file
        open(empty_file, "w").close()

        # Create file with headers but no data
        pd.DataFrame(columns=REQUIRED_COLUMNS).to_csv(header_only_file, index=False)

        cases = [
            ("Missing file", missing_file),
            ("Empty file", empty_file),
            ("Header-only file", header_only_file),
        ]

        for case_name, file_path in cases:
            try:
                load_data(file_path)

                results.append(f"{case_name}: Unexpectedly accepted.")

            except (FileNotFoundError, ValueError) as error:
                results.append(f"{case_name}: Correctly rejected ({error}).")

    passed = len(results) == 3 and all(
        "Correctly rejected" in result for result in results
    )

    observed = " ".join(results)

    print("T02 passed." if passed else "T02 failed.")

    return {
        "test_id": "T02",
        "expected": (
            "Missing or empty input should fail cleanly with a clear error message."
        ),
        "observed": observed,
        "pass_fail": "PASS" if passed else "FAIL",
        "evidence": ("Temporary missing, empty and header-only CSV files were tested."),
    }


# ==========================================================
# 11. T03: CONSTRAINT VIOLATION TEST
# ==========================================================


def test_constraint_violation():

    print("\nRunning T03: Constraint Violation Test")

    synthetic_data = pd.DataFrame(
        {
            "order_id": ["TEST001"],
            "date": ["not-a-valid-date"],
            "category": ["Electronics"],
            "quantity": [2],
            "region": ["Lagos"],
            "unit_price": [500],
            "unit_cost": [300],
            "returned": [0],
        }
    )

    try:
        # Receive all THREE values returned by clean_data()
        valid, quarantined, duplicate_ids = clean_data(synthetic_data)

        passed = (
            len(quarantined) == 1
            and len(valid) == 0
            and "Invalid date" in quarantined.iloc[0]["quarantine_reason"]
        )

        if passed:
            observed = (
                "Invalid date was detected and the record was successfully quarantined."
            )
            evidence = (
                "Synthetic record TEST001 was tested and "
                "found in the quarantined records."
            )
        else:
            observed = (
                f"Expected 1 quarantined record and 0 valid records. "
                f"Found {len(quarantined)} quarantined and "
                f"{len(valid)} valid records."
            )
            evidence = "The synthetic invalid-date record was tested."

        print("T03:", "PASS" if passed else "FAIL")

        return {
            "test_id": "T03",
            "expected": "A record containing an invalid date should be quarantined.",
            "observed": observed,
            "pass_fail": "PASS" if passed else "FAIL",
            "evidence": evidence,
        }

    except Exception as error:  # noqa: BLE001
        print("T03 Error:", error)

        return {
            "test_id": "T03",
            "expected": "A record containing an invalid date should be quarantined.",
            "observed": str(error),
            "pass_fail": "FAIL",
            "evidence": "See terminal error message.",
        }


# ==========================================================
# 12. SAVE COMPLETED VALIDATION TEMPLATE
# ==========================================================


def save_validation_template(results):

    if not os.path.exists(TEMPLATE_FILE):
        raise FileNotFoundError(f"Validation template not found: {TEMPLATE_FILE}")

    template = pd.read_csv(TEMPLATE_FILE, dtype=str, keep_default_na=False)

    required_columns = [
        "test_id",
        "test_case",
        "expected",
        "observed",
        "pass_fail",
        "evidence",
    ]

    if list(template.columns) != required_columns:
        raise ValueError(
            "Validation template columns do not match the required format."
        )

    result_lookup = {result["test_id"]: result for result in results}

    for index, row in template.iterrows():
        test_id = row["test_id"].strip()

        if test_id not in result_lookup:
            raise ValueError(f"Missing validation result for {test_id}")

        result = result_lookup[test_id]

        template.at[index, "expected"] = result["expected"]

        template.at[index, "observed"] = result["observed"]

        template.at[index, "pass_fail"] = result["pass_fail"]

        template.at[index, "evidence"] = result["evidence"]

    os.makedirs(OUTPUT_FOLDER, exist_ok=True)

    output_path = os.path.join(OUTPUT_FOLDER, "validation-template-completed.csv")

    template.to_csv(output_path, index=False)

    print("\nValidation template saved:", output_path)

    return output_path


# ==========================================================
# 13. MAIN PROGRAM
# ==========================================================


def main():

    print("\n==============================================")
    print(" RETAIL PROFITABILITY DATA CLEANING PROJECT")
    print("==============================================")

    validation_results = []

    # T02: Missing or empty input
    validation_results.append(test_missing_or_empty_input())

    # T03: Constraint violation
    validation_results.append(test_constraint_violation())

    # T01: Normal input
    validation_results.append(test_normal_input())

    # Save completed validation template
    try:
        save_validation_template(validation_results)

    except Exception as error:  # noqa: BLE001
        print("\nValidation template error:", error)

    # Display validation summary
    print("\n==============================================")
    print("             VALIDATION SUMMARY")
    print("==============================================")

    for result in validation_results:
        print(f"{result['test_id']} - {result['pass_fail']}")

        print(f"Observed: {result['observed']}")

        print("----------------------------------------------")

    passed_tests = sum(result["pass_fail"] == "PASS" for result in validation_results)

    print(f"\nTests passed: {passed_tests}/3")

    print("\nPROJECT EXECUTION COMPLETED.")

    print("==============================================")


# ==========================================================
# 14. RUN PROGRAM
# ==========================================================

if __name__ == "__main__":
    main()
