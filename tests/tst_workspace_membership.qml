import QtTest
import "../src/lib/WorkspaceModel.js" as WorkspaceModel

TestCase {
  name: "WorkspaceMembership"

  function test_rebasesMembershipOnLatestSettings() {
    // Workspace 6 was removed and 9 was added after the first read.
    var latest = [7, 9]
    var changes = [{ id: 8, present: true }, { id: 7, present: false }]
    compare(WorkspaceModel.workspaceIdsAfterChanges(latest, changes), [8, 9])
    compare(latest, [7, 9])
  }

  function test_replaysOverlappingChangesInOrder() {
    var changes = [{ id: 6, present: true }, { id: 6, present: false },
      { id: 7, present: false }, { id: 7, present: true }]
    compare(WorkspaceModel.workspaceIdsAfterChanges([7, 8], changes), [7, 8])
  }

  function test_handlesMissingAndLegacyMembership() {
    compare(WorkspaceModel.workspaceIdsAfterChanges(undefined, [{ id: 8, present: true }]), [8])
    compare(WorkspaceModel.workspaceIdsAfterChanges(["8", 6, 8, 0, -1, 9.5], []), [6, 8])
  }
}
