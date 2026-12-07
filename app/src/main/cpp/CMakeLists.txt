cmake_minimum_required(VERSION 3.22.1)
project(hearassist LANGUAGES CXX)

add_library(hearassist SHARED native_audio.cpp)

find_package(oboe REQUIRED CONFIG)

target_compile_features(hearassist PRIVATE cxx_std_17)
target_compile_options(hearassist PRIVATE
    -O3
    -Wall
    -Wextra
    -Werror=return-type
    -fno-exceptions
    -fno-rtti
)

target_link_libraries(hearassist PRIVATE oboe::oboe log android)
