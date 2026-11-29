#include "handover-security.h"

#include <iostream>
#include <stdexcept>

using namespace secureai;

void
Expect(Verdict actual, Verdict expected, const char* caseName)
{
    if (actual != expected)
    {
        throw std::runtime_error(caseName);
    }
    std::cout << "PASS " << caseName << '\n';
}

int
main()
{
    const auto secret = GenerateSecret();
    const LinkIdentity link{2, 1, 2};
    Endpoint ue(secret, link, Role::Ue);
    Endpoint target(secret, link, Role::Target);
    Endpoint other(GenerateSecret(), link, Role::Target);
    Endpoint otherCell(secret, {2, 1, 3}, Role::Target);
    const auto request = ue.Seal(10, 4);
    auto corrupted = request;
    corrupted.tag[0] ^= 1;
    Expect(target.Verify(corrupted, 10, 4), Verdict::Integrity, "invalid tag");
    Expect(other.Verify(request, 10, 4), Verdict::Integrity, "different credential");
    Expect(otherCell.Verify(request, 10, 4), Verdict::Integrity, "different target binding");
    Expect(target.Verify(request, 10, 5), Verdict::Context, "wrong context");
    Expect(target.Verify(request, 9, 4), Verdict::Freshness, "future timestamp");
    Expect(target.Verify(request, 111, 4), Verdict::Freshness, "expired timestamp");
    Expect(target.Verify(request, 110, 4), Verdict::Accepted, "valid request after rejected inputs");
    Expect(target.Verify(request, 110, 4), Verdict::Sequence, "duplicate request");
    const auto response = target.Seal(110, request.sequence);
    Expect(ue.Verify(response, 110, request.sequence + 1), Verdict::Context, "wrong confirmation");
    Expect(ue.Verify(response, 110, request.sequence), Verdict::Accepted, "valid confirmation");
}
