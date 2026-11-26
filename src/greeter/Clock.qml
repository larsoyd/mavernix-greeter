import QtQuick
import "Theme.js" as Theme

ShadowText {
    id: clock
    property date now: new Date()
    property var statusInfo: ({})
    property int mode: 0 // 0 = clock, 1 = hostname, 2 = os_name

    readonly property var cfg: theme.clock ?? ({})
    readonly property bool allowCycle: (theme.status?.hostname ?? true) && ((statusInfo.hostname ?? "") !== "")

    function formatClock(d) {
        const fmt = cfg.format ?? ""
        if (!fmt && !cfg.show_date && !cfg.region_time && !cfg.region_date) {
            return Qt.locale().toString(d, Qt.locale().timeFormat(Locale.ShortFormat))
        }
        const effectiveFmt = fmt || "HH:mm"
        const lead = effectiveFmt.match(/^(dddd?)[ ,]*/)?.[1] ?? ""
        const parts = []
        if (lead !== "") {
            parts.push(cfg.region_date ? d.toLocaleString(Qt.locale(), lead) : Qt.formatDateTime(d, lead))
        }
        if (cfg.show_date) {
            const style = cfg.date_style ?? "long"
            if (style === "short") {
                parts.push(d.toLocaleDateString(Qt.locale(), Locale.ShortFormat))
            } else {
                const df = style === "medium" ? "MMM d" : "MMMM d"
                parts.push(cfg.region_date ? d.toLocaleString(Qt.locale(), df) : Qt.formatDateTime(d, df))
            }
        }
        if (cfg.show_time ?? true) {
            if (cfg.region_time) {
                let rf = Qt.locale().timeFormat(Locale.ShortFormat)
                if (/s/.test(effectiveFmt.replace(/'[^']*'/g, "")) && !/s/.test(rf))
                    rf = rf.replace(/mm/, "mm:ss")
                parts.push(d.toLocaleString(Qt.locale(), rf))
            } else {
                parts.push(Qt.formatDateTime(d, effectiveFmt.replace(/^(dddd?)[ ,]*/, "")))
            }
        }
        return parts.join(" ")
    }

    text: mode === 1 && statusInfo.hostname ? statusInfo.hostname
        : mode === 2 && statusInfo.os_name ? statusInfo.os_name
        : formatClock(now)
    font.pixelSize: theme.fonts.clock_size
    color: Theme.color(theme.colors.clock) ?? "white"
    shadowColor: Theme.color(theme.colors.label_shadow) ?? "transparent"
    shadowY: 1

    Timer {
        interval: 1000
        repeat: true
        running: true
        onTriggered: clock.now = new Date()
    }

    MouseArea {
        anchors.fill: parent
        enabled: clock.allowCycle
        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: clock.mode = (clock.mode + 1) % 3
    }
}
