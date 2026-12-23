cmake_minimum_required(VERSION 3.20)
project(Tuto LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
set(CMAKE_CXX_EXTENSIONS OFF) # -std=c++20 au lieu de -std=gnu++20
add_compile_options(-Wall -Wextra -Wpedantic -Wsign-conversion)

add_executable(hello1 hello.cpp)
add_executable(standard1 standard.cpp)
