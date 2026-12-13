import QtQuick
import QtQuick.Controls.Basic

Button {
    id: button
    property string symbol: ""
    property bool primary: false
    implicitWidth: Math.max(90, caption.implicitWidth + (symbol ? 51 : 30))
    implicitHeight: 38
    hoverEnabled: true
    Accessible.name: text
    HoverHandler { cursorShape: Qt.PointingHandCursor }

    contentItem: Row {
        anchors.centerIn: parent
        width: implicitWidth
        height: implicitHeight
        spacing: 8
        Image {
            visible: button.symbol.length > 0
            source: visible ? "../assets/" + button.symbol + (button.primary ? "-light" : "") + ".svg" : ""
            width: 16
            height: 16
            anchors.verticalCenter: parent.verticalCenter
        }
        PaperText {
            id: caption
            text: button.text
            color: button.primary ? "#f5f8f2" : "#315474"
            font.pixelSize: 13
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    background: Rectangle {
        radius: 11
        border.width: 1
        border.color: button.visualFocus ? "#488377" : button.primary ? "#3d6560" : "#d4dfe8"
        color: button.primary ? (button.down ? "#224642" : button.hovered ? "#456f91" : "#345e80")
              : (button.down ? "#c0d1c7" : button.hovered ? "#e1ebe1" : "#f8fbff")
        opacity: button.enabled ? 1 : 0.45
    }

    opacity: enabled ? 1 : 0.66
}
