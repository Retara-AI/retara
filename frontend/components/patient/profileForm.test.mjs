import test from "node:test";
import assert from "node:assert/strict";
import { prepareProfile } from "./profileForm.ts";

const saved = {
  full_name: "Pat Example", date_of_birth: "2000-04-18", age: 26,
  gender: "other", phone: "+1 202-555-0147", city: "Lahore",
};
const prepare = (draft) => prepareProfile(saved, { ...saved, ...draft }, "2026-12-22");

test("only changed profile fields are sent, including explicit clears", () => {
  assert.deepEqual(prepare({ age: 12, city: " Lahore " }).changes, {});
  assert.deepEqual(prepare({ date_of_birth: null, phone: "", city: " Multan " }).changes,
    { date_of_birth: null, phone: "", city: "Multan" });
});

test("reject blank name, future birth date, invalid phone and long city together", () => {
  const { errors } = prepare({
    full_name: " ", date_of_birth: "2026-12-23", phone: "1234567-", city: "x".repeat(81),
  });
  assert.deepEqual(Object.keys(errors).sort(), ["city", "date_of_birth", "full_name", "phone"]);
});

test("legacy blank name allows a partial first save", () => {
  const legacy = { ...saved, full_name: "", phone: "" };
  const phone = "+1 (202) 555-0119";
  assert.deepEqual(prepareProfile(legacy, { ...legacy, phone }, "2026-12-22"),
    { changes: { phone }, errors: {} });
});
