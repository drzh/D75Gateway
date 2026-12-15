cmake_minimum_required(VERSION 3.16)
project(d75rx LANGUAGES CXX)
# No FetchContent/downloads. Review and install the exact dependency first.
find_package(mbe-neo 2.2.0 EXACT CONFIG REQUIRED)
add_library(d75rx SHARED ../d75rx.cpp)
target_compile_features(d75rx PRIVATE cxx_std_17)
target_link_libraries(d75rx PRIVATE mbe_neo::mbe_shared)
set_target_properties(d75rx PROPERTIES CXX_VISIBILITY_PRESET hidden)

if(UNIX AND NOT ANDROID)
    set_target_properties(d75rx PROPERTIES INSTALL_RPATH "$ORIGIN")
endif()
install(TARGETS d75rx LIBRARY DESTINATION . RUNTIME DESTINATION .)
