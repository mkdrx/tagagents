# Evaluation results

Model: gemini-3.5-flash-lite. Datasets: tune_301, tune_302.

## Quality

| System | Runs | Precision | Recall | Exact recall | Judgment precision | Judgment recall | Traps hit |
|---|---|---|---|---|---|---|---|
| code_only | 2 | 100.0% | 54.5% | 100.0% | n/a | 0.0% | 0/24 |
| single_llm | 2 | 85.4% | 79.5% | 83.3% | 93.8% | 75.0% | 1/24 |
| code_plus_llm | 2 | 100.0% | 84.1% | 100.0% | 100.0% | 65.0% | 0/24 |
| workflow | 2 | 100.0% | 95.5% | 100.0% | 100.0% | 90.0% | 0/24 |

## Judgment issues, runs without API failures only

| System | Complete runs | Found | Missed | False alarms | Precision | Recall |
|---|---|---|---|---|---|---|
| single_llm | 2 | 15 | 5 | 1 | 93.8% | 75.0% |
| code_plus_llm | 2 | 13 | 7 | 0 | 100.0% | 65.0% |
| workflow | 1 | 10 | 0 | 0 | 100.0% | 100.0% |
| workflow, judge ignored | 1 | 10 | 0 | 1 | 90.9% | 100.0% |

## Cost and time (runs without API failures)

| System | Calls | Input tokens | Output tokens | Cost per audit | Median time | Slowest | Failed runs |
|---|---|---|---|---|---|---|---|
| code_only | 0.0 | 0 | 0 | $0.0000 | 0.0 s | 0.0 s | 0 |
| single_llm | 1.0 | 18,293 | 2,429 | $0.0116 | 7.2 s | 8.5 s | 0 |
| code_plus_llm | 1.0 | 10,732 | 831 | $0.0053 | 2.7 s | 2.7 s | 0 |
| workflow | 11.0 | 18,714 | 2,844 | $0.0127 | 18.2 s | 18.2 s | 1 |

## What the judge did

- False alarms correctly rejected: 1
- Real issues wrongly rejected: 0
- Re-check rounds: 0
- Judge calls: 2 in 2 audits

## Errors by system

### code_only

Missed: 20 in 2 runs

- tune_301: likely_duplicate login / signin_complete (x1)
- tune_301: likely_duplicate new_account / sign_up (x1)
- tune_301: suspicious_value add_to_cart.price (x1)
- tune_301: suspicious_value begin_checkout.item_count (x1)
- tune_301: suspicious_value generate_lead.form_name (x1)
- tune_301: suspicious_value purchase.value (x1)
- tune_301: suspicious_value refund.value (x1)
- tune_301: unclear_naming consent_update.data_s (x1)
- tune_301: unclear_naming event_7 (x1)
- tune_301: unclear_naming newsletter_signup.p1 (x1)
- tune_302: likely_duplicate login / signin_complete (x1)
- tune_302: likely_duplicate run_search / search (x1)
- tune_302: suspicious_value generate_lead.form_name (x1)
- tune_302: suspicious_value purchase.value (x1)
- tune_302: suspicious_value search.search_term (x1)
- tune_302: suspicious_value view_item.price (x1)
- tune_302: suspicious_value view_item_list.list_name (x1)
- tune_302: unclear_naming consent_update.data_s (x1)
- tune_302: unclear_naming event_7 (x1)
- tune_302: unclear_naming newsletter_signup.p1 (x1)

False alarms: 0 in 2 runs


### single_llm

Missed: 9 in 2 runs

- tune_301: invalid_value refund.currency (x1)
- tune_301: missing_parameter search_clear.results_count (x1)
- tune_301: suspicious_value add_to_cart.price (x1)
- tune_301: suspicious_value refund.value (x1)
- tune_301: unclear_naming consent_update.data_s (x1)
- tune_302: missing_parameter add_to_cart.item_id (x1)
- tune_302: missing_parameter refund_rejected.currency (x1)
- tune_302: suspicious_value view_item.price (x1)
- tune_302: suspicious_value view_item_list.list_name (x1)

False alarms: 6 in 2 runs

- tune_301: consent_violation new_account.gclid (x1)
- tune_301: missing_parameter purchase.coupon (x1)
- tune_301: missing_parameter purchase.shipping_tier (x1)
- tune_302: consent_violation email_verified.gclid (x1)
- tune_302: consent_violation sign_up.gclid (x1)
- tune_302: suspicious_value begin_checkout.item_count (x1)

### code_plus_llm

Missed: 7 in 2 runs

- tune_301: likely_duplicate login / signin_complete (x1)
- tune_301: likely_duplicate new_account / sign_up (x1)
- tune_301: suspicious_value add_to_cart.price (x1)
- tune_301: suspicious_value begin_checkout.item_count (x1)
- tune_301: suspicious_value refund.value (x1)
- tune_302: suspicious_value purchase.value (x1)
- tune_302: suspicious_value view_item.price (x1)

False alarms: 0 in 2 runs


### workflow

Missed: 2 in 2 runs

- tune_301: suspicious_value purchase.value (x1)
- tune_301: suspicious_value refund.value (x1)

False alarms: 0 in 2 runs
