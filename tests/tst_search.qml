import QtQuick
import QtTest
import "../vendor/plasma/plasmoids/org.kde.windowsmodern.startmenu/contents/ui/pages" as Pages

Item {
    width: 780
    height: 620
    function i18n(message) { return message; }
    ListModel { id: sample }
    Pages.SearchPage {
        id: page
        anchors.fill: parent
        searching: true
        resultsView.model: sample
    }
    TestCase {
        name: "SearchHeadings"
        when: windowShown

        function fill(categories) {
            sample.clear()
            for (const category of categories)
                sample.append({category, enabled: true, display: category + " result",
                               decoration: "help-about", subtext: ""})
        }

        function headings() {
            const found = []
            function collect(item) {
                if (!item.visible)
                    return
                if (item.objectName === "wmSearchCategory")
                    found.push({name: item.section, y: item.mapToItem(page, 0, 0).y})
                for (const child of item.children)
                    collect(child)
            }
            collect(page.resultsView.contentItem)
            return found.sort((a, b) => a.y - b.y).map(h => h.name)
        }

        function checkHeadings(expected) {
            tryVerify(() => JSON.stringify(headings()) === JSON.stringify(expected), 1500)
        }

        function test_query_changes() {
            const launcher = "ArtCraft Launcher"
            const store = "Software Center"
            for (let i = 0; i < 4; ++i) {
                fill(["Applications", "System Settings", "Global Shortcuts"])
                checkHeadings(["Applications", "System Settings", "Global Shortcuts"])
                fill([launcher, store, store])
                checkHeadings([launcher, store])
                const height = page.resultsView.itemAtIndex(0).height
                page.toggleCollapsed(launcher)
                tryCompare(page.resultsView.itemAtIndex(0), "height", height - 44)
                compare(headings(), [launcher, store])
                page.toggleCollapsed(launcher)
                tryCompare(page.resultsView.itemAtIndex(0), "height", height)
                sample.move(0, 2, 1)
                checkHeadings([store, launcher])
                sample.remove(2)
                checkHeadings([store])
                sample.clear()
                checkHeadings([])
            }
        }
    }
}
