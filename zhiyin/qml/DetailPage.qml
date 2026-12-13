import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    spacing: 9
    RowLayout {
        Layout.fillWidth: true
        Layout.topMargin: 16
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        PaperText {
            Layout.fillWidth: true
            text: studio.detail.title || "文稿"
            font.pixelSize: 20
            elide: Text.ElideRight
        }
        PaperButton {
            text: "复制"
            symbol: "copy"
            onClicked: studio.copy(studio.detail.body || "")
        }
        PaperButton {
            text: "导出"
            symbol: "file"
            onClicked: studio.exportRecord()
        }
    }
    ScrollView {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        Layout.bottomMargin: 15
        contentWidth: availableWidth
        clip: true
        TextArea {
            text: studio.detail.body || ""
            textFormat: TextEdit.PlainText
            readOnly: true
            selectByMouse: true
            wrapMode: TextEdit.Wrap
            font.family: "Microsoft YaHei UI"
            font.pixelSize: 15
            color: "#28423b"
            padding: 13
            background: Rectangle { radius: 10; color: "#aff8f9ef" }
        }
    }
}
