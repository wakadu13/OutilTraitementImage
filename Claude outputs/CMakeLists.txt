cmake_minimum_required(VERSION 3.24)
project(td1_cpp LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(OpenCV REQUIRED COMPONENTS core imgproc imgcodecs highgui)

# Ajoute un executable construit a partir d'un seul fichier source
function(ajouter_programme nom source)
  add_executable(${nom} ${source})
  target_link_libraries(${nom} PRIVATE ${OpenCV_LIBS})
  target_include_directories(${nom} PRIVATE src exercices)
  if(MSVC)
    target_compile_options(${nom} PRIVATE /W3 /utf-8)
  else()
    target_compile_options(${nom} PRIVATE -Wall -Wextra)
  endif()
endfunction()

# Le TD1 d'origine
ajouter_programme(td1 src/td1.cpp)

# Un executable par fichier .cpp du dossier exercices/ (meme nom, sans l'extension)
file(GLOB EXERCICES CONFIGURE_DEPENDS exercices/*.cpp)
foreach(source ${EXERCICES})
  get_filename_component(nom ${source} NAME_WE)
  ajouter_programme(${nom} ${source})
endforeach()
