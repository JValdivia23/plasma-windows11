/***************************************************************************
 *   License: GPL-3.0-or-later
 *   Author: Jeysef
 *
 *   Account and power options popup for the Start footer.
 *   Keep the popup inside the Start dialog's scene. A separate Qt popup
 *   window uses the wrong coordinate space on Wayland layer-shell dialogs.
 ***************************************************************************/

import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts

import org.kde.plasma.plasmoid
import org.kde.plasma.components as PlasmaComponents3
import org.kde.plasma.private.sessions
import org.kde.kirigami as Kirigami

import "../code/startMenuMetrics.js" as Metrics
import "../code/footerNavigation.js" as FooterNavigation

Item {
    id: root

    property Item visualParent
    property bool accountMode: false
    readonly property bool opened: popup.visible
    property bool acrylicEnabled: false
    readonly property rect materialRect: Qt.rect(root.x + popup.x, root.y + popup.y, popup.width, popup.height)
    readonly property Item materialSurface: popup.background
    readonly property var options: [settingsOption, lockOption, logoutOption, switchOption,
                                    sleepOption, hibernateOption, shutdownOption, rebootOption]
    readonly property bool hasAnyPowerOption: sleepOption.shownForMenu || hibernateOption.shownForMenu
        || shutdownOption.shownForMenu || rebootOption.shownForMenu

    signal closed
    signal accountSettingsRequested
    signal actionInvoked

    FontMetrics { id: footerMetrics; font: Kirigami.Theme.defaultFont }

    function moveFocus(direction) {
        const available = options.map(option => option.visible && option.optionEnabled);
        const current = options.findIndex(option => option.activeFocus);
        const next = FooterNavigation.nextEnabledIndex(available, current, direction);
        if (next >= 0) {
            const option = options[next];
            option.forceActiveFocus();
            if (option.y < powerScroll.contentY) powerScroll.contentY = option.y;
            else if (option.y + option.height > powerScroll.contentY + powerScroll.height)
                powerScroll.contentY = Math.max(0, option.y + option.height - powerScroll.height);
        } else {
            menuContent.forceActiveFocus();
        }
    }

    function finishAction() {
        root.close();
        root.actionInvoked();
    }

    SessionManagement { id: sessionManager }

    function triggerShutdown() {
        if (sessionManager.canShutdown) {
            sessionManager.requestShutdown()
        }
    }

    QQC2.Popup {
        id: popup
        objectName: "wmStartFooterPopup"
        parent: root
        popupType: QQC2.Popup.Item
        modal: true
        dim: false
        focus: true
        padding: 0
        // Close on press outside while modal blockInput consumes the press,
        // so clicking the footer button dismisses cleanly without reopening or hanging on Qt 6.11.
        closePolicy: QQC2.Popup.CloseOnEscape | QQC2.Popup.CloseOnPressOutside
        z: 100
        enter: Transition {
            NumberAnimation {
                property: "opacity"
                from: 0.0
                to: 1.0
                duration: Kirigami.Units.shortDuration > 0 ? 120 : 0
                easing.type: Easing.OutCubic
            }
        }
        exit: Transition {}

        readonly property var visibleOptions: root.options.filter(option => option && option.shownForMenu)
        onOpened: {
            powerColumn.forceLayout();
            powerScroll.contentY = 0;
            menuContent.forceActiveFocus();
        }
        onClosed: root.closed()

        width: Math.max(0, Math.min(root.width - 2 * Metrics.popupEdgeInset,
            Metrics.accountMenuMaximumWidth,
            Math.max(Metrics.shutdownMenuTextWidthPadding
                 + (visibleOptions.length ? 0 : Math.ceil(footerMetrics.advanceWidth(noOptionsLabel.text)) + 4),
                 ...visibleOptions.map(option =>
                     Math.max(option.implicitLabelWidth,
                              Math.ceil(footerMetrics.advanceWidth(option.label)) + 4)
                     + Metrics.shutdownMenuTextWidthPadding))))
        property rect anchorRect: Qt.rect(0, 0, 0, 0)
        readonly property real naturalHeight: visibleOptions.reduce((sum, option) => sum + option.height, 0)
            + (!root.accountMode && !root.hasAnyPowerOption ? noOptionsLabel.implicitHeight : 0)
            + 2 * Metrics.menuInset
        readonly property var placement: FooterNavigation.popupPosition(anchorRect, root.width,
            root.height, width, naturalHeight, Metrics.shutdownMenuAnchorGap, Metrics.popupEdgeInset,
            root.accountMode !== (root.visualParent ? root.visualParent.LayoutMirroring.enabled : false))
        x: placement.x
        y: placement.y
        height: placement.height

        // Share the host's foreground occlusion and existing Acrylic.
        background: StartMenuBackground { acrylicEnabled: root.acrylicEnabled }
        contentItem: FocusScope {
            id: menuContent
            focus: true
        Flickable {
            id: powerScroll
            anchors.fill: parent
            anchors.margins: Metrics.menuInset
            contentWidth: width
            contentHeight: powerColumn.implicitHeight
            clip: true
            interactive: contentHeight > height
            boundsBehavior: Flickable.StopAtBounds
            HoverHandler { id: powerHover }
            QQC2.ScrollBar.vertical: StartScrollBar {
                viewportHovered: powerHover.hovered
                scrolling: powerScroll.moving || powerScroll.flicking
            }

            Column {
                id: powerColumn
                width: powerScroll.width
                spacing: 0

            PowerOption {
                id: settingsOption
                readonly property bool shownForMenu: root.accountMode
                visible: shownForMenu
                iconSource: "configure-symbolic"
                label: i18n("Account settings")
                onActivated: {
                    root.close();
                    root.accountSettingsRequested();
                }
                onNavigationRequested: direction => root.moveFocus(direction)
            }

            PowerOption {
                id: lockOption
                readonly property bool shownForMenu: root.accountMode && sessionManager.canLock
                visible: shownForMenu
                iconSource: "system-lock-screen-symbolic"
                label: i18n("Lock")
                optionEnabled: sessionManager.canLock
                onActivated: {
                    sessionManager.lock();
                    root.finishAction();
                }
                onNavigationRequested: direction => root.moveFocus(direction)
            }

            PowerOption {
                id: logoutOption
                readonly property bool shownForMenu: root.accountMode
                visible: shownForMenu
                iconSource: "system-log-out-symbolic"
                label: i18n("Sign out")
                optionEnabled: sessionManager.canLogout
                onActivated: {
                    sessionManager.requestLogout();
                    root.finishAction();
                }
                onNavigationRequested: direction => root.moveFocus(direction)
            }

            PowerOption {
                id: switchOption
                readonly property bool shownForMenu: root.accountMode
                visible: shownForMenu
                iconSource: "system-switch-user-symbolic"
                label: i18n("Switch user")
                optionEnabled: sessionManager.canSwitchUser && sessionManager.canLock
                onActivated: {
                    sessionManager.switchUser();
                    root.finishAction();
                }
                onNavigationRequested: direction => root.moveFocus(direction)
            }

            PowerOption {
                id: sleepOption
                readonly property bool shownForMenu: !root.accountMode && sessionManager.canSuspend && Plasmoid.configuration.showSleepButton
                visible: shownForMenu
                iconSource: "system-suspend-symbolic"
                label: i18n("Sleep")
                optionEnabled: sessionManager.canSuspend
                onActivated: {
                    sessionManager.suspend();
                    root.finishAction();
                }
                onNavigationRequested: direction => root.moveFocus(direction)
            }

            // Optional E823 clock glyph from the original Windows font.
            // Confirm the exact 26H2 shell role during desktop acceptance.
            PowerOption {
                id: hibernateOption
                readonly property bool shownForMenu: !root.accountMode && sessionManager.canHibernate
                visible: shownForMenu
                iconSource: "system-suspend-hibernate"
                label: i18n("Hibernate")
                optionEnabled: sessionManager.canHibernate
                onActivated: {
                    sessionManager.hibernate();
                    root.finishAction();
                }
                onNavigationRequested: direction => root.moveFocus(direction)
            }

            PowerOption {
                id: shutdownOption
                readonly property bool shownForMenu: !root.accountMode && sessionManager.canShutdown
                visible: shownForMenu
                iconSource: "system-shutdown-symbolic"
                label: i18n("Shut down")
                optionEnabled: sessionManager.canShutdown
                onActivated: {
                    sessionManager.requestShutdown();
                    root.finishAction();
                }
                onNavigationRequested: direction => root.moveFocus(direction)
            }

            PowerOption {
                id: rebootOption
                readonly property bool shownForMenu: !root.accountMode && sessionManager.canReboot && Plasmoid.configuration.showRestartButton
                visible: shownForMenu
                iconSource: "system-reboot-symbolic"
                label: i18n("Restart")
                optionEnabled: sessionManager.canReboot
                onActivated: {
                    sessionManager.requestReboot();
                    root.finishAction();
                }
                onNavigationRequested: direction => root.moveFocus(direction)
            }

            PlasmaComponents3.Label {
                id: noOptionsLabel
                visible: !root.accountMode && !root.hasAnyPowerOption
                width: powerColumn.width
                padding: Metrics.menuTextInset
                text: i18n("There are currently no power options available.")
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                color: Kirigami.Theme.disabledTextColor
                font: footerMetrics.font
            }
            }
        }

        // Consume unhandled keys while the popup owns focus, rather than
        // accidentally sending printable characters or shortcuts to Start search.
        Keys.onPressed: event => {
            event.accepted = true;
            if (event.key === Qt.Key_Escape) {
                root.close();
            } else if (event.key === Qt.Key_Up || event.key === Qt.Key_Backtab) {
                root.moveFocus(-1);
            } else if (event.key === Qt.Key_Down || event.key === Qt.Key_Tab) {
                root.moveFocus(event.modifiers & Qt.ShiftModifier ? -1 : 1);
            }
        }

        }
    }

    // ── Positioning logic ──────────────────────────────────────────────
    onWidthChanged: if (popup.visible) close()
    onHeightChanged: if (popup.visible) close()

    function toggleAt(button, account) {
        const sameAnchor = popup.visible && root.visualParent === button;
        if (popup.visible) close();
        if (sameAnchor) return;
        root.visualParent = button;
        root.accountMode = account;
        open();
    }

    function open() {
        if (!root.visualParent || !root.visualParent.visible || root.width <= 16 || root.height <= 16) return

        // Both the anchor and the bounds are in the Start scene's logical
        // coordinates, independent of global output position and DPR.
        const topLeft = root.visualParent.mapToItem(root, 0, 0);
        const bottomRight = root.visualParent.mapToItem(root,
            root.visualParent.width, root.visualParent.height);
        popup.anchorRect = Qt.rect(topLeft.x, topLeft.y,
            bottomRight.x - topLeft.x, bottomRight.y - topLeft.y);
        if (popup.height > 2 * Metrics.menuInset)
            popup.open();
    }

    function close() {
        popup.close();
    }
}
