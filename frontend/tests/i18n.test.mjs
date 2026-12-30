import { test } from "node:test";
import assert from "node:assert/strict";
import { translator, currency, number } from "../src/i18n.ts";

test("language choices and unknown keys", () => {
  assert.equal(translator("en")("Plan crops"), "Plan crops");
  assert.equal(translator("te")("Plan crops"), "పంట ప్రణాళిక");
  assert.equal(translator("te")("custom text"), "custom text");
});
test("currency formatting and missing values", () => {
  assert.equal(currency(null), "—");
  assert.equal(currency(120000), "₹1,20,000");
  assert.equal(number(0), "0");
  assert.equal(number(2.345, 2), "2.35");
});
