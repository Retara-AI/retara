import assert from "node:assert/strict";
import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const ts = require("typescript");
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, "..");

function loadMedicalDisclaimer() {
  const sourcePath = path.join(
    frontendRoot,
    "components",
    "common",
    "MedicalDisclaimer.tsx"
  );
  const tsxSource = fs.readFileSync(sourcePath, "utf8");
  const { outputText } = ts.transpileModule(tsxSource, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      jsx: ts.JsxEmit.ReactJSX,
      target: ts.ScriptTarget.ES2020,
      esModuleInterop: true,
    },
  });

  const cssModuleMock = new Proxy(
    {},
    {
      get: (_target, prop) => String(prop),
    }
  );

  function MockLink({ href, className, children }) {
    return React.createElement("a", { href, className }, children);
  }

  const moduleExports = {};
  const fakeModule = { exports: moduleExports };
  const customRequire = (specifier) => {
    if (specifier === "next/link") {
      return { __esModule: true, default: MockLink };
    }
    if (specifier.endsWith(".module.css")) {
      return { __esModule: true, default: cssModuleMock };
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
  fn(fakeModule.exports, customRequire, fakeModule, sourcePath, path.dirname(sourcePath));
  return fakeModule.exports.MedicalDisclaimer;
}

const MedicalDisclaimer = loadMedicalDisclaimer();

test("renders accessible non-diagnostic copy and licensed professional advice", () => {
  const html = renderToStaticMarkup(React.createElement(MedicalDisclaimer));

  assert.match(html, /<aside[^>]*role="note"/);
  assert.match(html, /aria-label="Medical disclaimer"/);
  assert.match(html, /Preliminary screening only — not a medical diagnosis/);
  assert.match(html, /does not provide a medical diagnosis, prescription, or treatment dose/i);
  assert.match(html, /consult a licensed healthcare professional/i);
  assert.doesNotMatch(html, /\/dashboard\/patient\/doctors/);
});

test("supports inline, banner, and print variants plus optional specialist link and className", () => {
  for (const variant of ["inline", "banner", "print"]) {
    const html = renderToStaticMarkup(
      React.createElement(MedicalDisclaimer, {
        variant,
        showSpecialistLink: true,
        className: "custom-marker",
      })
    );
    assert.ok(
      html.includes(`class="disclaimer ${variant} custom-marker"`),
      `Expected variant class "${variant}" in rendered HTML: ${html}`
    );
    assert.match(html, /href="\/dashboard\/patient\/doctors"/);
    assert.match(html, /Find a licensed eye specialist/);
  }
});

test("includes @media print rules to keep disclaimer visible and unclipped", () => {
  const cssPath = path.join(
    frontendRoot,
    "components",
    "common",
    "MedicalDisclaimer.module.css"
  );
  const css = fs.readFileSync(cssPath, "utf8");

  assert.match(css, /@media print\s*\{/);
  assert.match(css, /display:\s*flex\s*!important/);
  assert.match(css, /visibility:\s*visible\s*!important/);
  assert.match(css, /break-inside:\s*avoid/);
  assert.match(css, /page-break-inside:\s*avoid/);
  assert.match(css, /print-color-adjust:\s*exact/);
});

test("is integrated into PatientScreeningFlow result step and PatientDashboard", () => {
  const flowPath = path.join(
    frontendRoot,
    "components",
    "patient",
    "PatientScreeningFlow.tsx"
  );
  const dashboardPath = path.join(
    frontendRoot,
    "components",
    "patient",
    "PatientDashboard.tsx"
  );

  const flowSrc = fs.readFileSync(flowPath, "utf8");
  const dashboardSrc = fs.readFileSync(dashboardPath, "utf8");

  assert.match(
    flowSrc,
    /import\s*\{\s*MedicalDisclaimer\s*\}\s*from\s*"@\/components\/common\/MedicalDisclaimer"/
  );
  assert.match(flowSrc, /<MedicalDisclaimer\s+variant="banner"\s+showSpecialistLink\s*\/>/);

  assert.match(
    dashboardSrc,
    /import\s*\{\s*MedicalDisclaimer\s*\}\s*from\s*"@\/components\/common\/MedicalDisclaimer"/
  );
  assert.match(
    dashboardSrc,
    /<MedicalDisclaimer\s+variant="banner"\s+showSpecialistLink\s*\/>/
  );
});
