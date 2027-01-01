"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const appSource = fs.readFileSync(path.join(__dirname, "..", "app.js"), "utf8");
const marker = "const memorySync = (() => {";
const start = appSource.indexOf(marker);
assert.notEqual(start, -1, "app.js must contain the tested memorySync helper");
const endMarker = "})();";
const end = appSource.indexOf(endMarker, start);
assert.notEqual(end, -1, "memorySync helper must be closed");
const context = {};
vm.runInNewContext(
  appSource.slice(start, end + endMarker.length) + "\nglobalThis.__memorySync = memorySync;",
  context,
);
const memorySync = context.__memorySync;
const plain = value => JSON.parse(JSON.stringify(value));

test("mergeById appends unseen page records without duplicates", () => {
  const merged = memorySync.mergeById(
    [{ id: "10", content: "newest" }, { id: "local-a", content: "device-only" }],
    [{ id: "10", content: "updated" }, { id: "9", content: "older" }],
  );
  assert.deepEqual(plain(merged), [
    { id: "10", content: "updated" },
    { id: "local-a", content: "device-only" },
    { id: "9", content: "older" },
  ]);
});

test("pendingLocalItems excludes facts already present in all cloud pages", () => {
  const pending = memorySync.pendingLocalItems([
    { id: "12", content: "  Рабочий факт " },
    { id: "local-a", content: "рабочий факт" },
    { id: "local-b", content: "Уникальный локальный факт" },
  ]);
  assert.deepEqual(plain(pending).map(item => item.id), ["local-b"]);
});

test("pendingLocalItems deduplicates repeated local facts", () => {
  const pending = memorySync.pendingLocalItems([
    { id: "local-a", content: "Один и тот же факт" },
    { id: "local-b", content: "  один и тот же факт " },
    { id: "local-c", content: "Другой факт" },
  ]);
  assert.deepEqual(plain(pending).map(item => item.id), ["local-a", "local-c"]);
});

test("removeLocalContent clears local duplicates only after a successful cloud write", () => {
  const items = [
    { id: "local-a", content: "same fact" },
    { id: "local-b", content: " SAME FACT " },
    { id: "local-c", content: "other fact" },
    { id: "30", content: "same fact" },
  ];
  assert.deepEqual(
    plain(memorySync.removeLocalContent(items, "Same Fact")).map(item => item.id),
    ["local-c", "30"],
  );
});

test("remoteItems separates local-only facts from cloud records", () => {
  const items = [
    { id: "20", content: "cloud newest" },
    { id: "local-a", content: "device fact" },
    { id: "19", content: "cloud older" },
  ];
  assert.deepEqual(plain(memorySync.remoteItems(items)).map(item => item.id), ["20", "19"]);
});

test("local offline cache keeps up to 500 pending facts", () => {
  const items = Array.from({ length: 503 }, (_, index) => ({
    id: "local-" + index,
    content: "offline fact " + index,
  }));
  const retained = memorySync.limitLocalCache(items);
  assert.equal(retained.length, 500);
  assert.equal(retained[0].id, "local-0");
  assert.equal(retained[499].id, "local-499");
});

test("removeById preserves all unrelated local facts", () => {
  const items = [
    { id: "20", content: "cloud" },
    { id: "local-a", content: "first local" },
    { id: "local-b", content: "second local" },
  ];
  assert.deepEqual(plain(memorySync.removeById(items, "20")).map(item => item.id), ["local-a", "local-b"]);
  assert.deepEqual(plain(memorySync.removeById(items, "local-a")).map(item => item.id), ["20", "local-b"]);
});
