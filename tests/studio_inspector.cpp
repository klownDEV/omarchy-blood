// Drive the actual views against the isolated programs supplied by studio.sh.
#include <QClipboard>
#include <QGuiApplication>
#include <QJsonDocument>
#include <QProcess>
#include <QQuickItem>
#include <QQuickWindow>
#include <QtTest/QTest>

static QQuickItem *visual(QQuickItem *parent, const QString &name) {
    if (parent->objectName() == name) return parent;
    for (auto *child : parent->childItems())
        if (auto *item = visual(child, name)) return item;
    return nullptr;
}

void testInspector(QQuickWindow *w, QObject *backend, bool doctor) {
    auto item = [w](const QString &name) {
        auto *found = visual(w->contentItem(), name);
        if (!found) qFatal("Missing inspector control");
        return found;
    };
    auto *health = item("doctorView");
    auto *inspector = item("shortcutView");
    auto *search = item("shortcutSearch");
    auto *list = item("shortcutList");
    auto *title = item("shortcutTitle");
    auto report = [&] { return health->property("report").toMap(); };
    auto groups = [&] { return inspector->property("rows").toList(); };
    auto running = [&] {
        int count = 0;
        for (auto *proc : backend->findChildren<QProcess *>())
            if (proc->arguments().contains("shortcuts") && proc->state() != QProcess::NotRunning) ++count;
        return count;
    };
    auto ready = [&](int page) {
        return w->property("page").toInt() == page && w->property("ready").toList().value(page).toBool()
            && !w->property("failed").toList().value(page).toBool();
    };
    auto shot = [&](const QString &file) {
        QTest::qWait(100);
        auto *last = item("helpButton");
        if (last->mapToScene(QPointF(last->width(), 0)).x() > w->width())
            qFatal("Navigation exceeds the window");
        for (int i = 0; i < 7; ++i) {
            auto *tab = item("viewTab" + QString::number(i));
            if (!tab->isVisible() || tab->width() < tab->implicitWidth() - 1)
                qFatal("Clipped tab %d", i);
        }
        if (QJsonDocument::fromVariant(report()).toJson().contains("PRIVATE_") ||
            QJsonDocument::fromVariant(groups()).toJson().contains("PRIVATE_"))
            qFatal("Private detail reached a Studio view");
        if (!w->grabWindow().save(file + ".png")) qFatal("No inspector image");
    };
    auto click = [&](const QString &name) {
        auto *action = item(name);
        QTest::mouseClick(w, Qt::LeftButton, Qt::NoModifier,
                          action->mapToScene(QPointF(action->width() / 2, action->height() / 2)).toPoint());
    };
    auto key = [w](Qt::Key k, Qt::KeyboardModifiers mods = Qt::NoModifier) { QTest::keyClick(w, k, mods); };
    auto type = [&](const QByteArray &text) {
        key(Qt::Key_A, Qt::ControlModifier);
        for (const auto c : text) QTest::keyClick(w, c);
    };
    auto expect = [&](int n, const QString &chord) {
        if (!QTest::qWaitFor([&] {
            return ready(5) && inspector->isVisible() && !inspector->property("waiting").toBool()
                && list->property("count").toInt() == n && title->property("text").toString() == chord;
        }, 3000)) qFatal("Unexpected shortcut selection, expected %d groups, got %d", n, list->property("count").toInt());
    };
    QGuiApplication::clipboard()->setText("unchanged");
    if (doctor) {
        if (!QTest::qWaitFor([&] { return ready(6) && health->isVisible(); }, 3500))
            qFatal("Doctor startup failed");
        if (report()["review"].toInt() != 2 || report()["passed"].toInt() != 4 ||
            health->property("currentId").toString() != "root_free_mib" ||
            item("doctorCommand")->property("text").toString() != "df -h /" || running() ||
            !w->property("names").toList().isEmpty()) qFatal("Unexpected Doctor summary or unrelated startup");
        shot("doctor");
        if (QGuiApplication::clipboard()->text() != "unchanged") qFatal("Doctor copied data without a click");
        click("copyDiagnostic");
        if (QGuiApplication::clipboard()->text() != "df -h /") qFatal("Unexpected Doctor clipboard value");
        key(Qt::Key_J);
        if (health->property("currentId").toString() != "system_services") qFatal("Doctor navigation failed");
        key(Qt::Key_Down);
        if (health->property("currentId").toString() != "user_services") qFatal("Missing user scope");
        shot("doctor-services");
        click("check-packages");
        if (item("doctorCommand")->property("text").toString() != "pacman -Dk") qFatal("Missing local package hint");
        key(Qt::Key_C, Qt::ControlModifier | Qt::ShiftModifier);
        if (QGuiApplication::clipboard()->text() != "pacman -Dk") qFatal("Doctor keyboard copy failed");
        QGuiApplication::clipboard()->setText("unchanged");
        w->resize(760, 540);
        qputenv("BLOOD_STUDIO_CASE", "config");
        key(Qt::Key_Space);
        if (!QTest::qWaitFor([&] { return ready(6) && report()["review"].toInt() == 3; }, 2500))
            qFatal("Config errors did not reach Doctor");
        shot("doctor-compact");
        qputenv("BLOOD_STUDIO_CASE", "offline");
        key(Qt::Key_R);
        if (!QTest::qWaitFor([&] { return ready(6) && report()["unavailable"].toInt() == 1; }, 2500))
            qFatal("Unreadable configuration must not pass");
        click("check-hyprland_errors");
        shot("doctor-offline");
        qputenv("BLOOD_STUDIO_CASE", "healthy");
        key(Qt::Key_R, Qt::ControlModifier);
        if (!QTest::qWaitFor([&] { return ready(6) && report()["passed"].toInt() == 6; }, 2500))
            qFatal("Doctor retry failed");
        shot("doctor-healthy");
        key(Qt::Key_6);
        expect(13, "SUPER + SHIFT + S");
        if (!report().isEmpty()) qFatal("Doctor retained old results");
    } else {
        expect(13, "SUPER + SHIFT + S");
        if (!QTest::qWaitFor([&] { return search->hasActiveFocus(); }, 1500) ||
            inspector->property("skipped").toInt() != 1 || inspector->property("overlaps").toInt() != 2 ||
            !inspector->property("conflict").toBool() || !w->property("names").toList().isEmpty() ||
            !report().isEmpty() || running() != 1) qFatal("Unexpected shortcut startup state");
        shot("shortcuts");
        type("q rjk 1234567");
        expect(0, "");
        if (search->property("text").toString() != "q rjk 1234567") qFatal("Key intercepted while typing");
        shot("shortcuts-none");
        type("win s");
        expect(2, "SUPER + SHIFT + S");
        key(Qt::Key_E, Qt::ControlModifier);
        expect(0, "");
        type("super shift s");
        expect(2, "SUPER + SHIFT + S");
        shot("shortcuts-exact");
        click("exactFilter");
        expect(2, "SUPER + SHIFT + S");
        key(Qt::Key_Down);
        if (inspector->property("conflict").toBool()) qFatal("Release counted as conflict");
        key(Qt::Key_O, Qt::ControlModifier);
        expect(1, "SUPER + SHIFT + S");
        key(Qt::Key_A, Qt::ControlModifier);
        key(Qt::Key_Backspace);
        expect(2, "SUPER + SHIFT + S");
        shot("shortcuts-conflicts");
        key(Qt::Key_Escape);
        if (search->hasActiveFocus()) qFatal("Shortcut search kept focus");
        key(Qt::Key_J);
        expect(2, "CTRL + ALT + T");
        click("overlapFilter");
        expect(13, "SUPER + SHIFT + S");
        key(Qt::Key_F, Qt::ControlModifier);
        type("m");
        expect(2, "SUPER + SHIFT + M");
        key(Qt::Key_Down);
        if (inspector->property("group").toMap()["context"].toInt() != 1)
            qFatal("Anonymous submap not reachable");
        w->resize(760, 540);
        shot("shortcuts-compact");
        qputenv("BLOOD_STUDIO_CASE", "offline");
        key(Qt::Key_R, Qt::ControlModifier);
        if (!QTest::qWaitFor([&] {
            return w->property("failed").toList().value(5).toBool() && groups().isEmpty() && !running();
        }, 3000)) qFatal("Stale shortcuts after failed refresh");
        shot("shortcuts-offline");
        qputenv("BLOOD_STUDIO_CASE", "empty");
        key(Qt::Key_R, Qt::ControlModifier);
        expect(0, "");
        shot("shortcuts-empty");
        qunsetenv("BLOOD_STUDIO_CASE");
        key(Qt::Key_R, Qt::ControlModifier);
        expect(13, "SUPER + SHIFT + S");
        if (!QTest::qWaitFor([&] { return search->hasActiveFocus(); }, 1200)) qFatal("Missing search focus after retry");
        key(Qt::Key_Escape);
        if (w->property("typing").toBool()) qFatal("Escape kept editor focus after retry (input=%d, view=%d, visible=%d, editing=%d)",
            search->hasActiveFocus(), inspector->hasActiveFocus(), search->isVisible(), inspector->property("editing").toBool());
        key(Qt::Key_7);
        if (!QTest::qWaitFor([&] { return ready(6) && !running() && groups().isEmpty(); }, 2500))
            qFatal("Page switch left page %d with %d active readers and %d groups", w->property("page").toInt(),
                   running(), int(groups().size()));
        key(Qt::Key_6);
        expect(13, "SUPER + SHIFT + S");
    }
    w->hide();
    if (!QTest::qWaitFor([&] { return !running() && groups().isEmpty() && search->property("text").toString().isEmpty(); }, 1500))
        qFatal("Shortcut reader or query retained in a hidden window");
    if (QGuiApplication::clipboard()->text() != "unchanged") qFatal("Unexpected automatic clipboard write");
}
