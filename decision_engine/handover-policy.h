#pragma once

#include <optional>

namespace secureai
{

enum class HandoverAction
{
    Allow,
    Reject,
    Review
};

// A missing score means the radio and cryptographic policy operates on its own.
// A review withholds the request from the RRC handover path.
HandoverAction DecideHandover(bool verified, std::optional<double> riskScore);

} // namespace secureai
