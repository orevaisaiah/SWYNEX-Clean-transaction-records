# Retail Sales Data Cleaning and Profitability Analysis

## 1. Project overview

This project cleans a fictional retail transaction dataset and prepares
valid records for a basic profitability analysis. It checks for
duplicate records, invalid dates, missing or invalid values, and invalid
return indicators. Records that fail the defined validation rules are
separated into a quarantine file rather than silently discarded.

The project is a simulated practice exercise. It does not use real
client or customer data.

## 2. Input file

Place the supplied input file in the project folder and name it:

``` text
retail-sales-raw.csv
```

The expected columns are:

  Column         Description
  -------------- -------------------------------------------------------
  `order_id`     Transaction/order identifier
  `date`         Transaction date
  `category`     Product category
  `quantity`     Quantity sold
  `region`       Sales region
  `unit_price`   Selling price per unit
  `unit_cost`    Cost per unit
  `returned`     Return indicator (`0` = not returned, `1` = returned)

The script expects these column names. If the input uses different
names, update the column mapping or rename the columns before running
the script.

## 3. Requirements

-   Python 3.9 or later
-   pandas

Install pandas from a terminal:

``` bash
python -m pip install pandas
```

## 4. How to run

1.  Save the project script as `clean_retail_sales_raw.py`.
2.  Put `retail-sales-raw.csv` in the input folder`.
3.  Put `validation-template.csv` in the input folder.
4.  Open a terminal in the project folder.
5.  Run:

``` bash
python clean_retail_sales_raw.py
```

The script creates an `output` folder if it does not already exist and
writes the generated files there.

## 5. Data-cleaning rules and assumptions

The script applies the following rules:

1.  **Exact duplicates:** removes exact duplicate rows while keeping the
    first occurrence.
2.  **Repeated order IDs:** identifies repeated order IDs for review.
    Different rows are not automatically removed merely because they
    share an order ID.
3.  **Text cleanup:** trims leading and trailing spaces from category
    and region values.
4.  **Dates:** parses dates using day-first interpretation. Dates that
    cannot be parsed are quarantined.
5.  **Numeric fields:** checks that quantity, unit price and unit cost
    contain usable numeric values. Missing or invalid values are
    quarantined.
6.  **Order IDs:** records with a missing order ID are quarantined.
7.  **Return indicator:** accepts only `0` or `1`; other or missing
    values are quarantined.
8.  **Profitability:** for valid, non-returned transactions:
    -   Revenue = quantity × unit price
    -   Cost = quantity × unit cost
    -   Profit = revenue − cost
9.  **Returned transactions:** assumes a returned transaction
    contributes zero revenue, cost and profit in this exercise. This is
    a simplifying assumption; a real business may require a more
    detailed returns/refunds policy.

A record with more than one validation issue may have multiple reasons
recorded in its quarantine reason. Quarantined records are retained
separately for review and are not included in the clean output.

## 6. Output files

The script generates the following files in `output/`:

  -------------------------------------------------------------------------
  File                                  Purpose
  ------------------------------------- -----------------------------------
  `retail-sales-clean.csv`              Validated transaction records with
                                        profitability calculations

  `quarantined-records.csv`             Records that failed one or more
                                        validation rules, with reasons

  `duplicate-order-ids.csv`             Repeated order IDs identified for
                                        review
  `exact-duplicate-order-ids.csv`       exact repeated order IDs identified 
                                        and removed

  `quality-log.txt`                     Text summary of the cleaning
                                        process and record counts

  `validation-template-completed.csv`   Completed validation results for
                                        T01, T02 and T03
  -------------------------------------------------------------------------

## 7. Validation and test evidence

The script is designed to run three validation cases:

  -----------------------------------------------------------------------
  Test ID                 Test case               Expected result
  ----------------------- ----------------------- -----------------------
  T01                     Normal input            The full input is
                                                  processed; exact
                                                  duplicates are removed;
                                                  invalid records are
                                                  quarantined; valid
                                                  records are retained.

  T02                     Missing or empty input  Missing, empty and
                                                  header-only CSV files
                                                  are rejected with clear
                                                  error messages.

  T03                     Constraint violation    A synthetic record with
                                                  an invalid date is
                                                  quarantined.
  -----------------------------------------------------------------------

### Recorded normal-run results

The reported T01 run processed **525 original records**:

-   25 exact duplicate rows removed
-   185 valid records retained
-   315 records quarantined

These figures describe the run recorded in the supplied validation
results. They may change if the input dataset changes.

### T02 evidence

The reported test successfully rejected: - A missing input file - An
empty CSV file - A header-only CSV file with no transaction records

### T03 evidence

The constraint test uses a synthetic record with an invalid date and
checks that it is placed in the quarantined dataset.

Run the script to regenerate the validation output. A test should be
marked as passed only when its observed result meets its expected
result.

## 8. Reproducibility

To reproduce the results:

1.  Use the same `retail-sales-raw.csv` input.
2.  Use the same version of `clean_retail_sales_raw.py`.
3.  Install the required pandas dependency.
4.  Run `python clean_retail_sales_raw.py` from the project folder.
5.  Review the generated files in `output/`, especially
    `quality-log.txt`, `quarantined-records.csv` and
    `validation-template-completed.csv`.

Keep the original raw CSV unchanged so that the cleaning process can be
repeated and audited.

## 9. Limitations

-   The dataset is fictional and intended for learning and
    demonstration.
-   The profitability calculations use the supplied unit price and unit
    cost; they do not account for taxes, discounts, shipping, overhead
    or other business expenses unless those are added to the dataset and
    code.
-   The treatment of returned transactions is a simplifying assumption
    and should be confirmed with business rules before using a similar
    process on real data.
-   Repeated order IDs are flagged for review; the script does not
    assume that every repeated ID represents an exact duplicate.
-   Date parsing uses day-first interpretation. Confirm the source date
    convention before applying the script to another dataset.

## 10. Suggested project folder structure

``` text
retail-data-cleaning/
├── clean_retail_sales_raw.py
└── input/
    ├── retail-sales-raw.csv
    ├── validation-template.csv
└── output/
    ├── retail-sales-clean.csv
    ├── quarantined-records.csv
    ├── duplicate-order-ids.csv
    ├── quality-log.txt
    ├── exact-duplicates-removed.csv
    └── validation-template-completed.csv
```

------------------------------------------------------------------------

**Project purpose:** Demonstrate a repeatable data-cleaning workflow,
transparent handling of invalid records, basic profitability
calculations, and validation of normal and failure scenarios.
