#include <iostream>

int main()
{
    double total = 0.0;
    for (long i = 1; i <= 500'000'000; ++i)
        total += 1.0 / static_cast<double>(i);

    std::cout << total << '\n';
    return 0;
}