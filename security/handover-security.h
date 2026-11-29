#pragma once

#include <array>
#include <cstdint>

namespace secureai
{

using Secret = std::array<unsigned char, 32>;

struct LinkIdentity
{
    uint64_t ue;
    uint16_t source;
    uint16_t target;
};

enum class Role : uint8_t
{
    Ue = 1,
    Target = 2
};

struct Envelope
{
    uint64_t sequence;
    uint64_t issuedMs;
    std::array<unsigned char, 8> ciphertext;
    std::array<unsigned char, 16> tag;
};

enum class Verdict
{
    Accepted,
    Integrity,
    Freshness,
    Sequence,
    Context
};

Secret GenerateSecret();

class Endpoint
{
  public:
    Endpoint(const Secret& root, LinkIdentity link, Role role);
    ~Endpoint();
    Endpoint(const Endpoint&) = delete;
    Endpoint& operator=(const Endpoint&) = delete;

    Envelope Seal(uint64_t nowMs, uint64_t context);
    Verdict Verify(const Envelope& message, uint64_t nowMs, uint64_t expectedContext);

  private:
    Secret m_sendKey;
    Secret m_receiveKey;
    uint64_t m_sent{0};
    uint64_t m_received{0};
};

} // namespace secureai
