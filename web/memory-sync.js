(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.VersalMemorySync = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  function normalizedContent(item) {
    return String(item && item.content || "").trim().toLocaleLowerCase("ru-RU");
  }

  function isLocal(item) {
    return String(item && item.id || "").startsWith("local-");
  }

  function mergeById(existing, incoming) {
    const merged = [];
    const positions = new Map();
    for (const item of [...(existing || []), ...(incoming || [])]) {
      if (!item || item.id === undefined || item.id === null) continue;
      const key = String(item.id);
      if (positions.has(key)) {
        merged[positions.get(key)] = item;
      } else {
        positions.set(key, merged.length);
        merged.push(item);
      }
    }
    return merged;
  }

  function removeById(items, id) {
    const key = String(id);
    return (items || []).filter(item => String(item && item.id) !== key);
  }

  function pendingLocalItems(items) {
    const known = new Set(
      (items || []).filter(item => !isLocal(item)).map(normalizedContent).filter(Boolean)
    );
    return (items || []).filter(item => {
      const content = normalizedContent(item);
      return isLocal(item) && content && !known.has(content);
    });
  }

  function remoteItems(items) {
    return (items || []).filter(item => !isLocal(item));
  }

  return Object.freeze({ mergeById, removeById, pendingLocalItems, remoteItems });
});
