import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ItemDelegate {
    id: control
    property string symbol: "arrow"
    property string label: ""
    property string summary: ""
    property color iconBackground: "transparent"
    property bool line: true
    implicitHeight: 54
    hoverEnabled: true
    Accessible.name: label
    Accessible.description: summary

    background: Rectangle {
        radius: 7
        color: control.down ? "#a9c8c0b3" : control.hovered ? "#62ffffff" : "transparent"
        Rectangle {
            visible: control.line
            anchors { bottom: parent.bottom; left: parent.left; right: parent.right; margins: 3 }
            height: 1
            color: "#dce4eb"
        }
    }

    contentItem: RowLayout {
        spacing: 12
        Rectangle {
            Layout.alignment: Qt.AlignVCenter
            Layout.preferredWidth: 27
            Layout.preferredHeight: 27
            radius: 7
            color: control.iconBackground
            Image {
                anchors.centerIn: parent
                width: 20
                height: 20
                source: "../assets/" + control.symbol + ".svg"
            }
        }
        PaperText {
            text: control.label
            Layout.fillWidth: true
            elide: Text.ElideRight
        }
        PaperText {
            text: control.summary
            font.pixelSize: 13
            color: "#566961"
            maximumLineCount: 1
            elide: Text.ElideRight
            Layout.maximumWidth: control.width * 0.44
        }
        Image {
            source: "../assets/arrow.svg"
            Layout.preferredWidth: 16
            Layout.preferredHeight: 16
            opacity: control.enabled ? 0.85 : 0.45
        }
    }
}
