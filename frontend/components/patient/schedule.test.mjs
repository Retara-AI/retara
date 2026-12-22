import assert from "node:assert/strict";
import test from "node:test";
import { formatWindow } from "./schedule.ts";

process.env.TZ = "UTC";

test("shows both boundaries in local time, respecting API offsets", () => {
  const text = formatWindow("2027-01-12T14:00:00+05:00", "2027-01-12T09:30:00Z");
  assert.match(text, /Jan 12, 2027.*9:00.*9:30.*UTC/);
});

test("shows both dates across midnight", () => {
  const text = formatWindow("2027-01-12T23:30:00Z", "2027-01-13T00:30:00Z");
  assert.match(text, /Jan 12.*11:30.*Jan 13.*12:30/);
});

test("does not invent times for invalid windows", () => {
  assert.equal(formatWindow("", "invalid"), "Time unavailable");
});
