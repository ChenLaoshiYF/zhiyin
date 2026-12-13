import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: page
    property bool searchMode: false
    spacing: 8
    function focusSearch() { search.forceActiveFocus() }

    RowLayout {
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        Layout.topMargin: 16
        spacing: 11
        PaperText {
            visible: !page.searchMode
            text: "课堂文稿"
            font.pixelSize: 20
            Layout.fillWidth: true
        }
        PaperField {
            id: search
            visible: page.searchMode
            Layout.fillWidth: true
            placeholderText: "输入俄语原文或中文译文"
            onTextChanged: delay.restart()
            onAccepted: studio.search(text)
        }
        PaperButton {
            visible: !page.searchMode
            text: "打开目录"
            symbol: "folder"
            onClicked: studio.openFolder()
        }
        PaperButton {
            visible: page.searchMode
            text: "搜索"
            symbol: "search"
            onClicked: studio.search(search.text)
        }
    }

    Timer {
        id: delay
        interval: 250
        onTriggered: studio.search(search.text)
    }

    Item {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.margins: 20
        Layout.topMargin: 3

        ListView {
            id: library
            anchors.fill: parent
            clip: true
            spacing: 2
            model: page.searchMode ? studio.matches : studio.records
            ScrollBar.vertical: ScrollBar {}
            delegate: ItemDelegate {
                id: card
                required property var modelData
                width: ListView.view.width - 6
                implicitHeight: modelData.snippet ? 78 : 63
                padding: 12
                hoverEnabled: true
                Accessible.name: modelData.title
                onClicked: studio.openRecord(modelData.key)
                background: Rectangle {
                    radius: 9
                    color: card.hovered ? "#e1f9faf1" : "#ceffffff"
                }
                contentItem: RowLayout {
                    spacing: 13
                    Image {
                        source: "../assets/file.svg"
                        Layout.preferredWidth: 21
                        Layout.preferredHeight: 21
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        PaperText {
                            Layout.fillWidth: true
                            text: card.modelData.title
                            elide: Text.ElideRight
                        }
                        PaperText {
                            Layout.fillWidth: true
                            text: card.modelData.snippet || card.modelData.date
                            color: "#536c61"
                            font.pixelSize: 13
                            elide: Text.ElideRight
                        }
                    }
                    Image {
                        source: "../assets/arrow.svg"
                        Layout.preferredWidth: 17
                        Layout.preferredHeight: 17
                    }
                }
            }
        }

        PaperText {
            visible: library.count === 0
            anchors.centerIn: parent
            text: page.searchMode ? (search.text.trim() ? "没有匹配的文稿" : "搜索已保存的双语文稿") :
                  "还没有课堂文稿"
            color: "#536b62"
            font.pixelSize: 17
        }
    }
}
