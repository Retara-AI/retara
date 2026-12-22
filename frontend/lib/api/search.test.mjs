import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import test from "node:test";

// Node doesn't resolve the Next.js alias. Keep the real session/redirect logic.
const hooks = registerHooks({
  resolve(specifier, context, nextResolve) {
    return nextResolve(specifier === "@/lib/api/auth" ? "./auth.ts" : specifier, context);
  },
});
const { getDoctorDetail, searchDoctors, searchClinics } = await import("./search.ts");
hooks.deregister();

const doctor = {
  id: 42, full_name: "Dr. Example", clinic_id: 7, clinic_name: "Example Clinic",
  specialty: "Retina", city: "Lahore", consultation_fee: "1250.50", fee: "1250.50",
  experience_years: 8, bio: "Example biography.", availability: [], is_active: true,
};

test("detail uses the selected ID and a fresh authenticated GET", async (t) => {
  const request = t.mock.method(globalThis, "fetch", async () => Response.json({ doctor }));
  const { signal } = new AbortController();
  assert.deepEqual(await getDoctorDetail("42", signal), doctor);
  assert.equal(request.mock.callCount(), 1);
  const [url, options] = request.mock.calls[0].arguments;
  assert.equal(url, "/api/doctors/42/");
  assert.equal(options.method, "GET");
  assert.equal(options.credentials, "include");
  assert.equal(options.cache, "no-store");
  assert.equal(options.signal, signal);
});

test("invalid profile IDs never reach the API", async (t) => {
  const request = t.mock.method(globalThis, "fetch", async () => Response.json({ doctor }));
  for (const id of ["", "0", "-1", "42/other", "9007199254740992"]) {
    assert.equal(await getDoctorDetail(id, new AbortController().signal), null);
  }
  assert.equal(request.mock.callCount(), 0);
});

test("a different doctor or invalid schedule cannot be shown as the selected profile", async (t) => {
  for (const invalid of [{ ...doctor, id: 43 }, { ...doctor, availability: null }]) {
    const request = t.mock.method(globalThis, "fetch", async () => Response.json({ doctor: invalid }));
    await assert.rejects(getDoctorDetail("42", new AbortController().signal), /Invalid doctor profile/);
    request.mock.restore();
  }
});

for (const [status, code, destination] of [
  [401, "not_authenticated", "/login?reason=expired"],
  [403, "password_change_required", "/change-password"],
  [403, "forbidden", null],
]) {
  test(`detail handles ${status} ${code}`, async (t) => {
    const replace = t.mock.fn();
    globalThis.window = { location: { pathname: "/dashboard/patient/doctors/42", replace } };
    t.after(() => { delete globalThis.window; });
    t.mock.method(globalThis, "fetch", async () => Response.json({ code }, { status }));
    await assert.rejects(getDoctorDetail("42", new AbortController().signal), /Could not load/);
    assert.deepEqual(replace.mock.calls.map((call) => call.arguments), destination ? [[destination]] : []);
  });
}

test("404 means missing profile, while search reports an invalid page", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response(null, { status: 404 }));
  assert.equal(await getDoctorDetail("42", new AbortController().signal), null);
  const page = await searchDoctors({ page: 3 });
  assert.equal(page.invalidPage, true);
});

test("server and network failures reject; a fresh request can recover", async (t) => {
  const request = t.mock.method(globalThis, "fetch", async () => Response.json({ doctor }));
  request.mock.mockImplementationOnce(async () => new Response("Unavailable", { status: 503 }), 0);
  request.mock.mockImplementationOnce(async () => { throw new TypeError("offline"); }, 1);
  const load = () => getDoctorDetail("42", new AbortController().signal);
  await assert.rejects(load(), /Could not load/);
  await assert.rejects(load(), /offline/);
  assert.deepEqual(await load(), doctor);
  assert.equal(request.mock.callCount(), 3);
});

test("doctor and clinic searches send the applied filters and page without changing them", async (t) => {
  const filters = Object.freeze({ q: " Eye & Care ", name: "Example", city: "Lahore", specialty: "Retina", page: 2 });
  const page = { count: 11, next: null, previous: "?page=1", results: [doctor] };
  const request = t.mock.method(globalThis, "fetch", async () => Response.json(page));
  assert.deepEqual(await searchDoctors(filters), { ok: true, data: page });
  await searchClinics(filters);
  const paths = request.mock.calls.map(({ arguments: [path] }) => {
    const url = new URL(path, "https://example.test");
    assert.deepEqual(Object.fromEntries(url.searchParams), { ...filters, q: "Eye & Care", page: "2" });
    return url.pathname;
  });
  assert.deepEqual(paths, ["/api/doctors/", "/api/clinics/"]);
});
