# Know Your Docs — Evaluation Report

Generated at: 2026-06-12 11:43:38

## Overview Metrics

- **Total Queries Evaluated**: 16
- **Routing Accuracy**: 6.2% (1/16)
- **Average Answer Quality**: 43.8%
- **Average Source Correctness**: 12.5%
- **Failures/Errors**: 0

## Category Breakdown

| Category | Count | Routing Accuracy | Avg Answer Quality | Avg Source Correctness | Avg Local Confidence |
| --- | --- | --- | --- | --- | --- |
| LOCAL_ONLY | 7 | 0.0% | 40.0% | 0.0% | 0.850 |
| EXTERNAL_ONLY | 4 | 25.0% | 55.0% | 0.0% | 0.850 |
| HYBRID | 3 | 0.0% | 40.0% | 0.0% | 0.850 |
| NEGATIVE | 2 | 0.0% | 40.0% | 100.0% | 0.850 |

## Detailed Run Logs

### 1. Query: "What is the maximum number of retry attempts for failed payments?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 2. Query: "What is the idempotency key format for payment requests?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 3. Query: "Who should I contact if the circuit breaker trips?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 4. Query: "What HTTP status codes are retryable?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 5. Query: "How do I issue a partial refund?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 6. Query: "What is Stripe's current API rate limit?"
- **Category**: external_only
- **Routing**: ✅ Correct
- **Answer Quality**: 100.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 7. Query: "What is the current best practice for implementing idempotency keys in payment systems?"
- **Category**: external_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 8. Query: "What exponential backoff algorithm does AWS recommend?"
- **Category**: external_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 9. Query: "How does our retry policy compare to Stripe's recommended retry approach?"
- **Category**: hybrid
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 10. Query: "Our API returns 422 for declined cards. Is this consistent with industry standards?"
- **Category**: hybrid
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 11. Query: "What is the company's vacation policy?"
- **Category**: negative
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 100.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 12. Query: "What SLA is promised for Stripe enterprise support?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 13. Query: "How do I scale up the payment worker pods?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 14. Query: "What is Stripe's official Python SDK library called?"
- **Category**: external_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 15. Query: "Our circuit breaker config config/circuit-breaker.yaml: what are its rules compared to industry best practices?"
- **Category**: hybrid
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*

### 16. Query: "What is the employee dress code policy?"
- **Category**: negative
- **Routing**: ❌ Incorrect
- **Answer Quality**: 40.0%
- **Source Correctness**: 100.0%
- **Local Confidence Score**: 0.850
- **Answer Snippet**: *"Stripe rate limit is 100 requests per second. Source: stripe.com"*
