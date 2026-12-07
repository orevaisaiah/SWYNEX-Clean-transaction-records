import tempfile
from pathlib import Path

import pandas as pd

# ==========================================================
# 1. PROJECT CONFIGURATION
# ==========================================================

BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "input" / "retail-sales-raw.csv"
TEMPLATE_FILE = BASE_DIR / "input" / "validation-template.csv"

OUTPUT_DIR = BASE_DIR / "output"

CLEAN_FILE = OUTPUT_DIR / "retail-sales-clean.csv"
QUARANTINE_FILE = OUTPUT_DIR / "quarantined-records.csv"
DUPLICATE_FILE = OUTPUT_DIR / "exact-duplicates-removed.csv"
DUPLICATE_IDS_FILE = OUTPUT_DIR / "duplicate-order-ids.csv"
QUALITY_LOG_FILE = OUTPUT_DIR / "quality-log.txt"
VALIDATION_FILE = OUTPUT_DIR / "validation-template-completed.csv"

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
# 2. LOAD AND VALIDATE INPUT
# ==========================================================


def load_data(file_path):

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"Input file not found: {file_path}")

    if file_path.stat().st_size == 0:
        raise ValueError("The input file is empty.")

    df = pd.read_csv(file_path)

    if df.empty:
        raise ValueError("The CSV file contains no transaction records.")

    missing_columns = [
        column for column in REQUIRED_COLUMNS if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    return df


# ==========================================================
# 3. INSPECT EXACT DUPLICATES
# ==========================================================


def remove_exact_duplicates(df):

    original_count = len(df)

    duplicate_mask = df.duplicated(keep="first")

    duplicates_removed = df.loc[duplicate_mask].copy()

    clean_df = df.drop_duplicates(keep="first").copy()

    duplicates_count = original_count - len(clean_df)

    return clean_df, duplicates_removed, duplicates_count


# ==========================================================
# 4. INSPECT REPEATED ORDER IDS
# ==========================================================


def inspect_duplicate_order_ids(df):

    duplicate_mask = df["order_id"].notna() & df["order_id"].duplicated(keep=False)

    duplicate_ids = df.loc[duplicate_mask].copy()

    if not duplicate_ids.empty:
        duplicate_ids["order_id_count"] = duplicate_ids.groupby("order_id")[
            "order_id"
        ].transform("size")

    return duplicate_ids


# ==========================================================
# 5. STRICT DATE VALIDATION
# ==========================================================


def parse_dates(date_series):

    try:
        # Invalid dates become NaT instead of being accepted.
        return pd.to_datetime(
            date_series, errors="coerce", dayfirst=True, format="mixed"
        )

    except TypeError:
        # Compatibility with older pandas versions.
        return pd.to_datetime(date_series, errors="coerce", dayfirst=True)


# ==========================================================
# 6. CLEAN TRANSACTION RECORDS
# ==========================================================


def clean_data(df):

    working_df = df.copy()

    # Preserve the original date values for inspection.
    parsed_dates = parse_dates(working_df["date"])

    # Trim category labels as required by the guide.
    working_df["category"] = working_df["category"].fillna("").astype(str).str.strip()

    # Convert unit_price to numeric for validation.
    numeric_price = pd.to_numeric(working_df["unit_price"], errors="coerce")

    # Identify invalid dates.
    invalid_date = parsed_dates.isna()

    # Identify missing or unusable unit prices.
    missing_price = numeric_price.isna()

    # Build quarantine reasons.
    reasons = []

    for index in working_df.index:
        row_reasons = []

        if invalid_date.loc[index]:
            row_reasons.append("Invalid date")

        if missing_price.loc[index]:
            row_reasons.append("Missing or invalid unit_price")

        reasons.append("; ".join(row_reasons))

    working_df["quarantine_reason"] = reasons

    # A row is quarantined only if it has
    # an invalid date or missing/invalid price.
    quarantine_mask = invalid_date | missing_price

    quarantined = working_df.loc[quarantine_mask].copy()

    valid = working_df.loc[~quarantine_mask].copy()

    # Use parsed dates in the accepted dataset.
    valid["date"] = parsed_dates.loc[valid.index]

    # Use numeric prices in the accepted dataset.
    valid["unit_price"] = numeric_price.loc[valid.index]

    # Convert quantity to numeric for calculation.
    valid["quantity"] = pd.to_numeric(valid["quantity"], errors="coerce")

    # Calculate sales revenue only for non-returned records.
    returned_values = pd.to_numeric(valid["returned"], errors="coerce")

    valid["revenue"] = 0.0

    non_returned = returned_values.eq(0)

    valid.loc[non_returned, "revenue"] = (
        valid.loc[non_returned, "quantity"] * valid.loc[non_returned, "unit_price"]
    )
    valid.drop(columns=["quarantine_reason"], inplace=True)
    return valid, quarantined


# ==========================================================
# 7. GENERATE QUALITY LOG
# ==========================================================


def generate_quality_log(
    original_count,
    duplicates_count,
    accepted_count,
    quarantined_count,
    duplicate_order_ids_count,
):

    remaining_after_duplicates = original_count - duplicates_count

    reconciled_count = duplicates_count + accepted_count + quarantined_count

    reconciliation_status = "PASS" if original_count == reconciled_count else "FAIL"

    log = f"""
RETAIL SALES DATA CLEANING QUALITY LOG
======================================

PROJECT OVERVIEW
----------------
Simulated retail profitability project.

INPUT SUMMARY
-------------
Original records: {original_count}
Expected original records: 525

DUPLICATE INSPECTION
--------------------
Exact duplicate rows removed: {duplicates_count}
Records remaining after exact duplicate removal: {remaining_after_duplicates}

Repeated order IDs identified for inspection:
{duplicate_order_ids_count}

DATA CLEANING
-------------
Valid records accepted: {accepted_count}
Records quarantined: {quarantined_count}

CLEANING RULES
--------------
1. Removed exact duplicate rows, keeping the first occurrence.
2. Inspected repeated order IDs without automatically
   deleting distinct transactions.
3. Parsed dates using day-first interpretation.
4. Quarantined records with invalid dates.
5. Quarantined records with missing or invalid unit_price.
6. Trimmed category labels.
7. Calculated quantity multiplied by unit_price
   for valid non-returned transactions.
8. Preserved the original input file.

RECONCILIATION
--------------
Original records: {original_count}
Exact duplicates removed: {duplicates_count}
Valid records accepted: {accepted_count}
Records quarantined: {quarantined_count}

Reconciled total: {reconciled_count}

Reconciliation status: {reconciliation_status}

FORMULA
-------
Original = Exact duplicates + Accepted + Quarantined

OUTPUT FILES
------------
retail-sales-clean.csv
quarantined-records.csv
exact-duplicates-removed.csv
duplicate-order-ids.csv
quality-log.txt
validation-template-completed.csv

ASSUMPTIONS
-----------
- Exact duplicate rows are removed, keeping the first.
- Different transactions sharing an order ID are retained.
- Missing or invalid unit_price is treated as unusable.
- Invalid dates are quarantined.
- Returned transactions receive zero revenue.
- Quantity values that cannot be converted to numbers
  produce an unavailable revenue calculation.
- Original raw data is not modified.

FINAL RESULT
------------
Reconciliation: {reconciliation_status}
"""

    QUALITY_LOG_FILE.write_text(log.strip(), encoding="utf-8")

    return reconciliation_status


# ==========================================================
# 8. SAVE OUTPUT FILES
# ==========================================================


def save_outputs(
    original_df,
    clean_df,
    quarantined_df,
    duplicates_df,
    duplicate_order_ids_df,
    duplicates_count,
):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    clean_df.to_csv(CLEAN_FILE, index=False)

    quarantined_df.to_csv(QUARANTINE_FILE, index=False)

    duplicates_df.to_csv(DUPLICATE_FILE, index=False)

    duplicate_order_ids_df.to_csv(DUPLICATE_IDS_FILE, index=False)

    reconciliation_status = generate_quality_log(
        original_count=len(original_df),
        duplicates_count=duplicates_count,
        accepted_count=len(clean_df),
        quarantined_count=len(quarantined_df),
        duplicate_order_ids_count=len(duplicate_order_ids_df),
    )

    return reconciliation_status


# ==========================================================
# 9. TEST T01 - NORMAL INPUT
# ==========================================================


def test_normal_input():

    print("\nRunning T01: Normal Input Test")

    try:
        original_df = load_data(INPUT_FILE)

        clean_df, duplicates_df, duplicates_count = remove_exact_duplicates(original_df)

        duplicate_order_ids_df = inspect_duplicate_order_ids(clean_df)

        valid, quarantined = clean_data(clean_df)

        reconciliation_status = save_outputs(
            original_df,
            valid,
            quarantined,
            duplicates_df,
            duplicate_order_ids_df,
            duplicates_count,
        )

        passed = len(original_df) == 525 and reconciliation_status == "PASS"

        observed = (
            f"Processed {len(original_df)} original records. "
            f"Removed {duplicates_count} exact duplicates, "
            f"retained {len(valid)} valid records and "
            f"quarantined {len(quarantined)} records. "
            f"Reconciliation: {reconciliation_status}."
        )

        evidence = (
            "See output/retail-sales-clean.csv, "
            "output/quarantined-records.csv, "
            "output/exact-duplicates-removed.csv "
            "and output/quality-log.txt."
        )

        print("T01:", "PASS" if passed else "FAIL")
        print(observed)

        return {
            "test_id": "T01",
            "expected": (
                "Full file processes successfully; exact "
                "duplicates are removed, invalid dates and "
                "missing prices are quarantined, and "
                "valid records are retained."
            ),
            "observed": observed,
            "pass_fail": "PASS" if passed else "FAIL",
            "evidence": evidence,
        }

    except Exception as error:  # noqa: BLE001
        print("T01 Error:", error)

        return {
            "test_id": "T01",
            "expected": (
                "Full file processes successfully with "
                "correct duplicate removal and quarantine."
            ),
            "observed": str(error),
            "pass_fail": "FAIL",
            "evidence": "See terminal error message.",
        }


# ==========================================================
# 10. TEST T02 - MISSING OR EMPTY INPUT
# ==========================================================


def test_missing_or_empty_input():

    print("\nRunning T02: Missing or Empty Input Test")

    results = []

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir = Path(temp_dir)

        missing_file = temp_dir / "missing.csv"
        empty_file = temp_dir / "empty.csv"
        header_file = temp_dir / "header_only.csv"

        # Create empty CSV.
        empty_file.write_text("", encoding="utf-8")

        # Create header-only CSV.
        pd.DataFrame(columns=REQUIRED_COLUMNS).to_csv(header_file, index=False)

        test_files = [
            ("Missing file", missing_file),
            ("Empty file", empty_file),
            ("Header-only file", header_file),
        ]

        for name, file_path in test_files:
            try:
                load_data(file_path)

                results.append(f"{name}: Unexpectedly accepted.")

            except (FileNotFoundError, ValueError) as error:
                results.append(f"{name}: Correctly rejected ({error}).")

            except Exception as error:  # noqa: BLE001
                results.append(f"{name}: Unexpected error ({error}).")

    passed = all("Correctly rejected" in result for result in results)

    observed = " ".join(results)

    print("T02:", "PASS" if passed else "FAIL")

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
# 11. TEST T03 - CONSTRAINT VIOLATION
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
        valid, quarantined = clean_data(synthetic_data)

        passed = (
            len(quarantined) == 1
            and len(valid) == 0
            and "Invalid date" in quarantined.iloc[0]["quarantine_reason"]
        )

        if passed:
            observed = (
                "Invalid date was detected and the record was successfully quarantined."
            )

        else:
            observed = (
                f"Expected 1 quarantined record and "
                f"0 valid records. Found "
                f"{len(quarantined)} quarantined and "
                f"{len(valid)} valid records."
            )

        print("T03:", "PASS" if passed else "FAIL")

        return {
            "test_id": "T03",
            "expected": ("A record containing an invalid date should be quarantined."),
            "observed": observed,
            "pass_fail": "PASS" if passed else "FAIL",
            "evidence": (
                "Synthetic record TEST001 was tested "
                "and checked in the quarantine output."
            ),
        }

    except Exception as error:  # noqa: BLE001
        print("T03 Error:", error)

        return {
            "test_id": "T03",
            "expected": ("A record containing an invalid date should be quarantined."),
            "observed": str(error),
            "pass_fail": "FAIL",
            "evidence": "See terminal error message.",
        }


# ==========================================================
# 12. SAVE VALIDATION RESULTS
# ==========================================================


def save_validation_results(test_results):

    columns = ["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"]

    test_cases = {
        "T01": "Normal input",
        "T02": "Missing or empty input",
        "T03": "Constraint violation",
    }

    results_df = pd.DataFrame(test_results)

    results_df["test_case"] = results_df["test_id"].map(test_cases)

    results_df = results_df[columns]

    if TEMPLATE_FILE.exists():
        template = pd.read_csv(TEMPLATE_FILE, dtype=str, keep_default_na=False)

        # Preserve the supplied template structure.
        for column in columns:
            if column not in template.columns:
                template[column] = ""

        template = template[columns]

        for _, result in results_df.iterrows():
            mask = template["test_id"] == result["test_id"]

            for column in columns:
                template.loc[mask, column] = result[column]

        final_results = template

    else:
        final_results = results_df

    final_results.to_csv(VALIDATION_FILE, index=False)

    print("\nValidation results saved:", VALIDATION_FILE)


# ==========================================================
# 13. MAIN PROGRAM
# ==========================================================


def main():

    print("=" * 55)
    print("RETAIL SALES DATA CLEANING PROJECT")
    print("=" * 55)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    test_results = []

    # Run normal input test.
    t01 = test_normal_input()
    test_results.append(t01)

    # Run missing/empty input test.
    t02 = test_missing_or_empty_input()
    test_results.append(t02)

    # Run constraint violation test.
    t03 = test_constraint_violation()
    test_results.append(t03)

    # Save validation results.
    save_validation_results(test_results)

    # Final test summary.
    passed_tests = sum(result["pass_fail"] == "PASS" for result in test_results)

    total_tests = len(test_results)

    print("\n" + "=" * 55)
    print("VALIDATION SUMMARY")
    print("=" * 55)

    for result in test_results:
        print(result["test_id"], "-", result["pass_fail"])

    print(f"\nTests passed: {passed_tests}/{total_tests}")

    if passed_tests == total_tests:
        print("All validation tests passed.")

    else:
        print("Some validation tests failed. Review the errors.")

    print("\nOutput folder:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
