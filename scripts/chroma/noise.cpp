#include "core/rng_mt19937.hpp"
#include <cstdio>
#include <cstdlib>
int main(int argc, char **argv) {
  if (argc != 3)
    return 1;
  MT19937RNG rng(std::strtoull(argv[1], nullptr, 10));
  auto x = rng.randn(std::strtoul(argv[2], nullptr, 10));
  return std::fwrite(x.data(), sizeof(float), x.size(), stdout) != x.size();
}
