const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const page = fs.readFileSync(path.join(__dirname, "keepsake/index.html"), "utf8");
const script = page.match(/<script>([\s\S]*?)<\/script>/)[1];
const learnPage = fs.readFileSync(path.join(__dirname, "keepsake/learn.html"), "utf8");
const learnScript = learnPage.match(/<script>([\s\S]*?)<\/script>/)[1];

test("keepsake links to Chantal's LinkedIn profile", () => {
  assert.match(page, /href="https:\/\/www\.linkedin\.com\/in\/chantal-shirley-dartmouth14"/);
});

async function render(hash, fetchIndex = async () => ({ ok: true, json: async () => ({
  version: 1, encounters: [],
}) })) {
  const elements = {};
  for (const id of ["encounter", "missing", "generation", "tag", "encounter-id", "headline",
    "build-status", "build-link"]) {
    elements[id] = { hidden: true, textContent: "" };
  }
  elements.links = Array.from({ length: 6 }, () => ({ hash: "" }));
  await vm.runInNewContext(script, {
    location: { hash },
    fetch: fetchIndex,
    console: { error() {} },
    document: {
      getElementById: (id) => elements[id],
      querySelectorAll: () => elements.links,
    },
  });
  return elements;
}

test("valid generation link shows its specific result", async () => {
  const result = await render("#1.0123456789abcdef.2.MET.OK");
  assert.equal(result.encounter.hidden, false);
  assert.equal(result.missing.hidden, true);
  assert.equal(result.generation.textContent, "Generation 2");
  assert.equal(result.tag.textContent, "Person · OK");
  assert.equal(result.headline.textContent, "We met.");
  assert.equal(result["encounter-id"].textContent, "0123456789abcdef");
  assert.equal(result.links[0].hash, "#1.0123456789abcdef.2.MET.OK");
  assert.equal(result.links[4].hash, "#1.0123456789abcdef.2.MET.OK");
  assert.equal(result["build-status"].textContent, "No published Nix build found for this keepsake.");
  assert.equal(result["build-link"].hidden, true);
});

test("non-person categories have clear labels and appropriate headlines", async () => {
  for (const [category, label, headline] of [
    ["ORG", "Organization", "A connection, kept."],
    ["SES", "Session", "A session, kept."],
    ["SWG", "Swag / Coffee", "A find, kept."],
  ]) {
    const result = await render(`#1.0123456789abcdef.2.${category}.OK`);
    assert.equal(result.tag.textContent, `${label} · OK`);
    assert.equal(result.headline.textContent, headline);
  }
});

test("malformed and unsupported links do not display an encounter", async () => {
  for (const hash of ["", "#1.0123456789abcdef.1.MET.A", "#1.0123456789abcdef.1.MET.TOOLONG",
    "#1.0123456789abcdef.1.toString.AA", "#2.0123456789abcdef.1.MET.AA"]) {
    const result = await render(hash, () => { throw new Error("must not fetch"); });
    assert.equal(result.encounter.hidden, true);
    assert.equal(result.missing.hidden, false);
    assert.equal(result.links[0].hash, "");
  }
});

test("build link requires an exact encounter match and a safe generation page", async () => {
  const hash = "#1.0123456789abcdef.2.MET.OK";
  const entry = { id: "0123456789abcdef", generation: 2, category: "MET", tag: "OK",
    page: "generation-2-abcdef12.html" };
  const index = (item) => async () => ({ ok: true, json: async () => ({
    version: 1, encounters: [item],
  }) });
  const found = await render(hash, index(entry));
  assert.equal(found["build-link"].hidden, false);
  assert.equal(found["build-link"].href, "preview/generation-2-abcdef12.html" + hash);
  assert.equal(found["build-status"].textContent, "A Nix-built generation is available.");
  for (const altered of [
    { tag: "NO" }, { category: "ORG" }, { generation: 3 }, { id: "fedcba9876543210" },
    { page: "../generation-2-abcdef12.html" }, { page: "generation-3-abcdef12.html" },
  ]) {
    const result = await render(hash, index({ ...entry, ...altered }));
    assert.equal(result["build-link"].hidden, true);
  }
});

test("build lookup errors do not claim a match", async () => {
  const hash = "#1.0123456789abcdef.2.MET.OK";
  for (const fetchIndex of [
    async () => { throw new Error("offline"); },
    async () => ({ ok: false }),
    async () => ({ ok: true, json: async () => ({ version: 2, encounters: [] }) }),
  ]) {
    const result = await render(hash, fetchIndex);
    assert.equal(result["build-link"].hidden, true);
    assert.equal(result["build-status"].textContent, "Build lookup unavailable. Try again later.");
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
