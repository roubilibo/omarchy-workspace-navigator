.pragma library

function parseAltTabScope(raw) {
  var config
  try {
    config = JSON.parse(String(raw || "{}"))
  } catch (e) {
    return { ok: false, hasScope: false, scope: "workspace", validScope: false }
  }

  if (!config || typeof config !== "object" || Array.isArray(config))
    return { ok: false, hasScope: false, scope: "workspace", validScope: false }

  if (!Object.prototype.hasOwnProperty.call(config, "altTabScope"))
    return { ok: true, hasScope: false, scope: "workspace", validScope: true }

  var validScope = config.altTabScope === "all" || config.altTabScope === "workspace"
  return {
    ok: true,
    hasScope: true,
    scope: validScope ? config.altTabScope : "workspace",
    validScope: validScope
  }
}
