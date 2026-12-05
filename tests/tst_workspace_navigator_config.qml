import QtTest
import "../src/lib/WorkspaceNavigatorConfig.js" as PluginConfig

TestCase {
  name: "WorkspaceNavigatorConfig"

  function test_acceptsAllWorkspaceScope() {
    var result = PluginConfig.parseAltTabScope('{"altTabScope":"all"}')
    verify(result.ok)
    verify(result.hasScope)
    verify(result.validScope)
    compare(result.scope, "all")
  }

  function test_acceptsCurrentWorkspaceScope() {
    var result = PluginConfig.parseAltTabScope('{"altTabScope":"workspace"}')
    verify(result.ok)
    verify(result.hasScope)
    verify(result.validScope)
    compare(result.scope, "workspace")
  }

  function test_missingScopeUsesCurrentWorkspaceDefault() {
    var result = PluginConfig.parseAltTabScope('{"unrelated":true}')
    verify(result.ok)
    verify(!result.hasScope)
    compare(result.scope, "workspace")
  }

  function test_invalidScopeFallsBackToCurrentWorkspace() {
    var result = PluginConfig.parseAltTabScope('{"altTabScope":"monitor"}')
    verify(result.ok)
    verify(result.hasScope)
    verify(!result.validScope)
    compare(result.scope, "workspace")
  }

  function test_rejectsInvalidJsonAndNonObjects() {
    verify(!PluginConfig.parseAltTabScope("{").ok)
    verify(!PluginConfig.parseAltTabScope("[]").ok)
  }
}
