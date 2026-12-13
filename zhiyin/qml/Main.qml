import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ApplicationWindow {
    id: shell
    objectName: "desktop"
    title: "纸音 · 俄汉同传"
    width: 1112
    height: 740
    minimumWidth: 640
    minimumHeight: 590
    visible: true
    color: "#dbe3da"
    palette.window: "#e7eee4"
    palette.windowText: "#25403a"
    palette.base: "#f4f7ed"
    palette.text: "#25403a"
    palette.button: "#e8f0e5"
    palette.buttonText: "#25403a"
    palette.highlight: "#3e756b"
    palette.highlightedText: "#f8faf3"
    property int currentPage: 0
    property int priorPage: 2
    readonly property var pageNames: ["同传", "字幕", "文稿", "搜索", "我的", "阅读文稿"]
    readonly property var pageIcons: ["wave", "captions", "records", "search", "person"]
    readonly property var scenery: ["home", "captions", "records", "search", "settings", "records"]
    readonly property var sceneryNames: [
        "索契 · 远处雪峰", "西伯利亚 · 雪山冻河", "阿尔泰 · 楚亚河口",
        "堪察加 · 科里亚克火山", "阿尔泰 · 雾中河谷", "阿尔泰 · 楚亚河口"
    ]

    function navigate(page) {
        if (page === 5) priorPage = currentPage
        currentPage = page
        if (page === 2) studio.refresh()
    }

    onClosing: function(close) {
        close.accepted = false
        if (studio.state === "idle" && !studio.overlayVisible) studio.quit()
        else exitSheet.open()
    }

    Dialog {
        id: exitSheet
        objectName: "exitSheet"
        anchors.centerIn: parent
        modal: true
        width: 444
        padding: 24
        background: Rectangle { color: "#fafbff"; radius: 20 }
        contentItem: ColumnLayout {
            spacing: 16
            PaperText { text: "关闭纸音"; font.pixelSize: 22 }
            PaperText {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: studio.state === "idle" ? "保留悬浮字幕后，可继续回看本次内容。" :
                      "保留字幕会让同传在后台继续运行。可从系统托盘重新打开主窗口。"
            }
            RowLayout {
                Layout.fillWidth: true
                PaperButton { text: "取消"; onClicked: exitSheet.close() }
                Item { Layout.fillWidth: true }
                PaperButton { text: "全部退出"; onClicked: { exitSheet.close(); studio.quit() } }
                PaperButton {
                    text: "保留字幕"; primary: true
                    onClicked: { exitSheet.close(); studio.background() }
                }
            }
        }
    }

    Connections {
        target: studio
        function onJump(page) { shell.navigate(page) }
    }

    Shortcut { sequence: "Ctrl+F"; onActivated: shell.navigate(3) }

    background: Rectangle {
        gradient: Gradient {
            GradientStop { position: 0; color: "#e6eff7" }
            GradientStop { position: 0.66; color: "#f2f3f8" }
            GradientStop { position: 1; color: "#f9eced" }
        }
    }
    RowLayout {
        anchors.fill: parent
        spacing: 0
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: shell.width < 900 ? 76 : 148
            color: "#70ffffff"
            ColumnLayout {
                anchors { fill: parent; margins: 12; topMargin: 24; bottomMargin: 26 }
                spacing: 10
                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    spacing: 10
                    Image { source: "../assets/logo.svg"; sourceSize.width: 44; sourceSize.height: 44 }
                    PaperText { visible: shell.width >= 900; text: "纸音"; font.pixelSize: 21; font.weight: Font.DemiBold }
                }
                Item { Layout.preferredHeight: 20 }
                Repeater {
                    model: shell.pageIcons
                    delegate: ItemDelegate {
                        id: nav
                        required property int index
                        required property string modelData
                        readonly property bool active: shell.currentPage === index ||
                            (shell.currentPage === 5 && shell.priorPage === index)
                        Layout.fillWidth: true
                        Layout.preferredHeight: 46
                        Accessible.name: shell.pageNames[index]
                        ToolTip.visible: hovered && shell.width < 900
                        ToolTip.text: shell.pageNames[index]
                        background: Rectangle {
                            radius: 14
                            color: nav.active ? "#ffffff" : nav.hovered ? "#66ffffff" : "transparent"
                        }
                        contentItem: Row {
                            spacing: 13
                            leftPadding: shell.width < 900 ? 8 : 14
                            Image {
                                source: "../assets/" + nav.modelData + ".svg"
                                width: 22; height: 22
                                anchors.verticalCenter: parent.verticalCenter
                            }
                            PaperText {
                                visible: shell.width >= 900
                                anchors.verticalCenter: parent.verticalCenter
                                text: shell.pageNames[nav.index]
                                color: nav.active ? "#264968" : "#637484"
                                font.bold: nav.active
                            }
                        }
                        onClicked: shell.navigate(index)
                    }
                }
                Item { Layout.fillHeight: true }
                PaperText {
                    Layout.alignment: Qt.AlignHCenter
                    text: studio.version
                    font.pixelSize: 12; color: "#778494"
                }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 14
            spacing: 0
            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 55
                Layout.leftMargin: 20
                Layout.rightMargin: 20
                PaperButton {
                    visible: shell.currentPage === 5
                    text: "返回"; symbol: "back"
                    onClicked: shell.navigate(shell.priorPage)
                }
                PaperText {
                    text: shell.currentPage === 0 ? "同声传译" : shell.pageNames[shell.currentPage]
                    font.pixelSize: 24; font.weight: Font.DemiBold
                }
                Item { Layout.fillWidth: true }
                Rectangle {
                    implicitWidth: 8; implicitHeight: 8; radius: 4
                    color: studio.state === "idle" ? "#96a7ba" : studio.paused ? "#d99479" : "#35a793"
                }
                PaperText {
                    text: studio.state === "idle" ? "待机" : studio.paused ? "已暂停" :
                          studio.state === "loading" ? "正在准备" : studio.state === "stopping" ? "正在结束" :
                          (studio.compute.toUpperCase() + (studio.latency ? "  ·  末段处理 " + studio.latency + " ms" : ""))
                    font.pixelSize: 13; color: "#526779"
                }
            }
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            StackLayout {
                anchors { fill: parent; margins: 1 }
                currentIndex: shell.currentPage
                HomePage { onNavigate: function(page) { shell.navigate(page) } }
                CaptionPage {}
                LibraryPage { searchMode: false }
                LibraryPage {
                    id: searchPage
                    searchMode: true
                    onVisibleChanged: if (visible) focusSearch()
                }
                SettingsPage {}
                DetailPage {}
            }

            Rectangle {
                anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 8 }
                height: 34
                radius: 9
                visible: shell.currentPage !== 0 && studio.message.length > 0 && noticeTimer.running
                color: "#f2f6ef"
                border.color: "#a6b9ad"
                PaperText {
                    anchors { left: parent.left; right: parent.right; margins: 11; verticalCenter: parent.verticalCenter }
                    text: studio.message
                    color: "#425e55"
                    elide: Text.ElideRight
                    font.pixelSize: 12
                }
            }
        }

        }
    }
    Timer { id: noticeTimer; interval: 4500 }
    Connections {
        target: studio
        property string lastNotice: ""
        function onStateChanged() {
            if (lastNotice !== studio.message) {
                lastNotice = studio.message
                if (lastNotice) noticeTimer.restart()
            }
        }
    }
}
