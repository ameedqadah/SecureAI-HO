#include "handover-policy.h"

#include <limits>
#include <stdexcept>

using secureai::DecideHandover;
using secureai::HandoverAction;

int
main()
{
    const std::optional<double> absent;
    const double nan = std::numeric_limits<double>::quiet_NaN();
    const double infinity = std::numeric_limits<double>::infinity();
    for (const auto score : {absent, std::optional<double>(0), std::optional<double>(1),
                             std::optional<double>(nan)})
    {
        if (DecideHandover(false, score) != HandoverAction::Reject)
        {
            throw std::runtime_error("Failed verification must always reject");
        }
    }

    if (DecideHandover(true, absent) != HandoverAction::Allow ||
        DecideHandover(true, 0) != HandoverAction::Allow ||
        DecideHandover(true, 0.799) != HandoverAction::Allow)
    {
        throw std::runtime_error("Verified handover with low or absent risk must allow");
    }
    for (const double score : {-0.1, 0.8, 1.0, 1.1, infinity, nan})
    {
        if (DecideHandover(true, score) != HandoverAction::Review)
        {
            throw std::runtime_error("High or malformed risk must require review");
        }
    }
}
