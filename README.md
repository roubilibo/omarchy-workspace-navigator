# Workspace Navigator

Workspace navigation panel for Omarchy Shell with live Hyprland window
thumbnails.



https://github.com/user-attachments/assets/0df6a9ee-ff00-40c7-9eb1-ff119a4b6a82





## Features

- Mission Control overview with a horizontal workspace strip and one large preview of the selected workspace.
- The strip follows Omarchy's per-monitor workspace blocks and local slot numbers. It starts with five slots; use `Add workspace` to add slots up to ten. Workspaces visiting from another block appear after a gap.
- Workspace previews update live while the overview is open.
- Live thumbnails showing each window's layout.
- Left-click a workspace to enter it.
- Left-click a window thumbnail to focus it.
- Right-click a workspace for rename, persistence, move, and delete actions.
- Drag windows between workspaces while preserving their floating or tiled state. A tiled window becomes floating during the drag so the remaining tiles can reflow, then returns to tiling when released. Overview previews follow the reflow, and at least half of a dragged window stays visible near workspace edges.
- A dragged window keeps its size inside the large preview and shrinks after the pointer crosses the preview's top edge toward the strip. It returns to its original size when the pointer re-enters the preview. Drags between strip thumbnails keep their size.
- Drop a tiled window on another tiled window in the same workspace to swap their layout positions.
- Delete empty workspaces added beyond the first five.
- Alt+Tab switcher with live window previews.
- Alt+Tab previews preserve each window's original aspect ratio.
- Alt+Tab cards adapt to the display, with the bottom row holding the larger share up to 10 windows; larger sets wrap into a vertically scrollable grid.
- Alt+Tab scope can be limited to the current workspace or include all workspaces.
- Keyboard navigation with arrows, `H/J/K/L`, `Tab`, and `Enter`.

## Settings

Alt+Tab scope is configured in
`${XDG_CONFIG_HOME:-~/.config}/omarchy/workspace-navigator.json`. Create the file
with one of these values:

```json
{ "altTabScope": "workspace" }
```

This selects the current workspace. New installs use this scope by default.
Existing installs with a saved scope keep using it while this file omits the
`altTabScope` key. To include windows from every workspace, use:

```json
{ "altTabScope": "all" }
```

Restart `omarchy-shell` after changing the file. The former settings screen is
read-only and shows the file path and accepted values. Workspace slot
membership is stored separately in
`~/.local/state/omarchy/settings/workspace-navigator.json`.

The overview follows `Appearance → Windows → Window Opacity`: backdrop blur is
enabled only in Glassy mode, and disabled in Opaque or Transparent mode.

Horizontal two-finger touchpad swipes move through the workspace strip.

### Mouse behavior

- Click a workspace card to focus it.
- Click a window thumbnail to focus that window.
- Drag a floating thumbnail to reposition it, or drag any thumbnail to another workspace to move it.
- Tiled windows become floating during a drag so other windows can reflow, then return to tiling when released. Drop one on another tiled thumbnail in the same workspace to swap their layout positions. At least half of the dragged window stays visible near workspace edges.
- Right-click a workspace card to open its action menu.

The configuration help card can also be opened directly with:

```bash
omarchy-shell roubilibo.workspace-navigator settings
```

### Development drag logs

To trace overview drag and drop behavior, temporarily set `debugDrag` to
`true` near the top of `src/Panel.qml`. The plugin emits structured lines with
the `[workspace-navigator][drag]` prefix to the `omarchy-shell` process log.
Pointer and drop-area position events are rate-limited to one line per event
type every 100 ms. While a drag is active, the plugin samples
`hyprctl clients -j` every 100 ms to update preview geometry; with `debugDrag`
enabled, it also logs the compositor-reported position, the most recently
requested position, and their difference. Set `debugDrag` back to `false`
after collecting a trace.

### Alt+Tab

The local Hyprland binding replaces Omarchy's default Alt+Tab actions with the
Workspace Navigator preview switcher. Hold Alt, press Tab to cycle, and release
Alt to focus the highlighted window. Esc cancels the switcher.

## Install

```bash
omarchy plugin add https://github.com/roubilibo/omarchy-workspace-navigator.git --enable --yes
install -Dm755 ~/.config/omarchy/plugins/roubilibo.workspace-navigator/bin/omarchy ~/.local/bin/omarchy
```

The second command installs a user-level dispatcher wrapper. It forwards
ordinary Omarchy commands and synchronizes this plugin's Hyprland bindings when
it is enabled, disabled, updated, or removed. Use `omarchy plugin enable`,
`disable`, `update`, and `remove` through the wrapper. After a successful
uninstall, it removes a Setup menu entry left by older plugin versions and the
managed keybinding loader, then removes itself so the packaged Omarchy
dispatcher is used normally.

## Dependencies

Requires Omarchy Shell 4.5 or newer, Hyprland with `hyprctl`, and Python 3.
These are included in a standard Omarchy installation; no extra packages are
needed.

When enabled, the plugin adds its managed loader block to
`~/.config/hypr/bindings.lua` and reloads Hyprland if the file changes. It
backs up an existing bindings file before editing it. The dispatcher wrapper
reloads Hyprland after this plugin is enabled or disabled, restoring Omarchy's
default shortcuts when the plugin is off.

The overview follows Omarchy's selected language live. English and Indonesian
catalogs are included; other languages use the English fallback.

The source is organized by responsibility: `src/Panel.qml` coordinates plugin
state, reusable QML UI lives in `src/components/`, and shared JavaScript logic
lives in `src/lib/`. The Hyprland binding source is in `hypr/`; only its small
loader block is added to `bindings.lua`. The bounded, no-follow config-file
helper is in `bin/`. The plugin reloads Hyprland automatically when it adds or
repairs the block.

The plugin can also be opened directly without a keybinding:

```bash
omarchy-shell shell toggle roubilibo.workspace-navigator
```

Update the plugin and reinstall the dispatcher wrapper so uninstall uses the
current cleanup code.

```bash
omarchy plugin update roubilibo.workspace-navigator &&
  install -Dm755 ~/.config/omarchy/plugins/roubilibo.workspace-navigator/bin/omarchy ~/.local/bin/omarchy
```

To remove it:

```bash
omarchy plugin remove roubilibo.workspace-navigator --yes
```

The plugin uses compositor-backed previews only. It does not save screenshots,
access the network, or use privilege escalation. Omarchy plugins run as
unsandboxed code inside `omarchy-shell`; only install repositories you trust.

## License

MIT
