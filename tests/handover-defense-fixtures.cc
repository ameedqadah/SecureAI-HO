#include "handover-security.h"

#include <iostream>
#include <string_view>

using namespace secureai;

namespace
{

std::string_view
Name(Verdict verdict)
{
    switch (verdict)
    {
    case Verdict::Accepted:
        return "accepted";
    case Verdict::Integrity:
        return "integrity";
    case Verdict::Freshness:
        return "freshness";
    case Verdict::Sequence:
        return "sequence";
    case Verdict::Context:
        return "context";
    }
    return "unknown";
}

} // namespace

int
main()
{
    const auto credential = GenerateSecret();
    const LinkIdentity link{2, 1, 2};
    Endpoint ue(credential, link, Role::Ue);
    Endpoint target(credential, link, Role::Target);
    Endpoint differentTarget(credential, {2, 1, 3}, Role::Target);
    Endpoint differentCredential(GenerateSecret(), link, Role::Target);
    constexpr uint64_t context = 4;
    unsigned int failures = 0;
    unsigned int row = 0;

    std::cout << "fixture_version,event_id,scenario,ground_truth,time_ms,sequence,expected_verdict,"
                 "observed_verdict\n";
    auto check = [&](std::string_view scenario,
                     std::string_view label,
                     Endpoint& receiver,
                     const Envelope& envelope,
                     uint64_t time,
                     uint64_t expectedContext,
                     Verdict expected) {
        const auto observed = receiver.Verify(envelope, time, expectedContext);
        failures += observed != expected;
        std::cout << "1," << ++row << ',' << scenario << ',' << label << ',' << time << ','
                  << envelope.sequence << ',' << Name(expected) << ',' << Name(observed) << '\n';
    };

    const auto original = ue.Seal(10, context);
    check("normal", "valid", target, original, 10, context, Verdict::Accepted);
    check("duplicate", "invalid", target, original, 11, context, Verdict::Sequence);
    const auto candidate = ue.Seal(20, context);
    check("unknown_credential", "invalid", differentCredential, candidate, 20, context,
          Verdict::Integrity);
    check("target_mismatch", "invalid", differentTarget, candidate, 20, context,
          Verdict::Integrity);
    auto invalid = candidate;
    invalid.tag[0] ^= 1;
    check("invalid_tag", "invalid", target, invalid, 20, context, Verdict::Integrity);
    check("context_mismatch", "invalid", target, candidate, 20, context + 1, Verdict::Context);
    check("expired", "invalid", target, candidate, 121, context, Verdict::Freshness);
    const auto recovery = ue.Seal(122, context);
    check("valid_after_rejection", "valid", target, recovery, 123, context, Verdict::Accepted);

    // The same burst can arise from legitimate or suspicious behavior. The endpoint
    // authenticates each message independently, and the fixture records both labels.
    for (const auto scenario : {"benign_burst", "abnormal_burst"})
    {
        const bool benign = std::string_view(scenario) == "benign_burst";
        const uint64_t start = benign ? 200 : 400;
        for (uint64_t tick = start; tick < start + 8; ++tick)
        {
            const auto envelope = ue.Seal(tick, context);
            check(scenario, benign ? "valid" : "anomalous", target, envelope, tick, context,
                  Verdict::Accepted);
        }
    }

    return failures == 0 && std::cout ? 0 : 1;
}
