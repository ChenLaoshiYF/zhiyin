import QtQuick
import QtQuick.Controls.Basic

TextField {
    id: field
    color: "#22374c"
    placeholderTextColor: "#657871"
    selectedTextColor: "#f5f8f2"
    selectionColor: "#49786e"
    selectByMouse: true
    font.family: "Microsoft YaHei UI"
    font.pixelSize: 15
    implicitHeight: 44
    leftPadding: 13
    rightPadding: 13
    background: Rectangle {
        radius: 10
        color: "#dbffffff"
        border.width: 1
        border.color: field.activeFocus ? "#4a7b70" : "#cddce5"
    }
}
