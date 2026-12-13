import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ColumnLayout {
    id: page
    spacing: 8
    readonly property bool canPause: studio.state === "live" || studio.state === "files"

    RowLayout {
        Layout.fillWidth: true
        Layout.topMargin: 16
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        spacing: 8
        PaperText {
            text: studio.paused ? "已暂停" : "实时双语"
            font.pixelSize: 20
            Layout.fillWidth: true
        }
        PaperButton {
            text: studio.paused ? "继续" : "暂停"
            symbol: studio.paused ? "play" : "pause"
            visible: page.canPause
            onClicked: studio.pause()
        }
        PaperButton {
            text: studio.overlayVisible ? "隐藏悬浮窗" : "显示悬浮窗"
            symbol: "captions"
            onClicked: studio.showOverlay()
        }
        PaperButton {
            primary: true
            visible: studio.state !== "idle"
            enabled: studio.state !== "stopping"
            text: "结束"
            symbol: "stop"
            onClicked: studio.stop()
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        PaperText {
            Layout.fillWidth: true
            font.pixelSize: 13
            color: "#596e82"
            text: timeline.stickToEnd ? "跟随最新字幕  ·  点按句子复制双语" : "正在回看  ·  同传继续更新"
        }
        PaperButton {
            visible: !timeline.stickToEnd
            text: "回到最新"
            symbol: "wave"
            onClicked: { timeline.stickToEnd = true; timeline.positionViewAtEnd() }
        }
    }

    Rectangle {
        visible: Boolean(studio.latest.partial) && timeline.stickToEnd && !studio.paused
        Layout.fillWidth: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        implicitHeight: provisional.implicitHeight + 28
        color: "#e6f5fbff"
        radius: 14
        PaperText {
            id: provisional
            width: parent.width - 30
            anchors.centerIn: parent
            text: "预览  ·  " + (studio.latest.chinese || "")
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }
    }

    Item {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.leftMargin: 20
        Layout.rightMargin: 20
        Layout.bottomMargin: 12
        ListView {
            id: timeline
            anchors.fill: parent
            model: studio.captions
            clip: true
            spacing: 3
            ScrollBar.vertical: ScrollBar { id: vertical }
            property bool stickToEnd: true
            onMovementEnded: stickToEnd = atYEnd
            onContentYChanged: if (moving || vertical.pressed) stickToEnd = atYEnd
            onContentHeightChanged: if (stickToEnd && !moving) Qt.callLater(positionViewAtEnd)
            onCountChanged: if (stickToEnd) Qt.callLater(positionViewAtEnd)
            delegate: ItemDelegate {
                id: line
                required property string stamp
                required property string russian
                required property string chinese
                width: ListView.view.width - 8
                padding: 11
                Accessible.name: stamp + " " + russian + " " + chinese
                onClicked: studio.copy(russian + "\n" + chinese)
                background: Rectangle {
                    radius: 9
                    color: line.hovered ? "#d3f9faf0" : "#ceffffff"
                }
                contentItem: RowLayout {
                    spacing: 12
                    PaperText {
                        text: line.stamp
                        font.pixelSize: 12
                        color: "#557c70"
                        Layout.alignment: Qt.AlignTop
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 5
                        PaperText {
                            Layout.fillWidth: true
                            text: line.russian
                            font.family: "Segoe UI"
                            horizontalAlignment: Text.AlignHCenter
                            font.pixelSize: 17
                            wrapMode: Text.Wrap
                        }
                        PaperText {
                            Layout.fillWidth: true
                            text: line.chinese || "正在翻译…"
                            font.pixelSize: 18
                            font.weight: Font.DemiBold
                            horizontalAlignment: Text.AlignHCenter
                            color: line.chinese ? "#22374c" : "#5c6f66"
                            wrapMode: Text.Wrap
                        }
                    }
                    Image {
                        source: "../assets/copy.svg"
                        Layout.preferredWidth: 16
                        Layout.preferredHeight: 16
                        opacity: line.hovered ? 0.85 : 0.44
                    }
                }
            }
        }

        Column {
            anchors.centerIn: parent
            visible: timeline.count === 0 && !studio.latest.partial
            spacing: 11
            Image {
                anchors.horizontalCenter: parent.horizontalCenter
                source: "../assets/captions.svg"
                width: 40; height: 40
                opacity: 0.72
            }
            PaperText {
                anchors.horizontalCenter: parent.horizontalCenter
                text: studio.state === "idle" ? "还没有字幕" : "等待俄语声音"
                font.pixelSize: 19
            }
            PaperButton {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: studio.state === "idle"
                text: "开始同传"
                symbol: "play"
                onClicked: studio.start()
            }
        }
    }
}
