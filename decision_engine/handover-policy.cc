#include "handover-policy.h"

#include <cmath>

namespace secureai
{

HandoverAction
DecideHandover(bool verified, std::optional<double> riskScore)
{
    if (!verified)
    {
        return HandoverAction::Reject;
    }

    constexpr double reviewThreshold = 0.8;
    if (riskScore &&
        (!std::isfinite(*riskScore) || *riskScore < 0 || *riskScore >= reviewThreshold))
    {
        return HandoverAction::Review;
    }
    return HandoverAction::Allow;
}

} // namespace secureai
