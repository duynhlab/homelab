// k6/http with the run's baggage member on every request (ADR-074).
//
// Services with PROFILING_K6_RUN_LABEL=true (local-stack, Kind) copy the
// baggage member k6.test_run_id into the k6_test_run_id profile label, so two
// runs can be compared side by side in Pyroscope's diff view. The Makefile sets
// K6_TEST_RUN_ID once per make invocation; a bare `k6 run` sends no baggage.
// Only the four methods the suites use are wrapped: a new one fails loudly
// rather than going out unlabelled.

import http from 'k6/http';

const RUN = __ENV.K6_TEST_RUN_ID || '';
if (RUN && !/^[A-Za-z0-9_-]{1,64}$/.test(RUN)) {
  throw new Error(`K6_TEST_RUN_ID=${RUN} must match ^[A-Za-z0-9_-]{1,64}$`);
}
const MEMBER = `k6.test_run_id=${RUN}`;

function withRun(params) {
  if (!RUN) return params;
  const p = Object.assign({}, params);
  const headers = Object.assign({}, p.headers);
  headers.baggage = headers.baggage ? `${headers.baggage},${MEMBER}` : MEMBER;
  p.headers = headers;
  return p;
}

export default {
  get: (url, params) => http.get(url, withRun(params)),
  post: (url, body, params) => http.post(url, body, withRun(params)),
  put: (url, body, params) => http.put(url, body, withRun(params)),
  del: (url, body, params) => http.del(url, body, withRun(params)),
};
