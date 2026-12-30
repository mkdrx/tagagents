# Evaluation results

Model: gemini-3.5-flash-lite. Datasets: test_101, test_102, test_103, test_104, test_105.

`workflow_with_judge` is the earlier workflow, with a judge that could reject findings. `workflow_replayed` applies the current code to the worker answers recorded in those same runs: no judge, and suspicious values that repeat an exact finding are dropped. Its cost and time leave out the judge calls.

## Quality

| System | Runs | Precision | Recall | Exact recall | Judgment precision | Judgment recall | Traps hit |
|---|---|---|---|---|---|---|---|
| code_only | 5 | 100.0% | 60.0% | 100.0% | n/a | 0.0% | 0/25 |
| single_llm | 15 | 87.8% | 57.7% | 53.3% | 96.2% | 64.2% | 1/75 |
| code_plus_llm | 15 | 100.0% | 84.3% | 100.0% | 100.0% | 60.8% | 0/75 |
| workflow_with_judge | 15 | 100.0% | 94.3% | 100.0% | 100.0% | 85.8% | 0/75 |
| workflow_replayed | 15 | 99.7% | 96.3% | 100.0% | 99.1% | 90.8% | 0/75 |

## Judgment issues, runs without API failures only

| System | Complete runs | Found | Missed | False alarms | Precision | Recall |
|---|---|---|---|---|---|---|
| single_llm | 11 | 77 | 11 | 3 | 96.2% | 87.5% |
| code_plus_llm | 12 | 73 | 23 | 0 | 100.0% | 76.0% |
| workflow_with_judge | 13 | 95 | 9 | 0 | 100.0% | 91.3% |
| workflow_replayed | 13 | 101 | 3 | 0 | 100.0% | 97.1% |

## Cost and time (runs without API failures)

| System | Calls | Input tokens | Output tokens | Cost per audit | Median time | Slowest | Failed runs |
|---|---|---|---|---|---|---|---|
| code_only | 0.0 | 0 | 0 | $0.0000 | 0.0 s | 0.0 s | 0 |
| single_llm | 1.0 | 16,003 | 2,076 | $0.0100 | 6.2 s | 11.1 s | 4 |
| code_plus_llm | 1.0 | 9,420 | 720 | $0.0046 | 4.6 s | 10.3 s | 3 |
| workflow_with_judge | 8.8 | 15,369 | 2,038 | $0.0097 | 14.9 s | 35.4 s | 2 |
| workflow_replayed | 7.8 | 13,782 | 1,673 | $0.0083 | 11.1 s | 33.7 s | 2 |

## Errors by system

### code_only

Missed: 40 in 5 runs

- test_101: likely_duplicate add_to_cart / cart_add (x1)
- test_101: likely_duplicate search / site_search (x1)
- test_101: suspicious_value purchase.value (x1)
- test_101: suspicious_value refund.transaction_id (x1)
- test_101: suspicious_value view_item.price (x1)
- test_101: unclear_naming click_2 (x1)
- test_101: unclear_naming file_download.num (x1)
- test_101: unclear_naming view_item_list.info (x1)
- test_102: likely_duplicate add_to_cart / cart_add (x1)
- test_102: likely_duplicate search / site_search (x1)
- test_102: suspicious_value add_to_cart.item_name (x1)
- test_102: suspicious_value search.results_count (x1)
- test_102: suspicious_value view_item.item_name (x1)
- test_102: unclear_naming action_b (x1)
- test_102: unclear_naming add_payment_info.pt (x1)
- test_102: unclear_naming file_download.num (x1)
- test_103: likely_duplicate login / user_signed_in (x1)
- test_103: likely_duplicate order_refunded / refund (x1)
- test_103: suspicious_value page_view.page_path (x1)
- test_103: suspicious_value purchase.transaction_id (x1)
- test_103: suspicious_value remove_from_cart.item_id (x1)
- test_103: unclear_naming click_2 (x1)
- test_103: unclear_naming file_download.num (x1)
- test_103: unclear_naming view_item_list.info (x1)
- test_104: likely_duplicate add_to_cart / cart_add (x1)
- test_104: likely_duplicate registration_complete / sign_up (x1)
- test_104: suspicious_value add_to_cart.item_name (x1)
- test_104: suspicious_value purchase.value (x1)
- test_104: suspicious_value view_item.item_name (x1)
- test_104: unclear_naming generate_lead.misc (x1)
- test_104: unclear_naming step_x (x1)
- test_104: unclear_naming view_item_list.info (x1)
- test_105: likely_duplicate order_completed / purchase (x1)
- test_105: likely_duplicate search / site_search (x1)
- test_105: suspicious_value page_view.page_path (x1)
- test_105: suspicious_value view_item.item_name (x1)
- test_105: suspicious_value view_item.price (x1)
- test_105: unclear_naming action_b (x1)
- test_105: unclear_naming click_2 (x1)
- test_105: unclear_naming step_x (x1)

False alarms: 0 in 5 runs


### single_llm

Missed: 127 in 15 runs

- test_101: consent_violation generate_lead.gclid (x1)
- test_101: consent_violation refund (x3)
- test_101: invalid_value purchase.shipping_tier (x1)
- test_101: invalid_value sign_up.method (x1)
- test_101: likely_duplicate add_to_cart / cart_add (x1)
- test_101: likely_duplicate search / site_search (x1)
- test_101: missing_parameter file_download.file_name (x3)
- test_101: missing_parameter purchase.transaction_id (x3)
- test_101: missing_parameter sign_up.marketing_opt_in (x3)
- test_101: suspicious_value purchase.value (x1)
- test_101: suspicious_value refund.transaction_id (x1)
- test_101: suspicious_value view_item.price (x1)
- test_101: unclear_naming click_2 (x1)
- test_101: unclear_naming file_download.num (x1)
- test_101: unclear_naming view_item_list.info (x1)
- test_101: undocumented_event promo_banner_click (x1)
- test_101: undocumented_parameter page_view.user_type (x1)
- test_101: wrong_type add_to_cart.price (x1)
- test_101: wrong_type begin_checkout.item_count (x1)
- test_101: wrong_type remove_from_cart.quantity (x1)
- test_102: consent_violation action_b (x3)
- test_102: consent_violation sign_up.gclid (x1)
- test_102: invalid_value add_payment_info.currency (x1)
- test_102: invalid_value refund.reason (x1)
- test_102: likely_duplicate add_to_cart / cart_add (x1)
- test_102: likely_duplicate search / site_search (x1)
- test_102: missing_parameter cart_add.price (x2)
- test_102: missing_parameter newsletter_signup.placement (x3)
- test_102: missing_parameter purchase.currency (x1)
- test_102: suspicious_value add_to_cart.item_name (x1)
- test_102: suspicious_value search.results_count (x1)
- test_102: suspicious_value view_item.item_name (x1)
- test_102: unclear_naming action_b (x1)
- test_102: unclear_naming add_payment_info.pt (x1)
- test_102: unclear_naming file_download.num (x1)
- test_102: undocumented_event promo_banner_click (x1)
- test_102: undocumented_parameter page_view.ab_variant (x1)
- test_102: wrong_type purchase.is_first_order (x2)
- test_102: wrong_type sign_up.marketing_opt_in (x2)
- test_102: wrong_type view_item_list.item_count (x1)
- test_103: likely_duplicate login / user_signed_in (x1)
- test_103: missing_parameter order_refunded.currency (x1)
- test_103: missing_parameter sign_up.method (x3)
- test_103: missing_parameter view_item.item_name (x2)
- test_103: unclear_naming file_download.num (x1)
- test_103: unclear_naming view_item_list.info (x1)
- test_103: wrong_type refund.value (x1)
- test_104: consent_violation cart_add (x3)
- test_104: consent_violation page_view.gclid (x2)
- test_104: invalid_value login.method (x2)
- test_104: invalid_value newsletter_signup.placement (x2)
- test_104: likely_duplicate add_to_cart / cart_add (x2)
- test_104: likely_duplicate registration_complete / sign_up (x2)
- test_104: missing_parameter add_payment_info.currency (x3)
- test_104: missing_parameter step_x.item_count (x2)
- test_104: missing_parameter view_item.currency (x2)
- test_104: suspicious_value add_to_cart.item_name (x2)
- test_104: suspicious_value purchase.value (x2)
- test_104: suspicious_value view_item.item_name (x3)
- test_104: unclear_naming generate_lead.misc (x3)
- test_104: unclear_naming step_x (x2)
- test_104: unclear_naming view_item_list.info (x3)
- test_104: undocumented_event chat_opened (x2)
- test_104: undocumented_parameter sign_up.app_version (x2)
- test_104: wrong_type cart_add.quantity (x2)
- test_104: wrong_type step_x.value (x2)
- test_104: wrong_type view_item_list.item_count (x2)
- test_105: consent_violation login (x3)
- test_105: consent_violation page_view.gclid (x1)
- test_105: invalid_value view_item.currency (x1)
- test_105: likely_duplicate order_completed / purchase (x3)
- test_105: missing_parameter add_payment_info.payment_type (x3)
- test_105: missing_parameter sign_up.marketing_opt_in (x1)
- test_105: missing_parameter step_x.value (x2)
- test_105: suspicious_value page_view.page_path (x2)
- test_105: wrong_type order_completed.value (x1)

False alarms: 24 in 15 runs

- test_101: consent_violation page_view.gclid (x2)
- test_101: consent_violation purchase.gclid (x2)
- test_101: consent_violation sign_up.gclid (x2)
- test_101: suspicious_value add_to_cart.item_id (x1)
- test_101: suspicious_value search.search_term (x1)
- test_102: consent_violation generate_lead.gclid (x1)
- test_102: consent_violation page_view.gclid (x1)
- test_103: consent_violation generate_lead.gclid (x1)
- test_103: consent_violation purchase.gclid (x1)
- test_103: consent_violation sign_up.gclid (x2)
- test_103: unclear_naming click_2.channel (x1)
- test_105: consent_violation generate_lead.gclid (x1)
- test_105: consent_violation order_completed (x1)
- test_105: consent_violation order_completed.gclid (x3)
- test_105: consent_violation purchase.gclid (x1)
- test_105: consent_violation sign_up.gclid (x2)
- test_105: invalid_value page_view.page_path (x1)

### code_plus_llm

Missed: 47 in 15 runs

- test_101: suspicious_value refund.transaction_id (x2)
- test_101: unclear_naming view_item_list.info (x3)
- test_102: likely_duplicate add_to_cart / cart_add (x1)
- test_102: suspicious_value search.results_count (x3)
- test_102: unclear_naming add_payment_info.pt (x1)
- test_103: suspicious_value purchase.transaction_id (x3)
- test_103: unclear_naming file_download.num (x2)
- test_103: unclear_naming view_item_list.info (x1)
- test_104: likely_duplicate add_to_cart / cart_add (x2)
- test_104: likely_duplicate registration_complete / sign_up (x3)
- test_104: suspicious_value add_to_cart.item_name (x1)
- test_104: suspicious_value purchase.value (x1)
- test_104: suspicious_value view_item.item_name (x1)
- test_104: unclear_naming generate_lead.misc (x2)
- test_104: unclear_naming step_x (x1)
- test_104: unclear_naming view_item_list.info (x2)
- test_105: likely_duplicate order_completed / purchase (x3)
- test_105: likely_duplicate search / site_search (x2)
- test_105: suspicious_value page_view.page_path (x3)
- test_105: suspicious_value view_item.item_name (x2)
- test_105: suspicious_value view_item.price (x2)
- test_105: unclear_naming action_b (x2)
- test_105: unclear_naming click_2 (x2)
- test_105: unclear_naming step_x (x2)

False alarms: 0 in 15 runs


### workflow_with_judge

Missed: 17 in 15 runs

- test_101: likely_duplicate add_to_cart / cart_add (x1)
- test_101: likely_duplicate search / site_search (x1)
- test_101: suspicious_value purchase.value (x2)
- test_101: suspicious_value view_item.price (x1)
- test_101: unclear_naming click_2 (x1)
- test_101: unclear_naming file_download.num (x1)
- test_101: unclear_naming view_item_list.info (x1)
- test_104: suspicious_value add_to_cart.item_name (x1)
- test_104: suspicious_value purchase.value (x2)
- test_104: suspicious_value view_item.item_name (x1)
- test_105: likely_duplicate order_completed / purchase (x3)
- test_105: suspicious_value view_item.item_name (x1)
- test_105: suspicious_value view_item.price (x1)

False alarms: 0 in 15 runs


### workflow_replayed

Missed: 11 in 15 runs

- test_101: likely_duplicate add_to_cart / cart_add (x1)
- test_101: likely_duplicate search / site_search (x1)
- test_101: suspicious_value purchase.value (x1)
- test_101: unclear_naming click_2 (x1)
- test_101: unclear_naming file_download.num (x1)
- test_101: unclear_naming view_item_list.info (x1)
- test_105: likely_duplicate order_completed / purchase (x3)
- test_105: suspicious_value view_item.item_name (x1)
- test_105: suspicious_value view_item.price (x1)

False alarms: 1 in 15 runs

- test_101: suspicious_value cart_add.currency (x1)
