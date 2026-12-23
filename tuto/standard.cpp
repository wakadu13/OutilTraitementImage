#include <iostream>

int main()
{
    std::cout << "__cplusplus = " << __cplusplus << '\n';

    if (__cplusplus >= 202302L)      std::cout << "C++23\n";
    else if (__cplusplus >= 202002L) std::cout << "C++20\n";
    else if (__cplusplus >= 201703L) std::cout << "C++17\n";
    else if (__cplusplus >= 201402L) std::cout << "C++14\n";
    else                             std::cout << "C++11 ou plus ancien\n";

    return 0;
}