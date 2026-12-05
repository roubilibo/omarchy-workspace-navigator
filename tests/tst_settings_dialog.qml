import QtQuick
import QtTest
import "../src/components"

TestCase {
  id: testCase
  name: "SettingsDialog"
  when: windowShown
  visible: true
  width: 800
  height: 600

  property var dialogInstance: null

  QtObject {
    id: testStrings
    function t(key, fallback) { return fallback }
  }

  Component {
    id: dialogFactory
    SettingsDialog {
      strings: testStrings
      opened: true
      configPath: "/home/test/.config/omarchy/workspace-navigator.json"
      altTabScope: "all"
    }
  }

  function init() {
    dialogInstance = createTemporaryObject(dialogFactory, testCase)
    verify(dialogInstance !== null)
  }

  function cleanup() {
    dialogInstance = null
  }

  function test_showsConfigPathAndCurrentScopeExample() {
    compare(findChild(dialogInstance, "altTabConfigPath").text,
      "/home/test/.config/omarchy/workspace-navigator.json")
    compare(findChild(dialogInstance, "altTabScopeExample").text,
      '{ "altTabScope": "all" }')
  }
}
