cmake_minimum_required(VERSION 3.24)
project(td1_cpp LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(OpenCV REQUIRED COMPONENTS core imgproc imgcodecs highgui)

add_executable(td1 src/td1.cpp)
target_link_libraries(td1 PRIVATE ${OpenCV_LIBS})

if(MSVC)
  target_compile_options(td1 PRIVATE /W4 /utf-8)
else()
  target_compile_options(td1 PRIVATE -Wall -Wextra)
endif()
