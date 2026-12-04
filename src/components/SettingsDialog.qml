import QtQuick
import QtQuick.Layouts
import qs.Commons
import qs.Commons as Commons
import qs.Ui

Rectangle {
  id: root

  property var strings: null
  property bool opened: false
  property var options: []
  property int selectedIndex: 0
  property string altTabScope: "workspace"
  signal toggleRequested(int index)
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
      text: root.translated("settings.intro", "Enable optional workspace navigation behaviors.")
      color: Util.alpha(Commons.Color.menu.text, 0.70)
      font.family: Style.font.family
      font.pixelSize: Style.font.bodySmall
      horizontalAlignment: Text.AlignHCenter
      wrapMode: Text.WordWrap
    }

    Repeater {
      model: root.options

      delegate: Toggle {
        required property var modelData
        required property int index
        Layout.fillWidth: true
        label: modelData.label
        description: modelData.description
        hasCursor: root.selectedIndex === index
        checked: root.altTabScope === "all"
        onClicked: root.toggleRequested(index)
      }
    }

    Text {
      Layout.fillWidth: true
      text: root.translated("settings.autosave",
        "Changes are saved automatically. Press Esc to close.")
      color: Util.alpha(Commons.Color.menu.text, 0.52)
      font.family: Style.font.family
      font.pixelSize: Style.font.bodySmall
      horizontalAlignment: Text.AlignHCenter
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
