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

test("local time can move both boundaries to the next day and retain seconds", (t) => {
  const previous = process.env.TZ;
  t.after(() => { process.env.TZ = previous; });
  process.env.TZ = "Asia/Karachi";
  const text = formatWindow("2027-01-12T20:00:15Z", "2027-01-12T20:30:45Z");
  assert.match(text, /Jan 13, 2027.*1:00:15.*1:30:45.*AM/);
});
