"""Code-to-label mappings, transcribed from the FFIEC public LAR data dictionary
(https://ffiec.cfpb.gov/documentation/publications/loan-level-datasets/lar-data-fields,
copy saved at data/raw/hmda/ffiec_public_lar_data_fields.html)."""

ACTION_TAKEN = {
    1: "Loan originated",
    2: "Application approved but not accepted",
    3: "Application denied",
    4: "Application withdrawn by applicant",
    5: "File closed for incompleteness",
    6: "Purchased loan",
    7: "Preapproval request denied",
    8: "Preapproval request approved but not accepted",
}

DENIAL_REASON = {
    1: "Debt-to-income ratio",
    2: "Employment history",
    3: "Credit history",
    4: "Collateral",
    5: "Insufficient cash (downpayment, closing costs)",
    6: "Unverifiable information",
    7: "Credit application incomplete",
    8: "Mortgage insurance denied",
    9: "Other",
    10: "Not applicable",  # denial_reason-1 only; used when the application was not denied
    1111: "Exempt",  # partially exempt reporter; not listed for denial reasons in the dictionary but present in the 2024 file
}
# Short column-friendly names for reason flags.
DENIAL_REASON_SHORT = {
    1: "dti",
    2: "employment",
    3: "credit_history",
    4: "collateral",
    5: "insufficient_cash",
    6: "unverifiable_info",
    7: "incomplete",
    8: "mortgage_insurance_denied",
    9: "other",
}
# Grouping used in the paper (the research question contrasts property-side vs borrower-side).
REASON_GROUP = {
    "collateral": "property/insurance",
    "mortgage_insurance_denied": "property/insurance",
    "dti": "borrower credit",
    "credit_history": "borrower credit",
    "employment": "borrower credit",
    "insufficient_cash": "borrower credit",
    "unverifiable_info": "process",
    "incomplete": "process",
    "other": "other",
}

# Ordered DTI levels exactly as published (binned at the tails, exact 36-49).
DTI_LEVELS = (
    ["<20%", "20%-<30%", "30%-<36%"]
    + [str(i) for i in range(36, 50)]
    + ["50%-60%", ">60%"]
)
