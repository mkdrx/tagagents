# Evaluation results

Model: gemini-3.5-flash-lite. Datasets: final_201, final_202, final_203, final_204, final_205.

`workflow_with_judge` is the earlier workflow, with a judge that could reject findings. `workflow_replayed` applies the current code to the worker answers recorded in those same runs: no judge, and suspicious values that repeat an exact finding are dropped. Its cost and time leave out the judge calls.

## Quality

| System | Runs | Precision | Recall | Exact recall | Judgment precision | Judgment recall | Traps hit |
|---|---|---|---|---|---|---|---|
| code_only | 5 | 100.0% | 60.0% | 100.0% | n/a | 0.0% | 0/27 |
| single_llm | 15 | 89.0% | 59.3% | 61.7% | 97.1% | 55.8% | 2/81 |
| code_plus_llm | 15 | 99.2% | 85.7% | 100.0% | 97.5% | 64.2% | 2/81 |
| workflow | 5 | 100.0% | 99.0% | 100.0% | 100.0% | 97.5% | 0/27 |
| workflow_with_judge | 15 | 99.0% | 100.0% | 100.0% | 97.6% | 100.0% | 0/81 |
| workflow_replayed | 15 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 0/81 |

## Judgment issues, runs without API failures only

| System | Complete runs | Found | Missed | False alarms | Precision | Recall |
|---|---|---|---|---|---|---|
| single_llm | 14 | 67 | 45 | 2 | 97.1% | 59.8% |
| code_plus_llm | 15 | 77 | 43 | 2 | 97.5% | 64.2% |
| workflow | 5 | 39 | 1 | 0 | 100.0% | 97.5% |
| workflow_with_judge | 15 | 120 | 0 | 3 | 97.6% | 100.0% |
| workflow_replayed | 15 | 120 | 0 | 0 | 100.0% | 100.0% |

## Cost and time (runs without API failures)

| System | Calls | Input tokens | Output tokens | Cost per audit | Median time | Slowest | Failed runs |
|---|---|---|---|---|---|---|---|
| code_only | 0.0 | 0 | 0 | $0.0000 | 0.0 s | 0.0 s | 0 |
| single_llm | 1.0 | 15,838 | 1,672 | $0.0089 | 8.2 s | 20.8 s | 1 |
| code_plus_llm | 1.0 | 9,308 | 611 | $0.0043 | 4.1 s | 15.6 s | 0 |
| workflow | 8.0 | 13,953 | 1,953 | $0.0091 | 12.5 s | 13.4 s | 0 |
| workflow_with_judge | 8.7 | 15,359 | 2,057 | $0.0098 | 24.4 s | 33.2 s | 0 |
| workflow_replayed | 7.7 | 13,582 | 1,659 | $0.0082 | 22.5 s | 27.0 s | 0 |

## Errors by system

### code_only

Missed: 40 in 5 runs

- final_201: likely_duplicate order_completed / purchase (x1)
- final_201: likely_duplicate registration_complete / sign_up (x1)
- final_201: suspicious_value add_to_cart.item_name (x1)
- final_201: suspicious_value refund.transaction_id (x1)
- final_201: suspicious_value view_item.price (x1)
- final_201: unclear_naming click_2 (x1)
- final_201: unclear_naming newsletter_signup.field_3 (x1)
- final_201: unclear_naming step_x (x1)
- final_202: likely_duplicate login / user_signed_in (x1)
- final_202: likely_duplicate order_refunded / refund (x1)
- final_202: suspicious_value purchase.transaction_id (x1)
- final_202: suspicious_value search.results_count (x1)
- final_202: suspicious_value view_item.item_name (x1)
- final_202: unclear_naming action_b (x1)
- final_202: unclear_naming generate_lead.misc (x1)
- final_202: unclear_naming newsletter_signup.field_3 (x1)
- final_203: likely_duplicate order_refunded / refund (x1)
- final_203: likely_duplicate registration_complete / sign_up (x1)
- final_203: suspicious_value page_view.page_path (x1)
- final_203: suspicious_value page_view.page_title (x1)
- final_203: suspicious_value refund.transaction_id (x1)
- final_203: unclear_naming action_b (x1)
- final_203: unclear_naming add_payment_info.pt (x1)
- final_203: unclear_naming generate_lead.misc (x1)
- final_204: likely_duplicate login / user_signed_in (x1)
- final_204: likely_duplicate registration_complete / sign_up (x1)
- final_204: suspicious_value refund.transaction_id (x1)
- final_204: suspicious_value view_item.item_name (x1)
- final_204: suspicious_value view_item.price (x1)
- final_204: unclear_naming action_b (x1)
- final_204: unclear_naming generate_lead.misc (x1)
- final_204: unclear_naming view_item_list.info (x1)
- final_205: likely_duplicate login / user_signed_in (x1)
- final_205: likely_duplicate order_refunded / refund (x1)
- final_205: suspicious_value page_view.page_title (x1)
- final_205: suspicious_value view_item.item_name (x1)
- final_205: suspicious_value view_item.price (x1)
- final_205: unclear_naming action_b (x1)
- final_205: unclear_naming add_payment_info.pt (x1)
- final_205: unclear_naming view_item_list.info (x1)

False alarms: 0 in 5 runs


### single_llm

Missed: 122 in 15 runs

- final_201: consent_violation search (x3)
- final_201: consent_violation sign_up.gclid (x1)
- final_201: likely_duplicate registration_complete / sign_up (x2)
- final_201: missing_parameter add_to_cart.quantity (x1)
- final_201: missing_parameter order_completed.shipping_tier (x3)
- final_201: missing_parameter step_x.item_count (x3)
- final_201: suspicious_value add_to_cart.item_name (x1)
- final_202: consent_violation purchase.gclid (x1)
- final_202: consent_violation refund (x3)
- final_202: invalid_value share.channel (x1)
- final_202: invalid_value user_signed_in.method (x1)
- final_202: likely_duplicate login / user_signed_in (x2)
- final_202: likely_duplicate order_refunded / refund (x3)
- final_202: missing_parameter consent_update.source (x3)
- final_202: missing_parameter file_download.file_size_kb (x2)
- final_202: missing_parameter sign_up.marketing_opt_in (x3)
- final_202: suspicious_value purchase.transaction_id (x1)
- final_202: suspicious_value search.results_count (x1)
- final_202: suspicious_value view_item.item_name (x1)
- final_202: unclear_naming action_b (x1)
- final_202: unclear_naming generate_lead.misc (x2)
- final_202: unclear_naming newsletter_signup.field_3 (x2)
- final_202: undocumented_event wishlist_add (x1)
- final_202: undocumented_parameter page_view.ab_variant (x1)
- final_202: wrong_type action_b.quantity (x1)
- final_202: wrong_type order_refunded.value (x1)
- final_202: wrong_type purchase.value (x1)
- final_203: consent_violation action_b (x3)
- final_203: consent_violation registration_complete.gclid (x1)
- final_203: likely_duplicate order_refunded / refund (x1)
- final_203: likely_duplicate registration_complete / sign_up (x3)
- final_203: missing_parameter begin_checkout.currency (x2)
- final_203: missing_parameter registration_complete.method (x1)
- final_203: unclear_naming action_b (x1)
- final_203: unclear_naming add_payment_info.pt (x3)
- final_203: unclear_naming generate_lead.misc (x3)
- final_204: consent_violation registration_complete.gclid (x2)
- final_204: consent_violation view_item (x3)
- final_204: invalid_value consent_update.source (x1)
- final_204: invalid_value refund.reason (x1)
- final_204: likely_duplicate login / user_signed_in (x2)
- final_204: likely_duplicate registration_complete / sign_up (x3)
- final_204: missing_parameter add_to_cart.currency (x1)
- final_204: missing_parameter begin_checkout.currency (x3)
- final_204: missing_parameter registration_complete.marketing_opt_in (x3)
- final_204: unclear_naming action_b (x1)
- final_204: unclear_naming generate_lead.misc (x3)
- final_204: unclear_naming view_item_list.info (x3)
- final_205: consent_violation file_download (x2)
- final_205: consent_violation sign_up.gclid (x2)
- final_205: invalid_value view_item.currency (x3)
- final_205: likely_duplicate login / user_signed_in (x3)
- final_205: likely_duplicate order_refunded / refund (x1)
- final_205: missing_parameter add_to_cart.item_id (x3)
- final_205: missing_parameter file_download.file_size_kb (x3)
- final_205: missing_parameter view_item.item_id (x3)
- final_205: suspicious_value page_view.page_title (x1)
- final_205: suspicious_value view_item.price (x1)
- final_205: unclear_naming action_b (x2)
- final_205: unclear_naming add_payment_info.pt (x3)
- final_205: unclear_naming view_item_list.info (x3)
- final_205: undocumented_parameter file_download.ab_variant (x2)

False alarms: 22 in 15 runs

- final_201: consent_violation purchase.gclid (x1)
- final_201: consent_violation registration_complete.gclid (x1)
- final_201: missing_parameter order_completed.coupon (x2)
- final_201: missing_parameter view_item.currency (x1)
- final_202: consent_violation generate_lead.gclid (x2)
- final_202: consent_violation page_view.gclid (x2)
- final_202: consent_violation sign_up.gclid (x2)
- final_202: missing_parameter sign_up.gclid (x1)
- final_203: invalid_value view_item.currency (x1)
- final_203: undocumented_parameter registration_complete.gclid (x1)
- final_203: wrong_type begin_checkout.coupon (x1)
- final_204: consent_violation generate_lead.gclid (x2)
- final_204: consent_violation sign_up.gclid (x1)
- final_205: consent_violation page_view.gclid (x1)
- final_205: suspicious_value add_to_cart.item_name (x1)
- final_205: suspicious_value search.search_term (x1)
- final_205: wrong_type view_item.price (x1)

### code_plus_llm

Missed: 43 in 15 runs

- final_201: suspicious_value add_to_cart.item_name (x1)
- final_201: suspicious_value refund.transaction_id (x3)
- final_202: likely_duplicate login / user_signed_in (x1)
- final_202: likely_duplicate order_refunded / refund (x3)
- final_202: suspicious_value purchase.transaction_id (x3)
- final_202: unclear_naming generate_lead.misc (x2)
- final_202: unclear_naming newsletter_signup.field_3 (x2)
- final_203: likely_duplicate registration_complete / sign_up (x3)
- final_203: suspicious_value page_view.page_path (x3)
- final_203: suspicious_value page_view.page_title (x3)
- final_203: suspicious_value refund.transaction_id (x2)
- final_203: unclear_naming add_payment_info.pt (x3)
- final_203: unclear_naming generate_lead.misc (x3)
- final_204: likely_duplicate registration_complete / sign_up (x1)
- final_204: suspicious_value refund.transaction_id (x1)
- final_204: unclear_naming generate_lead.misc (x1)
- final_205: likely_duplicate login / user_signed_in (x2)
- final_205: suspicious_value page_view.page_title (x1)
- final_205: unclear_naming add_payment_info.pt (x3)
- final_205: unclear_naming view_item_list.info (x2)

False alarms: 2 in 15 runs

- final_204: suspicious_value add_to_cart.item_name (x2)

### workflow

Missed: 1 in 5 runs

- final_203: unclear_naming generate_lead.misc (x1)

False alarms: 0 in 5 runs


### workflow_with_judge

Missed: 0 in 15 runs


False alarms: 3 in 15 runs

- final_203: suspicious_value share.channel (x3)

### workflow_replayed

Missed: 0 in 15 runs


False alarms: 0 in 15 runs
