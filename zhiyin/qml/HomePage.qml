import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import QtQuick.Layouts

ScrollView {
    id: page
    signal navigate(int page)
    readonly property bool active: studio.state !== "idle"
    readonly property bool waiting: studio.state === "loading" || studio.state === "stopping"
    readonly property bool narrow: width < 812
    contentWidth: availableWidth
    contentHeight: dashboard.implicitHeight + 24
    clip: true
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    GridLayout {
        id: dashboard
        width: page.availableWidth - 44
        x: 22
        y: 16
        columns: page.narrow ? 1 : 2
        columnSpacing: 22
        rowSpacing: 18

        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            Layout.preferredWidth: 560
            spacing: 13

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 48
                radius: 10
                color: "#caffffff"
                border.color: "#dbe4ed"
                RowLayout {
                    anchors { fill: parent; leftMargin: 12; rightMargin: 12 }
                    Image { source: "../assets/search.svg"; Layout.preferredWidth: 20; Layout.preferredHeight: 20 }
                    PaperText { text: "查找俄语原文或中文译文"; Layout.fillWidth: true }
                    PaperText { text: "搜索"; color: "#2c6057"; font.pixelSize: 13 }
                }
                TapHandler { onTapped: page.navigate(3) }
                Accessible.role: Accessible.Button
                Accessible.name: "查找俄语原文或中文译文"
            }

            RowLayout {
                Layout.fillWidth: true
                PaperText { text: "俄汉同传"; font.pixelSize: 20; Layout.fillWidth: true }
                PaperText {
                    text: studio.options.backend === "local" ? "本地翻译" :
                          studio.options.backend === "hybrid" ? "本地初译 · 云端精译" :
                          studio.options.backend === "fast" ? "在线词典" : "在线 / 本机 API"
                    font.pixelSize: 13
                    color: "#305f55"
                }
            }

            Item {
                id: hero
                Layout.fillWidth: true
                Layout.preferredHeight: page.narrow ? 206 : 258

                Rectangle { anchors.fill: parent; color: "#16384c"; radius: 22 }
                Image {
                    id: heroPhoto
                    anchors.fill: parent
                    source: "../assets/hero.jpg"
                    fillMode: Image.PreserveAspectCrop
                    visible: false
                }
                Rectangle {
                    id: photoMask
                    anchors.fill: parent
                    radius: 22
                    visible: false
                    layer.enabled: true
                }
                MultiEffect {
                    anchors.fill: parent
                    source: heroPhoto
                    maskEnabled: true
                    maskSource: photoMask
                    maskThresholdMin: 0.47
                    maskSpreadAtMin: 0.15
                }
                ColumnLayout {
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 22 }
                    spacing: 8
                    PaperText {
                        text: studio.state === "files" ? "正在处理 · 本地音频" :
                              studio.state === "live" ? "正在监听 · 系统播放声音" :
                              studio.state === "loading" ? "正在启动同传" :
                              studio.state === "stopping" ? "正在保存文稿" : "俄语   →   简体中文"
                        color: "#e1eeef"
                        font.pixelSize: 13
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                    PaperText {
                        text: studio.paused ? "Пауза" : "Слушаем."
                        color: "#f7f8f4"
                        font.family: "Georgia"
                        font.pixelSize: shellFont()
                        function shellFont() { return hero.width < 420 ? 34 : 44 }
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        PaperText {
                            text: studio.paused ? "同传已暂停" : page.active ? (studio.source || "请稍候") : "系统声音实时听译"
                            color: "#f6f9f7"
                            Layout.fillWidth: true
                            font.pixelSize: 13
                            elide: Text.ElideRight
                        }
                        PaperButton {
                            primary: true
                            text: page.active ? "结束同传" : "开始同传"
                            symbol: page.active ? "stop" : "play"
                            enabled: studio.state !== "stopping"
                            onClicked: page.active ? studio.stop() : studio.start()
                        }
                    }
                }
            }

            PaperText {
                text: studio.message || (studio.state === "idle" ?
                      "播放俄语网课或视频，纸音将同步显示双语字幕。" : "当前音源 · " + (studio.source || "正在准备"))
                color: "#51645b"
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
                font.pixelSize: 13
            }

            ColumnLayout {
                visible: !page.active && !studio.latest.russian && studio.records.length > 0
                Layout.fillWidth: true
                spacing: 6
                PaperText { text: "最近文稿"; font.pixelSize: 17; Layout.topMargin: 10 }
                Repeater {
                    model: studio.records.slice(0, 2)
                    delegate: ActionRow {
                        required property var modelData
                        Layout.fillWidth: true
                        symbol: "file"; label: modelData.title
                        summary: modelData.date
                        onClicked: studio.openRecord(modelData.key)
                    }
                }
            }
            ColumnLayout {
                visible: Boolean(studio.latest.russian)
                Layout.fillWidth: true
                spacing: 6
                PaperText { text: "当前字幕"; font.pixelSize: 17 }
                PaperText {
                    text: studio.latest.russian || ""
                    font.family: "Georgia"
                    wrapMode: Text.WordWrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                PaperText {
                    text: studio.latest.chinese || "正在翻译…"
                    wrapMode: Text.WordWrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            Layout.preferredWidth: 415
            spacing: 12

            PaperText { text: "常用工具"; font.pixelSize: 20 }
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: actions.implicitHeight
                radius: 12
                color: "#caffffff"
                ColumnLayout {
                    id: actions
                    anchors { left: parent.left; right: parent.right; margins: 4 }
                    spacing: 0
                    ActionRow {
                        Layout.fillWidth: true
                        symbol: "file"; label: "打开音频"
                        summary: "本地音视频"
                        enabled: !page.active
                        onClicked: studio.openAudio()
                    }
                    ActionRow {
                        Layout.fillWidth: true
                        symbol: "captions"; label: "悬浮字幕"
                        summary: studio.overlayVisible ? "已显示" : "置顶双语字幕"
                        onClicked: studio.showOverlay()
                    }
                    ActionRow {
                        Layout.fillWidth: true
                        symbol: "records"; label: "课堂文稿"
                        summary: studio.options.save ? "自动保存" : "已关闭自动保存"
                        line: false
                        onClicked: page.navigate(2)
                    }
                }
            }

            PaperText { text: "快捷设置"; font.pixelSize: 19 }

            GridLayout {
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 10
                rowSpacing: 0
                ActionRow {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 125
                    symbol: "sliders"; label: "翻译设置"
                    line: false
                    iconBackground: "#edd9cc"
                    onClicked: page.navigate(4)
                }
                ActionRow {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 125
                    symbol: "audio"; label: page.active ? (studio.paused ? "继续同传" : "暂停同传") : "输出音源"
                    line: false
                    enabled: !page.waiting
                    iconBackground: "#e8e4f5"
                    onClicked: page.active ? studio.pause() : page.navigate(4)
                }
                ActionRow {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 125
                    symbol: "folder"; label: "文稿目录"
                    line: false
                    iconBackground: "#f1e6be"
                    onClicked: studio.openFolder()
                }
                ActionRow {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 125
                    symbol: "pin"; label: studio.transparentInput ? "关闭穿透" : "鼠标穿透"
                    line: false
                    iconBackground: "#d8e6ed"
                    onClicked: studio.passInput()
                }
            }

            RowLayout {
                visible: page.active
                Layout.fillWidth: true
                PaperText {
                    text: studio.compute === "cuda" ? "GPU" : studio.compute === "cpu" ? "CPU" : "加载中"
                    color: "#526963"
                    font.pixelSize: 12
                }
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 5
                    radius: 3
                    color: "#b4c4b7"
                    Rectangle {
                        width: Math.round(parent.width * studio.level)
                        height: parent.height
                        radius: 3
                        color: "#4f897a"
                    }
                }
            }
        }

        Item { Layout.preferredHeight: 12; Layout.columnSpan: page.narrow ? 1 : 2 }
    }
}
