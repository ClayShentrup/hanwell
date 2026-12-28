# The circuit's tables, solved once while building and embedded, so that no user waits for them (11 s of CPU on every core when a
# host first prepares Hanwell; replayed, 0.3 s). hanwell_tables records them from the engine's own sources; since the recording
# depends on that program and the program on the headers, a changed circuit records them again. The recording holds every value its tables
# come from, and hw::useTables() turns down one that differs from these sources in any of them; it also solves some points of
# every table afresh as it loads them, and tests/tables_test.cpp compares all of them.
#
#   include(cmake/HanwellTables.cmake)        after JUCE and Rootstock are added, and after enable_testing()
#   hanwell_embed_tables(Hanwell)             for each target that compiles source/PluginProcessor.cpp
#
# SPDX-License-Identifier: AGPL-3.0-or-later
add_executable(hanwell_tables ${CMAKE_CURRENT_SOURCE_DIR}/tools/hanwell_tables.cpp)
target_link_libraries(hanwell_tables PRIVATE rootstock::dsp)
find_package(Threads REQUIRED)
target_link_libraries(hanwell_tables PRIVATE Threads::Threads)

set(HANWELL_TABLES_BIN ${CMAKE_CURRENT_BINARY_DIR}/hanwell_tables.bin)
add_custom_command(OUTPUT ${HANWELL_TABLES_BIN}
    COMMAND hanwell_tables ${HANWELL_TABLES_BIN}
    DEPENDS hanwell_tables
    COMMENT "Solving Hanwell's circuit tables (a few seconds)"
    VERBATIM)
juce_add_binary_data(HanwellTables HEADER_NAME HanwellTables.h NAMESPACE HanwellTables SOURCES ${HANWELL_TABLES_BIN})

function(hanwell_embed_tables target)
    target_link_libraries(${target} PRIVATE HanwellTables)
    target_compile_definitions(${target} PRIVATE HW_EMBED_TABLES=1)
endfunction()

add_executable(hanwell_tables_test ${CMAKE_CURRENT_SOURCE_DIR}/tests/tables_test.cpp)
target_link_libraries(hanwell_tables_test PRIVATE rootstock::dsp Threads::Threads)
hanwell_embed_tables(hanwell_tables_test)
add_test(NAME hanwell_tables_test COMMAND hanwell_tables_test)
