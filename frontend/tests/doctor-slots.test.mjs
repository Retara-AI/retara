import assert from "node:assert/strict";
import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const ts = require("typescript");

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, "..");

function loadDoctorsApi(mockApiFetch) {
  const sourcePath = path.join(frontendRoot, "lib", "api", "doctors.ts");
  const tsSource = fs.readFileSync(sourcePath, "utf8");
  const { outputText } = ts.transpileModule(tsSource, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2020,
      esModuleInterop: true,
    },
  });

  const fakeModule = { exports: {} };
  const customRequire = (specifier) => {
    if (specifier === "@/lib/api/auth") {
      return { apiFetch: mockApiFetch };
    }
    return require(specifier);
  };

  const fn = new Function(
    "exports",
    "require",
    "module",
    "__filename",
    "__dirname",
    outputText
  );
  fn(
    fakeModule.exports,
    customRequire,
    fakeModule,
    sourcePath,
    path.dirname(sourcePath)
  );
  return fakeModule.exports;
}

function jsonResponse(status, body) {
  return {
    ok: status >= 200 && status < 300,
    status,
    async json() {
      return body;
    },
  };
}

test("listMyDoctorSlots returns slots on 200 and flags 401/403 cleanly", async () => {
  const calls = [];
  const api = loadDoctorsApi(async (url, init) => {
    calls.push({ url, init });
    if (calls.length === 1) {
      return jsonResponse(200, {
        slots: [{ id: 1, slot_start: "2027-02-01T09:00:00Z", slot_end: "2027-02-01T10:00:00Z" }],
      });
    }
    if (calls.length === 2) {
      return jsonResponse(401, { code: "not_authenticated", message: "Expired" });
    }
    return jsonResponse(403, { code: "forbidden", message: "Doctors only" });
  });

  const okRes = await api.listMyDoctorSlots();
  assert.equal(okRes.ok, true);
  assert.equal(okRes.slots.length, 1);
  assert.equal(calls[0].url, "/api/doctors/me/slots/");
  assert.equal(calls[0].init.method, "GET");

  const unauthRes = await api.listMyDoctorSlots();
  assert.equal(unauthRes.ok, false);
  assert.equal(unauthRes.unauthenticated, true);

  const forbiddenRes = await api.listMyDoctorSlots();
  assert.equal(forbiddenRes.ok, false);
  assert.equal(forbiddenRes.forbidden, true);
});

test("createMyDoctorSlot posts payload and surfaces overlapping_availability", async () => {
  const calls = [];
  const api = loadDoctorsApi(async (url, init) => {
    calls.push({ url, init });
    if (calls.length === 1) {
      return jsonResponse(201, {
        slot: { id: 5, slot_start: "2027-02-02T09:00:00Z", slot_end: "2027-02-02T10:00:00Z" },
      });
    }
    return jsonResponse(400, {
      code: "overlapping_availability",
      message: "Availability slots cannot overlap.",
    });
  });

  const created = await api.createMyDoctorSlot({
    slot_start: "2027-02-02T09:00:00Z",
    slot_end: "2027-02-02T10:00:00Z",
  });
  assert.equal(created.ok, true);
  assert.equal(created.slot.id, 5);
  assert.equal(calls[0].url, "/api/doctors/me/slots/");
  assert.equal(calls[0].init.method, "POST");

  const overlap = await api.createMyDoctorSlot({
    slot_start: "2027-02-02T09:30:00Z",
    slot_end: "2027-02-02T10:30:00Z",
  });
  assert.equal(overlap.ok, false);
  assert.equal(overlap.error.code, "overlapping_availability");
});

test("updateMyDoctorSlot and deleteMyDoctorSlot handle 200/204 and 404 slot_not_found", async () => {
  const calls = [];
  const api = loadDoctorsApi(async (url, init) => {
    calls.push({ url, init });
    if (init.method === "PATCH" && url.endsWith("/5/")) {
      return jsonResponse(200, {
        slot: { id: 5, slot_start: "2027-02-02T09:00:00Z", slot_end: "2027-02-02T10:30:00Z" },
      });
    }
    if (init.method === "DELETE" && url.endsWith("/5/")) {
      return jsonResponse(204, null);
    }
    return jsonResponse(404, {
      code: "slot_not_found",
      message: "Availability slot not found.",
    });
  });

  const updated = await api.updateMyDoctorSlot(5, {
    slot_end: "2027-02-02T10:30:00Z",
  });
  assert.equal(updated.ok, true);
  assert.equal(calls[0].url, "/api/doctors/me/slots/5/");
  assert.equal(calls[0].init.method, "PATCH");

  const deleted = await api.deleteMyDoctorSlot(5);
  assert.equal(deleted.ok, true);
  assert.equal(calls[1].url, "/api/doctors/me/slots/5/");
  assert.equal(calls[1].init.method, "DELETE");

  const missingDelete = await api.deleteMyDoctorSlot(999);
  assert.equal(missingDelete.ok, false);
  assert.equal(missingDelete.error.code, "slot_not_found");
});

test("DoctorAvailabilityManager and DoctorShell expose /doctor/availability without window.confirm", () => {
  const managerSrc = fs.readFileSync(
    path.join(frontendRoot, "components", "doctor", "DoctorAvailabilityManager.tsx"),
    "utf8"
  );
  const shellSrc = fs.readFileSync(
    path.join(frontendRoot, "components", "doctor", "DoctorShell.tsx"),
    "utf8"
  );
  const pageSrc = fs.readFileSync(
    path.join(frontendRoot, "app", "doctor", "availability", "page.tsx"),
    "utf8"
  );

  assert.match(shellSrc, /href:\s*"\/doctor\/availability"/);
  assert.match(pageSrc, /DoctorAvailabilityManager/);
  assert.match(managerSrc, /listMyDoctorSlots/);
  assert.match(managerSrc, /createMyDoctorSlot/);
  assert.match(managerSrc, /updateMyDoctorSlot/);
  assert.match(managerSrc, /deleteMyDoctorSlot/);
  assert.match(managerSrc, /Confirm remove/);
  assert.doesNotMatch(managerSrc, /window\.confirm/);
});

test("createMyDoctorSlot and updateMyDoctorSlot reject <45-min and past-time 400 responses", async () => {
  const api = loadDoctorsApi(async (_url, init) => {
    const payload = JSON.parse(init.body);
    if (payload.slot_start && Date.parse(payload.slot_start) <= Date.now()) {
      return jsonResponse(400, {
        code: "invalid_availability",
        message: "Availability slot start time must be in the future.",
      });
    }
    return jsonResponse(400, {
      code: "invalid_availability",
      message: "Each availability slot must be at least 45 minutes long.",
    });
  });

  const shortCreate = await api.createMyDoctorSlot({
    slot_start: "2027-02-05T09:00:00Z",
    slot_end: "2027-02-05T09:30:00Z",
  });
  assert.equal(shortCreate.ok, false);
  assert.equal(shortCreate.error.code, "invalid_availability");
  assert.match(shortCreate.error.message, /45 minutes/i);

  const pastCreate = await api.createMyDoctorSlot({
    slot_start: "2020-01-01T09:00:00Z",
    slot_end: "2020-01-01T10:00:00Z",
  });
  assert.equal(pastCreate.ok, false);
  assert.equal(pastCreate.error.code, "invalid_availability");
  assert.match(pastCreate.error.message, /future/i);

  const shortEdit = await api.updateMyDoctorSlot(5, {
    slot_start: "2027-02-05T09:00:00Z",
    slot_end: "2027-02-05T09:30:00Z",
  });
  assert.equal(shortEdit.ok, false);
  assert.equal(shortEdit.error.code, "invalid_availability");
});
