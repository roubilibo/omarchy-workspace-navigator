-- Workspace Navigator keybindings for Hyprland configured in Lua.
--
-- Load this file from ~/.config/hypr/bindings.lua with the small loader block
-- documented in README.md. The loader intentionally points into this plugin
-- directory so the binding implementation can be updated with the plugin.
--
-- Loading it twice in one Lua state is a no-op. The snippet does not retain
-- Hyprland objects or tear them down; a fresh Hyprland Lua state picks up an
-- updated plugin file on the next config reload.

if rawget(_G, "__workspace_navigator") then
  return true
end

-- Omarchy installs plugins under ~/.config/omarchy/plugins. If the plugin is
-- disabled or removed from shell.json, leave Omarchy's default bindings alone.
local function enabled()
  local file = io.open((os.getenv("HOME") or "") .. "/.config/omarchy/shell.json", "r")
  if not file then return false end
  local text = file:read("a") or ""
  file:close()
  return text:find('"id"%s*:%s*"roubilibo%.workspace%-navigator"') ~= nil
end

if not enabled() then
  return false
end

_G.__workspace_navigator = true

hl.define_submap("workspace_navigator", function()
  hl.bind("CTRL + ALT + ESCAPE", function()
    hl.dispatch(hl.dsp.submap("reset"))
    hl.exec_cmd("omarchy-shell shell toggle roubilibo.workspace-navigator")
  end, {
    description = "Workspace Navigator: emergency exit modal input",
  })
  hl.bind("catchall", function() end, { non_consuming = true })
end)

hl.unbind("SUPER + TAB")
o.bind("SUPER + TAB", "Workspace Navigator",
  "omarchy-shell shell toggle roubilibo.workspace-navigator")

hl.unbind("ALT + TAB")
hl.unbind("ALT + SHIFT + TAB")
_G.__workspace_navigator_alt_tab_pending = false
hl.bind("ALT + TAB", function()
  _G.__workspace_navigator_alt_tab_pending = true
  hl.exec_cmd([[omarchy-shell shell summon roubilibo.workspace-navigator '{"mode":"alt-tab-next"}']])
end, { description = "Workspace Navigator: next window" })
hl.bind("ALT + SHIFT + TAB", function()
  _G.__workspace_navigator_alt_tab_pending = true
  hl.exec_cmd([[omarchy-shell shell summon roubilibo.workspace-navigator '{"mode":"alt-tab-previous"}']])
end, { description = "Workspace Navigator: previous window" })

hl.unbind("ALT")
-- XKB keycodes for Alt_L and Alt_R. Raw key events avoid Hyprland 0.57.2's
-- missed modifier-only release when Tab is still held.
local altKeysDown = {}
hl.on("input.keyboard.key", function(keycode, _, state)
  if keycode ~= 64 and keycode ~= 108 then return end
  altKeysDown[keycode] = state ~= 0

  if state ~= 0
    or altKeysDown[64]
    or altKeysDown[108]
    or not _G.__workspace_navigator_alt_tab_pending then
    return
  end

  _G.__workspace_navigator_alt_tab_pending = false
  hl.exec_cmd("omarchy-shell roubilibo.workspace-navigator altTabCommit")
end)

return true
