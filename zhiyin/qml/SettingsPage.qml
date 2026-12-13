import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

ScrollView {
    id: page
    clip: true
    contentWidth: availableWidth
    contentHeight: form.implicitHeight + 24
    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
    property var outputs: ["auto"]
    property var modes: ["local", "hybrid", "cloud", "fast"]
    property var accelerators: ["auto", "cpu", "cuda"]
    property var providers: ["openai", "ollama"]
    property var dictionaries: ["mymemory", "baidu"]
    readonly property bool remote: mode.currentIndex === 1 || mode.currentIndex === 2
    readonly property bool fast: mode.currentIndex === 3
    readonly property bool local: mode.currentIndex < 2

    function position(values, current) { return Math.max(0, values.indexOf(current)) }

    function fill() {
        const settings = studio.options
        mode.currentIndex = position(modes, settings.backend)
        acceleration.currentIndex = position(accelerators, settings.device)
        if (outputs.indexOf(settings.output_device) < 0)
            outputs = outputs.concat([settings.output_device])
        output.currentIndex = position(outputs, settings.output_device)
        provider.currentIndex = position(providers, settings.provider)
        dictionary.currentIndex = position(dictionaries, settings.fast_provider)
        endpoint.text = settings.endpoint
        key.text = settings.api_key
        model.text = settings.model
        refiner.text = settings.refiner
        appId.text = settings.baidu_appid
        secret.text = settings.baidu_secret
        asr.text = settings.asr_model
        mt.text = settings.mt_model
        directory.text = settings.transcript_dir
        terms.text = settings.glossary
        saving.checked = settings.save
        through.checked = settings.click_through
        original.value = settings.source_font
        translated.value = settings.target_font
        opacitySetting.value = Math.round(settings.opacity * 100)
        panelWidth.value = settings.width
    }

    function save() {
        studio.saveOptions({
            backend: modes[mode.currentIndex], device: accelerators[acceleration.currentIndex],
            output_device: outputs[output.currentIndex], provider: providers[provider.currentIndex],
            fast_provider: dictionaries[dictionary.currentIndex],
            endpoint: endpoint.text.trim(), api_key: key.text.trim(), model: model.text.trim(),
            refiner: refiner.text.trim(), baidu_appid: appId.text.trim(), baidu_secret: secret.text.trim(),
            asr_model: asr.text.trim(), mt_model: mt.text.trim(),
            transcript_dir: directory.text.trim(), glossary: terms.text,
            save: saving.checked, click_through: through.checked, opacity: opacitySetting.value / 100,
            source_font: original.value, target_font: translated.value, width: panelWidth.value
        })
    }

    Component.onCompleted: fill()
    Connections {
        target: studio
        function onOptionsChanged() { page.fill() }
        function onModelsReady(items) {
            availableModels.model = items
            if (items.length === 1) model.text = items[0]
        }
    }

    component FormLabel: PaperText {
        Layout.preferredWidth: 108
        font.pixelSize: 14
    }
    component FormBox: ComboBox {
        id: box
        Layout.fillWidth: true
        implicitHeight: 35
        font.family: "Microsoft YaHei UI"
        font.pixelSize: 14
        padding: 11
        rightPadding: 34
        background: Rectangle {
            radius: 9
            border.color: box.activeFocus ? "#4a7b70" : "#cddce5"
            color: box.down ? "#d6e5d9" : "#caffffff"
        }
        contentItem: PaperText {
            text: box.displayText
            font.pixelSize: 14
            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
        }
        indicator: Image {
            x: box.width - 25
            y: (box.height - height) / 2
            width: 14
            height: 14
            source: "../assets/arrow.svg"
            rotation: box.popup.visible ? -90 : 90
        }
    }
    component FormField: PaperField {
        Layout.fillWidth: true
        implicitHeight: 35
        font.pixelSize: 14
    }
    component Heading: PaperText {
        font.pixelSize: 19
        Layout.topMargin: 12
        Layout.bottomMargin: 0
    }
    component Divider: Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 1
        color: "#cddce5"
    }

    ColumnLayout {
        id: form
        width: page.availableWidth - 44
        x: 22
        y: 16
        spacing: 10

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 96
            radius: 13
            border.color: "#f8fbf4"
            gradient: Gradient {
                GradientStop { position: 0; color: "#fffaf9" }
                GradientStop { position: 1; color: "#d9e8f4" }
            }
            RowLayout {
                anchors { fill: parent; margins: 15 }
                spacing: 15
                Image {
                    source: "../assets/logo.svg"
                    sourceSize.width: 128
                    sourceSize.height: 128
                    Layout.preferredWidth: 65
                    Layout.preferredHeight: 65
                    Layout.fillWidth: false
                }
                ColumnLayout {
                    Layout.fillWidth: false
                    PaperText { text: "纸音"; font.pixelSize: 27 }
                    PaperText {
                        text: "俄汉同传 · " + studio.version
                        font.pixelSize: 13
                        color: "#526a60"
                    }
                }
                Item { Layout.fillWidth: true }
                PaperButton { text: "保存设置"; primary: true; symbol: "check"; onClicked: page.save() }
            }
        }

        Heading { text: "音源与翻译" }
        Divider {}
        RowLayout {
            Layout.fillWidth: true
            FormLabel { text: "播放设备" }
            FormBox {
                id: output
                model: page.outputs.map(item => item === "auto" ? "自动跟随 Windows 默认输出" : item)
            }
            PaperButton {
                text: "刷新设备"
                onClicked: {
                    const previous = page.outputs[output.currentIndex]
                    page.outputs = studio.scanOutputs()
                    output.currentIndex = page.position(page.outputs, previous)
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            FormLabel { text: "识别加速" }
            FormBox { id: acceleration; model: ["自动选择（GPU 优先）", "CPU", "NVIDIA CUDA"] }
        }
        RowLayout {
            Layout.fillWidth: true
            FormLabel { text: "翻译方式" }
            FormBox { id: mode; model: ["离线翻译", "离线翻译 + API 精译", "仅 API 翻译", "在线词典"] }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: page.remote
            FormLabel { text: "API 类型" }
            FormBox { id: provider; model: ["OpenAI 兼容", "Ollama"] }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: page.remote
            FormLabel { text: "服务地址" }
            FormField { id: endpoint; placeholderText: provider.currentIndex === 1 ? "http://127.0.0.1:11434" : "https://api.deepseek.com/v1" }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: page.remote && provider.currentIndex === 0
            FormLabel { text: "API 密钥" }
            FormField { id: key; echoMode: TextInput.Password; placeholderText: "按所选服务填写" }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: page.remote
            FormLabel { text: "模型名称" }
            FormField { id: model; placeholderText: "选择或输入服务端模型名" }
            PaperButton {
                text: "检测模型"
                onClicked: studio.scanModels(page.providers[provider.currentIndex], endpoint.text, key.text)
            }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: page.remote && availableModels.count > 0
            FormLabel { text: "可用模型" }
            FormBox { id: availableModels; onActivated: model.text = currentText }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: mode.currentIndex === 0
            FormLabel { text: "本机精译" }
            FormField { id: refiner; placeholderText: "Ollama 模型名，留空时关闭" }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: page.fast
            FormLabel { text: "词典服务" }
            FormBox { id: dictionary; model: ["MyMemory", "百度通用翻译"] }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: page.fast && dictionary.currentIndex === 1
            FormLabel { text: "百度 App ID" }
            FormField { id: appId }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: page.fast && dictionary.currentIndex === 1
            FormLabel { text: "百度密钥" }
            FormField { id: secret; echoMode: TextInput.Password }
        }
        RowLayout {
            Layout.fillWidth: true
            FormLabel { text: "识别模型目录" }
            FormField { id: asr }
            PaperButton {
                text: "选择目录"
                onClicked: { const value = studio.chooseFolder(asr.text); if (value) asr.text = value }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            visible: page.local
            FormLabel { text: "翻译模型目录" }
            FormField { id: mt }
            PaperButton {
                text: "选择目录"
                onClicked: { const value = studio.chooseFolder(mt.text); if (value) mt.text = value }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            FormLabel { text: "双语术语" }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: 65
                TextArea {
                    id: terms
                    font.family: "Microsoft YaHei UI"
                    font.pixelSize: 13
                    placeholderText: "一行一条　俄语=中文"
                    placeholderTextColor: "#657871"
                    color: "#22374c"
                    selectByMouse: true
                    wrapMode: TextEdit.Wrap
                    background: Rectangle {
                        radius: 9
                        border.color: terms.activeFocus ? "#4a7b70" : "#cddce5"
                        color: "#dbffffff"
                    }
                }
            }
        }

        Heading { text: "字幕与文稿" }
        Divider {}
        GridLayout {
            Layout.fillWidth: true
            columns: page.width > 760 ? 4 : 2
            rowSpacing: 8
            columnSpacing: 10
            FormLabel { text: "俄文字号" }
            SpinBox { id: original; from: 12; to: 48; editable: true; Layout.fillWidth: true }
            FormLabel { text: "中文字号" }
            SpinBox { id: translated; from: 12; to: 48; editable: true; Layout.fillWidth: true }
            FormLabel { text: "字幕宽度" }
            SpinBox { id: panelWidth; from: 420; to: 1600; stepSize: 20; editable: true; Layout.fillWidth: true }
            FormLabel { text: "底衬不透明度" }
            SpinBox { id: opacitySetting; from: 75; to: 100; editable: true; Layout.fillWidth: true }
        }
        RowLayout {
            Layout.fillWidth: true
            Switch { id: through; text: "启动时鼠标穿透（Ctrl+Shift+T 切换）" }
        }
        RowLayout {
            Layout.fillWidth: true
            Switch { id: saving; text: "自动保存双语 Markdown 文稿" }
        }
        RowLayout {
            Layout.fillWidth: true
            FormLabel { text: "文稿目录" }
            FormField { id: directory }
            PaperButton {
                text: "选择目录"
                onClicked: { const value = studio.chooseFolder(directory.text); if (value) directory.text = value }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            PaperButton { text: "导入旧版设置"; symbol: "file"; onClicked: studio.importConfig() }
            Item { Layout.fillWidth: true }
            PaperButton { text: "保存设置"; primary: true; symbol: "check"; onClicked: page.save() }
        }
        Item { Layout.preferredHeight: 12 }
    }
}
