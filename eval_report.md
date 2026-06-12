# Know Your Docs — Evaluation Report

Generated at: 2026-06-12 13:48:19

## Overview Metrics

- **Total Queries Evaluated**: 16
- **Routing Accuracy**: 0.0% (0/16)
- **Average Answer Quality**: 0.0%
- **Average Source Correctness**: 0.0%
- **Failures/Errors**: 16

## Category Breakdown

| Category | Count | Routing Accuracy | Avg Answer Quality | Avg Source Correctness | Avg Local Confidence |
| --- | --- | --- | --- | --- | --- |
| LOCAL_ONLY | 7 | 0.0% | 0.0% | 0.0% | 0.000 |
| EXTERNAL_ONLY | 4 | 0.0% | 0.0% | 0.0% | 0.052 |
| HYBRID | 3 | 0.0% | 0.0% | 0.0% | 0.000 |
| NEGATIVE | 2 | 0.0% | 0.0% | 0.0% | 0.000 |

## Detailed Run Logs

### 1. Query: "What is the maximum number of retry attempts for failed payments?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99756, Requested 1949. Please try again in 24m33.12s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 2. Query: "What is the idempotency key format for payment requests?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99756, Requested 2016. Please try again in 25m31.008s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 3. Query: "Who should I contact if the circuit breaker trips?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99756, Requested 1947. Please try again in 24m31.392s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 4. Query: "What HTTP status codes are retryable?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99697, Requested 1945. Please try again in 23m38.688s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 5. Query: "How do I issue a partial refund?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99696, Requested 2033. Please try again in 24m53.856s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 6. Query: "What is Stripe's current API rate limit?"
- **Category**: external_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.208
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99893, Requested 2034. Please try again in 27m44.928s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 7. Query: "What is the current best practice for implementing idempotency keys in payment systems?"
- **Category**: external_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99892, Requested 1954. Please try again in 26m34.944s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 8. Query: "What exponential backoff algorithm does AWS recommend?"
- **Category**: external_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99891, Requested 1946. Please try again in 26m27.168s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 9. Query: "How does our retry policy compare to Stripe's recommended retry approach?"
- **Category**: hybrid
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99890, Requested 1950. Please try again in 26m29.76s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 10. Query: "Our API returns 422 for declined cards. Is this consistent with industry standards?"
- **Category**: hybrid
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99890, Requested 2041. Please try again in 27m48.384s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 11. Query: "What is the company's vacation policy?"
- **Category**: negative
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99889, Requested 1945. Please try again in 26m24.575999999s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 12. Query: "What SLA is promised for Stripe enterprise support?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99889, Requested 2035. Please try again in 27m42.336s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 13. Query: "How do I scale up the payment worker pods?"
- **Category**: local_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99888, Requested 1947. Please try again in 26m25.44s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 14. Query: "What is Stripe's official Python SDK library called?"
- **Category**: external_only
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99888, Requested 2035. Please try again in 27m41.472s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 15. Query: "Our circuit breaker config config/circuit-breaker.yaml: what are its rules compared to industry best practices?"
- **Category**: hybrid
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99888, Requested 2024. Please try again in 27m31.968s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`

### 16. Query: "What is the employee dress code policy?"
- **Category**: negative
- **Routing**: ❌ Incorrect
- **Answer Quality**: 0.0%
- **Source Correctness**: 0.0%
- **Local Confidence Score**: 0.000
- **Error Details**: `Error code: 429 - {'error': {'message': 'Rate limit reached for model `llama-3.3-70b-versatile` in organization `org_01ktxcjcd1ehbr1qhxdmwx5xjg` service tier `on_demand` on tokens per day (TPD): Limit 100000, Used 99887, Requested 2011. Please try again in 27m19.872s. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/settings/billing', 'type': 'tokens', 'code': 'rate_limit_exceeded'}}`
