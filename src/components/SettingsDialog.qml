import QtQuick
import QtQuick.Layouts
import qs.Commons
import qs.Commons as Commons

Rectangle {
  id: root

  property var strings: null
  property bool opened: false
  property string configPath: ""
  property string altTabScope: "workspace"
  signal dismissRequested()

  function translated(key, fallback) {
    return root.strings ? root.strings.t(key, fallback) : fallback
  }

  visible: root.opened
  z: 10
  anchors.centerIn: parent
  width: Math.min(parent.width - Style.space(48), Style.space(560))
  height: settingsColumn.implicitHeight + Style.space(48)
  radius: Style.cornerRadius
  color: Commons.Color.menu.background
  border.width: 1
  border.color: Util.alpha(Commons.Color.menu.border, 0.52)

  ColumnLayout {
    id: settingsColumn
    anchors.fill: parent
    anchors.margins: Style.space(24)
    spacing: Style.space(12)

    Text {
      Layout.fillWidth: true
      text: root.translated("settings.title", "Workspace Navigator Settings")
      color: Commons.Color.menu.text
      font.family: Style.font.family
      font.pixelSize: Style.font.title
      font.bold: true
      horizontalAlignment: Text.AlignHCenter
    }

    Text {
      Layout.fillWidth: true
      text: root.translated("settings.intro", "Alt+Tab scope is configured in this file.")
      color: Util.alpha(Commons.Color.menu.text, 0.70)
      font.family: Style.font.family
      font.pixelSize: Style.font.bodySmall
      horizontalAlignment: Text.AlignHCenter
      wrapMode: Text.WordWrap
    }

    Text {
      objectName: "altTabConfigPath"
      Layout.fillWidth: true
      text: root.configPath
      color: Commons.Color.menu.text
      font.family: Style.font.family
      font.pixelSize: Style.font.bodySmall
      wrapMode: Text.WrapAnywhere
    }

    Text {
      objectName: "altTabScopeExample"
      Layout.fillWidth: true
      text: '{ "altTabScope": "' + root.altTabScope + '" }'
      color: Commons.Color.menu.text
      font.family: Style.font.family
      font.pixelSize: Style.font.bodySmall
      wrapMode: Text.WordWrap
      horizontalAlignment: Text.AlignHCenter
    }

    Text {
      Layout.fillWidth: true
      text: root.translated("settings.values",
        'Use "all" for every workspace or "workspace" for the current workspace. Restart omarchy-shell after editing.')
      color: Util.alpha(Commons.Color.menu.text, 0.58)
      font.family: Style.font.family
      font.pixelSize: Style.font.bodySmall
      horizontalAlignment: Text.AlignHCenter
      wrapMode: Text.WordWrap
    }

    Rectangle {
      Layout.alignment: Qt.AlignHCenter
      implicitWidth: Style.space(110)
      implicitHeight: Style.space(36)
      radius: height / 2
      color: Util.alpha(Commons.Color.accent, 0.22)
      border.width: 1
      border.color: Util.alpha(Commons.Color.accent, 0.70)

      Text {
        anchors.fill: parent
        text: root.translated("settings.close", "Close")
        color: Commons.Color.menu.text
        font.family: Style.font.family
        font.pixelSize: Style.font.bodySmall
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
      }

      TapHandler { onTapped: root.dismissRequested() }
    }
  }
}
