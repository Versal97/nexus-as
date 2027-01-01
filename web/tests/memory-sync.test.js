"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {
  mergeById,
  removeById,
  pendingLocalItems,
  remoteItems,
} = require("../memory-sync.js");

test("mergeById appends unseen page records without duplicates", () => {
  const merged = mergeById(
    [{ id: "10", content: "newest" }, { id: "local-a", content: "device-only" }],
    [{ id: "10", content: "updated" }, { id: "9", content: "older" }],
  );
  assert.deepEqual(merged, [
    { id: "10", content: "updated" },
    { id: "local-a", content: "device-only" },
    { id: "9", content: "older" },
  ]);
});

test("pendingLocalItems excludes facts already present in cloud pages", () => {
  const pending = pendingLocalItems([
    { id: "12", content: "  Рабочий факт " },
    { id: "local-a", content: "рабочий факт" },
    { id: "local-b", content: "Уникальный локальный факт" },
  ]);
  assert.deepEqual(pending.map(item => item.id), ["local-b"]);
});

test("remoteItems separates local-only facts from cloud records", () => {
  const items = [
    { id: "20", content: "cloud newest" },
    { id: "local-a", content: "device fact" },
    { id: "19", content: "cloud older" },
  ];
  assert.deepEqual(remoteItems(items).map(item => item.id), ["20", "19"]);
});

test("removeById removes only the selected entry and preserves other local facts", () => {
  const items = [
    { id: "20", content: "cloud" },
    { id: "local-a", content: "first local" },
    { id: "local-b", content: "second local" },
  ];
  assert.deepEqual(removeById(items, "20").map(item => item.id), ["local-a", "local-b"]);
  assert.deepEqual(removeById(items, "local-a").map(item => item.id), ["20", "local-b"]);
});
