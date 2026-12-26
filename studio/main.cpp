#include <QClipboard>
#include <QDir>
#include <QFileSystemWatcher>
#include <QGuiApplication>
#include <QIcon>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLocale>
#include <QProcess>
#include <QQmlApplicationEngine>
#include <QQmlComponent>
#include <QQuickStyle>
#include <QQuickWindow>
#include <QRegularExpression>
#include <QSet>
#include <QTimer>
#include <QTranslator>
#include <utility>
#ifdef STUDIO_TEST
#include <QQuickItem>
#include <QTemporaryDir>
#include <QtTest/QTest>
void testCommandView(QQuickWindow *w, QObject *backend);
void testInspector(QQuickWindow *w, QObject *backend, bool doctor);
#endif

// The UI only requests read-only subcommands. The Blood CLI owns the data
// formats and filtering, including the allowlist for display properties.
class Studio final : public QTranslator {
    Q_OBJECT
    Q_PROPERTY(QString language READ language NOTIFY preferencesChanged)
    Q_PROPERTY(QColor accent READ accent NOTIFY preferencesChanged)
    Q_PROPERTY(int radius READ radius NOTIFY preferencesChanged)
    QFileSystemWatcher watcher;
    QTimer debounce;
    QJsonObject translations;
    QString currentLanguage;
    QColor accentColor;
    int corners = 0;
    QProcess *queries[7] = {};
    QProcess *stream = nullptr;
    int streamPage = -1;
    QTimer watchdog;
    QByteArray pending;
    int catalogSize = -1;
    bool searching = false;
    QString currentQuery;
    QString latestQuery;

    static QString executable() {
        return QCoreApplication::applicationDirPath() + "/omarchy-blood";
    }

    void stopStream(bool failed) {
        auto *proc = std::exchange(stream, nullptr);
        if (!proc) return;
        const int page = std::exchange(streamPage, -1);
        watchdog.stop();
        pending.clear();
        catalogSize = -1;
        searching = false;
        latestQuery.clear();
        currentQuery.clear();
        // A late signal from a previous view must never replace a new reading.
        proc->disconnect(this);
        if (proc->state() != QProcess::NotRunning) {
            connect(proc, &QProcess::finished, proc, &QObject::deleteLater);
            proc->kill();
        } else {
            proc->deleteLater();
        }
        if (failed) emit loaded(page, {}, false);
    }

    void submitQuery() {
        searching = true;
        currentQuery = latestQuery;
        const auto bytes = currentQuery.toUtf8() + '\n';
        watchdog.start();
        if (stream->write(bytes) != bytes.size()) stopStream(true);
    }

    // Reject partial replies. A damaged or mismatched CLI must never turn a
    // skipped check or unreadable binding into an apparent all-clear.
    static bool validShortcuts(const QJsonObject &obj) {
        const int total = obj["total"].toInt(-1);
        const int skipped = obj["skipped"].toInt(-1);
        if (total < 0 || total > 8192 || skipped < 0 || skipped > total || !obj["groups"].isArray()) return false;
        static const QSet<QString> events{"press", "release", "long_press", "click", "drag"};
        static const QRegularExpression chord(
            R"(\A(?:(?:SUPER|SHIFT|CTRL|ALT) \+ ){0,4}(?:[A-Za-z0-9_]{1,64}|(?:code|mouse):[0-9]{1,5})\z)");
        int overlaps = 0;
        QSet<int> seen;
        for (const auto &row : obj["groups"].toArray()) {
            const auto group = row.toObject();
            const auto positions = group["positions"].toArray();
            if (positions.isEmpty() || !events.contains(group["event"].toString()) ||
                group["context"].toInt(-1) < 0 || group["context"].toInt() > total ||
                !chord.match(group["chord"].toString()).hasMatch()) return false;
            if (positions.size() > 1) ++overlaps;
            for (const auto &pos : positions) {
                const int n = pos.toInt(-1);
                if (n <= 0 || n > total || seen.contains(n)) return false;
                seen.insert(n);
            }
        }
        return seen.size() + skipped == total && overlaps == obj["possible_overlaps"].toInt(-1);
    }

    static bool validDoctor(const QJsonObject &obj) {
        QSet<QString> checks{"tools", "packages", "hyprland_errors", "root_free_mib", "system_services", "user_services"};
        QSet<QString> tools{"omarchy", "hyprctl", "pacman", "df", "systemctl"};
        if (!obj["missing_tools"].isArray() || obj["minimum_free_mib"].toInt() <= 0) return false;
        const auto missing = obj["missing_tools"].toArray();
        for (const auto &name : missing)
            if (!tools.remove(name.toString())) return false;
        int passed = 0, review = 0, unavailable = 0;
        for (const auto &entry : obj["checks"].toArray()) {
            const auto check = entry.toObject();
            const auto id = check["id"].toString();
            const auto status = check["status"].toString();
            if (!checks.remove(id)) return false;
            if (status == "ok") ++passed;
            else if (status == "review") ++review;
            else if (status == "unavailable") ++unavailable;
            else return false;
            const auto value = check["value"];
            if (id == "tools" && value.toInt(-1) != missing.size()) return false;
            if (id == "packages" || status == "unavailable") {
                if (!value.isNull()) return false;
            } else if (value.toInteger(-1) < 0) return false;
        }
        return checks.isEmpty() && obj["passed"].toInt(-1) == passed &&
               obj["review"].toInt(-1) == review && obj["unavailable"].toInt(-1) == unavailable;
    }

    void readSearch(const QJsonDocument &reply) {
        // The first line holds the complete, visible catalog. Only indexes
        // cross the pipe after that. Idle sessions have no timeout.
        watchdog.stop();
        if (catalogSize < 0) {
            const auto obj = reply.object();
            if (streamPage == 5) {
                if (!validShortcuts(obj)) return stopStream(true);
                catalogSize = obj["groups"].toArray().size();
                emit loaded(5, obj.toVariantMap(), true);
                return;
            }
            const auto rows = obj["commands"].toArray();
            if (!obj["ok"].toBool() || !obj["commands"].isArray() || rows.size() > 4096)
                return stopStream(true);
            for (const auto &row : rows) {
                const auto record = row.toObject();
                if (record["route"].toString().isEmpty() || !record["summary"].isString() ||
                    !record["aliases"].isArray() || !record["examples"].isArray() ||
                    record["hidden"].toBool(true) || !record["requires_sudo"].isBool())
                    return stopStream(true);
            }
            catalogSize = rows.size();
            emit loaded(4, obj.toVariantMap(), true);
            return;
        }
        if (!searching || !reply.isArray() || reply.array().size() > catalogSize)
            return stopStream(true);
        for (const auto &value : reply.array()) {
            const auto index = value.toInt(-1);
            if (index < 0 || index >= catalogSize) return stopStream(true);
        }
        searching = false;
        // Coalesce bursts of typing and never paint a stale result.
        if (currentQuery != latestQuery) return submitQuery();
        emit searchResults(streamPage, reply.array().toVariantList());
    }

    void readStream() {
        pending += stream->readAllStandardOutput();
        while (stream) {
            const int limit = streamPage == 3 ? 4096 : catalogSize < 0 ? 4194304 : 65536;
            const auto end = pending.indexOf('\n');
            if (end < 0) {
                if (pending.size() > limit) stopStream(true);
                return;
            }
            if (end > limit) return stopStream(true);
            const auto reply = QJsonDocument::fromJson(pending.left(end));
            pending.remove(0, end + 1);
            if (streamPage == 4 || streamPage == 5) {
                readSearch(reply);
                continue;
            }
            const auto data = reply.object();
            const auto memory = data["memory_percent"].toDouble(-1);
            const auto cpu = data["cpu_percent"];
            if (memory < 0 || memory > 100 ||
                !(cpu.isNull() || (cpu.toDouble(-1) >= 0 && cpu.toDouble() <= 100)))
                return stopStream(true);
            watchdog.start();
            emit loaded(3, data.toVariantMap(), true);
        }
    }

    static QByteArray read(const QString &path, int maximum) {
        QFile file(path);
        if (!QFileInfo(path).isFile() || !file.open(QIODevice::ReadOnly)) return {};
        return file.read(maximum);
    }

    void preferences() {
        const auto config = qEnvironmentVariable("XDG_CONFIG_HOME", QDir::homePath() + "/.config") + "/omarchy";
        const auto state = QDir::homePath() + "/.local/state/omarchy/current";
        const QString langFile = config + "/language";
        const QString colors = state + "/theme/colors.toml";
        const auto old = watcher.files() + watcher.directories();
        if (!old.isEmpty()) watcher.removePaths(old);
        for (const QString &path : {config, langFile, state, colors})
            if (QFileInfo::exists(path)) watcher.addPath(path);
        auto language = QString::fromUtf8(read(langFile, 16)).trimmed();
        if (!QRegularExpression("^[a-z]{2,3}(-[A-Za-z]{2})?$").match(language).hasMatch()) language = "en";
        if (language != currentLanguage) {
            currentLanguage = language;
            translations = QJsonDocument::fromJson(read(":/i18n/" + language.section('-', 0, 0) + ".json", 65536)).object();
            const QLocale locale(language);
            QLocale::setDefault(locale);
            QGuiApplication::setLayoutDirection(locale.textDirection());
        }
        static const QRegularExpression accentLine(
            "(?m)^\\s*accent\\s*=\\s*[\"']?(#[\\da-fA-F]{6})[\"']?\\s*(?:#.*)?$");
        const auto match = accentLine.match(QString::fromUtf8(read(colors, 65536)));
        accentColor = QColor(match.hasMatch() ? match.captured(1) : "#FFD60A");
        emit preferencesChanged();
    }

public:
    Studio() {
        watchdog.setSingleShot(true);
        watchdog.setInterval(5000);
        connect(&watchdog, &QTimer::timeout, this, [this] { stopStream(true); });
        debounce.setSingleShot(true);
        debounce.setInterval(120);
        connect(&watcher, &QFileSystemWatcher::fileChanged, this, [this] { debounce.start(); });
        connect(&watcher, &QFileSystemWatcher::directoryChanged, this, [this] { debounce.start(); });
        connect(&debounce, &QTimer::timeout, this, &Studio::preferences);
        preferences();
        if (!qEnvironmentVariableIsEmpty("HYPRLAND_INSTANCE_SIGNATURE")) {
            auto *proc = new QProcess(this);
            connect(proc, &QProcess::finished, this, [this, proc](int code, QProcess::ExitStatus status) {
                if (code == 0 && status == QProcess::NormalExit) {
                    const auto obj = QJsonDocument::fromJson(proc->readAllStandardOutput()).object();
                    corners = qBound(0, obj["int"].toInt(), 32);
                    emit preferencesChanged();
                }
                proc->deleteLater();
            });
            QTimer::singleShot(1000, proc, &QProcess::kill);
            proc->start("hyprctl", {"getoption", "decoration:rounding", "-j"});
        }
    }
    ~Studio() override {
        for (auto *proc : findChildren<QProcess *>()) {
            proc->disconnect(this);
            if (proc->state() != QProcess::NotRunning) {
                proc->kill();
                proc->waitForFinished(1000);
            }
        }
    }
    QString language() const { return currentLanguage; }
    QColor accent() const { return accentColor; }
    int radius() const { return corners; }
    bool isEmpty() const override { return false; }
    QString translate(const char *, const char *source, const char *, int) const override {
        return translations.value(QString::fromUtf8(source)).toString();
    }
    Q_INVOKABLE void copyColor(const QString &value) {
        if (QRegularExpression("^#[0-9a-fA-F]{6}$").match(value).hasMatch())
            QGuiApplication::clipboard()->setText(value);
    }
    Q_INVOKABLE bool copyCommand(const QString &route) {
        // Only a command name, with no arguments, shell syntax or newline.
        static const QRegularExpression allowed(R"(\Aomarchy(?: [A-Za-z0-9][A-Za-z0-9_.-]*)+\z)");
        if (streamPage != 4 || route.size() > 256 || !allowed.match(route).hasMatch()) return false;
        QGuiApplication::clipboard()->setText(route);
        return true;
    }
    Q_INVOKABLE void filter(int page, const QString &query) {
        if (streamPage != page || catalogSize < 0) return;
        latestQuery = query.left(200).simplified();
        if (!searching) submitQuery();
    }
    Q_INVOKABLE void readPage(int page) {
        stopStream(false);
        if (page != 3 && page != 4 && page != 5) return;
        streamPage = page;
        stream = new QProcess(this);
        connect(stream, &QProcess::readyReadStandardOutput, this, &Studio::readStream);
        connect(stream, &QProcess::readyReadStandardError, this, [this] { stream->readAllStandardError(); });
        connect(stream, &QProcess::errorOccurred, this, [this] { stopStream(true); });
        connect(stream, &QProcess::finished, this, [this] { stopStream(true); });
        watchdog.start();
        const QStringList args = page == 3 ? QStringList{"system", "--watch"} :
                                 page == 4 ? QStringList{"commands", "--stream"} :
                                             QStringList{"shortcuts", "--stream"};
        stream->start(executable(), args);
    }
    Q_INVOKABLE void refresh(int page) {
        if (page < 0 || (page > 2 && page != 6) || queries[page]) return;
        static const QStringList commands[] = {{"theme", "catalog"}, {"battery", "--json"},
            {"monitor", "list", "--json"}, {}, {}, {}, {"doctor", "--json"}};
        auto *proc = new QProcess(this);
        proc->setStandardErrorFile(QProcess::nullDevice());
        queries[page] = proc;
        auto finish = [this, proc, page](bool success) {
            if (queries[page] != proc) return;
            queries[page] = nullptr;
            const auto buffer = proc->readAllStandardOutput().trimmed();
            const auto doc = QJsonDocument::fromJson(buffer);
            const bool missingBattery = page == 1 && buffer == "null";
            const bool valid = success && (doc.isObject() || missingBattery) && (page != 6 || validDoctor(doc.object()));
            emit loaded(page, valid ? doc.object().toVariantMap() : QVariantMap{}, valid);
            proc->deleteLater();
        };
        connect(proc, &QProcess::errorOccurred, this, [finish](QProcess::ProcessError e) {
            if (e == QProcess::FailedToStart) finish(false);
        });
        connect(proc, &QProcess::finished, this, [finish](int code, QProcess::ExitStatus status) {
            finish(code == 0 && status == QProcess::NormalExit);
        });
        QTimer::singleShot(page == 6 ? 14000 : 5000, proc, &QProcess::kill);
        proc->start(executable(), commands[page]);
    }
signals:
    void preferencesChanged();
    void loaded(int page, QVariantMap data, bool ok);
    void searchResults(int page, QVariantList indexes);
};

int main(int argc, char **argv) {
    // Load the real QML imports and the icon without opening a window, reading
    // preferences or starting any of the desktop readers.
    const bool check = argc == 2 && QByteArray(argv[1]) == "--check-runtime";
    if (check) {
        qputenv("QT_QPA_PLATFORM", "offscreen");
        qputenv("QT_QPA_PLATFORMTHEME", "basic");
        qputenv("QT_STYLE_OVERRIDE", "Fusion");
        qputenv("QT_QUICK_BACKEND", "software");
        qputenv("QML_DISABLE_DISK_CACHE", "1");
    }
    QGuiApplication app(argc, argv);
    app.setApplicationName("omarchy-blood-studio");
    app.setDesktopFileName("omarchy-blood-studio");
    app.setWindowIcon(QIcon(":/studio.svg"));
    QQuickStyle::setStyle("Material");
    if (check) {
        QQmlEngine engine;
        QQmlComponent ui(&engine, QUrl("qrc:/Main.qml"));
        if (!ui.isReady() || app.windowIcon().pixmap(32, 32).isNull()) {
            qCritical("Studio requires Qt Quick, Controls, Layouts, Material and SVG.");
            return 1;
        }
        return 0;
    }
    Studio studio;
    app.installTranslator(&studio);
    QQmlApplicationEngine engine;
    engine.setInitialProperties({{"backend", QVariant::fromValue(&studio)}});
    QObject::connect(&studio, &Studio::preferencesChanged, &engine, &QQmlEngine::retranslate);
    engine.load(QUrl("qrc:/Main.qml"));
    if (engine.rootObjects().isEmpty()) return 1;
#ifdef STUDIO_TEST
    auto *w = qobject_cast<QQuickWindow *>(engine.rootObjects().first());
    if (!w) return 2;
    if (app.arguments().contains("--shortcuts") || app.arguments().contains("--doctor")) {
        QTimer::singleShot(0, w, [w, &studio, &app] {
            testInspector(w, &studio, app.arguments().contains("--doctor"));
            QCoreApplication::quit();
        });
        return app.exec();
    }
    if (app.arguments().contains("--commands")) {
        QTimer::singleShot(0, w, [w, &studio] {
            testCommandView(w, &studio);
            QCoreApplication::quit();
        });
        return app.exec();
    }
    if (app.arguments().contains("--system")) {
        QTimer::singleShot(0, w, [w] {
            if (!QTest::qWaitFor([w] {
                return w->property("page").toInt() == 3 && w->property("watching").toBool() &&
                       w->property("ready").toList().value(3).toBool() &&
                       !w->property("failed").toList().value(3).toBool();
            }, 2500)) qFatal("System startup failed");
            if (!w->property("names").toList().isEmpty()) qFatal("Loaded unused themes on startup");
            w->hide();
            if (!QTest::qWaitFor([w] { return !w->property("watching").toBool(); }, 1500))
                qFatal("Reader active in hidden window");
            QCoreApplication::quit();
        });
        return app.exec();
    }
    QTimer::singleShot(600, w, [w, &studio] {
        auto check = [w](bool ok, const QString &name) {
            if (!ok) qFatal("Studio test failed: %s", qPrintable(name));
            const auto image = w->grabWindow();
            if (image.isNull() || !image.save(name + ".png")) qFatal("No test image");
            auto *plot = w->findChild<QQuickItem *>("historyPlot");
            if (plot && plot->isVisible()) {
                if (plot->height() < 100 || plot->width() < 500) qFatal("Graph collapsed");
                const auto origin = plot->mapToScene(QPointF(0, 0));
                const auto area = QRectF(origin, plot->size());
                const auto region = image.copy(QRectF(area.topLeft() * image.devicePixelRatio(),
                                                      area.size() * image.devicePixelRatio()).toRect());
                int colored = 0;
                for (int y = 0; y < region.height(); ++y)
                    for (int x = 0; x < region.width(); ++x)
                        if (region.pixelColor(x, y).value() > 150) ++colored;
                if (colored < 400) qFatal("Graph traces are missing");
            }
        };
        check(w->property("names").toList().size() > 1, "themes");
        const auto before = w->property("selected").toInt();
        QTest::keyClick(w, Qt::Key_Down);
        QTest::qWait(100);
        check(w->property("selected").toInt() != before, "next");
        QTest::keyClick(w, Qt::Key_2);
        QTest::qWait(350);
        check(w->property("battery").toMap().value("percentage").toInt() == 64, "battery");
        QTest::keyClick(w, Qt::Key_3);
        QTest::qWait(350);
        check(w->property("screens").toList().size() == 2, "monitors");
        auto *view = w->findChild<QObject *>("systemView");
        if (!view || qEnvironmentVariableIsEmpty("OMARCHY_BLOOD_SYSTEM_ROOT"))
            qFatal("System fixture missing");
        auto samples = [view] { return view->property("samples").toList(); };
        auto running = [&studio] {
            for (auto *proc : studio.findChildren<QProcess *>())
                if (proc->arguments().contains("--watch") && proc->state() != QProcess::NotRunning)
                    return true;
            return false;
        };
        QTest::keyClick(w, Qt::Key_4);
        if (!QTest::qWaitFor([&] { return samples().size() >= 2; }, 4000))
            qFatal("No live JSON lines");
        auto point = samples().last().toMap();
        if (point["memory_percent"].toDouble() != 37.5 || point["temperature_c"].toDouble() != 54.75)
            qFatal("Unexpected synthetic readings");
        // Fill one minute with invented data so each graph point and both
        // ends of the rolling buffer are exercised without a minute-long test.
        for (int i = 0; i < 68; ++i) {
            const int peak = (i >= 16 && i < 25) ? 34 : (i >= 42 && i < 46 ? 56 : 0);
            point["cpu_percent"] = 12 + (i * 13 + i * i) % 17 + peak + (i > 54 ? 11 : 0);
            const int used = 5734400 + (i > 16 ? 1228800 : 0) + (i > 42 ? 409600 : 0) + i * 8192;
            point["memory_used_kib"] = used;
            point["memory_available_kib"] = 16777216 - used;
            point["memory_percent"] = 100.0 * used / 16777216;
            emit studio.loaded(3, point, true);
        }
        QTest::qWait(100);
        check(samples().size() == 61 && running(), "system");
        QTest::keyClick(w, Qt::Key_Space);
        if (!QTest::qWaitFor([&] { return !running(); }, 1500)) qFatal("Pause did not stop the reader");
        QTest::keyClick(w, Qt::Key_Left);
        QTest::qWait(80);
        check(view->property("age").toInt() == 1 && w->property("paused").toBool(), "paused");
        QTest::keyClick(w, Qt::Key_Right);
        w->resize(760, 540);
        QTest::qWait(100);
        check(view->property("age").toInt() == 0, "system-compact");
        QTemporaryDir empty;
        if (!empty.isValid()) qFatal("Cannot create isolated fixture");
        const auto root = qgetenv("OMARCHY_BLOOD_SYSTEM_ROOT");
        qputenv("OMARCHY_BLOOD_SYSTEM_ROOT", empty.path().toUtf8());
        QTest::keyClick(w, Qt::Key_Space);
        if (!QTest::qWaitFor([&] { return w->property("failed").toList().value(3).toBool(); }, 2500))
            qFatal("A missing system reader must show an error");
        check(samples().isEmpty() && !running(), "system-error");
        qputenv("OMARCHY_BLOOD_SYSTEM_ROOT", root);
        QTest::keyClick(w, Qt::Key_Space);
        if (!QTest::qWaitFor([&] { return samples().size() == 1 && running(); }, 2000))
            qFatal("System reader retry failed");
        QTest::keyClick(w, Qt::Key_1);
        if (!QTest::qWaitFor([&] { return !running() && samples().isEmpty(); }, 1200))
            qFatal("Hidden system reader still running");
        QTest::qWait(120);
        check(w->property("page").toInt() == 0, "compact");
        QCoreApplication::quit();
    });
#endif
    return app.exec();
}
#include "main.moc"
