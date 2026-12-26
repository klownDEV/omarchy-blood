// Run only with the isolated fixtures and offscreen platform in studio.sh.
#include <QClipboard>
#include <QGuiApplication>
#include <QProcess>
#include <QQuickItem>
#include <QQuickWindow>
#include <QTemporaryDir>
#include <QtTest/QTest>

void testCommandView(QQuickWindow *w, QObject *backend) {
    auto *guide = w->findChild<QQuickItem *>("commandView");
    auto *search = w->findChild<QQuickItem *>("commandSearch");
    auto *list = w->findChild<QQuickItem *>("commandList");
    auto *details = w->findChild<QQuickItem *>("commandDetails");
    auto *title = w->findChild<QQuickItem *>("commandTitle");
    auto *copy = w->findChild<QQuickItem *>("copyCommand");
    if (!guide || !search || !list || !details || !title || !copy) qFatal("Missing command view");
    auto running = [backend] {
        int n = 0;
        for (auto *proc : backend->findChildren<QProcess *>())
            if (proc->arguments().contains("--stream") && proc->state() != QProcess::NotRunning)
                n++;
        return n;
    };
    auto loaded = [&] {
        return w->property("page").toInt() == 4 && guide->isVisible() && search->hasActiveFocus() &&
               running() == 1 && guide->property("rows").toList().size() == 10;
    };
    auto count = [list] { return list->property("count").toInt(); };
    auto route = [title] { return title->property("text").toString(); };
    auto expect = [&](int rows, const QString &name) {
        if (!QTest::qWaitFor([&] {
            return !guide->property("waiting").toBool() && count() == rows && route() == name;
        }, 2000)) qFatal("Unexpected command results (%d rows, expected %d)", count(), rows);
    };
    auto shot = [w](const QString &file) {
        QTest::qWait(100);
        if (!w->grabWindow().save(file + ".png")) qFatal("No command image");
    };
    auto type = [w](const QByteArray &text) {
        QTest::keyClick(w, Qt::Key_A, Qt::ControlModifier);
        for (const auto c : text) QTest::keyClick(w, c);
    };
    if (!QTest::qWaitFor(loaded, 3500)) qFatal("Command startup failed");
    if (!w->property("names").toList().isEmpty()) qFatal("Read unused stock themes");
    expect(10, "omarchy audio output volume");
    shot("commands");
    type("q rjk 12345");
    expect(0, "");
    if (search->property("text").toString() != "q rjk 12345" || w->property("page").toInt() != 4)
        qFatal("A shortcut intercepted the query");
    shot("commands-empty");
    type("screenshot");
    expect(3, "omarchy capture screenshot");
    shot("commands-search");
    QTest::keyClick(w, Qt::Key_Down);
    expect(3, "omarchy capture qr");
    QTest::keyClick(w, Qt::Key_Up);
    expect(3, "omarchy capture screenshot");
    QTest::mouseClick(w, Qt::LeftButton, Qt::NoModifier,
                      copy->mapToScene(QPointF(copy->width() / 2, copy->height() / 2)).toPoint());
    if (QGuiApplication::clipboard()->text() != "omarchy capture screenshot")
        qFatal("Copy must contain only the canonical command name");
    bool accepted = true;
    if (!QMetaObject::invokeMethod(backend, "copyCommand", Q_RETURN_ARG(bool, accepted),
                                   Q_ARG(QString, QString("omarchy example\nextra"))) || accepted)
        qFatal("Unexpected multi-line clipboard value");
    QTest::keyClick(w, Qt::Key_Escape);
    if (search->hasActiveFocus()) qFatal("Search kept focus");
    QTest::keyClick(w, Qt::Key_J);
    expect(3, "omarchy capture qr");
    QTest::keyClick(w, Qt::Key_F, Qt::ControlModifier);
    if (!search->hasActiveFocus()) qFatal("Cannot focus command search");
    search->setProperty("text", QString::fromUtf8("skärmdump"));
    expect(3, "omarchy capture screenshot");
    w->resize(760, 540);
    shot("commands-compact");
    QTest::keyClick(w, Qt::Key_PageDown);
    if (details->property("contentY").toReal() <= 0) qFatal("Cannot scroll command details");
    QTest::keyClick(w, Qt::Key_PageUp);
    if (details->property("contentY").toReal() != 0) qFatal("Cannot return to the top");
    type("screenrecording");
    expect(1, "omarchy capture screenrecording");
    shot("commands-long");
    type("starta om wifi");
    expect(1, "omarchy restart wifi");
    if (!guide->property("command").toMap().value("requires_sudo").toBool())
        qFatal("Missing sudo notice");
    shot("commands-sudo");
    QTest::keyClick(w, Qt::Key_C, Qt::ControlModifier | Qt::ShiftModifier);
    if (QGuiApplication::clipboard()->text() != "omarchy restart wifi") qFatal("Keyboard copy failed");
    QTest::keyClick(w, Qt::Key_Return);
    if (search->hasActiveFocus()) qFatal("Enter must return to browsing");
    QTest::keyClick(w, Qt::Key_F1);
    shot("commands-help");
    QTest::keyClick(w, Qt::Key_Escape);
    QTest::qWait(250);

    // Loss of the source directory must discard all old results. Restore it
    // and repeat the active query without a restart or an extra reader.
    QTemporaryDir empty;
    if (!empty.isValid()) qFatal("Cannot isolate command fixture");
    const auto previous = qgetenv("OMARCHY_PATH");
    qputenv("OMARCHY_PATH", empty.path().toUtf8());
    QTest::keyClick(w, Qt::Key_R, Qt::ControlModifier);
    if (!QTest::qWaitFor([&] {
        return w->property("failed").toList().value(4).toBool() &&
               guide->property("rows").toList().isEmpty() && !running();
    }, 2500)) qFatal("Command refresh did not surface a missing catalog");
    shot("commands-error");
    qputenv("OMARCHY_PATH", previous);
    QTest::keyClick(w, Qt::Key_R, Qt::ControlModifier);
    if (!QTest::qWaitFor(loaded, 2500)) qFatal("Cannot restore command catalog");
    expect(1, "omarchy restart wifi");
    QTest::keyClick(w, Qt::Key_Escape);
    QTest::keyClick(w, Qt::Key_4);
    if (!QTest::qWaitFor([&] {
        return w->property("watching").toBool() && !running() && search->property("text").toString().isEmpty();
    }, 2500)) qFatal("Leaving the view retained the command session");
    QTest::keyClick(w, Qt::Key_5);
    if (!QTest::qWaitFor(loaded, 2500)) qFatal("Cannot switch back to commands");
    expect(10, "omarchy audio output volume");
    w->hide();
    if (!QTest::qWaitFor([&] { return !running(); }, 1500)) qFatal("Reader active in hidden view");
}
