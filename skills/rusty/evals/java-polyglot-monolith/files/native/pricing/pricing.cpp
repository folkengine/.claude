// Volume discount kernel.
#include <string>
#include <vector>

struct Tier {
    long min_cents;
    int percent_off;
};

long discounted(long cents, const std::vector<Tier>& tiers, const std::string& currency) {
    if (currency.empty()) {
        return cents;
    }
    int best = 0;
    for (std::vector<Tier>::const_iterator it = tiers.begin(); it != tiers.end(); ++it) {
        if (cents >= it->min_cents && it->percent_off > best) {
            best = it->percent_off;
        }
    }
    return cents - cents * best / 100;
}
