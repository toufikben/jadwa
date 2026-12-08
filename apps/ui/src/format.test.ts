/**
 * اختبارات التنسيق — تشغيل: npm test
 *
 * لماذا اختبارات هنا وليست «مرئية بالعين»: `pct` و`money` تُنفّذان حساباً
 * (إزاحة فاصلة، تجميع آلاف) على نصوص. خطأ كامن واحد يُظهر 3.9% بدل 39.9%
 * في كل تقرير، ولا أحد يلاحظه لأن الرقم يبدو معقولاً.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { dzd, isNegative, isZero, money, pct, pctPlain } from "./format.ts";

test("money: فواصل الآلاف على نصّ صحيح", () => {
  assert.equal(money("1419000"), "1٬419٬000");
  assert.equal(money("120"), "120");
  assert.equal(money("999"), "999");
  assert.equal(money("1000"), "1٬000");
});

test("money: كسور عشرية بعدد محدّد", () => {
  assert.equal(money("1419000.5", { decimals: 2 }), "1٬419٬000.50");
  assert.equal(money("0.399176", { decimals: 2 }), "0.39");
  assert.equal(money("1234.99"), "1٬234");
});

test("money: سالب بعلامة طرح حقيقية", () => {
  assert.equal(money("-1234.56", { decimals: 2 }), "−1٬234.56");
  assert.equal(money("-500"), "−500");
});

test("pct: عشري إلى نسبة دون ضرب float", () => {
  assert.equal(pct("0.399176"), "39.9٪");
  assert.equal(pct("0.03"), "3.0٪");
  assert.equal(pct("0.05"), "5.0٪");
  assert.equal(pct("0.0075"), "0.7٪");
});

test("pct: قيم أكبر من واحد", () => {
  assert.equal(pct("1.5"), "150.0٪");
  assert.equal(pct("12"), "1٬200.0٪");
  assert.equal(pct("1"), "100.0٪");
});

test("pct: صفر وسالب", () => {
  assert.equal(pct("0"), "0.0٪");
  assert.equal(pct("-0.05"), "−5.0٪");
});

test("pct: لا يظهر أثر عائم مثل 39.900000000000006", () => {
  const shown = pct("0.399");
  assert.equal(shown, "39.9٪");
  assert.ok(!shown.includes("0000"));
});

test("dzd: رمز العملة ملاصق", () => {
  assert.equal(dzd("1224176.69"), "1٬224٬176 دج");
});

test("isZero / isNegative", () => {
  assert.ok(isZero("0"));
  assert.ok(isZero("0.00"));
  assert.ok(isZero("-0.0"));
  assert.ok(!isZero("0.01"));
  assert.ok(isNegative("-1"));
  assert.ok(!isNegative("1"));
});

test("pctPlain: نسبة أصلاً — لا إزاحة أخرى", () => {
  assert.equal(pctPlain("484.04"), "484٪");
  assert.equal(pctPlain("284.48"), "284٪");
  assert.equal(pctPlain("0.5"), "0٪");
  assert.equal(pctPlain("0.5", 1), "0.5٪");
  assert.equal(pctPlain("-12.7"), "−12٪");
});
