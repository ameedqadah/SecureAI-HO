#pragma once

#include "handover-security.h"
#include "ns3/event-id.h"
#include "ns3/nstime.h"

#include <functional>
#include <optional>

namespace secureai
{
// One instance per UE and source gate. The configured endpoint pair serves one target.
class AsyncVerification
{
  public:
    struct Transaction
    {
        uint32_t id;
        uint16_t rnti;
        uint16_t target;
        ns3::Time started;
        uint64_t sequence{};
        double cryptoUs{};
    };

    using Send = std::function<bool(uint32_t, const Envelope&)>;
    using Decision = std::function<void(const Transaction&, bool, const char*)>;

    AsyncVerification(Endpoint* ue, Endpoint* target, uint16_t provisionedCell,
                      ns3::Time validity, std::function<bool(uint16_t)> connected,
                      Send sendRequest, Decision decide);
    ~AsyncVerification();
    AsyncVerification(const AsyncVerification&) = delete;
    AsyncVerification& operator=(const AsyncVerification&) = delete;
    void Nominate(uint16_t rnti, uint16_t target);
    void Withdraw(uint16_t rnti);
    void ConnectionLost();
    void Request(uint32_t id, const Envelope& request, uint16_t currentRnti, const Send& reply);
    void Confirmation(uint32_t id, const Envelope& reply);

  private:
    void Finish(uint32_t id, bool verified, const char* reason);
    Endpoint* m_ue;
    Endpoint* m_target;
    uint16_t m_cell;
    ns3::Time m_validity;
    std::function<bool(uint16_t)> m_connected;
    Send m_send;
    Decision m_decide;
    uint32_t m_lastId{};
    std::optional<Transaction> m_pending;
    ns3::EventId m_timeout;
};
}
