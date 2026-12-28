cmake_minimum_required(VERSION 3.22)
project(Hanwell VERSION 1.4.0 LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_OSX_DEPLOYMENT_TARGET "11.0" CACHE STRING "")

add_subdirectory(JUCE)
add_subdirectory(clap-juce-extensions EXCLUDE_FROM_ALL)
# Rootstock: the shared amp framework (header-only rootstock::dsp: half-band oversampling, ADAA, zero-delay feedback, knob laws, guards)
add_subdirectory(extern/rootstock)

juce_add_plugin(Hanwell
    COMPANY_NAME "Hanwell"
    COMPANY_WEBSITE "https://github.com/ClayShentrup/hanwell"
    BUNDLE_ID com.hanwell.amp
    PLUGIN_MANUFACTURER_CODE Hnwl
    PLUGIN_CODE Hn50
    FORMATS VST3 AU Standalone
    PRODUCT_NAME "Hanwell"
    DESCRIPTION "A JFET and class AB guitar amp, simulated from its circuit: one gain knob from a singing clean to full saturation"
    IS_SYNTH FALSE
    NEEDS_MIDI_INPUT FALSE
    NEEDS_MIDI_OUTPUT FALSE
    EDITOR_WANTS_KEYBOARD_FOCUS FALSE
    COPY_PLUGIN_AFTER_BUILD FALSE
    VST3_CATEGORIES Fx Distortion
    AU_MAIN_TYPE kAudioUnitType_Effect
    MICROPHONE_PERMISSION_ENABLED TRUE
    MICROPHONE_PERMISSION_TEXT "The standalone app needs audio input to hear your guitar.")

target_sources(Hanwell PRIVATE source/PluginProcessor.cpp source/PluginEditor.cpp)
target_compile_definitions(Hanwell PUBLIC JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0 JUCE_VST3_CAN_REPLACE_VST2=0)
target_link_libraries(Hanwell
    PRIVATE juce::juce_audio_utils
    PUBLIC juce::juce_recommended_config_flags juce::juce_recommended_lto_flags juce::juce_recommended_warning_flags)

clap_juce_extensions_plugin(TARGET Hanwell
    CLAP_ID "com.hanwell.amp"
    CLAP_FEATURES audio-effect distortion mono)

# tools
juce_add_console_app(hanwell_screenshot PRODUCT_NAME "hanwell_screenshot")
target_sources(hanwell_screenshot PRIVATE tools/screenshot.cpp source/PluginProcessor.cpp source/PluginEditor.cpp)
target_compile_definitions(hanwell_screenshot PRIVATE JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0 HANWELL_NO_PLUGIN_ENTRY=1)
target_link_libraries(hanwell_screenshot PRIVATE juce::juce_audio_utils juce::juce_gui_basics PUBLIC juce::juce_recommended_config_flags)

add_executable(hanwell_cli tools/hanwell_cli.cpp)
# the reference engine (tests/reference/, tools/reference_check.py) and the CPU benchmark (tools/hanwell_bench.cpp)
add_executable(hanwell_cli_ref tools/hanwell_cli.cpp)
target_compile_definitions(hanwell_cli_ref PRIVATE HW_REFERENCE=1)
add_executable(hanwell_bench tools/hanwell_bench.cpp)
# the converged ground truth (round 3): the same engine at 32x oversampling, for the reference set, convergence and standard checks
add_executable(hanwell_cli_ref32 tools/hanwell_cli.cpp)
target_compile_definitions(hanwell_cli_ref32 PRIVATE HW_OS=32)
# (1.4) the amp at 108 V and 132 V mains, and at 108 V with every supply part at its low end: what tools/amp_sanity.py's supply checks play through (the plug-in is the 120 V amp)
add_executable(hanwell_cli_108 tools/hanwell_cli.cpp)
target_compile_definitions(hanwell_cli_108 PRIVATE HW_MAINS=0.9)
add_executable(hanwell_cli_132 tools/hanwell_cli.cpp)
target_compile_definitions(hanwell_cli_132 PRIVATE HW_MAINS=1.1)
add_executable(hanwell_cli_108_low tools/hanwell_cli.cpp)
target_compile_definitions(hanwell_cli_108_low PRIVATE HW_MAINS=0.9 HW_LOW_END=1)

# tests: tests/hanwell_tests.cpp (run with ctest, or hanwell_tests --update to rewrite the goldens on purpose)
enable_testing()
add_executable(hanwell_tests tests/hanwell_tests.cpp)
add_test(NAME hanwell_tests COMMAND hanwell_tests)
# the same tests on the reference engine, against its own goldens (tests/golden/reference): it stays buildable as it was
add_executable(hanwell_tests_reference tests/hanwell_tests.cpp)
target_compile_definitions(hanwell_tests_reference PRIVATE HW_REFERENCE=1)
add_test(NAME hanwell_tests_reference COMMAND hanwell_tests_reference)
if(MSVC)
    target_link_options(hanwell_tests PRIVATE /STACK:8388608)
    target_link_options(hanwell_tests_reference PRIVATE /STACK:8388608)
endif()

# (1.4) the circuit's tables, solved once while building and embedded; hanwell_tables_test holds them to this source
include(cmake/HanwellTables.cmake)
hanwell_embed_tables(Hanwell)
hanwell_embed_tables(hanwell_screenshot)

# (1.4) the solvers and tables the tests above reach only through sound, each against its own exact solve
foreach(t pair_table_test output_solve_test effect_pop_test nan_sweep_test)
    add_executable(${t} tests/${t}.cpp)
    target_include_directories(${t} PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
    target_link_libraries(${t} PRIVATE rootstock::dsp Threads::Threads)
endforeach()
add_test(NAME pair_table_test COMMAND pair_table_test)
add_test(NAME output_solve_test COMMAND output_solve_test)
add_test(NAME nan_sweep_test COMMAND nan_sweep_test quick)   # every value the engine keeps with no argument: some minutes, before a release
# effect_pop_test reads a recording: tests/effect_pop.py runs it, 1 minute in the quick tier, 10 before a release

# (1.4) the real processor as a host drives it: reset and bypass leave nothing behind, and a 1.3 session opens as the same sound
foreach(t plugin_reset_test plugin_state_test)
    juce_add_console_app(${t} PRODUCT_NAME "${t}")
    target_sources(${t} PRIVATE tests/${t}.cpp source/PluginProcessor.cpp source/PluginEditor.cpp)
    target_include_directories(${t} PRIVATE source)
    target_compile_definitions(${t} PRIVATE JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0 HANWELL_NO_PLUGIN_ENTRY=1)
    target_link_libraries(${t} PRIVATE juce::juce_audio_utils juce::juce_gui_basics rootstock::dsp HanwellFonts PUBLIC juce::juce_recommended_config_flags)
    hanwell_embed_tables(${t})
endforeach()
add_test(NAME plugin_reset_test COMMAND plugin_reset_test)
add_test(NAME plugin_state_test COMMAND plugin_state_test ${CMAKE_CURRENT_SOURCE_DIR}/tests/state/session_131.bin)

foreach(t Hanwell hanwell_screenshot hanwell_cli hanwell_cli_ref hanwell_cli_ref32 hanwell_cli_108 hanwell_cli_132 hanwell_cli_108_low hanwell_bench hanwell_tests hanwell_tests_reference)
    target_link_libraries(${t} PRIVATE rootstock::dsp)
endforeach()

juce_add_binary_data(HanwellFonts SOURCES resources/Michroma-Regular.ttf)
target_link_libraries(Hanwell PRIVATE HanwellFonts)
target_link_libraries(hanwell_screenshot PRIVATE HanwellFonts)
