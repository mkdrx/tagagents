# Evaluation results

Model: gemini-3.5-flash-lite. Datasets: hard_401, hard_402, hard_403, hard_404.

## Quality

| System | Runs | Precision | Recall | Exact recall | Judgment precision | Judgment recall | Traps hit |
|---|---|---|---|---|---|---|---|
| code_only | 4 | 100.0% | 54.5% | 100.0% | n/a | 0.0% | 0/48 |
| single_llm | 12 | 79.6% | 45.8% | 56.9% | 78.0% | 32.5% | 9/144 |
| code_plus_llm | 12 | 97.6% | 76.1% | 100.0% | 91.9% | 47.5% | 5/144 |
| workflow | 12 | 97.2% | 92.0% | 100.0% | 93.4% | 82.5% | 2/144 |

## Judgment issues, runs without API failures only

| System | Complete runs | Found | Missed | False alarms | Precision | Recall |
|---|---|---|---|---|---|---|
| single_llm | 10 | 39 | 61 | 11 | 78.0% | 39.0% |
| code_plus_llm | 12 | 57 | 63 | 5 | 91.9% | 47.5% |
| workflow | 10 | 83 | 17 | 6 | 93.3% | 83.0% |
| workflow, judge ignored | 10 | 83 | 17 | 7 | 92.2% | 83.0% |

## Cost and time (runs without API failures)

| System | Calls | Input tokens | Output tokens | Cost per audit | Median time | Slowest | Failed runs |
|---|---|---|---|---|---|---|---|
| code_only | 0.0 | 0 | 0 | $0.0000 | 0.0 s | 0.0 s | 0 |
| single_llm | 1.0 | 19,272 | 1,839 | $0.0104 | 4.8 s | 7.4 s | 2 |
| code_plus_llm | 1.0 | 11,714 | 596 | $0.0050 | 4.6 s | 7.4 s | 0 |
| workflow | 11.0 | 19,920 | 2,490 | $0.0122 | 19.1 s | 22.9 s | 2 |

## What the judge did

- False alarms correctly rejected: 1
- Real issues wrongly rejected: 0
- Re-check rounds: 0
- Judge calls: 12 in 12 audits

## Errors by system

### code_only

Missed: 40 in 4 runs

- hard_401: likely_duplicate account_created / sign_up (x1)
- hard_401: likely_duplicate login / sign_in (x1)
- hard_401: suspicious_value begin_checkout.value (x1)
- hard_401: suspicious_value generate_lead.form_name (x1)
- hard_401: suspicious_value purchase.transaction_id (x1)
- hard_401: suspicious_value refund.transaction_id (x1)
- hard_401: suspicious_value view_item.price (x1)
- hard_401: unclear_naming consent_update.var_c (x1)
- hard_401: unclear_naming interaction_3 (x1)
- hard_401: unclear_naming newsletter_signup.attr_2 (x1)
- hard_402: likely_duplicate account_created / sign_up (x1)
- hard_402: likely_duplicate login / sign_in (x1)
- hard_402: suspicious_value add_to_cart.quantity (x1)
- hard_402: suspicious_value begin_checkout.value (x1)
- hard_402: suspicious_value refund.transaction_id (x1)
- hard_402: suspicious_value remove_from_cart.quantity (x1)
- hard_402: suspicious_value view_item.price (x1)
- hard_402: unclear_naming consent_update.var_c (x1)
- hard_402: unclear_naming interaction_3 (x1)
- hard_402: unclear_naming newsletter_signup.attr_2 (x1)
- hard_403: likely_duplicate checkout_success / purchase (x1)
- hard_403: likely_duplicate money_returned / refund (x1)
- hard_403: suspicious_value generate_lead.form_name (x1)
- hard_403: suspicious_value purchase.transaction_id (x1)
- hard_403: suspicious_value refund.transaction_id (x1)
- hard_403: suspicious_value refund.value (x1)
- hard_403: suspicious_value view_item_list.list_name (x1)
- hard_403: unclear_naming consent_update.var_c (x1)
- hard_403: unclear_naming interaction_3 (x1)
- hard_403: unclear_naming newsletter_signup.attr_2 (x1)
- hard_404: likely_duplicate login / sign_in (x1)
- hard_404: likely_duplicate product_search / search (x1)
- hard_404: suspicious_value add_to_cart.item_name (x1)
- hard_404: suspicious_value begin_checkout.value (x1)
- hard_404: suspicious_value view_item.item_name (x1)
- hard_404: suspicious_value view_item.price (x1)
- hard_404: suspicious_value view_item_list.item_count (x1)
- hard_404: unclear_naming interaction_3 (x1)
- hard_404: unclear_naming newsletter_signup.attr_2 (x1)
- hard_404: unclear_naming sign_up.flag_b (x1)

False alarms: 0 in 4 runs


### single_llm

Missed: 143 in 12 runs

- hard_401: consent_violation account_created.gclid (x1)
- hard_401: consent_violation refund_request (x3)
- hard_401: likely_duplicate login / sign_in (x3)
- hard_401: missing_parameter cart_quantity_update.quantity (x3)
- hard_401: missing_parameter purchase.shipping_tier (x3)
- hard_401: suspicious_value begin_checkout.value (x3)
- hard_401: suspicious_value purchase.transaction_id (x3)
- hard_401: suspicious_value refund.transaction_id (x3)
- hard_401: suspicious_value view_item.price (x3)
- hard_401: unclear_naming consent_update.var_c (x3)
- hard_401: unclear_naming interaction_3 (x3)
- hard_401: unclear_naming newsletter_signup.attr_2 (x3)
- hard_401: wrong_type add_to_cart.price (x2)
- hard_401: wrong_type cart_quantity_update.price (x1)
- hard_402: consent_violation interaction_3 (x1)
- hard_402: consent_violation sign_up.gclid (x3)
- hard_402: invalid_value order_delivered.shipping_tier (x1)
- hard_402: invalid_value view_item.currency (x1)
- hard_402: likely_duplicate account_created / sign_up (x2)
- hard_402: likely_duplicate login / sign_in (x1)
- hard_402: missing_parameter purchase.currency (x2)
- hard_402: missing_parameter refund_request.currency (x2)
- hard_402: missing_parameter sign_in.method (x3)
- hard_402: suspicious_value add_to_cart.quantity (x1)
- hard_402: suspicious_value begin_checkout.value (x3)
- hard_402: suspicious_value refund.transaction_id (x2)
- hard_402: suspicious_value remove_from_cart.quantity (x3)
- hard_402: suspicious_value view_item.price (x3)
- hard_402: unclear_naming consent_update.var_c (x2)
- hard_402: unclear_naming interaction_3 (x3)
- hard_402: unclear_naming newsletter_signup.attr_2 (x2)
- hard_402: undocumented_event promo_banner_click (x1)
- hard_402: undocumented_parameter generate_lead.user_type (x1)
- hard_402: wrong_type order_delivered.value (x1)
- hard_402: wrong_type refund_request.value (x1)
- hard_402: wrong_type sign_up.marketing_opt_in (x1)
- hard_403: consent_violation checkout_success (x1)
- hard_403: consent_violation sign_up_start.gclid (x2)
- hard_403: invalid_value add_payment_info.payment_type (x1)
- hard_403: invalid_value refund.reason (x1)
- hard_403: likely_duplicate checkout_success / purchase (x1)
- hard_403: likely_duplicate money_returned / refund (x3)
- hard_403: missing_parameter checkout_success.value (x2)
- hard_403: missing_parameter sign_up.marketing_opt_in (x3)
- hard_403: missing_parameter view_item.currency (x3)
- hard_403: suspicious_value generate_lead.form_name (x1)
- hard_403: suspicious_value purchase.transaction_id (x3)
- hard_403: suspicious_value refund.transaction_id (x2)
- hard_403: suspicious_value refund.value (x3)
- hard_403: suspicious_value view_item_list.list_name (x3)
- hard_403: unclear_naming consent_update.var_c (x1)
- hard_403: unclear_naming interaction_3 (x1)
- hard_403: unclear_naming newsletter_signup.attr_2 (x1)
- hard_403: undocumented_event wishlist_add (x1)
- hard_403: undocumented_parameter generate_lead.app_version (x1)
- hard_403: wrong_type add_to_cart.price (x1)
- hard_403: wrong_type purchase.is_first_order (x1)
- hard_403: wrong_type remove_from_cart.quantity (x1)
- hard_404: consent_violation order_delivered.gclid (x2)
- hard_404: likely_duplicate login / sign_in (x3)
- hard_404: missing_parameter login.method (x3)
- hard_404: missing_parameter refund_request.currency (x3)
- hard_404: missing_parameter refund_request.reason (x3)
- hard_404: suspicious_value begin_checkout.value (x3)
- hard_404: suspicious_value view_item.item_name (x3)
- hard_404: suspicious_value view_item.price (x3)
- hard_404: unclear_naming interaction_3 (x1)
- hard_404: unclear_naming newsletter_signup.attr_2 (x1)
- hard_404: unclear_naming sign_up.flag_b (x2)
- hard_404: wrong_type product_search.results_count (x2)

False alarms: 31 in 12 runs

- hard_401: consent_violation generate_lead.gclid (x1)
- hard_401: consent_violation order_delivered.gclid (x1)
- hard_401: consent_violation page_view.gclid (x1)
- hard_401: consent_violation purchase.gclid (x1)
- hard_401: consent_violation sign_up.gclid (x3)
- hard_401: missing_parameter purchase.currency (x1)
- hard_401: suspicious_value remove_from_cart.quantity (x2)
- hard_402: consent_violation account_created.gclid (x1)
- hard_402: consent_violation generate_lead.gclid (x1)
- hard_402: consent_violation order_delivered.gclid (x1)
- hard_402: consent_violation page_view.gclid (x2)
- hard_402: consent_violation purchase.gclid (x1)
- hard_402: likely_duplicate refund / refund_request (x1)
- hard_403: consent_violation checkout_success.gclid (x1)
- hard_403: consent_violation page_view.gclid (x1)
- hard_403: consent_violation purchase.gclid (x1)
- hard_403: suspicious_value add_payment_info.value (x2)
- hard_403: suspicious_value add_to_cart.quantity (x2)
- hard_403: unclear_naming interaction_3.channel (x1)
- hard_404: consent_violation generate_lead.gclid (x1)
- hard_404: consent_violation page_view.gclid (x1)
- hard_404: consent_violation sign_up.gclid (x1)
- hard_404: suspicious_value add_to_cart.quantity (x2)
- hard_404: unclear_naming login / sign_in (x1)

### code_plus_llm

Missed: 63 in 12 runs

- hard_401: likely_duplicate login / sign_in (x1)
- hard_401: suspicious_value begin_checkout.value (x3)
- hard_401: suspicious_value purchase.transaction_id (x3)
- hard_401: suspicious_value refund.transaction_id (x3)
- hard_401: suspicious_value view_item.price (x3)
- hard_402: likely_duplicate account_created / sign_up (x3)
- hard_402: likely_duplicate login / sign_in (x3)
- hard_402: suspicious_value begin_checkout.value (x3)
- hard_402: suspicious_value refund.transaction_id (x3)
- hard_402: suspicious_value remove_from_cart.quantity (x3)
- hard_402: suspicious_value view_item.price (x3)
- hard_403: likely_duplicate money_returned / refund (x3)
- hard_403: suspicious_value purchase.transaction_id (x3)
- hard_403: suspicious_value refund.transaction_id (x3)
- hard_403: suspicious_value refund.value (x3)
- hard_403: suspicious_value view_item_list.list_name (x1)
- hard_404: likely_duplicate login / sign_in (x3)
- hard_404: suspicious_value add_to_cart.item_name (x3)
- hard_404: suspicious_value begin_checkout.value (x3)
- hard_404: suspicious_value view_item.item_name (x3)
- hard_404: suspicious_value view_item.price (x3)
- hard_404: unclear_naming newsletter_signup.attr_2 (x2)
- hard_404: unclear_naming sign_up.flag_b (x2)

False alarms: 5 in 12 runs

- hard_402: suspicious_value add_payment_info.value (x3)
- hard_403: suspicious_value add_payment_info.value (x2)

### workflow

Missed: 21 in 12 runs

- hard_401: suspicious_value begin_checkout.value (x3)
- hard_401: unclear_naming interaction_3 (x1)
- hard_402: suspicious_value begin_checkout.value (x3)
- hard_402: suspicious_value view_item.price (x3)
- hard_403: suspicious_value refund.value (x3)
- hard_403: suspicious_value view_item_list.list_name (x3)
- hard_404: suspicious_value begin_checkout.value (x3)
- hard_404: suspicious_value view_item.price (x1)
- hard_404: unclear_naming sign_up.flag_b (x1)

False alarms: 7 in 12 runs

- hard_402: suspicious_value order_delivered.shipping_tier (x2)
- hard_402: suspicious_value order_delivered.value (x3)
- hard_404: suspicious_value refund.transaction_id (x2)
