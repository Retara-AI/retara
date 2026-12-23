import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import test from "node:test";

// Resolve the Next.js alias for Node's test runner and exercise the real apiFetch.
const hooks = registerHooks({
  resolve(specifier, context, nextResolve) {
    return nextResolve(specifier === "@/lib/api/auth" ? "./auth.ts" : specifier, context);
  },
});
const { requestPatientProfile } = await import("./patients.ts");
hooks.deregister();

const url = "/api/patients/me/profile/";
const initial = {
  full_name: "Pat Example", date_of_birth: null, age: null, gender: "", phone: "", city: "",
  diabetes: null, hypertension: null, allergies: "", medications: "", health_notes: "",
};

test("load uses the current session and bypasses cached profile data", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json({ patient: initial }));
  assert.deepEqual(await requestPatientProfile(), { ok: true, patient: initial });
  const [path, options] = fetch.mock.calls[0].arguments;
  assert.equal(path, url);
  assert.equal(options.method, "GET");
  assert.equal(options.cache, "no-store");
  assert.equal(options.credentials, "include");
});

test("PATCH sends only edits and returns the server's name and calculated age", async (t) => {
  globalThis.document = { cookie: "csrftoken=fictional" };
  t.after(() => { delete globalThis.document; });
  const changes = { full_name: "Sam Example", date_of_birth: "2000-02-29" };
  const patient = { ...initial, ...changes, age: 26 };
  const fetch = t.mock.method(globalThis, "fetch", async (path) =>
    path === "/api/auth/csrf/" ? new Response(null, { status: 204 }) : Response.json({ patient }));
  assert.deepEqual(await requestPatientProfile(changes), { ok: true, patient });
  const [path, options] = fetch.mock.calls.at(-1).arguments;
  assert.equal(path, url);
  assert.equal(options.method, "PATCH");
  assert.equal(options.credentials, "include");
  assert.equal(options.headers.get("Content-Type"), "application/json");
  assert.equal(options.headers.get("X-CSRFToken"), "fictional");
  assert.deepEqual(JSON.parse(options.body), changes);
});

test("validation errors retain field messages and allow retrying the same edits", async (t) => {
  const fields = { city: ["Check the city."] };
  const changes = Object.freeze({ city: "York" });
  const patient = { ...initial, ...changes };
  let attempts = 0;
  t.mock.method(globalThis, "fetch", async (path) => {
    if (path !== url) return new Response(null, { status: 204 });
    if (++attempts === 1) return Response.json({ fields, message: "Invalid." }, { status: 400 });
    return Response.json({ patient });
  });
  assert.deepEqual(await requestPatientProfile(changes), { ok: false, fields, message: "Invalid." });
  assert.deepEqual(await requestPatientProfile(changes), { ok: true, patient });
});

test("distinguish expired sessions, denied access, invalid responses and offline saves", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch");
  for (const [status, message] of [
    [401, /session expired/i], [403, /denied/i], [500, /unable to load/i], [200, /unable to load/i],
  ]) {
    fetch.mock.mockImplementation(async () => new Response("unexpected", { status }));
    const result = await requestPatientProfile();
    assert.equal(result.ok, false);
    assert.match(result.message, message);
  }
  fetch.mock.mockImplementation(async () => { throw new TypeError("offline"); });
  const result = await requestPatientProfile({ city: "York" });
  assert.equal(result.ok, false);
  assert.match(result.message, /save.*connection/i);
});

test("normalizes missing optional health info fields safely", async (t) => {
  t.mock.method(globalThis, "fetch", async () =>
    Response.json({
      patient: {
        full_name: "Pat Example",
        date_of_birth: null,
        age: null,
        gender: "",
        phone: "",
        city: "",
      },
    })
  );
  const result = await requestPatientProfile();
  assert.deepEqual(result, { ok: true, patient: initial });
});
