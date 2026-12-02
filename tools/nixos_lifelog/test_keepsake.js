const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const page = fs.readFileSync(path.join(__dirname, "keepsake/index.html"), "utf8");
const script = page.match(/<script>([\s\S]*?)<\/script>/)[1];
const learnPage = fs.readFileSync(path.join(__dirname, "keepsake/learn.html"), "utf8");
const learnScript = learnPage.match(/<script>([\s\S]*?)<\/script>/)[1];

function render(hash) {
  const elements = {};
  for (const id of ["encounter", "missing", "generation", "tag", "encounter-id", "headline"]) {
    elements[id] = { hidden: true, textContent: "" };
  }
  elements.links = Array.from({ length: 6 }, () => ({ hash: "" }));
  vm.runInNewContext(script, {
    location: { hash },
    document: {
      getElementById: (id) => elements[id],
      querySelectorAll: () => elements.links,
    },
  });
  return elements;
}

test("valid generation link shows its specific result", () => {
  const result = render("#1.0123456789abcdef.2.MET.OK");
  assert.equal(result.encounter.hidden, false);
  assert.equal(result.missing.hidden, true);
  assert.equal(result.generation.textContent, "Generation 2");
  assert.equal(result.tag.textContent, "Person · OK");
  assert.equal(result.headline.textContent, "We met.");
  assert.equal(result["encounter-id"].textContent, "0123456789abcdef");
  assert.equal(result.links[0].hash, "#1.0123456789abcdef.2.MET.OK");
  assert.equal(result.links[4].hash, "#1.0123456789abcdef.2.MET.OK");
});

test("non-person categories have clear labels and appropriate headlines", () => {
  for (const [category, label, headline] of [
    ["ORG", "Organization", "A connection, kept."],
    ["SES", "Session", "A session, kept."],
    ["SWG", "Swag / Coffee", "A find, kept."],
  ]) {
    const result = render(`#1.0123456789abcdef.2.${category}.OK`);
    assert.equal(result.tag.textContent, `${label} · OK`);
    assert.equal(result.headline.textContent, headline);
  }
});

test("malformed and unsupported links do not display an encounter", () => {
  for (const hash of ["", "#1.0123456789abcdef.1.MET.A", "#1.0123456789abcdef.1.MET.TOOLONG",
    "#1.0123456789abcdef.1.toString.AA", "#2.0123456789abcdef.1.MET.AA"]) {
    const result = render(hash);
    assert.equal(result.encounter.hidden, true);
    assert.equal(result.missing.hidden, false);
    assert.equal(result.links[0].hash, "");
  }
});

test("the learning page preserves the keepsake link when navigating back", () => {
  const links = [{ hash: "" }, { hash: "" }, { hash: "" }];
  const hash = "#1.0123456789abcdef.2.MET.OK";
  vm.runInNewContext(learnScript, {
    location: { hash },
    document: { querySelectorAll: () => links },
  });
  assert.equal(links[0].hash, hash);
  assert.equal(links[1].hash, hash);
  assert.equal(links[2].hash, hash);
});
