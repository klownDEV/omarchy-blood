QT += core gui qml quick quickcontrols2
CONFIG += c++17 release
TARGET = omarchy-blood-studio
TEMPLATE = app
SOURCES += main.cpp
RESOURCES += resources.qrc
QMAKE_CXXFLAGS += -ffile-prefix-map=$$PWD=. -ffile-prefix-map=$$OUT_PWD=.
contains(CONFIG, studio_test) {
    QT += testlib
    SOURCES += ../tests/studio_commands.cpp ../tests/studio_inspector.cpp
    DEFINES += STUDIO_TEST
    TARGET = studio-test
}
