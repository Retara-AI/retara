import test from "node:test";
import assert from "node:assert/strict";
import { calculateAge, prepareProfile } from "./profileForm.ts";

const saved = {
  full_name: "Pat Example", date_of_birth: "2000-04-18", age: 26,
  gender: "other", phone: "+1 202-555-0147", city: "Lahore",
  diabetes: null, hypertension: null, allergies: "", medications: "", health_notes: "",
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

test("first save trims text, accepts today's date and excludes account and derived fields", () => {
  const initial = {
    full_name: "Pat Example", date_of_birth: null, age: null, gender: "", phone: "", city: "",
    diabetes: null, hypertension: null, allergies: "", medications: "", health_notes: "",
  };
  const draft = {
    ...initial,
    full_name: "  Sam Example ", date_of_birth: "2026-12-22", age: 42,
    gender: "female", phone: " +44 (20) 7946-0123 ", city: " York ", email: "sam@example.test",
  };
  assert.deepEqual(prepareProfile(initial, draft, "2026-12-22"), {
    changes: {
      full_name: "Sam Example", date_of_birth: "2026-12-22", gender: "female",
      phone: "+44 (20) 7946-0123", city: "York",
    },
    errors: {},
  });
});

test("clear all optional fields without overwriting the saved name", () => {
  const clear = { date_of_birth: null, gender: "", phone: "", city: "" };
  assert.deepEqual(prepare({ ...clear, phone: " ", city: " " }), { changes: clear, errors: {} });
});

test("name and city count Unicode characters at the limits", () => {
  const limits = { full_name: "𐐀".repeat(150), city: "𐐀".repeat(80) };
  assert.deepEqual(prepare(limits), { changes: limits, errors: {} });
  const { errors } = prepare({ full_name: limits.full_name + "a", city: limits.city + "b" });
  assert.deepEqual(Object.keys(errors).sort(), ["city", "full_name"]);
});

test("phone limits apply separately to digits and formatted length", () => {
  const maximum = "+" + "123456789012345".split("").join("-");
  for (const phone of ["1234567", maximum]) {
    assert.deepEqual(prepare({ phone }), { changes: { phone }, errors: {} });
  }
  for (const phone of ["123456", "1".repeat(16), "+ " + maximum.slice(1), "123+4567", "1234567x"]) {
    assert.ok(prepare({ phone }).errors.phone, phone);
  }
});

test("health info fields trim text, allow clearing to null/empty, and validate max lengths", () => {
  assert.deepEqual(
    prepare({
      diabetes: true,
      hypertension: false,
      allergies: "  Penicillin  ",
      medications: "  Metformin  ",
      health_notes: "  Annual exam  ",
    }),
    {
      changes: {
        diabetes: true,
        hypertension: false,
        allergies: "Penicillin",
        medications: "Metformin",
        health_notes: "Annual exam",
      },
      errors: {},
    }
  );

  const populated = {
    ...saved,
    diabetes: true,
    hypertension: false,
    allergies: "Penicillin",
    medications: "Metformin",
    health_notes: "Annual exam",
  };
  assert.deepEqual(
    prepareProfile(
      populated,
      {
        ...populated,
        diabetes: null,
        hypertension: null,
        allergies: "   ",
        medications: "",
        health_notes: " ",
      },
      "2026-12-22"
    ),
    {
      changes: {
        diabetes: null,
        hypertension: null,
        allergies: "",
        medications: "",
        health_notes: "",
      },
      errors: {},
    }
  );

  const { errors } = prepare({
    allergies: "a".repeat(1001),
    medications: "b".repeat(1001),
    health_notes: "c".repeat(2001),
  });
  assert.deepEqual(Object.keys(errors).sort(), ["allergies", "health_notes", "medications"]);
});

test("calculateAge computes completed years and rejects invalid or future dates", () => {
  assert.equal(calculateAge(null, "2026-12-22"), null);
  assert.equal(calculateAge("", "2026-12-22"), null);
  assert.equal(calculateAge("2000-04-18", "2026-12-22"), 26);
  assert.equal(calculateAge("2000-12-23", "2026-12-22"), 25);
  assert.equal(calculateAge("2000-12-22", "2026-12-22"), 26);
  assert.equal(calculateAge("2026-12-22", "2026-12-22"), 0);
  assert.equal(calculateAge("2000-02-29", "2026-02-28"), 25);
  assert.equal(calculateAge("2000-02-29", "2026-03-01"), 26);
  assert.equal(calculateAge("2000-02-29", "2024-02-29"), 24);
  assert.equal(calculateAge("2026-12-23", "2026-12-22"), null);
  assert.equal(calculateAge("2023-02-29", "2026-12-22"), null);
  assert.equal(calculateAge("2000-1-1", "2026-12-22"), null);
});
